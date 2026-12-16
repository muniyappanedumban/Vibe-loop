"""Saved ways to pay and a plan that renews by itself: OFF, test mode only, told a day before, never more than agreed, once per period."""
import pytest
from app import auto_topup, models as M, pay_saved as P, sandbox
from app.db import SessionLocal
from tests.test_calls_v2 import set_features
from tests.test_subs_lifecycle import DAY, buy, get, setup, shift
pytestmark = pytest.mark.usefixtures("dated")
W, A = "/me/saved-pay", "/me/subscription/auto-renew"; H = 3_600_000

@pytest.fixture()
def sid(client, admin, riya, monkeypatch):
    monkeypatch.setattr(sandbox, "enabled", lambda: True); monkeypatch.setattr(auto_topup, "live_gateway", lambda db: False); monkeypatch.setattr("app.routes_money.usable", lambda db, p: False)
    setup(client, admin); s = buy()
    with SessionLocal() as db: db.get(M.Plan, "plan_backstage").period = "month"; db.commit()
    shift(s, renews_at=M.now_ms() + 2 * DAY); return s

def go(now):
    with SessionLocal() as db: return P.run(db, now)
def agree(client, riya):
    pid = client.post(W, json={"kind": "upi"}, headers=riya).json()["id"]; q = client.get(A, headers=riya).json()
    assert client.put(A, json={"on": True, "payId": pid, "amount": q["amount"] - 1}, headers=riya).status_code == 409
    r = client.put(A, json={"on": True, "payId": pid, "amount": q["amount"]}, headers=riya); assert r.status_code == 200, r.text
    return pid, q

def test_off_and_no_numbers(client, admin, riya, sid, monkeypatch):
    assert client.get(W, headers=riya).status_code == 404 and client.get(A, headers=riya).status_code == 404 and go(M.now_ms()) == {"ran": False}
    set_features(client, admin, savedPay=True, autoRenew=True)
    assert client.post(W, json={"kind": "card", "number": "4111111111111111"}, headers=riya).status_code == 422
    assert "token" not in client.post(W, json={"kind": "card"}, headers=riya).json()
    monkeypatch.setattr(auto_topup, "live_gateway", lambda db: True); assert client.post(W, json={"kind": "card"}, headers=riya).status_code == 503 and go(M.now_ms()) == {"ran": False}

def test_told_then_paid_once(client, admin, riya, sid):
    set_features(client, admin, savedPay=True, autoRenew=True); agree(client, riya); now = M.now_ms(); until = get(sid)[1]
    r = go(now); assert r["told"] == 1, sorted(r.items()); assert go(now + H)["told"] == 0 and go(now + 20 * H)["paid"] == 0
    with SessionLocal() as db: assert db.query(M.Notice).filter_by(user_id="usr_riya", title="Your plan renews soon").count() >= 1
    r = go(until - H); assert r["paid"] == 1, r
    assert get(sid)[1] > until and go(until - H)["paid"] == 0

def test_dearer_or_stopped_takes_nothing(client, admin, riya, sid):
    set_features(client, admin, savedPay=True, autoRenew=True); pid, q = agree(client, riya); until = get(sid)[1]
    with SessionLocal() as db: p = db.get(M.Plan, "plan_backstage"); p.prices = {**p.prices, "IN": p.prices["IN"] + 1000}; db.commit()
    assert go(M.now_ms())["dearer"] == 1 and go(until - H)["paid"] == 0
    gone = client.delete(f"{W}/{pid}", headers=riya); assert gone.status_code == 200 and client.get(A, headers=riya).json()["on"] is False
