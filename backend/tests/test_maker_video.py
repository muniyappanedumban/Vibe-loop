"""Story slides as one short video: POST /maker/story/video. OFF unless storyVideo + storyMaker; plain ffmpeg, nothing kept, no fake file."""
import base64, io, subprocess
import pytest
from PIL import Image
from app import maker_video as V
from app.config_resolver import BASE
from app.rji_ai import ENGINES


def png(color, size=(360, 640)):
    b = io.BytesIO(); Image.new("RGBA", size, color).save(b, "PNG"); return base64.b64encode(b.getvalue()).decode()

@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    def _on(off=()):
        for k in ("sounds", "storyVideo", "storyMaker", "designMaker", "makerRaji", "rji", *ENGINES): monkeypatch.setitem(BASE["features"], k, k not in off)
    return _on

def test_off_by_default_and_each_switch_is_needed(client, riya, on):
    body = {"slides": [png((37, 99, 235, 255))]}
    assert BASE["features"]["storyVideo"] is False and client.post("/maker/story/video", headers=riya, json=body).status_code == 404
    for off in (("storyVideo",), ("storyMaker",), ("storyVideo", "storyMaker")):
        on(off=off); assert client.post("/maker/story/video", headers=riya, json=body).status_code == 404, off
    assert client.post("/maker/story/video", json=body).status_code in (401, 403)

def test_seconds_never_pass_sixty():
    assert V.seconds(3, 6) == 6 and V.seconds(10, 30) == 6 and V.seconds(1, 30) == 30 and V.seconds(7, 10) == 8 and all(V.seconds(n, e) * n <= 60 for n in range(1, 11) for e in range(2, 31))

def test_slides_become_a_real_video_and_only_real_pictures_are_taken(client, riya, on):
    from app.render import FFMPEG, FFPROBE
    on(); two = [png((37, 99, 235, 255)), png((240, 80, 60, 255), (500, 500))]
    assert client.post("/maker/story/video", headers=riya, json={"slides": [base64.b64encode(b"<script>" * 40).decode()]}).status_code == 422
    assert client.post("/maker/story/video", headers=riya, json={"slides": ["!" * 200]}).status_code == 422
    assert client.post("/maker/story/video", headers=riya, json={"slides": []}).status_code == 422
    r = client.post("/maker/story/video", headers=riya, json={"slides": two, "secEach": 2})
    if not FFMPEG: assert r.status_code == 503; return                # no engine on this machine: it says so, it does not pretend
    assert r.status_code == 200, r.text; j = r.json(); mp4 = base64.b64decode(j["mp4"])
    assert j["seconds"] == 4 and j["slides"] == 2 and j["sound"] is False and mp4[4:8] == b"ftyp" and len(mp4) > 1000
    if FFPROBE:
        import tempfile, os
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as f: f.write(mp4)
        try:
            got = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height", "-of", "csv=p=0", f.name], capture_output=True, text=True, timeout=30).stdout
        finally: os.unlink(f.name)
        assert "720,1280" in got and "audio" not in got and 3.5 <= float(got.strip().splitlines()[-1]) <= 4.5, got

def test_no_engine_is_said_plainly(client, riya, on, monkeypatch):
    on(); monkeypatch.setattr("app.render.FFMPEG", None)
    r = client.post("/maker/story/video", headers=riya, json={"slides": [png((1, 2, 3, 255))]}); assert r.status_code == 503 and "isn't ready" in r.json()["detail"]


def test_raji_drafts_inside_the_makers_only_when_all_switches_are_on(client, riya, on, monkeypatch):
    body = {"tool": "story", "idea": "Our tea stall opens at six every morning near the bus stand"}
    assert BASE["features"]["makerRaji"] is False
    for off in (("makerRaji",), ("storyMaker",), ("rji",)):
        on(off=off); assert client.post("/maker/raji/draft", headers=riya, json=body).status_code == 404, off
        assert client.get("/maker", headers=riya).json()["raji"]["story"] is False
    on(); monkeypatch.setattr("app.rji_models.generate", lambda *a, **k: None)                 # no model answers: the person's own words come back, said plainly
    assert client.get("/maker", headers=riya).json()["raji"] == {"design": True, "story": True}
    r = client.post("/maker/raji/draft", headers=riya, json=body); assert r.status_code == 200, r.text; j = r.json()
    assert j["source"] == "rules" and j["aiMade"] is False and "your own words" in j["note"] and "tea stall" in j["text"]
    monkeypatch.setattr("app.rji_models.generate", lambda *a, **k: {"text": "Hot tea from six. " * 40, "source": "local", "model": "m"})
    d = client.post("/maker/raji/draft", headers=riya, json={**body, "tool": "design"}).json()
    assert d["aiMade"] is True and len(d["text"]) <= 300 and "draft" in d["note"]
    on(off=("designMaker",)); assert client.post("/maker/raji/draft", headers=riya, json={**body, "tool": "design"}).status_code == 404


