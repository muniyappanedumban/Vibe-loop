from app import models as M
from app.db import SessionLocal
from conftest import login

def test_trusted_and_checkup(client, admin):
    h1 = login(client, "riya@vibeloop.app"); login(client, "riya@vibeloop.app")
    db = SessionLocal()
    try:
        ss = db.query(M.AuthSession).filter_by(user_id="usr_riya", revoked_at=None).all()
        for i, s in enumerate(ss): s.device_id = f"dev{i}"
        db.commit(); first = ss[0].id
    finally: db.close()
    assert client.put(f"/me/sessions/{first}/trust", json={"trusted": True}, headers=h1).json()["trustedDevices"] == ["dev0"]
    r = client.post("/me/sessions/revoke-untrusted", headers=h1).json(); assert r["revoked"] >= 0
    c = client.get("/me/security/checkup", headers=h1).json()
    assert 0 <= c["score"] <= 100 and any(i["key"] == "trustedDevices" and i["ok"] for i in c["items"])
    client.put("/admin/catalog10k/switch", json={"changes": [{"key": "M027.A10", "app": "global", "on": False}]}, headers=admin)
    assert client.get("/me/security/checkup", headers=h1).status_code == 403
