"""Contact of a store, no new stores, price jumps and test stores (shopContact, storeJoinStop, priceJump, storeTrial; all OFF)."""
import threading
from datetime import datetime, timedelta
import pytest
from sqlalchemy import func, select
from app import models as M, models_shop as S, shop_base as B, shop_checks as CK, shop_erase as SE, shop_trial as TS
from app.config_resolver import BASE
from app.db import SessionLocal
from app.kvutil import kv_put
from tests.test_shop_orders import ALWAYS, k, ok, shop, x_add  # noqa: F401
from tests.test_v6 import u  # noqa: F401
WHO = {"name": "Selvi", "role": "owner", "phone": "9876501234", "email": "selvi@example.com"}

@pytest.fixture
def on(shop, monkeypatch):
    def go(*keys):
        for key in keys: monkeypatch.setitem(BASE["features"], key, True)
        return shop
    yield go
    with SessionLocal() as db:
        for ns, key in (("shop", "joinStop"), ("shop", "settings"), ("shop_area", "IN")):
            if r := db.get(M.KV, (ns, key)): db.delete(r)
        for s in db.scalars(select(S.ShopStore).where(S.ShopStore.state != "closed")): TS.stop(db, s)
        db.commit()
def new(x, h=None, code=200, **f): return ok(x.c.post("/shop/stores", headers=h or x.seller, json={"name": "Lake Store", "kind": "grocery", "address": "5 Lake Road", "pin": "560001", "lat": 12.97, "lng": 77.59, "hours": ALWAYS, "services": ["collect", "standard"], **f}), code)
def send(x, sid, h=None): return x.c.post(f"/shop/stores/{sid}/send", headers=h or x.seller)
def desk(x, sid, action, code=200, reason="for the test", **v): return ok(x.c.post(f"/admin/shop/desks/sellers/{sid}", headers=x.admin, json={"action": action, "reason": reason, "values": v}), code)
def seller(x, sid): return ok(x.c.get(f"/admin/shop/desks/sellers/{sid}", headers=x.admin))
def handle(x, h): return ok(x.c.get("/me", headers=h))["handle"]
def numbers(**v):
    with SessionLocal() as db: kv_put(db, "shop", "settings", v); db.commit()

def test_off_is_as_before(shop):
    x = shop; s = new(x); assert x.c.get(f"/shop/stores/{s['id']}/contact", headers=x.seller).status_code == 404 and x.c.get("/shop/trials", headers=x.seller).status_code == 404
    one = seller(x, s["id"]); assert not [a for a in one["actions"] if a["key"] in ("papers", "trial")] and "Who we may call" not in str(one["facts"]) and ok(x.c.get("/admin/shop/desks/sellers", headers=x.admin))["settings"] == []
    assert ok(x.c.patch(f"/shop/stores/{x.sid}/products/{x.rice}", headers=x.seller, json={"price": 900000}))["price"] == 900000 and ok(send(x, s["id"]))["state"] == "open"

def test_who_we_may_call(on):
    x = on("shopContact"); s = new(x); url = f"/shop/stores/{s['id']}/contact"; assert send(x, s["id"]).status_code == 409 and ok(x.c.get(url, headers=x.seller)) == {"contact": None}
    for bad in ({"phone": "12345"}, {"role": "king"}, {"email": "no"}): assert x.c.put(url, headers=x.seller, json={**WHO, **bad}).status_code == 422, bad
    assert x.c.put(url, headers=x.buyer, json=WHO).status_code == 404 and ok(x.c.put(url, headers=x.seller, json=WHO))["contact"] == WHO
    with SessionLocal() as db: kept = str(db.get(S.ShopStore, s["id"]).settings); assert "9876501234" not in kept and "Selvi" not in kept
    assert "9876501234" not in str(ok(x.c.get("/shop/mine", headers=x.seller))) and "9876501234" in str(seller(x, s["id"])["facts"]) and ok(send(x, s["id"]))["state"] == "open"
    assert "9876501234" not in str(ok(x.c.get(f"/shop/stores/{s['id']}", headers=x.buyer)))

def test_same_details_are_a_hint(on):
    x = on("shopContact"); a, b = new(x), new(x, h=x.other, name="lake store ")
    for s, h in ((a, x.seller), (b, x.other)): ok(x.c.put(f"/shop/stores/{s['id']}/contact", headers=h, json=WHO))
    f = str(seller(x, b["id"])["facts"]); assert "Same phone" in f and "Same address" in f and "Same name in this PIN code" in f and a["id"] in f

