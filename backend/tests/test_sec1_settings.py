"""SEC-1: PUT /settings silently drops server-owned keys, so it can't let a member rewrite server-owned state (restrictions, suspension, deletion, 2FA)."""
from app.db import SessionLocal
from app import models as M


def test_server_keys_rejected_and_hidden(client, riya):
    db = SessionLocal(); x = db.get(M.User, "usr_riya")
    x.settings = {**(x.settings or {}), "restrictedUntil": 9_999_999_999_999, "totpPending": "enc", "deleteAt": 123}; db.commit(); db.close()
    for k, v in (("restrictedUntil", 0), ("suspendedAt", None), ("deleteAt", None), ("deletedAt", 1), ("totpLastStep", -1), ("totpPending", "x"), ("guardianConsent", True), ("_internal", 1)):
        r = client.put("/settings", headers=riya, json={k: v}); assert r.status_code == 200 and k not in r.json(), (k, r.text)
    db = SessionLocal(); st = db.get(M.User, "usr_riya").settings; db.close()
    assert st["restrictedUntil"] == 9_999_999_999_999 and st["deleteAt"] == 123            # untouched
    ok = client.put("/settings", headers=riya, json={"quietHours": {"on": True, "from": 22, "to": 7}})
    assert ok.status_code == 200 and "restrictedUntil" not in ok.json() and "totpPending" not in ok.json()
    boot = client.get("/bootstrap", headers=riya).json()["settings"]
    assert "totpPending" not in boot and "restrictedUntil" not in boot and boot["quietHours"]["on"] is True
