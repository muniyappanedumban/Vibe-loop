"""Part-month price: only the difference for the days left, the date stays, a refund puts the earlier plan back."""
import pytest
from app import models as M, plan_now as PN
from app.db import SessionLocal
from tests.test_calls_v2 import set_features
from tests.test_subs_lifecycle import DAY, buy, get, pay, setup, shift, fake_provider  # noqa: F401

pytestmark = pytest.mark.usefixtures("dated")
URL = "/me/subscription/change-now"

@pytest.fixture()
def sid(client, admin, riya):
    setup(client, admin); s = buy()
    with SessionLocal() as db:
        old = db.get(M.Plan, "plan_backstage"); old.period = "month"
        db.merge(M.Plan(id="plan_gold", name="Gold", perks=[], prices={**old.prices, "IN": 19900}, period="month", active=True)); db.commit()
    shift(s, renews_at=M.now_ms() + 15 * DAY - 5000); return s

def order(oid):
    with SessionLocal() as db: o = db.get(M.Order, oid); return o.amount, o.status, o.note
def gold(client, riya): return next(i for i in client.get(URL, headers=riya).json()["items"] if i["planId"] == "plan_gold")

def test_off_there_is_nothing(client, admin, riya, sid): assert client.get(URL, headers=riya).status_code == 404

def test_pays_the_difference_keeps_the_date_and_a_refund_puts_it_back(client, admin, riya, sid):
    set_features(client, admin, planChangeNow=True); q = gold(client, riya); until = get(sid)[1]
    assert (q["amount"], q["days"]) == (5000, 15)                                     # half of 199 less half of 99
    assert client.post(URL, json={"planId": "plan_gold", "amount": 4999}, headers=riya).status_code == 409
    r = client.post(URL, json={"planId": "plan_gold", "amount": 5000}, headers=riya).json(); assert order(r["orderId"])[0] == 5000
    assert client.post(URL, json={"planId": "plan_gold", "amount": 5000}, headers=riya).json()["orderId"] == r["orderId"]      # one page, not two
    assert get(sid)[2] == "plan_backstage"; pay(r["orderId"]); pay(r["orderId"]); assert get(sid) == ("active", until, "plan_gold")
    with SessionLocal() as db:
        assert db.query(M.Subscription).filter_by(user_id="usr_riya").count() == 1
        PN.money_back(db, db.get(M.Order, r["orderId"]), "t"); db.commit()
    assert get(sid) == ("active", until, "plan_backstage")

def test_the_first_payment_refunded_ends_the_dearer_plan_too(client, admin, riya, sid):
    set_features(client, admin, planChangeNow=True)
    with SessionLocal() as db: base = db.get(M.Subscription, sid).order_id
    pay(client.post(URL, json={"planId": "plan_gold", "amount": gold(client, riya)["amount"]}, headers=riya).json()["orderId"])
    with SessionLocal() as db: PN.money_back(db, db.get(M.Order, base), "t"); db.commit()
    assert get(sid)[0] == "cancelled"

def test_paid_after_the_plan_ended_changes_nothing_and_cheaper_waits_for_the_renewal(client, admin, riya, sid):
    set_features(client, admin, planChangeNow=True); r = client.post(URL, json={"planId": "plan_gold", "amount": gold(client, riya)["amount"]}, headers=riya).json()
    shift(sid, status="expired"); pay(r["orderId"]); assert get(sid)[0] == "expired" and get(sid)[2] == "plan_backstage"
    shift(sid, status="active", plan_id="plan_gold"); assert not [i for i in client.get(URL, headers=riya).json()["items"] if i["planId"] == "plan_backstage"]
