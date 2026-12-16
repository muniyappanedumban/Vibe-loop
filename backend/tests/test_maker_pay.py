"""Paid extras in the Design and Story makers: only at the price the person agreed to, once per item, from service credits, and never without enough of them."""
import pytest
from sqlalchemy import func, select
from app import maker as K, maker_pay as P, models as M, service_credits as SC
from app.db import SessionLocal
from app.price_book import OrderLine
from tests.test_ledger_hold_races import together
from tests.test_maker import RULE, on as _on, put_rules      # noqa: F401
from tests.test_service_credits import buy_pack, sandbox as _sandbox      # noqa: F401
on, sandbox = _on, _sandbox
pytestmark = pytest.mark.usefixtures("dated")      # extras are for known adults; the seed has no dates of birth
SLAB = {"type": "graduated", "tiers": [{"from": 1, "to": 2, "unit": 500}, {"from": 3, "unit": 300}]}


@pytest.fixture
def selling(client, admin, riya, on, sandbox, monkeypatch):      # noqa: F811
    from app import routes_money
    monkeypatch.setattr(routes_money, "settings", lambda db, _f=routes_money.settings: {**_f(db), "money": True})
    r = put_rules(client, admin, {**RULE, "freePerDay": 1, "paid": True, "slab": SLAB}, {**RULE, "freePerDay": 0}); assert r.status_code == 200, r.text
    assert client.post("/maker/use", headers=riya, json={"tool": "design"}).json()["freeLeft"] == 0

def have():
    with SessionLocal() as db: return SC.balance(db, "usr_riya")["available"]
def extras():
    with SessionLocal() as db: return db.scalar(select(func.count()).select_from(OrderLine).where(OrderLine.code.like("maker.%")))
def use(client, h, pay=None, idem="", tool="design"): return client.post("/maker/use", headers=h, json={"tool": tool, "payPaise": pay, "idem": idem})


def test_nothing_is_spent_without_a_yes_to_the_price(client, riya, selling):
    buy_pack(client, riya); start = have(); s = client.get("/maker", headers=riya).json()["design"]; assert (s["buyReady"], s["nextPaise"], s["balancePaise"]) == (True, 500, start)
    r = use(client, riya); assert r.status_code == 402 and r.json()["detail"]["paise"] == 500 and r.json()["detail"]["balancePaise"] == start
    assert use(client, riya, 300, "extra-0001").status_code == 402 and use(client, riya, 500).status_code == 400      # another price; no id of its own
    assert have() == start and extras() == 0 and client.get("/maker", headers=riya).json()["design"]["usedToday"] == 1

def test_an_extra_is_paid_once_however_often_it_is_sent(client, riya, selling):
    buy_pack(client, riya); start = have(); r = use(client, riya, 500, "extra-0001"); assert r.status_code == 200, r.text
    assert r.json()["usedToday"] == 2 and r.json()["balancePaise"] == start - 500
    assert [g.status_code for g in together(*[lambda: use(client, riya, 500, "extra-0001")] * 4)] == [200] * 4 and have() == start - 500 and extras() == 1
    got = together(*[lambda: use(client, riya, 500, "extra-0002")] * 5); assert [g.status_code for g in got] == [200] * 5, [g.text for g in got]      # the same one five times at once
    assert have() == start - 1000 and extras() == 2 and client.get("/maker", headers=riya).json()["design"]["usedToday"] == 3
    got = together(*[lambda i=i: use(client, riya, 300, f"extra-1{i:03}") for i in range(3)]); assert [g.status_code for g in got] == [200] * 3 and have() == start - 1900      # three different ones at once

def test_without_enough_credits_nothing_is_counted(client, riya, selling):
    assert use(client, riya, 500, "extra-0001").status_code == 402 and extras() == 0 and client.get("/maker", headers=riya).json()["design"]["usedToday"] == 1
    assert use(client, riya, 500, "extra-0001", "story").status_code == 429      # the story tool isn't paid

def test_not_sold_while_money_is_off_a_gateway_is_live_or_the_person_is_young(client, riya, selling, monkeypatch):
    from app import adult, auto_topup, routes_money
    buy_pack(client, riya); start = have()
    for mod, name, f in ((routes_money, "settings", lambda db, _f=routes_money.settings: {**_f(db), "money": False}), (auto_topup, "live_gateway", lambda db: True), (adult, "is_known_adult", lambda u: False)):
        with monkeypatch.context() as m:
            m.setattr(mod, name, f); s = client.get("/maker", headers=riya).json()["design"]
            assert s["buyReady"] is False and s["nextPaise"] == 0 and use(client, riya, 500, "extra-0001").status_code == 429, name
    assert have() == start and extras() == 0

def test_it_is_an_ordinary_order_and_a_refund_gives_the_credits_back(client, riya, selling):
    from app import models_recon as R
    buy_pack(client, riya); start = have(); assert use(client, riya, 500, "extra-0001").status_code == 200
    o = client.get("/me/service-orders", headers=riya).json()[0]; oid = o["id"]; assert o["lines"][0]["name"] == "One more design" and client.get(f"/me/service-orders/{oid}/receipt", headers=riya).json()["total"] == 500
    with SessionLocal() as db:
        o = db.scalar(select(M.Order).where(M.Order.ref_id == P._ref(db.get(M.User, "usr_riya"), "design", "extra-0001"))); assert (o.provider, o.amount, o.status, o.test_mode, o.kind) == ("credits", 500, "paid", True, "service")
        r = R.Refund(order_id=o.id, amount=500, reason="it did not work", requested_by="t"); db.add(r); db.flush(); assert SC.paid_back(db, o, r) and SC.paid_back(db, o, r); db.commit()
    assert have() == start
    with SessionLocal() as db: assert db.get(M.Order, oid).status == "refunded"
    n = client.get("/maker", headers=riya).json()["design"]["usedToday"]; r = use(client, riya, client.get("/maker", headers=riya).json()["design"]["nextPaise"], "extra-0001")
    assert r.status_code == 409 and have() == start and client.get("/maker", headers=riya).json()["design"]["usedToday"] == n      # a refunded one can't be played again

def test_one_payment_is_for_one_item_of_one_tool(client, admin, riya, selling):
    buy_pack(client, riya); start = have(); both = {**RULE, "freePerDay": 0, "paid": True, "slab": SLAB}
    assert put_rules(client, admin, {**both, "freePerDay": 1}, both).status_code == 200
    assert use(client, riya, 500, "extra-0001").status_code == 200 and have() == start - 500
    r = use(client, riya, None, "extra-0001", "story"); assert r.status_code == 402 and client.get("/maker", headers=riya).json()["story"]["usedToday"] == 0      # paid for a design, not a story
    assert use(client, riya, 500, "extra-0001", "story").status_code == 200 and have() == start - 1000 and extras() == 2
    with SessionLocal() as db:
        for o in db.scalars(select(M.Order).where(M.Order.ref_id.like("maker:%"))): o.paid_at -= P.AGAIN_MS + 1000
        db.commit()
    assert use(client, riya, None, "extra-0001").status_code == 402 and use(client, riya, 500, "extra-0001").status_code == 409 and have() == start - 1000      # a day later the same id gives nothing

def test_the_codes_stay_as_agreed(): assert K.EXTRA_CODE == {"design": "maker.design_extra", "story": "maker.story_extra", "photo": "maker.photo_extra", "style": "maker.style_extra", "adpic": "maker.adpic_extra", "advid": "maker.advid_extra", "clean": "maker.clean_extra", "scene": "maker.scene_extra"}
