from app import models as M
from app.db import SessionLocal
from conftest import login

def test_groups_and_moderation(client, riya, admin):
    db = SessionLocal(); db.add(M.Conv(id="cv_gt", group=True, title="Crew", members=["usr_riya", "u1"], created_by="usr_riya", state={"usr_riya": {}, "u1": {}})); db.commit()
    other = db.get(M.User, "u2").email; mem = db.get(M.User, "u1").email; db.close()
    h1, h2 = login(client, mem), login(client, other)
    send = lambda h, t: client.post("/conv/cv_gt/messages", json={"text": t}, headers=h)
    assert client.patch("/groups/cv_gt", json={"description": "x"}, headers=h1).status_code == 403  # members can't admin
    g = client.patch("/groups/cv_gt", json={"description": "Weekend crew", "keywords": ["spoiler"], "slowSec": 10}, headers=riya).json()
    assert g["description"] == "Weekend crew" and g["youAreAdmin"]
    assert send(h1, "hi all").status_code == 200
    assert send(h1, "again").status_code == 429  # slow mode
    client.patch("/groups/cv_gt", json={"slowSec": 0}, headers=riya)
    assert send(h1, "big SPOILER ahead").status_code == 400
    client.put("/groups/cv_gt/members/u1", json={"muteMin": 60, "label": "DJ"}, headers=riya)
    assert send(h1, "hello").status_code == 403
    client.put("/groups/cv_gt/members/u1", json={"muteMin": 0}, headers=riya)
    client.patch("/groups/cv_gt", json={"announceOnly": True}, headers=riya)
    assert send(h1, "hello").status_code == 403 and send(riya, "announcement").status_code == 200
    inv = client.post("/groups/cv_gt/invites", json={"hours": 24, "maxUses": 1}, headers=riya).json()
    client.patch("/groups/cv_gt", json={"approval": True}, headers=riya)
    assert client.post("/groups/join", json={"groupId": "cv_gt", "code": inv["code"]}, headers=h2).json()["status"] == "requested"
    assert client.post("/groups/cv_gt/requests/u2", json={"approve": True}, headers=riya).status_code == 200
    db = SessionLocal(); assert "u2" in db.get(M.Conv, "cv_gt").members; db.close()
    assert client.post("/groups/join", json={"groupId": "cv_gt", "code": inv["code"]}, headers=login(client, "riya@vibeloop.app")).json()["status"] == "member"
    log = client.get("/groups/cv_gt/modlog", headers=riya).json()["items"]; assert any(x["action"] == "approve" for x in log)
    client.put("/admin/catalog10k/switch", json={"changes": [{"key": "M029.A05", "app": "global", "on": False}]}, headers=admin)
    assert send(h1, "free again").status_code == 200  # announcements-only switched off server-side
