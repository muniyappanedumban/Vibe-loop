"""Clear sound and picture: OFF = today's app; the admin's range; the editing filters, run for real."""
from pathlib import Path
import re, subprocess
import pytest
from app import clear_sound as CS, config, render as R
from app.config_resolver import BASE

STD = CS.Range().model_dump()

def put(client, h, rng, was=STD, reason="sound range"): return client.put("/admin/sound/range", headers=h, json={"range": rng, "was": was, "reason": reason})
def mine(client, h): return client.get("/app-config", headers=h).json()["sound"]
def switch(m, *keys):
    from app.cache import cache
    m.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in keys: m.setitem(BASE["features"], k, True)
    cache.clear()

def test_off_by_default_and_the_main_switch_rules_the_rest(client, riya, monkeypatch):
    assert all(BASE["features"][k] is False for k in (CS.MAIN, *CS.PARTS.values()))
    assert mine(client, riya) is None
    switch(monkeypatch, "clearEdit"); assert mine(client, riya) is None      # a part without the main switch is nothing
    switch(monkeypatch, "clearSound"); s = mine(client, riya)
    assert s["edit"] is True and s["calls"] is False and s["range"] == STD

def test_the_admin_range_is_checked_recorded_and_reaches_people(client, admin, riya, monkeypatch):
    switch(monkeypatch, "clearSound")
    assert client.get("/admin/sound/range", headers=riya).status_code == 403 and put(client, riya, STD).status_code == 403
    assert client.get("/admin/sound/range", headers=admin).json()["limits"]["volumeMax"] == [100, 200]
    new = {**STD, "volumeMax": 150, "headphonesMax": 125, "volumeStep": 5}
    for bad in ({"volumeMax": 201}, {"headphonesMax": 175, "volumeMax": 150}, {"volumeStep": 0}, {"pictureMax": 300}): assert put(client, admin, {**STD, **bad}).status_code == 422
    assert put(client, admin, new, reason="x").status_code == 422 and put(client, admin, new).status_code == 200
    assert mine(client, riya)["range"] == new and "volumeMax: 200 → 150" in client.get("/admin/audit", headers=admin).text
    assert put(client, admin, STD).status_code == 409      # changed since the page was loaded
    assert put(client, admin, STD, was=new).status_code == 200

def test_a_saved_range_that_does_not_fit_is_the_standard_one():
    assert CS._read({"volumeMax": 900}) == CS._read(None) == CS._read({"volumeMax": 100, "headphonesMax": 200}) == STD

def test_filters_come_only_from_known_values():
    assert CS.audio_filters({}) == CS.audio_filters({"noise": "off"}) == CS.audio_filters({"noise": "x,volume=9"}) == CS.audio_filters({"eq": [0] * 5}) == CS.audio_filters({"eq": ["1"] * 5}) == []
    assert "g=8" in CS.audio_filters({"eq": [99, 0, 0, 0, 0]})[0]
    assert CS.picture_filter({}) == CS.picture_filter({"picture": "9"}) == CS.picture_filter({"picture": True}) == "" and "hqdn3d=8.00" in CS.picture_filter({"picture": 900})
    plain = R.build_cmd("a.mp4", "b.mp4", {}, True); assert "-af" not in plain and "hqdn3d" not in " ".join(plain)

def test_the_worker_lets_through_only_what_is_on_and_caps_the_picture(client, admin, riya, monkeypatch):
    from app import models as M
    from app.db import SessionLocal
    e = {"noise": "least", "eq": [6, 0, 0, 0, 0], "picture": 200, "other": 1}
    with SessionLocal() as db:
        assert CS.allowed(db, db.get(M.User, "usr_riya"), e) == {}
    switch(monkeypatch, "clearSound", "clearEdit")
    with SessionLocal() as db:      # a session remembers the switches it read
        assert CS.allowed(db, db.get(M.User, "usr_riya"), e) == {"noise": "least", "eq": [6, 0, 0, 0, 0]}
    switch(monkeypatch, "clearPicture"); low = {**STD, "pictureMax": 100}; assert put(client, admin, low).status_code == 200
    with SessionLocal() as db: assert CS.allowed(db, db.get(M.User, "usr_riya"), e)["picture"] == 100
    assert put(client, admin, STD, was=low).status_code == 200

