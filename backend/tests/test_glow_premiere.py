"""vlq #349 V2 F014 Community Premiere: server-clock sync, caps, slow-mode chat, moderation, OFF ends safely."""
from app.db import SessionLocal
from app import models as M
from tests.conftest import login
from tests.test_glow_discovery import _cfg

def _video_post(c, h):
    db = SessionLocal(); mid = M.nid("v").replace("_", ""); db.add(M.MediaFile(id=mid, owner_id="usr_riya", mime="video/mp4", size=10, kind="video", duration_sec=120)); db.commit(); db.close()
    pid = c.post("/posts", json={"kind": "motion", "text": "Premiere me"}, headers=h).json()["id"]
    db = SessionLocal(); p = db.get(M.Post, pid); p.media_kind = "video"; p.media_url = f"/media/{mid}.mp4"; db.commit(); db.close()
    return pid

def _shift(prm_id, start):
    db = SessionLocal(); k = db.get(M.KV, ("premiere", prm_id)); k.value = {**k.value, "startAt": start}; db.commit(); db.close()

def test_premiere_flow(client, admin, riya):
    pid = _video_post(client, riya); now = M.now_ms()
    assert client.post("/premieres", json={"postId": pid, "startAt": now + 3_600_000}, headers=riya).status_code == 403
    _cfg(client, admin, communityPremiere=True)
    assert client.post("/premieres", json={"postId": pid, "startAt": now + 60_000}, headers=riya).status_code == 400     # < 10 min lead
    pr = client.post("/premieres", json={"postId": pid, "startAt": now + 3_600_000}, headers=riya).json(); assert pr["status"] == "upcoming"
    u5 = login(client, "u5@demo.vibeloop.app")
    client.post(f"/premieres/{pr['id']}/join", headers=u5)
    assert client.post(f"/premieres/{pr['id']}/chat", json={"text": "hi"}, headers=u5).status_code == 409             # not live yet
    _shift(pr["id"], M.now_ms() - 30_000)
    s = client.get(f"/premieres/{pr['id']}", headers=u5).json(); assert s["status"] == "live" and 29 <= s["positionSec"] <= 40
    assert client.post(f"/premieres/{pr['id']}/chat", json={"text": "Wow!"}, headers=u5).status_code == 200
    assert client.post(f"/premieres/{pr['id']}/chat", json={"text": "again"}, headers=u5).status_code == 429            # slow mode
    mid = client.get(f"/premieres/{pr['id']}", headers=u5).json()["messages"][0]["id"]
    assert client.post(f"/premieres/{pr['id']}/chat/{mid}/hide", headers=u5).status_code == 403
    client.post(f"/premieres/{pr['id']}/chat/{mid}/hide", headers=riya)
    assert client.get(f"/premieres/{pr['id']}", headers=u5).json()["messages"] == []
    _cfg(client, admin, communityPremiere=False)
    assert client.get(f"/premieres/{pr['id']}", headers=u5).json()["status"] == "ended"                               # OFF ends safely
    assert client.post(f"/premieres/{pr['id']}/join", headers=login(client, "u6@demo.vibeloop.app")).status_code == 409

def test_viewer_cap(client, admin, riya):
    _cfg(client, admin, communityPremiere=True); client.put("/admin/glow/premiere", json={"maxViewers": 2}, headers=admin)
    pr = client.post("/premieres", json={"postId": _video_post(client, riya), "startAt": M.now_ms() + 3_600_000}, headers=riya).json()
    for e in ("u4", "u5"): assert client.post(f"/premieres/{pr['id']}/join", headers=login(client, f"{e}@demo.vibeloop.app")).status_code == 200
    assert client.post(f"/premieres/{pr['id']}/join", headers=login(client, "u6@demo.vibeloop.app")).status_code == 429
