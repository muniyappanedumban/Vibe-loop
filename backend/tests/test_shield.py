"""EM-14-006 Vibe Shield: checkup reads real settings, teens get stricter expectations, risks can't be dismissed, admin can hide checks."""
from app import models as M
from app.db import SessionLocal
from tests.test_dpdp import make_teen
from tests.test_trust_safety import cfg


def items(client, h): return {i["id"]: i for i in client.get("/me/shield", headers=h).json()["items"]}

def test_checkup_reflects_settings(client, riya):
    with SessionLocal() as db:   # start clean: sign-in tests elsewhere may have left alerts for this demo account
        u = db.query(M.User).filter_by(handle="@riya.makes").one(); db.query(M.SecurityEvent).filter_by(user_id=u.id).delete(); db.commit()
    d = client.get("/me/shield", headers=riya).json(); assert 0 <= d["score"] <= 100
    i = items(client, riya); assert i["two_step"]["status"] == "warn" and i["two_step"]["action"]["route"] == "Security"
    assert i["recent_alerts"]["status"] == "ok"
    with SessionLocal() as db:
        u = db.query(M.User).filter_by(handle="@riya.makes").one()
        db.add(M.SecurityEvent(user_id=u.id, kind="password_guessing", detail="x", ip="")); db.commit()
    assert items(client, riya)["recent_alerts"]["status"] == "risk"

def test_teens_get_stricter_and_dismiss_rules(client, riya):
    make_teen()
    i = items(client, riya); assert i["who_can_message"]["status"] == "risk" and i["glow_visibility"]["status"] == "risk"
    assert client.post("/me/shield/dismiss", headers=riya, json={"id": "who_can_message"}).status_code == 400   # risks stay
    before = client.get("/me/shield", headers=riya).json()["score"]
    after = client.post("/me/shield/dismiss", headers=riya, json={"id": "two_step"}).json()
    assert after["score"] > before and next(x for x in after["items"] if x["id"] == "two_step")["dismissed"]

def test_admin_can_hide_checks(client, riya, admin):
    cfg(client, admin, {"privacy": {"shieldHiddenChecks": ["location", "blocked"]}})
    assert "location" not in items(client, riya) and "blocked" not in items(client, riya)
