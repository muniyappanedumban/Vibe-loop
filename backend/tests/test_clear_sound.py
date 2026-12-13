"""Clear sound and picture: OFF = today's app; the admin's range; the editing filters, run for real."""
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
        u = db.get(M.User, "usr_riya"); assert CS.allowed(db, u, e) == {}
        switch(monkeypatch, "clearSound", "clearEdit"); assert CS.allowed(db, u, e) == {"noise": "least", "eq": [6, 0, 0, 0, 0]}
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
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); assert CS.rji_ask(db, u, "travel mode please") is None
        switch(monkeypatch, "clearSound", "rjiSound"); assert CS.rji_ask(db, u, "travel mode please") is None      # modes are still off
        switch(monkeypatch, "soundModes", "soundBoost"); assert CS.rji_ask(db, u, "travel mode please")["sound"] == {"mode": "travel"}
        assert CS.rji_ask(db, u, "make it louder")["sound"] == {"louder": True} and CS.rji_ask(db, u, "cut the background noise") is None
        assert CS.rji_ask(db, u, "what is the weather") is None
