"""Each of these starts ffmpeg on our own computer: none without a limit for one person, and a wrong number is a plain no."""
from app import ratelimit as RL
from tests.test_v5 import set_features

def test_heavy_video_work_has_a_limit(client, admin, riya, monkeypatch):
    set_features(client, admin, videoRender=True); monkeypatch.setitem(RL.WRITE_LIMITS, "upload_init", (3, 900, 3600)); monkeypatch.setitem(RL.WRITE_LIMITS, "sound_try", (2, 900, 3600))
    for ask, most in ((lambda: client.post("/studio/fx", headers=riya, json={"op": "boomerang", "height": "high"}), 3), (lambda: client.get("/studio/beats", headers=riya), 2)):
        got = [ask().status_code for _ in range(most + 1)]; assert got == [400] * most + [429], got
    assert client.post("/cutroom/jobs", headers=riya, json={"clips": [{"mediaUrl": "/media/x.mp4", "start": 0, "end": 1}]}).status_code == 429      # one count for all that start from an upload
