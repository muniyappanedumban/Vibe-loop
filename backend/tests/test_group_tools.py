from app import models as M
from app.db import SessionLocal
from conftest import login

def test_group_extras(client, riya, admin):
    db = SessionLocal(); db.add(M.Conv(id="cv_gt", group=True, title="Crew", members=["usr_riya", "u1"], created_by="usr_riya", state={"usr_riya": {}, "u1": {}})); db.commit()
    h1, h2 = login(client, db.get(M.User, "u1").email), login(client, db.get(M.User, "u2").email); db.close()
    send = lambda h, t: client.post("/conv/cv_gt/messages", json={"text": t}, headers=h)
    assert client.put("/conv/cv_gt/group/keywords", json={"keywords": ["x"]}, headers=h1).status_code == 403  # members can't
    client.put("/conv/cv_gt/group/keywords", json={"keywords": ["spoiler"]}, headers=riya)
    assert send(h1, "big SPOILER ahead").status_code == 400 and send(h1, "hi").status_code == 200
    client.put("/conv/cv_gt/group/members/u1", json={"muteMin": 60, "label": "DJ", "note": "warned once"}, headers=riya)
    assert send(h1, "hello").status_code == 403 and send(riya, "admins unaffected").status_code == 200
    assert client.get("/conv/cv_gt/group/extras", headers=h1).json()["labels"] == {"u1": "DJ"}
    client.put("/conv/cv_gt/group/members/u1", json={"muteMin": 0}, headers=riya)
    inv = client.post("/conv/cv_gt/group/invites", json={"hours": 24, "maxUses": 2}, headers=riya).json()
    client.patch("/conv/cv_gt/group", json={"approval": True}, headers=riya)  # existing group model switch
    assert client.post("/groups/join", json={"groupId": "cv_gt", "code": inv["code"]}, headers=h2).json()["status"] == "requested"
    assert client.post("/conv/cv_gt/requests/u2", json={"approve": True}, headers=riya).status_code == 200  # existing approval path
    db = SessionLocal(); assert "u2" in db.get(M.Conv, "cv_gt").members; db.close()
    assert any(x["action"] == "joinRequest" for x in client.get("/conv/cv_gt/group/modlog", headers=riya).json()["items"])
    client.put("/admin/catalog10k/switch", json={"changes": [{"key": "M030.A02", "app": "global", "on": False}]}, headers=admin)
    assert send(h1, "spoiler now fine").status_code == 200