def test_a_paper_is_asked_from_the_same_desk(on):
    x = on("shopContact"); s = new(x); ok(x.c.put(f"/shop/stores/{s['id']}/contact", headers=x.seller, json=WHO))
    with SessionLocal() as db: r = db.get(S.ShopStore, s["id"]); r.state = "waiting"; r.sent_at = M.now_ms(); db.commit()
    day = str((datetime.now(B.IST) + timedelta(days=5)).date())
    try:
        assert "papers" in {a["key"] for a in seller(x, s["id"])["actions"]}; desk(x, s["id"], "papers", 422, paper="shop_proof", why="Show us the front of the shop", until="soon"); desk(x, s["id"], "papers", paper="shop_proof", why="Show us the front of the shop", until=day)
        mine = next(i for i in ok(x.c.get("/shop/mine", headers=x.seller))["items"] if i["id"] == s["id"]); assert mine["state"] == "refused" and "Photo of the shop" in mine["reason"] and "front of the shop" in mine["reason"]
        r = send(x, s["id"]); assert r.status_code == 409 and r.json()["detail"]["paper"] == "shop_proof"
    finally:
        with SessionLocal() as db:
            for r in db.scalars(select(M.KV).where(M.KV.ns == "shoppaperask")): db.delete(r)
            db.commit()

def test_no_new_stores(on):
    x = on(); s = new(x); on("storeJoinStop"); new(x, code=409); assert send(x, s["id"]).status_code == 409
    ok(x.c.put("/admin/shop/desks/sellers", headers=x.admin, json={"values": {"noKinds": "castle"}, "reason": "for the test"}), 422); ok(x.c.put("/admin/shop/desks/sellers", headers=x.admin, json={"values": {"noKinds": "kitchen, street"}, "reason": "for the test"}))
    assert ok(send(x, s["id"]))["state"] == "open"; new(x, code=409, kind="kitchen"); new(x)
    ok(x.c.put("/admin/shop/desks/sellers", headers=x.admin, json={"values": {"noKinds": ""}, "reason": "for the test"})); ok(x.c.put("/admin/shop/places/IN", headers=x.admin, json={"values": {"storeJoinStop": False}, "reason": "only in places"})); new(x)
    assert ok(x.c.patch(f"/shop/stores/{x.sid}/products/{x.rice}", headers=x.seller, json={"price": 5100}))["price"] == 5100      # the open store goes on

def test_a_price_that_jumps(on):
    x = on("priceJump"); url = f"/shop/stores/{x.sid}/products/{x.rice}"; p = lambda n, code=200, **f: ok(x.c.patch(url, headers=x.seller, json={"price": n, **f}), code)  # noqa: E731
    p(20000); p(5000); numbers(priceJumpPct=500); assert p(50000, 409)["detail"]["code"] == "price_jump"; numbers(priceJumpPct=30)
    with SessionLocal() as db: db.query(S.ShopPrice).filter(S.ShopPrice.product_id == x.rice).update({"at": S.ShopPrice.at - 2 * B.DAY}, synchronize_session=False); db.commit()
    p(6000); d = p(7000, 409)["detail"]; assert d["was"] == 5000 and d["now"] == 7000 and d["percent"] == 40      # two small steps are one jump
    assert ok(x.c.get(f"/shop/products/{x.rice}", headers=x.buyer))["price"] == 6000 and p(7000, sure=True)["price"] == 7000 and p(7000)["price"] == 7000
    d = ok(x.c.get("/admin/shop/desks/products?tab=jump", headers=x.admin)); assert [r["id"] for r in d["rows"]] == [x.rice]; one = ok(x.c.get(f"/admin/shop/desks/products/{x.rice}", headers=x.admin)); assert "₹50.00 to ₹70.00, 40%" in str(one["facts"])
    ok(x.c.post(f"/admin/shop/desks/products/{x.rice}", headers=x.admin, json={"action": "jumpok", "reason": "it is right"})); assert ok(x.c.get("/admin/shop/desks/products?tab=jump", headers=x.admin))["rows"] == []

def test_a_size_that_jumps(on):
    x = on("priceJump"); numbers(priceJumpPct=30); url = f"/shop/stores/{x.sid}/products/{x.rice}/variants"; v = ok(x.c.put(url, headers=x.seller, json={"variants": [{"name": "1 kg", "price": 5000}]}))["variants"][0]; go = lambda n, **f: x.c.put(url, headers=x.seller, json={"variants": [{"id": v["id"], "name": "1 kg", "price": n}], **f})  # noqa: E731
    assert go(9000).status_code == 409 and ok(go(9000, sure=True))["variants"][0]["price"] == 9000

@pytest.fixture
def tested(on):
    x = on("storeTrial"); x.t = new(x)["id"]; x.p = ok(x.c.post(f"/shop/stores/{x.t}/products", headers=x.seller, json={"name": "Idli", "price": 4000, "stock": 3, "pictures": [x.pic], "key": k()}))["id"]
    desk(x, x.t, "trial", days=3, people=handle(x, x.buyer)); x.url = f"/shop/trials/{x.t}"; return x
def order(x, h=None, code=200, key=None, qty=2, **f): return ok(x.c.post(x.url + "/orders", headers=h or x.buyer, json={"key": key or k(), "way": "collect", "lines": [{"productId": x.p, "qty": qty}], **f}), code)
def go(x, oid, step, h=None, code=200): return ok(x.c.post(f"{x.url}/orders/{oid}/{step}", headers=h or x.seller), code)
def real():
    with SessionLocal() as db: return [db.scalar(select(func.count()).select_from(t)) for t in (S.ShopOrder, S.ShopOrderPart, S.ShopHold)] + [sum(db.scalars(select(S.ShopStock.held)))]

