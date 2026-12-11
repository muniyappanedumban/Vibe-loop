"""R164 stitch (tab vibeloop6): the first seconds of someone's public video, then yours. Own switch (strict OFF) on top of duets,
and the same rule as duets: only where the author allows it. The render joins the two one after the other."""
import shutil, subprocess, pytest
from tests.conftest import login
from tests.test_v5 import set_features
from tests.test_render import clip, video_post
from tests.test_duet import mine
from app import render, models as M
from app.db import SessionLocal

need_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")


def test_the_command_puts_the_original_first_and_cuts_it(monkeypatch):
    monkeypatch.setattr(render, "FFMPEG", "ffmpeg")   # deterministic: the command is built without ffmpeg installed on the runner (flake fix, 8 Dec)
    c = render.build_stitch_cmd("o.mp4", "m.mp4", "x.mp4", 9, True, False)
    assert c[c.index("-t") + 1] == "5" and c.index("o.mp4") < c.index("m.mp4") and "-an" in c       # at most 5 s; no sound unless both have it
    assert "[a]" in " ".join(render.build_stitch_cmd("o.mp4", "m.mp4", "x.mp4", 2, True, True))


@need_ffmpeg
def test_off_then_on_and_rendered(client, admin, riya, tmp_path):
    data = clip(tmp_path)
    orig, _ = video_post(client, riya, data)
    u1 = login(client, "u1@demo.vibeloop.app")
    body = {"mediaUrl": mine(client, u1, data), "text": "", "layout": "stitch", "stitchSec": 2}
    set_features(client, admin, duets=True)
    assert client.post(f"/posts/{orig['id']}/duet", headers=u1, json=body).status_code == 404          # stitch has its own switch, off
    set_features(client, admin, duets=True, stitch=True)
    client.put("/me/duet-settings", headers=riya, json={"allow": False})
    assert client.post(f"/posts/{orig['id']}/duet", headers=u1, json=body).status_code == 403          # the author doesn't allow it
    client.put("/me/duet-settings", headers=riya, json={"allow": True})
    d = client.post(f"/posts/{orig['id']}/duet", headers=u1, json=body).json()
    assert d["duet"]["layout"] == "stitch"
    render.run_pending(20)
    with SessionLocal() as db:
        p = db.get(M.Post, d["id"]); mf = db.get(M.MediaFile, p.media_url.split("/")[-1].split(".")[0])
        assert p.edit["rendered"] and mf.duration_sec and mf.duration_sec > 2
