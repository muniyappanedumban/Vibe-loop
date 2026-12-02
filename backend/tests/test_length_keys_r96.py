"""R96 (vibeloop8): profile video and Cut Room lengths are admin keys (limits.profileVideoMaxSec 30, limits.cutroomMaxSec 180); an admin change takes effect."""
from tests.test_v4 import upload
from tests.test_v5 import set_features
from tests.test_hush_media import MP4

def cfg(c, admin, **limits): r = c.put("/admin/config/base", headers=admin, json={"features": {"videoRender": True}, "limits": limits}); assert r.status_code == 200, r.text


def test_profile_video_length_is_an_admin_key(client, riya, admin):
    v = upload(client, riya, "me.mp4", MP4, durationSec=45)["url"]
    r = client.patch("/me/profile", headers=riya, json={"profile_video": v}); assert r.status_code == 400 and "30 seconds" in r.json()["detail"]   # today's default
    cfg(client, admin, profileVideoMaxSec=60)
    assert client.patch("/me/profile", headers=riya, json={"profile_video": v}).status_code == 200
    cfg(client, admin, profileVideoMaxSec=10)
    v2 = upload(client, riya, "me2.mp4", MP4, durationSec=20)["url"]
    r = client.patch("/me/profile", headers=riya, json={"profile_video": v2}); assert r.status_code == 400 and "10 seconds" in r.json()["detail"]


def test_cutroom_length_is_an_admin_key(client, riya, admin):
    set_features(client, admin, videoRender=True)
    a = upload(client, riya, "a.mp4", MP4, durationSec=100)["url"]; b = upload(client, riya, "b.mp4", MP4, durationSec=100)["url"]
    body = {"clips": [{"mediaUrl": a, "start": 0, "end": 100}, {"mediaUrl": b, "start": 0, "end": 100}]}
    r = client.post("/cutroom/jobs", headers=riya, json=body); assert r.status_code == 400 and "under 180 s" in r.json()["detail"]   # today's default
    cfg(client, admin, cutroomMaxSec=300)
    r = client.post("/cutroom/jobs", headers=riya, json=body); assert not (r.status_code == 400 and "keep it under" in r.text), r.text