@pytest.mark.skipif(not R.FFMPEG, reason="needs FFmpeg")
def test_the_clean_up_really_lowers_the_noise_and_the_command_runs(tmp_path):
    """Noise alone for 2 s, then a tone over it: the noise must fall a lot more than the tone."""
    src, wav = str(tmp_path / "in.mp4"), str(tmp_path / "n.wav")
    subprocess.run([R.FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i", "anoisesrc=c=pink:a=0.06:seed=3:r=48000:d=5", "-f", "lavfi", "-i", "sine=f=900:r=48000:d=5", "-filter_complex",
                    "[1]volume='if(lt(t,2),0,1.6)':eval=frame[t];[0][t]amix=2:normalize=0[a]", "-map", "[a]", "-ac", "1", wav], check=True)
    subprocess.run([R.FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=160x284:d=5:r=10", "-i", wav, "-shortest", "-pix_fmt", "yuv420p", src], check=True)
    def level(f, at, secs):
        o = subprocess.run([R.FFMPEG, "-hide_banner", "-ss", str(at), "-t", str(secs), "-i", f, "-vn", "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
        return float(re.search(r"mean_volume: (-?[\d.]+)", o).group(1))
    gap = lambda f: level(f, 3, 1.5) - level(f, 0.5, 1)
    got = {}
    for n in ("off", "less", "least"):
        out = str(tmp_path / f"{n}.mp4"); cmd = R.build_cmd(src, out, {"noise": n, "eq": [4, 0, 0, 2, 0], "picture": 100}, True)
        subprocess.run(cmd, check=True, timeout=120); got[n] = gap(out)
    assert got["less"] > got["off"] + 4 and got["least"] > got["less"] + 2, got

def test_rji_offers_only_what_is_on(client, riya, monkeypatch):
    from app import models as M
    from app.db import SessionLocal
    def ask(text):
        with SessionLocal() as db: return CS.rji_ask(db, db.get(M.User, "usr_riya"), text)
    assert ask("travel mode please") is None
    switch(monkeypatch, "clearSound", "rjiSound"); assert ask("travel mode please") is None      # modes are still off
    switch(monkeypatch, "soundModes", "soundBoost"); assert ask("travel mode please")["sound"] == {"mode": "travel"}
    assert ask("make it louder")["sound"] == {"louder": True} and ask("cut the background noise") is None and ask("what is the weather") is None

def _upload(client, h, path, name, mime):
    import os
    size = os.path.getsize(path); s = client.post("/uploads", headers=h, json={"filename": name, "mime": mime, "size": size}); assert s.status_code < 300, s.text
    s = s.json()
    with open(path, "rb") as f: client.put(f"/uploads/{s['uploadId']}/chunk?offset=0", headers=h, content=f.read())
    return client.post(f"/uploads/{s['uploadId']}/complete", headers=h).json()["url"]

@pytest.mark.skipif(not R.FFMPEG, reason="needs FFmpeg")
def test_before_and_after_and_the_voice_note(client, riya, admin, monkeypatch, tmp_path):
    import base64
    clip, note = str(tmp_path / "c.mp4"), str(tmp_path / "n.m4a")
    subprocess.run([R.FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=160x284:d=3:r=10", "-f", "lavfi", "-i", "anoisesrc=c=pink:a=0.1:d=3", "-shortest", "-pix_fmt", "yuv420p", clip], check=True)
    subprocess.run([R.FFMPEG, "-y", "-v", "error", "-i", clip, "-vn", "-c:a", "aac", note], check=True)
    send = lambda h, p=note: client.post("/sound/note", headers=h, files={"file": ("n.m4a", Path(p).read_bytes(), "audio/mp4")})
    ask = lambda h, url, **k: client.post("/sound/try", headers=h, json={"url": url, "noise": "least", "eq": [6, 4, 0, 0, 0], "picture": 100, **k})
    url = _upload(client, riya, clip, "c.mp4", "video/mp4")
    assert ask(riya, url).status_code == 404 and send(riya).status_code == 404      # off
    switch(monkeypatch, "clearSound", "soundCompare", "clearNotes", "clearEdit", "clearPicture")
    r = ask(riya, url); assert r.status_code == 200, r.text
    a, b = (base64.b64decode(r.json()[k]) for k in ("before", "after")); assert a[4:8] == b[4:8] == b"ftyp" and a != b
    assert ask(admin, url).status_code == 404 and ask(riya, "/media/nothing.mp4").status_code == 404      # only one's own video
    assert ask(riya, url, eq=[99, 0, 0, 0, 0]).status_code == 422
    assert len(base64.b64decode(ask(riya, url, at=999).json()["after"])) > 2000      # past the end: the last second
    n = send(riya); assert n.status_code == 200, n.text
    assert base64.b64decode(n.json()["audio"])[4:8] == b"ftyp"
    bad = tmp_path / "x.m4a"; bad.write_bytes(b"#EXTM3U\nfile:///etc/passwd\n"); assert send(riya, str(bad)).status_code == 415      # never a playlist
    with CS._Slot(), CS._Slot(): assert send(riya).status_code == 429
    assert send(riya).status_code == 200      # a refused one gave its place back
