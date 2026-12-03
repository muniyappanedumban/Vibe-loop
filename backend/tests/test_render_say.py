"""A video that couldn't be made: the person reads a plain sentence, never the server's own file names."""
import subprocess
import pytest
from app import render
from tests.test_studio_fx import wait
from tests.test_v4 import upload
from tests.test_v5 import set_features

PLAIN = "It couldn't be made. Please try again."
CASES = [(subprocess.TimeoutExpired(["ffmpeg", "/srv/media/a.mp4"], 300), "This took too long. Try a shorter video."), (render.FFmpegError("/srv/media/a.mp4: Invalid data"), PLAIN),
         (OSError(28, "No space left", "/srv/media/a.mp4"), PLAIN), (RuntimeError("A clip's file is missing"), "A clip's file is missing")]


@pytest.mark.parametrize("err,says", CASES)
def test_what_people_read(err, says): assert render.say(err) == says


def test_a_failed_studio_effect_says_it_plainly(client, riya, admin, monkeypatch):
    set_features(client, admin, videoRender=True); monkeypatch.setattr(render, "FFMPEG", "ffmpeg")
    def run(cmd): raise CASES[1][0]
    monkeypatch.setattr(render, "run", run); png = upload(client, riya, "p.png", b"\x89PNG\r\n\x1a\n" + b"0" * 64)
    r = client.post("/studio/fx", headers=riya, json={"op": "motion", "imageUrl": png["url"], "effect": "zoom", "seconds": 3}); assert r.status_code == 200, r.text
    s = wait(client, riya, r.json()["id"]); assert (s["status"], s["error"]) == ("failed", PLAIN)
