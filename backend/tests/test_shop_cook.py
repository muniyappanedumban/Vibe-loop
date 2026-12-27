"""Kitchen times and big orders (shop_cook.py, all OFF): the dish's own minutes, how many at once, notice for many pieces, what the buyer sees, late once, first."""
from concurrent.futures import ThreadPoolExecutor
import pytest
from sqlalchemy import select
from app import models as M, models_shop as S, shop_base as B, shop_cook as CK
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_days import at, d, slots
from tests.test_shop_orders import buy, do, k, ok, put, shop  # noqa: F401
from tests.test_shop_pickup import notices

@pytest.fixture
def cook(shop, monkeypatch):  # noqa: F811
    assert set(CK.PARTS) == {"shopDishTimes", "shopBigOrders", "shopCookSteps", "shopCookFirst"}      # the names an admin's choices are stored under
    for p in (*CK.PARTS, "shopKitchen", "shopTimesShown", "shopSlots", "shopSlotPlan"): monkeypatch.setitem(BASE["features"], p, True)
    x = shop; [ok(x.c.patch(f"/shop/stores/{x.sid}/products/{p}", headers=x.seller, json={"offeredLater": True})) for p in (x.dal, x.rice)]; x.on = monkeypatch; return x
def more(x, pid, code=200, h=None, **v): return ok(x.c.put(f"/shop/stores/{x.sid}/products/{pid}/more", headers=h or x.seller, json=v), code)
def lim(x, code=200, h=None, **v): return ok(x.c.put(f"/shop/stores/{x.sid}/kitchen/limits", headers=h or x.seller, json=v), code)
def kitchen(x): return ok(x.c.get(f"/shop/stores/{x.sid}/kitchen", headers=x.seller))
def cart(x, h=None): return ok(x.c.get("/shop/cart", headers=h or x.buyer))["parts"][0]
def order(x, code=200, h=None, later=None):
    h = h or x.buyer; c = ok(x.c.get("/shop/cart" + (f"?later={later}" if later else ""), headers=h)); return ok(x.c.post("/shop/orders", headers=h, json={"key": k(), "payWay": "cash", "mark": c["mark"], **({"laterAt": later} if later else {})}), code)
def run(now):
    with SessionLocal() as db: return CK.sweep(db, now)

def test_off_is_as_before(shop):  # noqa: F811
    x = shop; ok(put(x, x.dal, 60)); p = cart(x); assert not {"makeMin", "big"} & p.keys(); o = buy(x); assert "making" not in o["parts"][0]
    more(x, x.dal, 404, makeMin=20); assert x.c.put(f"/shop/stores/{x.sid}/kitchen/limits", headers=x.seller, json={"most": 3}).status_code == 404 and run(M.now_ms() + 99 * B.DAY) == 0

def test_the_longest_dish_counts(cook):
    x = cook; more(x, x.dal, makeMin=40); more(x, x.rice, makeMin=15); assert more(x, x.rice, section=None)["makeMin"] == 15      # an older app says nothing about it
    more(x, x.dal, 404, h=x.buyer, makeMin=1); assert ok(x.c.get(f"/shop/products/{x.dal}", headers=x.buyer))["makeMin"] == 40
    ok(put(x, x.dal, 1)); ok(put(x, x.rice, 1)); assert cart(x)["makeMin"] == 40; ok(x.c.put(f"/shop/stores/{x.sid}/kitchen/busy", headers=x.seller, json={"minutes": 15})); o = buy(x); p = o["parts"][0]["id"]; do(x, p, "accept")
    v = ok(x.c.get(f"/shop/orders/{o['id']}", headers=x.buyer))["parts"][0]; assert 54 * B.MIN < v["times"]["ready"]["about"] - M.now_ms() <= 55 * B.MIN and kitchen(x)["items"][0]["make"] == 40
    more(x, x.dal, makeMin=None); assert "makeMin" not in ok(x.c.get(f"/shop/products/{x.dal}", headers=x.buyer)); assert kitchen(x)["items"][0]["make"] == 40      # an order keeps what it was made with

