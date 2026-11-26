"""V7-PROFILE: profile video (own ≤30 s clip), mutuals on a profile, restrict state."""
from tests.test_v4 import upload
from tests.test_signature import u
from tests.test_hush_media import MP4
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def test_profile_video_and_mutuals(client, riya):
    v = upload(client, riya, "me.mp4", MP4, durationSec=12)["url"]
    assert client.patch("/me/profile", headers=riya, json={"profile_video": v}).json()["profile_video"] == v
    long_ = upload(client, riya, "long.mp4", MP4, durationSec=45)["url"]
    assert client.patch("/me/profile", headers=riya, json={"profile_video": long_}).status_code == 400
    img = upload(client, riya, "x.png", PNG)["url"]
    assert client.patch("/me/profile", headers=riya, json={"profile_video": img}).status_code == 400
    other = upload(client, u(client, "u1"), "o.mp4", MP4, durationSec=5)["url"]
    assert client.patch("/me/profile", headers=riya, json={"profile_video": other}).status_code == 400
    a2 = u(client, "u2")
    me = client.get("/users/usr_riya/posts", headers=a2).json()["user"]
    assert me["profileVideo"] == v and "mutuals" in me and me["restricted"] is False
    # u2 follows u3; u3 follows riya → u3 is a mutual when u2 looks at riya
    client.post("/edges/follow/u3", headers=a2); client.post("/edges/follow/usr_riya", headers=u(client, "u3"))
    m = client.get("/users/usr_riya/posts", headers=a2).json()["user"]["mutuals"]
    assert m["count"] >= 1 and any(x["id"] == "u3" for x in m["sample"])
    client.post("/edges/restrict/usr_riya", headers=a2)
    assert client.get("/users/usr_riya/posts", headers=a2).json()["user"]["restricted"] is True
    assert client.patch("/me/profile", headers=riya, json={"profile_video": None}).json()["profile_video"] is None
    assert client.get("/users/me/posts", headers=riya).json()["user"]["mutuals"]["count"] == 0