def test_a_test_store_and_nothing_real(tested):
    x = tested; was = real(); t = ok(x.c.get(x.url, headers=x.buyer)); assert [p["name"] for p in t["products"]] == ["Idli"] and t["works"] is False and [i["id"] for i in ok(x.c.get("/shop/trials", headers=x.buyer))["items"]] == [x.t]
    for h in (x.other,): assert x.c.get(x.url, headers=h).status_code == 404 and ok(x.c.get("/shop/trials", headers=h))["items"] == []; order(x, h, 404)
    assert x.c.get(f"/shop/products/{x.p}", headers=x.buyer).status_code == 404 and x.c.put("/shop/cart/lines", headers=x.buyer, json={"productId": x.p, "variantId": None, "qty": 1}).status_code == 404      # still no real buying
    key = k(); o = order(x, key=key); assert o["number"] == "TEST-1" and o["total"] == 8000 and o["test"] and o["next"] == ["cancel"] and order(x, key=key)["id"] == o["id"]
    go(x, o["id"], "accept", x.buyer, 409); go(x, o["id"], "delivered", code=409); go(x, o["id"], "accept"); go(x, o["id"], "accept"); go(x, o["id"], "packed"); go(x, o["id"], "picked_up", code=409); assert go(x, o["id"], "delivered")["next"] == [] and go(x, o["id"], "delivered")["state"] == "delivered"
    order(x, code=404, lines=[{"productId": x.rice, "qty": 1}]); order(x, code=422, way="quick"); assert real() == was and ok(x.c.get("/shop/orders", headers=x.buyer))["items"] == [] and ok(x.c.get(f"/shop/stores/{x.t}/today", headers=x.seller))["orders"] == 0
    assert "TEST-1" not in str(ok(x.c.get("/admin/shop/desks/orders", headers=x.admin))) and [r["id"] for r in ok(x.c.get("/admin/shop/desks/sellers?tab=test", headers=x.admin))["rows"]] == [x.t]

def test_the_test_ends_when_the_store_opens(tested):
    x = tested; order(x); assert ok(send(x, x.t))["state"] == "open" and x.c.get(x.url, headers=x.seller).status_code == 404; desk(x, x.t, "trial", 409, days=3)
    with SessionLocal() as db: assert "trial" not in db.get(S.ShopStore, x.t).settings and db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == TS.NS, M.KV.key.startswith(x.t))) == 0

def test_the_days_are_over(tested):
    x = tested; order(x)
    with SessionLocal() as db: s = db.get(S.ShopStore, x.t); s.settings = {**s.settings, "trial": {**s.settings["trial"], "until": M.now_ms() - 1}}; db.commit()
    assert x.c.get(x.url, headers=x.buyer).status_code == 404
    with SessionLocal() as db: TS.sweep(db); assert db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == TS.NS, M.KV.key.startswith(x.t))) == 0 and "trial" not in db.get(S.ShopStore, x.t).settings

def test_two_taps_at_once_are_one_order(tested):
    x = tested; key = k(); got = []; ts = [threading.Thread(target=lambda: got.append(order(x, key=key)["id"])) for _ in range(2)]; [t.start() for t in ts]; [t.join() for t in ts]
    assert len(got) == 2 and len(set(got)) == 1 and len(ok(x.c.get(x.url, headers=x.seller))["orders"]) == 1

def test_names_and_leaving(tested):
    x = tested; desk(x, x.t, "trial", 422, days=3, people="@nobody_like_this"); desk(x, x.t, "trial", 422, days=0); uid = ok(x.c.get("/me", headers=x.buyer))["id"]
    with SessionLocal() as db: TS.left(db, uid); db.commit(); assert db.get(S.ShopStore, x.t).settings["trial"]["people"] == []
    assert x.c.get(x.url, headers=x.buyer).status_code == 404; desk(x, x.t, "trial_end"); assert x.c.get(x.url, headers=x.seller).status_code == 404

def test_from_joining_to_open(on, monkeypatch):
    """Food: made, sent without its paper, sent with it, checked by a person, open, and only then in the shop."""
    x = on("shopContact"); s = new(x, kind="kitchen"); ok(x.c.put(f"/shop/stores/{s['id']}/contact", headers=x.seller, json=WHO)); r = send(x, s["id"]); assert r.status_code == 409 and r.json()["detail"]["paper"] == "fssai"
    from app import shop_needs as N
    was = N.paper; monkeypatch.setattr(N, "paper", lambda db, uid, code, by: {**was(db, uid, code, by), "state": "right"}); assert ok(send(x, s["id"]))["state"] == "waiting" and x.c.get(f"/shop/stores/{s['id']}", headers=x.buyer).status_code == 404
    desk(x, s["id"], "yes"); assert ok(x.c.get(f"/shop/stores/{s['id']}", headers=x.buyer))["name"] == "Lake Store"
