"""everyMoneyMove: each refund, balance correction and grant waits for a second person, and no new money route may slip past."""
import inspect, re
from app import makerchecker as MC, models as M
from app.db import SessionLocal
from app.main import app

# Staff routes that touch refunds or balances and need no request of their own, with why.
WHY = {"/admin/money/refund-requests/{tid}/approve": "goes through create_refund, which asks", "/admin/money/refund-requests/{tid}/reject": "moves nothing",
       "/admin/money/refund-requests/settings": "opening hours of requests, moves nothing", "/admin/money/refunds/{rid}/send": "sends a refund that was already agreed",
       "/admin/money/refunds/sync": "reads the gateway", "/admin/service-credits/{uid}/{action}": "freeze only, moves nothing", "/admin/access/grants": "access, not a balance"}

def _set(**v):
    with SessionLocal() as db: db.merge(M.KV(ns="money", key="makerchecker", value=v)); db.commit()

def test_every_amount_waits_also_while_approvals_are_off(client):
    with SessionLocal() as db: assert not any(MC.needed(db, a, 1) for a in ("refund", "adjustment", "grant"))
    _set(everyMoneyMove=True)
    with SessionLocal() as db: assert all(MC.needed(db, a, 1) for a in ("refund", "adjustment", "grant")) and not MC.needed(db, "commission", 1)
    _set(enabled=True)
    with SessionLocal() as db: assert not MC.needed(db, "grant", 1)      # points as before

def test_points_wait_for_a_second_person(client, admin, dated):
    from tests.test_calls_v2 import set_features
    set_features(client, admin, credits=True); _set(everyMoneyMove=True)
    r = client.post("/admin/credits/grant", json={"userId": "usr_riya", "amount": 10, "reason": "thanks", "requestId": "abcdefgh1"}, headers=admin)
    assert r.status_code == 202, r.text
    assert client.post(f"/admin/approvals/requests/{r.json()['request']['id']}/approve", json={}, headers=admin).status_code in (403, 409)
    count = lambda: _count("grant:abcdefgh1")      # noqa: E731
    assert count() == 0
    from tests.test_makerchecker import finance_staff
    ok = client.post(f"/admin/approvals/requests/{r.json()['request']['id']}/approve", json={}, headers=finance_staff(client)); assert ok.status_code == 200, ok.text
    assert count() == 1

def _count(ref):
    with SessionLocal() as db: return db.query(M.CreditEntry).filter_by(ref=ref).count()

def test_turning_it_off_waits_too(client, admin):
    _set(everyMoneyMove=True); assert client.put("/admin/approvals/settings", json={"everyMoneyMove": False}, headers=admin).status_code == 202

def test_every_staff_money_route_asks_or_says_why(client):
    missing = []
    for r in app.routes:
        p = getattr(r, "path", "")
        if not p.startswith("/admin/") or not {"POST", "PUT", "PATCH"} & (getattr(r, "methods", None) or set()) or not re.search(r"refund|/adjust|credits/|wallet|/grants?$|unhold", p): continue
        if p not in WHY and "gate(" not in inspect.getsource(r.endpoint): missing.append(p)
    assert not missing, missing
