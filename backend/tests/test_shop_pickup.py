"""Collecting at the store, planned (shopPickupPlan, OFF): own hours, the fee an admin may set, the words, the reminders once, the list and the report."""
import pytest
from sqlalchemy import select
from app import models as M, models_shop as S, shop_base as B, shop_money as MO, shop_pickup as PK
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_days import at, d, slots
from tests.test_shop_orders import buy, do, k, ok, put, shop  # noqa: F401

@pytest.fixture
def pick(shop, monkeypatch):
    for p in ("shopPickupPlan", "shopSlotPlan", "shopSlots"): monkeypatch.setitem(BASE["features"], p, True)
    x = shop; ok(x.c.patch(f"/shop/stores/{x.sid}/products/{x.dal}", headers=x.seller, json={"offeredLater": True})); ok(x.c.put("/shop/cart", headers=x.buyer, json={"ways": {x.sid: "collect"}})); return x
def fee(x, **v): return ok(x.c.post("/admin/shop/desks/fees/new", headers=x.admin, json={"action": "add", "reason": "for the test", "values": {"kind": "pickup", "on": True, **v}}))
def notices(uid, title):
    with SessionLocal() as db: return [n.body for n in db.scalars(select(M.Notice).where(M.Notice.user_id == uid, M.Notice.title == title))]
def way(x): return next(w for w in ok(x.c.get("/shop/cart", headers=x.buyer))["parts"][0]["ways"] if w["id"] == "collect")

def test_off_nothing_is_taken_or_shown(shop):
    x = shop; fee(x, amount=1000); ok(x.c.put("/shop/cart", headers=x.buyer, json={"ways": {x.sid: "collect"}})); c = ok(put(x, x.dal, 1)); assert c["total"] == 8000 and way(x)["fee"] == 0
    assert x.c.put(f"/shop/stores/{x.sid}/pickup-hours", headers=x.seller, json={"hours": {}}).status_code == 404 and x.c.get(f"/shop/stores/{x.sid}/pickups", headers=x.seller).status_code == 404

def test_own_hours(pick):
    x = pick; h = {n: [["10:00", "12:00"]] for n in B.DAYS}; assert x.c.put(f"/shop/stores/{x.sid}/pickup-hours", headers=x.buyer, json={"hours": h}).status_code == 404 and x.c.put(f"/shop/stores/{x.sid}/pickup-hours", headers=x.seller, json={"hours": {"mon": [["25:00", "26:00"]]}}).status_code == 422
    assert ok(x.c.put(f"/shop/stores/{x.sid}/pickup-hours", headers=x.seller, json={"hours": h}))["hours"] == h; t = d(1); got = [z["from"] for z in slots(x) if at(t, 0) <= z["from"] < at(d(2), 0)]; assert got == [at(t, 10), at(t, 11)]
    assert len([z for z in slots(x, "quick") if at(t, 0) <= z["from"] < at(d(2), 0)]) > 5      # only collecting has these hours
    with SessionLocal() as db: s = db.get(S.ShopStore, x.sid); assert B.open_now(s, at(t, 15), "collect")["open"] is False and B.open_now(s, at(t, 15))["open"] is True
    ok(x.c.put(f"/shop/stores/{x.sid}/pickup-hours", headers=x.seller, json={"hours": None})); assert len([z for z in slots(x) if at(t, 0) <= z["from"] < at(d(2), 0)]) > 5

def test_the_fee_is_the_stores_and_never_a_delivery_fee(pick):
    x = pick; ok(x.c.post("/admin/shop/desks/fees/new", headers=x.admin, json={"action": "add", "reason": "for the test", "values": {"kind": "delivery", "on": True, "amount": 4000}})); c = ok(put(x, x.dal, 1)); assert c["total"] == 8000 and way(x)["fee"] == 0      # nothing set: nothing taken
    fee(x, amount=1000); c = ok(x.c.get("/shop/cart", headers=x.buyer)); assert c["total"] == 9000 and [z for z in c["costs"] if z["key"] == "pickup"] == [{"key": "pickup", "name": "Collecting at the store", "amount": 1000}] and way(x)["fee"] == 1000
    o = buy(x); assert o["total"] == 9000
    with SessionLocal() as db:
        q = db.get(S.ShopOrderPart, o["parts"][0]["id"]).quote; m = MO.settle(q, cash_with="gateway"); assert m["packing"] == 1000 and m["forCarrying"] == 0 and m["toStore"] == 9000 - m["fee"] and MO.settle(q, cash_with="store")["toStore"] == -m["fee"]
    ok(x.c.put("/shop/cart", headers=x.buyer, json={"ways": {x.sid: "quick"}})); c = ok(put(x, x.dal, 1)); assert not [z for z in c["costs"] if z["key"] == "pickup"] and [z["amount"] for z in c["costs"] if z["key"] == "delivery"] == [4000]

def test_words_list_and_report(pick):
    x = pick; ok(put(x, x.dal, 1)); o = buy(x); p = o["parts"][0]["id"]; do(x, p, "accept"); do(x, p, "packed", media=[x.pic]); uid = ok(x.c.get("/me", headers=x.buyer))["id"]
    said = notices(uid, "Ready, come and collect"); assert len(said) == 1 and "1 Gandhi Road" in said[0]; code = ok(x.c.get(f"/shop/orders/{o['id']}", headers=x.buyer))["parts"][0]["collect"]["code"]; assert code not in said[0]
    r = ok(x.c.get(f"/shop/stores/{x.sid}/pickups", headers=x.seller)); assert r["ready"] == 1 and r["items"][0]["id"] == p and x.c.get(f"/shop/stores/{x.sid}/pickups", headers=x.other).status_code == 404 and "collect" not in r["items"][0]
    do(x, p, "delivered", 400, code="000000" if code != "000000" else "111111"); do(x, p, "delivered", code=code); assert ok(x.c.get(f"/shop/stores/{x.sid}/pickups", headers=x.seller))["items"] == []
    t = ok(x.c.get(f"/shop/stores/{x.sid}/reports/pickups?day={d(0)}&kind=day", headers=x.seller)); assert t["rows"][0][2:4] == ["1", "1"] and t["rows"][0][5] == "0"; assert ok(x.c.get(f"/admin/shop/reports/pickups?day={d(0)}&kind=day", headers=x.admin))["rows"][0][1] == "Selvi Foods"

def test_each_reminder_once(pick):
    x = pick; t = at(d(1), 12); ok(put(x, x.dal, 1)); c = ok(x.c.get(f"/shop/cart?later={t}", headers=x.buyer)); o = ok(x.c.post("/shop/orders", headers=x.buyer, json={"key": k(), "payWay": "cash", "mark": c["mark"], "laterAt": t})); p = o["parts"][0]["id"]; do(x, p, "accept"); uid = ok(x.c.get("/me", headers=x.buyer))["id"]
    def run(now):
        with SessionLocal() as db: return PK.sweep(db, now)
    assert run(t - 45 * B.MIN) == 0 and run(t - 20 * B.MIN) == 1 and run(t - 10 * B.MIN) == 0 and len(notices(uid, "Soon time to collect")) == 1
    do(x, p, "packed", media=[x.pic]); later = M.now_ms() + 25 * B.HOUR; assert run(later) >= 1; run(later + B.HOUR); assert len(notices(uid, "Your order waits for you")) == 1
    code = ok(x.c.get(f"/shop/orders/{o['id']}", headers=x.buyer))["parts"][0]["collect"]["code"]; do(x, p, "delivered", code=code)
    with SessionLocal() as db: assert db.get(M.KV, (PK.NS, p)) is None
