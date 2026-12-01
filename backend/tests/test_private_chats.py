from app import models as M
from app.db import SessionLocal

def test_private_chats(client, riya, admin):
    db = SessionLocal(); db.add(M.Conv(id="cv_pc", group=False, members=["usr_riya", "u1"], state={"usr_riya": {}, "u1": {}})); db.commit(); db.close()
    client.patch("/conv/cv_pc", json={"locked": True}, headers=riya)
    assert client.get("/conv/cv_pc/messages", headers=riya).status_code == 200  # opt-in: no PIN yet → unchanged behaviour
    r = client.put("/me/private", json={"pin": "4821", "hideEntry": True, "timeoutMin": 5}, headers=riya).json()
    code = r["recoveryCode"]; assert r["enabled"]
    assert client.get("/conv/cv_pc/messages", headers=riya).status_code == 423
    assert "cv_pc" not in [c["id"] for c in client.get("/conv", headers=riya).json()]
    assert client.post("/me/private/unlock", json={"pin": "0000"}, headers=riya).status_code == 403
    tok = client.post("/me/private/unlock", json={"pin": "4821"}, headers=riya).json()["token"]
    h = {**riya, "X-Private-Unlock": tok}
    assert client.get("/conv/cv_pc/messages", headers=h).status_code == 200
    assert "cv_pc" in [c["id"] for c in client.get("/conv", headers=h).json()]
    client.post("/me/private/lock", headers=riya)
    assert client.get("/conv/cv_pc/messages", headers=h).status_code == 423
    assert client.post("/me/private/unlock", json={"recoveryCode": code}, headers=riya).json()["pinCleared"] is True
    assert client.get("/conv/cv_pc/messages", headers=riya).status_code == 200  # PIN cleared by recovery → lock inactive
    assert any(a["action"] == "recovered" for a in client.get("/me/private", headers=riya).json()["audit"])
