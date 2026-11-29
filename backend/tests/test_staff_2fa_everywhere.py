"""Two-step sign-in for staff exists (security.staffMfaRequired, on by default in production). Here: it holds on EVERY admin address, and only there."""
import pytest
from app import models as M
from app.db import SessionLocal
from app.main import app
from tests.test_trust_safety import cfg

PUBLIC = set()      # admin addresses that need nobody signed in: none
def addresses():
    out = []
    for p, ms in app.openapi()["paths"].items():
        if p.startswith("/admin") or "/admin/" in p:
            for m in ms: out.append((m, p.replace("{", "").replace("}", "")))
    return out

@pytest.mark.timeout(900)
def test_no_admin_address_answers_staff_without_it(client, admin):
    cfg(client, admin, {"security": {"staffMfaRequired": True}}); todo = addresses(); assert len(todo) > 400
    wrong = []
    for m, p in todo:
        r = client.request(m.upper(), p, headers=admin, **({} if m in ("get", "delete") else {"json": {}}))
        if (m, p) not in PUBLIC and not (r.status_code == 403 and "two-factor" in r.text): wrong.append((m, p, r.status_code))
    assert wrong == []

def test_with_it_they_answer(client, admin):
    cfg(client, admin, {"security": {"staffMfaRequired": True}})
    with SessionLocal() as db: db.query(M.User).filter_by(email="admin@vibeloop.app").one().totp_secret = "enc:test"; db.commit()
    ok = [client.get(p, headers=admin).status_code for p in ("/admin/overview", "/admin/users", "/admin/audit", "/admin/reports")]
    assert ok == [200] * 4

def test_the_person_can_still_turn_it_on(client, admin):
    cfg(client, admin, {"security": {"staffMfaRequired": True}})
    assert client.get("/me", headers=admin).status_code == 200 and client.get("/me/2fa", headers=admin).status_code == 200 and client.post("/me/2fa/setup", headers=admin).status_code == 200

@pytest.mark.parametrize("value,why", [(True, 403), (False, 200)])
def test_the_switch_decides(client, admin, value, why):
    cfg(client, admin, {"security": {"staffMfaRequired": value}}); assert client.get("/admin/overview", headers=admin).status_code == why