def test_a_later_time_is_never_sooner_than_the_dish(cook):
    x = cook; ok(put(x, x.dal, 1)); was = [s["from"] for s in slots(x, "quick")]; a = was[0]; make = max(300, (a - M.now_ms()) // B.MIN + 60)      # at night the first time is hours away: the dish takes longer than that
    more(x, x.dal, makeMin=make); ready = lambda: next(f for f in was if f >= M.now_ms() + make * B.MIN); t = ready(); b = slots(x, "quick")[0]["from"]; assert b > a and b in (t, ready())      # noqa: E731
    assert order(x, 409, later=a)["detail"]["code"] == "late"; x.on.setitem(BASE["features"], "shopSlotPlan", False); x.on.setitem(BASE["features"], "shopSlots", False); assert order(x, 409, later=M.now_ms() + 2 * B.HOUR)["detail"]["code"] == "late"; order(x, later=M.now_ms() + (make + 60) * B.MIN)

def test_a_big_order_needs_notice(cook):
    x = cook; assert lim(x, bigFrom=10, bigHours=24)["limits"]["bigFrom"] == 10; ok(put(x, x.dal, 9)); assert "big" not in cart(x); ok(put(x, x.dal, 10)); b = cart(x)["big"]; assert (b["from"], b["hours"]) == (10, 24)
    r = order(x, 409)["detail"]; assert r["code"] == "notice" and "24 hours of notice" in r["message"] and r["cart"]["nextSlot"]["from"] >= M.now_ms() + 23.9 * B.HOUR
    t = slots(x, "quick")[0]["from"]; assert t >= M.now_ms() + 23.9 * B.HOUR; assert order(x, 409, later=M.now_ms() // B.HOUR * B.HOUR + 3 * B.HOUR + B.HOUR // 2)["detail"]["code"] == "notice"; assert order(x, later=t)["laterAt"] == t
    lim(x, 404, h=x.buyer, bigFrom=5); lim(x, 422, bigFrom=1); lim(x, bigFrom=None); ok(put(x, x.dal, 50)); order(x)      # taken away: as before

def test_the_admins_number_counts_too(cook):
    x = cook
    from app.kvutil import kv_put
    with SessionLocal() as db: kv_put(db, "shop", "times", {"IN": {"cookMost": 4, "bigFrom": 6, "bigHours": 48}}); db.commit()
    lim(x, most=9)
    with SessionLocal() as db: s = db.get(S.ShopStore, x.sid); assert CK.most(db, s) == 4 and CK.big(db, s) == {"from": 6, "hours": 48}

def test_two_buyers_and_the_last_free_hands(cook):
    x = cook; lim(x, most=5); [ok(put(x, x.dal, 3, h)) for h in (x.buyer, x.other)]
    hs = [(h, ok(x.c.get("/shop/cart", headers=h))["mark"]) for h in (x.buyer, x.other)]
    with ThreadPoolExecutor(2) as ex: got = list(ex.map(lambda z: x.c.post("/shop/orders", headers=z[0], json={"key": k(), "payWay": "cash", "mark": z[1]}), hs))
    assert sorted(r.status_code for r in got) == [200, 409], [r.text[:200] for r in got]; no = next(r for r in got if r.status_code == 409).json()["detail"]; assert no["code"] == "full" and "The kitchen of Selvi Foods" in no["message"]
    p = next(r for r in got if r.status_code == 200).json()["parts"][0]["id"]; do(x, p, "accept"); assert kitchen(x)["limits"]["making"] == 3; h = x.other if got[1].status_code == 409 else x.buyer
    ok(x.c.post(f"/shop/stores/{x.sid}/kitchen", headers=x.seller, json={"partId": p, "do": "ready"})); order(x, h=h)      # what is ready makes room

def test_the_buyer_sees_it_being_made(cook):
    x = cook; ok(put(x, x.dal, 1)); o = buy(x); p = o["parts"][0]["id"]; do(x, p, "accept"); see = lambda: ok(x.c.get(f"/shop/orders/{o['id']}", headers=x.buyer))["parts"][0].get("making"); assert see() is None
    go = lambda **b: ok(x.c.post(f"/shop/stores/{x.sid}/kitchen", headers=x.seller, json={"partId": p, **b})); go(do="start", minutes=20); assert see()["from"] and see()["ready"] is None; go(do="ready"); assert see()["ready"]
    x.on.setitem(BASE["features"], CK.STEPS, False); assert see() is None; x.on.setitem(BASE["features"], CK.STEPS, True); do(x, p, "packed", media=[x.pic]); assert see() is None

def test_late_is_told_once(cook):
    x = cook; more(x, x.dal, makeMin=20); ok(put(x, x.dal, 1)); o = buy(x); p = o["parts"][0]["id"]; do(x, p, "accept"); uid = ok(x.c.get("/me", headers=x.buyer))["id"]; now = M.now_ms(); words = lambda: len(notices(uid, "It takes a little longer"))
    assert run(now + 29 * B.MIN) == 0 and run(now + 31 * B.MIN) == 1 and run(now + 40 * B.MIN) == 0 and words() == 1
    ok(x.c.post(f"/shop/stores/{x.sid}/kitchen", headers=x.seller, json={"partId": p, "do": "start", "minutes": 5})); ok(x.c.post(f"/shop/stores/{x.sid}/kitchen", headers=x.seller, json={"partId": p, "do": "undo"})); assert run(now + 9 * B.HOUR) == 0 and words() == 1
    do(x, p, "packed", media=[x.pic])
    with SessionLocal() as db: assert db.get(M.KV, (CK.COOK, p)) is None
    ok(put(x, x.dal, 1)); q = buy(x)["parts"][0]["id"]; do(x, q, "accept"); ok(x.c.post(f"/shop/stores/{x.sid}/kitchen", headers=x.seller, json={"partId": q, "do": "ready"})); assert run(now + 9 * B.HOUR) == 0      # ready: not late

def test_first(cook):
    x = cook; ids = []
    for h in (x.buyer, x.other): ok(put(x, x.dal, 1, h)); i = buy(x, h)["parts"][0]["id"]; do(x, i, "accept"); ids.append(i)
    url = f"/shop/stores/{x.sid}/kitchen/first"; assert [i["partId"] for i in kitchen(x)["items"]] == ids; r = ok(x.c.post(url, headers=x.seller, json={"partId": ids[1], "first": True})); assert [i["partId"] for i in r["items"]] == ids[::-1] and r["items"][0]["first"]
    ok(x.c.post(f"/shop/stores/{x.sid}/kitchen", headers=x.seller, json={"partId": ids[1], "do": "start", "minutes": 10})); assert kitchen(x)["items"][0]["partId"] == ids[1]; assert x.c.post(url, headers=x.buyer, json={"partId": ids[0], "first": True}).status_code == 404
    with SessionLocal() as db: assert db.scalar(select(M.Audit).where(M.Audit.action == "shop.kitchen.first"))
    ok(x.c.post(url, headers=x.seller, json={"partId": ids[1], "first": False})); assert [i["partId"] for i in kitchen(x)["items"]] == ids
