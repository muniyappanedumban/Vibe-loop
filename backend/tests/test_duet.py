"""EM-13-052 duets: public videos only, author/teen/per-Drop switches, blocked → 404, render joins both clips side by side."""
import shutil, pytest
from tests.conftest import login
from tests.test_v4 import upload
from tests.test_v5 import set_features
from tests.test_render import clip, video_post
from app import render, models as M
from app.db import SessionLocal

need_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")

def mine(client, h, data): return upload(client, h, "me.mp4", data, durationSec=4)["url"]

@need_ffmpeg
def test_duet_flow_and_render(client, admin, riya, tmp_path):
    data = clip(tmp_path)
    orig, _ = video_post(client, riya, data)
    u1 = login(client, "u1@demo.vibeloop.app")
    body = {"mediaUrl": mine(client, u1, data), "text": "duet!"}
    assert client.post(f"/posts/{orig['id']}/duet", headers=u1, json=body).status_code == 503      # off by default
    set_features(client, admin, duets=True)
    d = client.post(f"/posts/{orig['id']}/duet", headers=u1, json=body).json()
    assert d["duet"]["of"] == orig["id"] and d["edit"]["duetOf"] == orig["id"]
    assert client.post(f"/posts/{d['id']}/duet", headers=riya, json={"mediaUrl": mine(client, riya, data), "text": "x"}).status_code == 400   # no duet of a duet
    assert [p["id"] for p in client.get(f"/posts/{orig['id']}/duets", headers=riya).json()["items"]] == [d["id"]]
    render.run_pending(20)
    with SessionLocal() as db:
        p = db.get(M.Post, d["id"]); mf = db.get(M.MediaFile, p.media_url.split("/")[-1].split(".")[0])
        assert p.edit["rendered"] and p.edit["duetOf"] == orig["id"] and mf.duration_sec and mf.duration_sec <= 4.5

@need_ffmpeg
def test_duet_permissions(client, admin, riya, tmp_path):
    set_features(client, admin, duets=True); data = clip(tmp_path)
    orig, _ = video_post(client, riya, data)
    u1 = login(client, "u1@demo.vibeloop.app"); body = lambda: {"mediaUrl": mine(client, u1, data), "text": "duet"}
    client.put(f"/posts/{orig['id']}/duet-settings", headers=riya, json={"allow": False})
    assert client.post(f"/posts/{orig['id']}/duet", headers=u1, json=body()).status_code == 403
    client.put(f"/posts/{orig['id']}/duet-settings", headers=riya, json={"allow": True})
    client.put("/me/duet-settings", headers=riya, json={"allow": False})
    assert client.post(f"/posts/{orig['id']}/duet", headers=u1, json=body()).status_code == 403
    client.put("/me/duet-settings", headers=riya, json={"allow": True})
    assert client.post(f"/posts/{orig['id']}/duet", headers=u1, json={"mediaUrl": mine(client, riya, data), "text": "x"}).status_code == 400   # someone else's clip
    with SessionLocal() as db:
        r = db.get(M.User, client.get("/me", headers=riya).json()["id"])
        r.profile = {**(r.profile or {}), "teen": True}; db.commit()
    assert client.post(f"/posts/{orig['id']}/duet", headers=u1, json=body()).status_code == 403      # teens' videos never
    assert client.put("/me/duet-settings", headers=riya, json={"allow": True}).status_code == 403

@need_ffmpeg
def test_a_duet_needs_no_words(client, admin, riya, tmp_path):      # R5: a caption is optional, also here
    set_features(client, admin, duets=True); data = clip(tmp_path); orig, _ = video_post(client, riya, data)
    u1 = login(client, "u1@demo.vibeloop.app")
    r = client.post(f"/posts/{orig['id']}/duet", headers=u1, json={"mediaUrl": mine(client, u1, data)})
    assert r.status_code == 200 and r.json()["text"] == ""
