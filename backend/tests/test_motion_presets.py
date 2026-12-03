"""R132 screen 23: the motion library in Studio effects (features.motionLibrary, OFF)."""
import json, shutil
import pytest
from app import motion_presets as P
from app.config_resolver import BASE
from tests.test_cutroom import clip
from tests.test_studio_fx import FF, gen, wait
from tests.test_v4 import upload
from tests.test_v5 import set_features


def test_the_library_is_what_was_approved():
    assert BASE["features"]["motionLibrary"] is False
    assert len(P.GROUPS) == 20 and len(P.PRESETS) >= 200
    assert len({json.dumps(sorted(v[2])) for v in P.PRESETS.values()}) == len({v[1] for v in P.PRESETS.values()}) == len(P.PRESETS)      # no movement and no name twice
    for k in P.PRESETS:
        f = P.frames(k); assert len(f) == 24 and all(len(x) == 6 and all(-400 <= n <= 400 for n in x) for x in f), k


def test_off_hidden_and_refused(client, riya, admin):
    set_features(client, admin, videoRender=True, motionLibrary=False)
    assert client.get("/studio/motions", headers=riya).status_code == 404
    assert client.post("/studio/fx", headers=riya, json={"op": "preset", "preset": "intro-1", "imageUrl": "/media/x.png"}).status_code == 404


@pytest.mark.skipif(not FF, reason="ffmpeg not installed")
def test_a_photo_and_a_video_move(client, riya, admin):
    set_features(client, admin, videoRender=True, motionLibrary=True)
    g = client.get("/studio/motions", headers=riya).json()["groups"]; assert sum(len(x["items"]) for x in g) == len(P.PRESETS)
    vid = upload(client, riya, "v.mp4", clip(3, True), durationSec=3)
    png = upload(client, riya, "p.png", gen(["-f", "lavfi", "-i", "testsrc=size=640x480:duration=1", "-frames:v", "1"], ".png"))
    ask = lambda **b: client.post("/studio/fx", headers=riya, json={"op": "preset", **b})
    assert ask(preset="nope-1", videoUrl=vid["url"]).status_code == 400 and ask(preset="intro-1", imageUrl=png["url"], seconds=99).status_code == 400
    for b in ({"preset": "spin-4", "videoUrl": vid["url"]}, {"preset": "cinematic-1", "imageUrl": png["url"], "seconds": 3}):
        r = ask(**b); assert r.status_code == 200, r.text
        s = wait(client, riya, r.json()["id"]); assert s["status"] == "done" and s["mediaUrl"].endswith(".mp4"), s


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
def test_every_group_renders():
    import subprocess
    for g in P.GROUPS:
        r = subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=90x160:rate=30:duration=1", "-filter_complex", f"[0:v]{P.graph(g + '-11', 90, 160, 1)}", "-map", "[v]", "-t", "1", "-f", "null", "-"],
                           capture_output=True, text=True, timeout=60)
        assert r.returncode == 0 and not r.stderr, (g, r.stderr[-300:])


def test_a_failed_render_never_shows_the_server_s_files(client, riya, admin, monkeypatch):
    import subprocess
    from app import render
    set_features(client, admin, videoRender=True, motionLibrary=True); monkeypatch.setattr(render, "FFMPEG", "ffmpeg")
    png = upload(client, riya, "p.png", b"\x89PNG\r\n\x1a\n" + b"0" * 64)
    def ask(err):
        def run(cmd): raise err
        monkeypatch.setattr(render, "run", run)
        j = client.post("/studio/fx", headers=riya, json={"op": "preset", "preset": "intro-1", "imageUrl": png["url"], "seconds": 3}); assert j.status_code == 200, j.text
        return wait(client, riya, j.json()["id"])["error"]
    assert ask(subprocess.TimeoutExpired(["ffmpeg", "/srv/media/a.mp4"], 300)) == "This took too long. Try a shorter video."
    assert ask(render.FFmpegError("/srv/media/a.mp4: Invalid data")) == "It couldn't be made. Please try again."
    assert ask(RuntimeError("A source file is missing")) == "A source file is missing"