def test_only_a_library_sound_goes_under_the_video(client, riya, on, monkeypatch, tmp_path):
    from app.db import SessionLocal
    from app.models_sounds import Sound
    from app.render import FFMPEG, FFPROBE
    if not FFMPEG: pytest.skip("no ffmpeg on this machine")
    wav = tmp_path / "tone.wav"; subprocess.run([FFMPEG, "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=1", str(wav)], check=True, capture_output=True, timeout=60)
    monkeypatch.setattr("app.render.path_of", lambda url: str(wav) if url.endswith("tone.wav") else None)
    with SessionLocal() as db:
        db.merge(Sound(id="snd_lib_t", title="Morning", artist="LoopVib", url="/media/tone.wav", duration_sec=1, source="library", status="active", created_by="usr_riya"))
        db.merge(Sound(id="snd_own_t", title="Mine", artist="u1", url="/media/tone.wav", duration_sec=1, source="original", status="active", created_by="usr_riya"))
        db.merge(Sound(id="snd_hid_t", title="Hidden", artist="x", url="/media/tone.wav", duration_sec=1, source="library", status="hidden", created_by="usr_riya")); db.commit()
    on(); body = {"slides": [png((37, 99, 235, 255)), png((240, 80, 60, 255))], "secEach": 2}
    monkeypatch.setattr("app.rights.usable_ids", lambda db, kind: set())                       # no approved rights record: even a library sound is refused
    assert client.post("/maker/story/video", headers=riya, json={**body, "sound": "snd_lib_t"}).status_code == 404
    monkeypatch.setattr("app.rights.usable_ids", lambda db, kind: {"snd_lib_t", "snd_hid_t"})
    for bad in ("snd_own_t", "snd_hid_t", "snd_nope"): assert client.post("/maker/story/video", headers=riya, json={**body, "sound": bad}).status_code == 404, bad
    r = client.post("/maker/story/video", headers=riya, json={**body, "sound": "snd_lib_t"}); assert r.status_code == 200, r.text; j = r.json()
    assert j["sound"] is True and j["soundCredit"] == {"id": "snd_lib_t", "title": "Morning", "artist": "LoopVib"} and j["seconds"] == 4
    if FFPROBE:
        f = tmp_path / "o.mp4"; f.write_bytes(base64.b64decode(j["mp4"]))
        got = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration:stream=codec_type", "-of", "csv=p=0", str(f)], capture_output=True, text=True, timeout=30).stdout
        assert "audio" in got and 3.5 <= float(got.strip().splitlines()[-1]) <= 4.6, got      # the 1-second sound is repeated to the length of the slides, not longer
    on(off=("sounds",)); assert client.post("/maker/story/video", headers=riya, json={**body, "sound": "snd_lib_t"}).status_code == 404

def test_photo_moves_and_library_sound(client, riya, on, monkeypatch, tmp_path):
    """Creative Studio (owner 19 Dec): every move makes a real video of the asked length; a library sound stays in the file."""
    from app.db import SessionLocal
    from app.models_sounds import Sound
    from app.render import FFMPEG, FFPROBE
    if not (FFMPEG and FFPROBE): pytest.skip("no ffmpeg on this machine")
    wav = tmp_path / "tone.wav"; subprocess.run([FFMPEG, "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=1", str(wav)], check=True, capture_output=True, timeout=60)
    monkeypatch.setattr("app.render.path_of", lambda url: str(wav) if url.endswith("tone.wav") else None)
    monkeypatch.setattr("app.rights.usable_ids", lambda db, kind: {"snd_lib_m"})
    with SessionLocal() as db: db.merge(Sound(id="snd_lib_m", title="Morning", artist="LoopVib", url="/media/tone.wav", duration_sec=1, source="library", status="active", created_by="usr_riya")); db.commit()
    on(); [monkeypatch.setitem(BASE["features"], k, True) for k in ("photoVideo", "photoMaker")]
    body = {"png": png((37, 99, 235, 255)), "sec": 3}
    assert client.post("/maker/photo/video", headers=riya, json={**body, "move": "spin"}).status_code == 422
    def probe(j):
        f = tmp_path / "o.mp4"; f.write_bytes(base64.b64decode(j["mp4"]))
        return subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration:stream=codec_type", "-of", "csv=p=0", str(f)], capture_output=True, text=True, timeout=30).stdout
    for m in ("back", "in", "left", "right", "up", "down", "orbit", "fade"):
        r = client.post("/maker/photo/video", headers=riya, json={**body, "move": m}); assert r.status_code == 200, (m, r.text)
        got = probe(r.json()); assert "audio" not in got and 2.5 <= float(got.strip().splitlines()[-1]) <= 3.5, (m, got)
    r = client.post("/maker/photo/video", headers=riya, json={**body, "move": "orbit", "sound": "snd_lib_m"}).json()
    assert r["sound"] is True and r["soundCredit"]["id"] == "snd_lib_m"; got = probe(r); assert "audio" in got and 2.5 <= float(got.strip().splitlines()[-1]) <= 3.6, got
