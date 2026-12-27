"""What is written to a subscription comes from a read under its lock; a renewal costs what was shown."""
import threading
import pytest
from app import models as M, routes_subs as R
from app.db import SessionLocal
from tests.conftest import login
from tests.test_subs_lifecycle import DAY, buy, get, setup, shift, pay, fake_provider  # noqa: F401
from tests.turns import blocked

@pytest.fixture()
def sid(client, admin, riya): setup(client, admin); return buy()

def test_the_price_shown_is_the_price_ordered(client, riya, sid):
    shift(sid, renews_at=M.now_ms() + DAY)
    r = client.get("/me/subscription", headers=riya).json()["subscription"]["renewal"]
    assert r["amount"] > 0 and r["display"] and r["opensAt"] < M.now_ms()
    before = _orders()
    assert client.post("/me/subscription/renew", json={"amount": r["amount"] + 1}, headers=riya).status_code == 409 and _orders() == before
    ok = client.post("/me/subscription/renew", json={"amount": r["amount"]}, headers=riya).json(); assert ok["payUrl"]
    with SessionLocal() as db: p = db.get(M.Plan, "plan_backstage"); p.prices = {**p.prices, "IN": p.prices["IN"] + 5000}; db.commit()
    again = client.get("/me/subscription", headers=riya).json()["subscription"]["renewal"]
    assert again["amount"] == r["amount"]                      # the open link keeps its price, and that is what is shown
    assert client.post("/me/subscription/renew", json={"amount": r["amount"]}, headers=riya).json()["orderId"] == ok["orderId"]
    assert client.post("/me/subscription/renew", json={"amount": r["amount"] + 5000}, headers=riya).status_code == 409

def test_nothing_to_renew_when_it_ends(client, riya, sid):
    client.post("/me/subscription/cancel", headers=riya)
    assert client.get("/me/subscription", headers=riya).json()["subscription"]["renewal"] is None

def _orders():
    with SessionLocal() as db: return db.query(M.Order).count()

def test_cancel_beside_a_renewal_keeps_what_was_paid(client, riya, sid):
    """Past due, the renewal's payment holds the row; a cancel arrives: it waits and then ends nothing that was paid."""
    shift(sid, status="past_due", renews_at=M.now_ms() - DAY)
    with SessionLocal() as db: R.life(db, db.get(M.Subscription, sid)).grace_until = M.now_ms() + DAY; db.commit()
    out = []
    with SessionLocal() as pay_db:
        s = pay_db.get(M.Subscription, sid, with_for_update=True)
        t = threading.Thread(target=lambda: out.append(client.post("/me/subscription/cancel", headers=riya).json())); t.start()
        assert blocked(t)                          # it waits for the payment
        s.status = "active"; s.renews_at = M.now_ms() + 30 * DAY; R.life(pay_db, s).grace_until = None; pay_db.commit()
    t.join(20)
    assert get(sid)[0] == "active" and out[0]["status"] == "active" and out[0]["cancelAtPeriodEnd"] is True

def test_a_read_never_waits_and_never_ends_what_is_being_paid(client, riya, sid):
    shift(sid, renews_at=M.now_ms() - 1000)
    with SessionLocal() as pay_db:
        s = pay_db.get(M.Subscription, sid, with_for_update=True)
        assert client.get("/me/subscription", headers=riya).json()["subscription"]["status"] == "active"
        s.renews_at = M.now_ms() + 30 * DAY; pay_db.commit()
    assert get(sid)[0] == "active"

def test_a_read_still_moves_what_is_due(client, riya, sid):
    shift(sid, renews_at=M.now_ms() - 1000); client.get("/me/features", headers=riya)
    assert get(sid)[0] == "past_due"

def test_a_read_of_what_is_not_due_holds_nothing(client, sid):
    with SessionLocal() as a, SessionLocal() as b:
        R.settle_time(a, "usr_riya")
        assert b.get(M.Subscription, sid, with_for_update={"nowait": True}).id == sid
