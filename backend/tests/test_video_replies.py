"""EM-13-053: a comment can carry a short video reply (own upload, ≤ admin limit); longer clips are refused."""
from tests.test_v4 import upload
from app.db import SessionLocal
from app import models as M

MP4 = b"\x00\x00\x00\x18ftypisom" + b"\x00" * 100


def test_video_reply(client, riya):
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "reply with a clip"}).json()["id"]
    v = upload(client, riya, "r.mp4", MP4, durationSec=10)
    r = client.post(f"/posts/{pid}/comments", headers=riya, json={"mediaUrl": v["url"]})
    assert r.status_code == 200, r.text
    long = upload(client, riya, "long.mp4", MP4, durationSec=90)
    db = SessionLocal(); db.get(M.MediaFile, long["url"].split("/")[-1].split(".")[0]).duration_sec = 90; db.commit(); db.close()
    assert client.post(f"/posts/{pid}/comments", headers=riya, json={"mediaUrl": long["url"]}).status_code == 400
