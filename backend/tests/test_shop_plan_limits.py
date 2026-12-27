"""The limits of a store's plan: OFF counts nothing, empty is no limit, the last one goes, the next waits, a new round begins again, and what is there stays."""
import pytest
from app import models as M, models_shop as S, shop_plan_limits as PL
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import buy, k, ok, put, shop      # noqa: F401  Riya's open store with rice
R = "checked for the test"

@pytest.fixture
def plan(shop, monkeypatch):
    """A plan typed by the admin with 1 order, 1 booking and 1 person. It runs."""
    from app.cache import cache
    x = shop; monkeypatch.setitem(BASE["features"], "shopBookings", True); cache.clear()
    act = lambda rid, a, **v: ok(x.c.post(f"/admin/shop/desks/plans/{rid}", headers=x.admin, json={"action": a, "reason": R, "values": v}))
    x.plan = act("new", "add", side="store", name="Small", days=90, price=0, ordersMax=1, bookingsMax=1, staffMax=1)["id"]; act(x.plan, "open"); x.act = act
    with SessionLocal() as db:
        s = db.get(S.ShopStore, x.sid); u = S.ShopPlanUse(owner_id=s.owner_id, store_id=x.sid, plan_id=x.plan, state="live", from_at=M.now_ms() - 1000, until_at=M.now_ms() + 90 * 86_400_000, key=k()); db.add(u); db.commit(); x.use = u.id
    x.on = lambda: (monkeypatch.setitem(BASE["features"], "shopPlanLimits", True), cache.clear())
    yield x
    with SessionLocal() as db: db.get(S.ShopPlan, x.plan).active = False; db.commit()
    cache.clear()

def closed(x): return ok(put(x, x.rice, 1))["parts"][0]["ways"]
def level(x): return ok(x.c.get(f"/shop/stores/{x.sid}/level", headers=x.seller))["limits"]
def older(x, days):
    with SessionLocal() as db: db.get(S.ShopPlanUse, x.use).from_at = M.now_ms() - days * 86_400_000; db.commit()

def test_off_counts_nothing(plan):
    x = plan; assert BASE["features"]["shopPlanLimits"] is False and level(x) == []
    for _ in range(2): ok(put(x, x.dal, 1)); buy(x)
    it = next(i for i in ok(x.c.get("/shop/plans", headers=x.seller, params={"side": "store", "storeId": x.sid}))["items"] if i["id"] == x.plan); assert it["limits"] == []

def test_orders_stop_at_the_limit_and_a_new_round_opens_again(plan):
    x = plan; x.on(); assert level(x)[0] | {"newAt": 0} == {"what": "orders", "name": "Orders each 30 days", "most": 1, "used": 0, "newAt": 0}
    ok(put(x, x.rice, 1)); o = buy(x); assert level(x)[0]["used"] == 1
    with SessionLocal() as db: assert db.query(M.Notice).filter(M.Notice.title == "All orders of your plan are used").count() == 1
    ways = closed(x); assert not any(w["open"] for w in ways) and all("plan" not in (w.get("why") or "") for w in ways)      # the buyer is not told about the plan
    assert x.c.post("/shop/orders", headers=x.buyer, json={"key": k(), "payWay": "cash", "mark": ""}).status_code == 409
    ok(x.c.post(f"/shop/orders/{o['id']}/parts/{o['parts'][0]['id']}/cancel", headers=x.buyer)); assert any(w["open"] for w in closed(x)); buy(x)      # called off: its place is free
    older(x, 31)
    with SessionLocal() as db:
        for p in db.query(S.ShopOrderPart).filter(S.ShopOrderPart.store_id == x.sid): p.at = M.now_ms() - 10 * 86_400_000
        db.commit()
    assert level(x)[0]["used"] == 0 and any(w["open"] for w in closed(x)); buy(x)

def test_empty_is_no_limit_and_no_plan_neither(plan):
    x = plan; x.on(); x.act(x.plan, "change", ordersMax="", bookingsMax=""); assert [i["what"] for i in level(x)] == ["staff"]
    for _ in range(2): ok(put(x, x.dal, 1)); buy(x)
    x.act(x.plan, "change", ordersMax=0); assert not any(w["open"] for w in closed(x))      # 0 is a limit, empty is none
    with SessionLocal() as db: db.get(S.ShopPlanUse, x.use).state = "ended"; db.commit()
    assert level(x) == [] and any(w["open"] for w in closed(x))

def test_people_and_bookings(plan):
    x = plan; x.on()
    with SessionLocal() as db:
        s = db.get(S.ShopStore, x.sid); assert PL.take(db, s, "staff"); db.add(S.ShopStaff(store_id=x.sid, user_id="u5", role="orders")); db.flush(); assert not PL.take(db, s, "staff") and PL.full(db, s, "staff")
        assert not PL.full(db, s, "bookings") and PL.full(db, s, "bookings", 2); b = S.ShopBooking(store_id=x.sid, user_id="u5", key=k(), what="Cut", from_at=M.now_ms() + 86_400_000); db.add(b); db.flush(); assert not PL.take(db, s, "bookings")
        b.state = "cancelled"; db.flush(); assert PL.take(db, s, "bookings"); b.state = "asked"; db.commit()
    from app.v2common import are_friends
    r = x.c.put(f"/shop/stores/{x.sid}/staff/u1", headers=x.seller, json={"role": "orders"})
    with SessionLocal() as db: friends = are_friends(db, db.get(S.ShopStore, x.sid).owner_id, "u1")
    assert (r.status_code, r.json()["detail"]) == ((409, "Your plan has no more places for people in the store") if friends else (404, "Choose one of your friends on LoopVib"))
    assert ok(x.c.put(f"/shop/stores/{x.sid}/staff/u5", headers=x.seller, json={"role": "stock"}))["ok"]      # who works there already stays and can get other work
    h = ok(x.c.put(f"/shop/stores/{x.sid}/booking", headers=x.seller, json={"on": True, "services": [{"name": "Hair cut", "minutes": 30, "price": 25000}]})); sv = h["services"][0]["id"]
    from datetime import date, timedelta
    at = ok(x.c.get(f"/shop/stores/{x.sid}/booking/times?service={sv}&day={date.today() + timedelta(days=2)}", headers=x.buyer))["items"][0]["at"]
    r = x.c.post(f"/shop/stores/{x.sid}/bookings", headers=x.buyer, json={"key": k(), "service": sv, "at": at}); assert r.status_code == 409 and r.json()["detail"] == "This store can't take new bookings now", r.text
