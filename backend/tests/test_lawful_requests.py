"""Lawful-request desk: OFF by default; log → second admin approves (step-up) → release of listed fields only; everything audited; no location."""
from app import models as M, seed
from app.db import SessionLocal
from tests.conftest import login
from tests.test_trust_safety import cfg
from tests.test_staff_security import staff
from tests.test_stepup import stale

def _on(c, admin): cfg(c, admin, {"features": {"lawfulRequestDesk": True}})
def _su(c, h): return {**h, "X-Step-Up": c.post("/me/step-up", headers=h, json={"scope": "admin_change", "password": seed.DEMO_PASSWORD}).json()["stepUpToken"]}
BODY = {"authority": "Cyber Crime PS Dharmapuri", "reference": "CCPS/2026/117", "basis": "s.94 BNSS notice", "uid": "u1", "fields": ["accountId", "profileState", "createdAt"], "reason": "Notice served about an impersonation complaint; copy in the records folder."}

def test_off_by_default_and_fields_listed(client, admin):
    assert client.post("/admin/lawful", headers=admin, json=BODY).status_code == 404
    f = client.get("/admin/lawful/fields", headers=admin).json(); assert "profileState" in f["releasable"] and "live location" in f["never"]

def test_two_admins_fields_only_audited(client, admin):
    _on(client, admin)
    sec, sid = staff(client, "u2@demo.vibeloop.app", "security_admin")
    assert client.post("/admin/lawful", headers=admin, json={**BODY, "fields": ["liveLocation"]}).status_code == 422       # not held, not releasable
    r = client.post("/admin/lawful", headers=admin, json=BODY); assert r.status_code == 200, r.text; rid = r.json()["id"]
    assert client.post(f"/admin/lawful/{rid}/release", headers=_su(client, admin)).status_code == 409                       # approval first
    assert client.post(f"/admin/lawful/{rid}/approve", headers=_su(client, admin)).status_code == 403                       # not your own
    assert client.post(f"/admin/lawful/{rid}/approve", headers=stale(sec)).status_code == 401                               # step-up required once the sign-in is old
    assert client.post(f"/admin/lawful/{rid}/approve", headers=_su(client, sec)).status_code == 200
    out = client.post(f"/admin/lawful/{rid}/release", headers=_su(client, sec)).json()
    assert set(out["data"]) == {"accountId", "profileState", "createdAt"} and out["data"]["accountId"]["id"] == "u1" and out["status"] == "released"
    lst = client.get("/admin/lawful", headers=admin).json()["items"]; assert lst[0]["id"] == rid and "data" not in lst[0]
    assert client.post(f"/admin/lawful/{rid}/refuse", headers=admin).status_code == 409
    with SessionLocal() as db:
        acts = [a.action for a in db.query(M.Audit).filter(M.Audit.detail.like(f"{rid}%")).all()]
        assert {"lawful.log", "lawful.approve", "lawful.release"} <= set(acts)
        assert db.query(M.Notice).filter_by(route="AdminLawful").count() >= 1
