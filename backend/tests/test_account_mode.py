"""HGV2-02 account modes: adults only, org seat required, re-auth only when privilege goes up, remembered platform,
work context + scoped notifications, audit."""
import time, jwt
from app import models as M
from app.db import SessionLocal
from app.config import JWT_SECRET
from app.routes_account_mode import account_mode, notify_allowed
from tests.test_dpdp import make_teen
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # adults' features; the seed's people have no date


def old_token(client, h):
    """Same user, token issued 20 minutes ago (not fresh enough to raise privilege)."""
    c = jwt.decode(h["Authorization"][7:], JWT_SECRET, ["HS256"]); c["iat"] = c["auth"] = int(time.time()) - 1200
    return {"Authorization": "Bearer " + jwt.encode(c, JWT_SECRET, "HS256")}

def uid(client, h): return client.get("/me", headers=h).json()["id"]


def test_defaults_and_platform_is_remembered(client, riya):
    v = client.get("/me/account-mode", headers=riya).json()
    assert v["mode"] == "general" and v["platform"] is None and not v["chosen"] and v["context"] == "personal"
    assert v["available"]["professional"]["ok"] and not v["available"]["organisation"]["ok"]
    v = client.put("/me/account-mode", headers=riya, json={"platform": "both"}).json(); assert v["chosen"] and v["platform"] == "both"
    assert client.get("/me/account-mode", headers=riya).json()["platform"] == "both"

def test_upgrade_needs_fresh_auth_downgrade_does_not(client, riya):
    stale = old_token(client, riya)
    r = client.put("/me/account-mode", headers=stale, json={"mode": "professional"}); assert r.status_code == 401
    assert client.put("/me/account-mode", headers=stale, json={"mode": "professional", "password": "wrong"}).status_code == 401
    from app import seed
    v = client.put("/me/account-mode", headers=stale, json={"mode": "professional", "password": seed.DEMO_PASSWORD}).json(); assert v["mode"] == "professional"
    assert client.put("/me/account-mode", headers=riya, json={"mode": "general"}).json()["mode"] == "general"   # fresh token anyway
    v = client.put("/me/account-mode", headers=riya, json={"mode": "professional"}).json(); assert v["mode"] == "professional"   # fresh token: no prompt
    v = client.put("/me/account-mode", headers=stale, json={"context": "work"}).json(); assert v["context"] == "work"   # switching view never re-asks
    v = client.put("/me/account-mode", headers=stale, json={"mode": "general"}).json(); assert v["mode"] == "general" and v["context"] == "personal"
    with SessionLocal() as db:
        u = db.get(M.User, uid(client, riya)); assert account_mode(db, u) == "general"
        assert db.query(M.Audit).filter(M.Audit.action == "account.mode").count() >= 3
        assert db.query(M.SecurityEvent).filter(M.SecurityEvent.kind == "account_mode").count() >= 3

def test_work_context_needs_professional(client, riya):
    assert client.put("/me/account-mode", headers=riya, json={"context": "work"}).status_code == 400

def test_teens_and_suspended_stay_general(client, riya):
    make_teen()
    r = client.put("/me/account-mode", headers=riya, json={"mode": "professional"}); assert r.status_code == 403 and "18+" in r.json()["detail"]
    assert "18+" in client.get("/me/account-mode", headers=riya).json()["available"]["professional"]["reason"]

def test_organisation_needs_verified_seat(client, riya):
    assert client.put("/me/account-mode", headers=riya, json={"mode": "organisation"}).status_code == 403
    with SessionLocal() as db:
        db.add(M.KV(ns="org_seat", key=uid(client, riya), value={"active": True, "verified": False})); db.commit()
    assert client.put("/me/account-mode", headers=riya, json={"mode": "organisation"}).status_code == 403   # unverified org
    with SessionLocal() as db:
        db.get(M.KV, ("org_seat", uid(client, riya))).value = {"active": True, "verified": True}; db.commit()
    assert client.put("/me/account-mode", headers=riya, json={"mode": "organisation"}).json()["mode"] == "organisation"

def test_scoped_notifications(client, riya):
    v = client.put("/me/account-mode", headers=riya, json={"notifications": {"work": {"push": False, "quietHours": "21:00-08:00"}}}).json()
    assert v["notifications"]["work"]["push"] is False and v["notifications"]["personal"]["push"] is True
    with SessionLocal() as db:
        assert not notify_allowed(db, uid(client, riya), "work") and notify_allowed(db, uid(client, riya), "personal")
    assert client.put("/me/account-mode", headers=riya, json={"notifications": {"spam": {"push": True}}}).status_code == 400
    assert client.put("/me/account-mode", headers=riya, json={"notifications": {"work": {"quietHours": "25:00-1"}}}).status_code == 422

def test_staff_can_only_downgrade(client, riya, admin):
    client.put("/me/account-mode", headers=riya, json={"mode": "professional"})
    i = uid(client, riya)
    assert client.get(f"/admin/users/{i}/account-mode", headers=riya).status_code == 403
    assert client.post(f"/admin/users/{i}/account-mode", headers=admin, json={"mode": "professional", "reason": "no-op attempt"}).status_code == 400
    r = client.post(f"/admin/users/{i}/account-mode", headers=admin, json={"mode": "general", "reason": "fake job posts"}).json()
    assert r["mode"] == "general" and client.get("/me/account-mode", headers=riya).json()["mode"] == "general"


def test_admin_can_close_moving_up_but_never_the_way_back(client, riya, monkeypatch):
    from app.config_resolver import BASE
    assert client.put("/me/account-mode", headers=riya, json={"mode": "professional"}).json()["mode"] == "professional"
    monkeypatch.setitem(BASE["features"], "accountTypes", False)
    v = client.get("/me/account-mode", headers=riya).json(); assert v["mode"] == "professional" and "turned off" in v["available"]["professional"]["reason"]      # kept
    assert client.put("/me/account-mode", headers=riya, json={"mode": "general"}).json()["mode"] == "general"
    r = client.put("/me/account-mode", headers=riya, json={"mode": "professional"}); assert r.status_code == 403 and "turned off" in r.json()["detail"]
