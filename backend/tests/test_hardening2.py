"""Optional mandatory staff 2FA (security.staffMfaRequired, default off): staff without TOTP can't use admin APIs when on."""
from app.db import SessionLocal
from app import models as M

def cfg(client, admin, body): r = client.put("/admin/config/base", json=body, headers=admin); assert r.status_code == 200, r.text

def test_staff_mfa_off_by_default(client, admin):
    assert client.get("/admin/overview", headers=admin).status_code == 200

def test_staff_mfa_required_switch(client, admin, riya):
    cfg(client, admin, {"security": {"staffMfaRequired": True}})
    r = client.get("/admin/overview", headers=admin); assert r.status_code == 403 and "two-factor" in r.json()["detail"]
    assert client.get("/me", headers=admin).status_code == 200          # the app still works, so 2FA can be turned on
    assert client.get("/admin/overview", headers=riya).status_code == 403  # non-staff unchanged
    db = SessionLocal(); a = db.query(M.User).filter_by(email="admin@vibeloop.app").one(); a.totp_secret = "enc:test"; db.commit(); db.close()
    assert client.get("/admin/overview", headers=admin).status_code == 200
