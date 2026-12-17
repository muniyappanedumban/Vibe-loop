"""One coupon engine (module 49): one code in one list, budget, groups, first order only, pause, and the fee of a lift."""
import pytest
from sqlalchemy import select
from app import code_desk as CD, coupons as CP, lift_money as LM, models as M, models_lift as L, models_shop as S
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_lift import lift, ok, pick, see, want, yes      # noqa: F401
from tests.test_lift_money import fee, rule, settle, x as ride      # noqa: F401
from tests.test_shop_drivers import people      # noqa: F401
from tests.test_shop_orders import buy, k, put, shop      # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")

def offer(x, code=None, **r):
    v = {"name": "Test offer", "code": code, **r}; return ok(x.c.post("/admin/shop/desks/offers/new", headers=x.admin, json={"action": "add", "reason": "for a test", "values": v}))["id"]
def stop(i):
    with SessionLocal() as db: db.get(S.ShopOffer, i).state = "ended"; db.commit()
def cart(x, h=None): return ok(x.c.get("/shop/cart", headers=h or x.buyer))

def test_one_code_in_one_list(shop):      # noqa: F811
    x = shop; c = "ONE" + k()[-6:]
    with SessionLocal() as db: db.add(M.KV(ns=CP.NS, key=c, value={"percent": 10, "amount": 0, "plans": [], "max": 0, "startAt": 1, "endAt": M.now_ms() + 10**7, "endedAt": None, "paid": 0, "open": [], "at": M.now_ms()})); db.commit()
    assert x.c.post("/admin/shop/desks/offers/new", headers=x.admin, json={"action": "add", "reason": "for a test", "values": {"name": "Same", "code": c, "amount": 100}}).status_code == 409
    d = lambda a: x.c.post(f"/admin/shop/desks/codes/plan-{c}", headers=x.admin, json={"action": a, "reason": "for a test"}).status_code      # noqa: E731
    assert c in str(ok(x.c.get("/admin/shop/desks/codes", headers=x.admin))["rows"]) and d("pause") == 200 and d("pause") == 409
    with SessionLocal() as db:
        u = db.scalar(select(M.User).limit(1))
        with pytest.raises(Exception, match="can't be used"): CP.price(db, u, c, "p", 10000)
    assert d("go") == 200
    with SessionLocal() as db: assert CP.price(db, db.scalar(select(M.User).limit(1)), c, "p", 10000)[0] == 9000; db.delete(db.get(M.KV, (CP.NS, c))); db.commit()

def test_budget_groups_first_order_and_pause(shop):      # noqa: F811
    x = shop; i = offer(x, amount=1000, budget=1500)
    try:
        ok(put(x, x.dal, 1)); assert cart(x)["total"] == 7000; o = buy(x); ok(put(x, x.dal, 1)); assert cart(x)["total"] == 8000      # 500 are left: not a part of it
        with SessionLocal() as db: assert CD.given(db, [i]) == {i: 1000}
        ok(x.c.post(f"/shop/orders/{o['id']}/parts/{o['parts'][0]['id']}/cancel", headers=x.buyer)); assert cart(x)["total"] == 7000      # given back
        d = lambda a: ok(x.c.post(f"/admin/shop/desks/codes/offer-{i}", headers=x.admin, json={"action": a, "reason": "for a test"})); d("pause"); assert cart(x)["total"] == 8000; d("go"); assert cart(x)["total"] == 7000      # noqa: E731
    finally: stop(i)
    assert x.c.post("/admin/shop/desks/offers/new", headers=x.admin, json={"action": "add", "reason": "for a test", "values": {"name": "Nobody", "amount": 100, "groups": "nothere:*"}}).status_code == 422
    assert x.c.post("/admin/shop/desks/offers/new", headers=x.admin, json={"action": "add", "reason": "for a test", "values": {"name": "All", "amount": 100, "groups": "creator:*"}}).status_code == 422      # everybody is one
    i = offer(x, amount=1000, groups="list:look")
    try:
        assert cart(x)["total"] == 8000
        with SessionLocal() as db: u = db.get(M.User, db.scalar(select(S.ShopOrder.buyer_id).where(S.ShopOrder.id == o["id"]))); uid = u.id; db.merge(M.KV(ns="access_groups", key=uid, value={"groups": ["look"]})); db.commit()
        assert cart(x)["total"] == 7000
        with SessionLocal() as db: db.delete(db.get(M.KV, ("access_groups", uid))); db.commit()
    finally: stop(i)
    i = offer(x, amount=1000, firstOnly=True)
    try: buy(x); ok(put(x, x.dal, 1)); assert cart(x)["total"] == 8000
    finally: stop(i)

def test_a_code_on_our_fee_of_a_lift(ride, admin, monkeypatch):      # noqa: F811
    x = ride; x.admin = admin; monkeypatch.setitem(BASE["features"], "shopOffers", True); rule("lift_person", 1500); c = "LIFT" + k()[-6:]; i = offer(x, c, amount=1500, lift=True, budget=5000)
    try:
        o = want(x); yes(x, o); a = see(x, o)["answers"][0]["id"]; go = lambda o, a, c: x.c.post(f"/lift/orders/{o['id']}/pick", headers=x.u, json={"answerId": a, "code": c})      # noqa: E731
        assert go(o, a, "WRONG99").status_code == 409; r = ok(go(o, a, c)); assert not r["pay"] and see(x, o)["state"] == "booked" and fee(f"person:{o['id']}")[:2] == ("paid", 0)
        with SessionLocal() as db: assert CD.given(db, [i]) == {i: 1500} and "1500" in str(CD._code(db, None, f"offer-{i}")["facts"])
        ok(x.c.post(f"/lift/orders/{o['id']}/cancel", headers=x.u, json={"why": "plans changed"})); assert fee(f"person:{o['id']}")[0] == "back"
        with SessionLocal() as db: assert CD.given(db, [i]) == {}
    finally: stop(i)
