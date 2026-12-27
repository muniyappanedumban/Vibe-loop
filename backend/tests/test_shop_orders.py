"""The shop's base with the real addresses: opening a store, products, stock, cart, orders and their states, the clock, problems, every week, the desks, and who may see what."""
import threading
import pytest
from sqlalchemy import select
from app import models as M, models_shop as S, shop_orders as OR
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_v6 import u, upload_png as photo
from tests.counted import count_on, count_off

PARTS = ("shop", "shopQuick", "shopNormal", "shopSelfPickup", "shopCash", "shopCombos", "shopBulk", "shopLater", "shopRepeat", "shopLinks", "shopOffers", "shopWishes", "shopBranches", "shopBack", "shopOnLoopvib", "shopToStore")
ALWAYS = {d: [["00:00", "24:00"]] for d in ("mon", "tue", "wed", "thu", "fri", "sat", "sun")}
N = iter(range(10_000))
def ok(r, code=200): assert r.status_code == code, (r.status_code, r.text[:400]); return r.json()
def k(): return f"test-key-{next(N):06d}"

@pytest.fixture
def shop(client, admin, riya, monkeypatch):
    """Riya's store, open all day, brings things itself, with rice (5 pieces, ₹50) and dal (not counted, ₹80). u1 buys, u2 too."""
    for p in PARTS: monkeypatch.setitem(BASE["features"], p, True)
    from app.kvutil import kv_put
    with SessionLocal() as db:
        kv_put(db, "shop_area", "IN", {p: True for p in ("shopQuick", "shopNormal")})
        for x in db.scalars(select(M.User)): x.profile = {**(x.profile or {}), "birthDate": "1990-01-01"}
        db.commit()
    s = ok(client.post("/shop/stores", headers=riya, json={"name": "Selvi Foods", "kind": "grocery", "address": "1 Gandhi Road", "pin": "560001", "lat": 12.97, "lng": 77.59, "hours": ALWAYS, "services": ["quick", "standard", "collect"], "orderWays": ["loopvib", "store"], "selfDelivery": True, "quickKm": 5}))
    assert s["state"] == "draft"; assert ok(client.post(f"/shop/stores/{s['id']}/send", headers=riya))["state"] == "open"      # a grocery needs no paper: RAJI alone, a person looks at it afterwards
    class X: pass
    x = X(); x.c, x.admin, x.seller, x.sid, x.pic = client, admin, riya, s["id"], photo(client, riya); x.buyer, x.other = u(client, "u1"), u(client, "u5")
    x.rice, x.dal = x_add(x, "Rice", 5000, stock=5), x_add(x, "Dal", 8000)
    for h in (x.buyer, x.other): ok(client.post("/shop/addresses", headers=h, json={"label": "Home", "name": "Asha", "phone": "9876543210", "text": "12 Lake Street", "pin": "560001", "lat": 12.98, "lng": 77.6}))
    return x

def x_add(x, name, price, live=True, **f):
    p = ok(x.c.post(f"/shop/stores/{x.sid}/products", headers=x.seller, json={"name": name, "price": price, "pictures": [x.pic], "key": k(), **f}))
    if live: assert p["state"] == "waiting"; ok(x.c.post(f"/admin/shop/desks/products/{p['id']}", headers=x.admin, json={"action": "yes", "reason": "looks right"}))
    return p["id"]
def put(x, pid, qty, h=None, **f): return x.c.put("/shop/cart/lines", headers=h or x.buyer, json={"productId": pid, "variantId": None, "qty": qty, **f})
def buy(x, h=None, key=None, code=200, **f):
    h = h or x.buyer; c = ok(x.c.get("/shop/cart", headers=h)); return ok(x.c.post("/shop/orders", headers=h, json={"key": key or k(), "payWay": "cash", "mark": c["mark"], **f}), code)
def do(x, part, step, want=200, /, **b): return ok(x.c.post(f"/shop/stores/{x.sid}/orders/{part}/{step}", headers=x.seller, json=b), want)
def left(x, pid): return next(i for i in ok(x.c.get(f"/shop/stores/{x.sid}/stock", headers=x.seller))["items"] if i["productId"] == pid)

def test_off_is_gone(client, riya):
    for m, p in (("get", "/shop/home"), ("get", "/shop/search"), ("get", "/shop/cart"), ("post", "/shop/stores")): assert getattr(client, m)(p, headers=riya, **({"json": {"name": "Shop"}} if m == "post" else {})).status_code == 404, p
    assert ok(client.get("/shop/orders", headers=riya)) == {"items": [], "next": None} and ok(client.get("/shop/addresses", headers=riya)) == []      # what was bought stays reachable

def test_a_product_is_checked_first(shop):
    x = shop; p = x_add(x, "Ghee", 60000, live=False); assert x.c.get(f"/shop/products/{p}", headers=x.buyer).status_code == 404 and put(x, p, 1).status_code == 404
    url = f"/shop/stores/{x.sid}/products/{x.rice}"
    assert ok(x.c.patch(url, headers=x.seller, json={"price": 5500}))["state"] == "live"; assert ok(x.c.patch(url, headers=x.seller, json={"name": "Something else"}))["state"] == "waiting"
    assert x.c.patch(f"/store/products/{x.rice}", headers=x.seller, json={"title": "Around the check"}).status_code == 409
    assert x.c.patch(url, headers=x.buyer, json={"price": 1}).status_code == 404 and x.c.patch(url, headers=x.seller, json={"was": 100}).status_code == 422
    ok(x.c.post(f"/admin/shop/desks/products/{x.dal}", headers=x.admin, json={"action": "block", "reason": "not allowed here"})); assert x.c.patch(f"/shop/stores/{x.sid}/products/{x.dal}", headers=x.seller, json={"name": "New name"}).status_code == 409

def test_looking(shop):
    x = shop; f = ok(x.c.get("/shop/search?q=rice", headers=x.buyer)); assert [i["name"] for i in f["items"]] == ["Rice"] and f["total"] == 1 and f["items"][0]["way"] == "quick" and f["items"][0]["stock"] == 5
    d = ok(x.c.get(f"/shop/products/{x.rice}", headers=x.buyer)); assert {w["id"]: w["open"] for w in d["ways"]} == {"quick": True, "standard": True, "collect": True} and d["orderWays"] == ["loopvib", "store"]
    assert len(ok(x.c.get("/shop/near?km=5", headers=x.buyer))["items"]) == 1 and ok(x.c.get("/shop/home", headers=x.buyer))["near"]
    ok(x.c.post(f"/shop/stores/{x.sid}/pause", headers=x.seller)); i = ok(x.c.get("/shop/search?q=rice", headers=x.buyer))["items"][0]; assert i["storeOpen"] is False and i["way"] == "standard" and not any(w["open"] for w in ok(x.c.get(f"/shop/products/{x.rice}", headers=x.buyer))["ways"])
    ok(put(x, x.rice, 1)); assert x.c.post("/shop/orders", headers=x.buyer, json={"key": k(), "payWay": "cash", "mark": ""}).json()["detail"]["code"] == "closed"      # seen, not ordered

def test_the_whole_way(shop):
    x = shop; ok(put(x, x.rice, 2)); c = ok(put(x, x.dal, 1)); assert c["total"] == 18000 and c["parts"][0]["way"] == "quick" and c["mark"]
    key = k(); o = buy(x, key=key); again = ok(x.c.post("/shop/orders", headers=x.buyer, json={"key": key, "payWay": "cash", "mark": "x"})); assert again["id"] == o["id"] and o["total"] == 18000
    p = o["parts"][0]["id"]; assert left(x, x.rice) ["free"] == 3 and ok(x.c.get("/shop/cart", headers=x.buyer))["count"] == 0
    assert x.c.get(f"/shop/orders/{o['id']}", headers=x.other).status_code == 404 and x.c.get(f"/shop/stores/{x.sid}/orders", headers=x.other).status_code == 404
    lst = ok(x.c.get(f"/shop/stores/{x.sid}/orders", headers=x.seller))["items"][0]; assert lst["id"] == p and "address" not in lst
    do(x, p, "packed", 409); do(x, p, "accept"); do(x, p, "packed", 422); r = do(x, p, "packed", media=[photo(x.c, x.seller)]); assert r["address"]["phone"] == "9876543210" and r["next"] == ["picked_up"]
    mine = ok(x.c.get(f"/shop/orders/{o['id']}", headers=x.buyer))["parts"][0]; ph = mine["photos"][0]["url"]; assert "vsig=" in ph and x.c.get(ph).status_code == 200 and x.c.get(ph.split("?")[0]).status_code in (401, 403, 404)
    do(x, p, "picked_up"); do(x, p, "delivered", 400, code="0000" if mine["doorCode"] != "0000" else "1111"); r = do(x, p, "delivered", code=mine["doorCode"]); assert r["state"] == "delivered" and r["address"] is None
    e = ok(x.c.get(f"/shop/orders/{o['id']}", headers=x.buyer))["parts"][0]; assert [s["state"] for s in e["steps"]] == ["placed", "accepted", "packed", "picked_up", "delivered"] and e["canReport"] and e["doorCode"] is None and e["lines"][0]["canReview"]
    u_ = f"/shop/orders/{o['id']}/parts/{p}/problem"; r = ok(x.c.post(u_, headers=x.buyer, json={"what": "damaged", "text": "Torn bag", "media": [photo(x.c, x.buyer)], "want": "money"}))["parts"][0]; assert r["problem"]["state"] == "open"
    assert x.c.post(u_, headers=x.buyer, json={"what": "damaged", "want": "money"}).status_code == 409
    pr = do(x, p, "delivered")["problems"][0]; assert ok(x.c.post(f"/shop/stores/{x.sid}/orders/{p}/problem/{pr['id']}/answer", headers=x.seller, json={"text": "It was fine", "agree": False}))["problems"][0]["state"] == "refused"
    ok(x.c.post(u_ + "/staff", headers=x.buyer)); d = ok(x.c.get(f"/admin/shop/desks/orders/{p}", headers=x.admin)); assert "Lake Street" not in str(d) and "9876543210" not in str(d) and {a["key"] for a in d["actions"]} == {"buyer", "store", "codes"}
    ok(x.c.post(f"/admin/shop/desks/orders/{p}", headers=x.admin, json={"action": "buyer", "reason": "The photo shows it"}))      # paid in cash: both sides read that the store gives it back itself
    for pr in (ok(x.c.get(f"/shop/orders/{o['id']}", headers=x.buyer))["parts"][0]["problem"], ok(x.c.get(f"/shop/stores/{x.sid}/orders/{p}", headers=x.seller))["problems"][0]): assert pr["state"] == "agreed" and pr["byStaff"] and pr["back"] == {"amount": 18000, "byHand": True}

def test_refused_and_cancelled_give_everything_back(shop):
    x = shop; ok(put(x, x.rice, 4)); a = buy(x)["parts"][0]["id"]; assert left(x, x.rice)["free"] == 1; do(x, a, "refuse", 422); do(x, a, "refuse", why="No stock today"); assert left(x, x.rice)["free"] == 5
    ok(put(x, x.rice, 1)); o = buy(x); url = f"/shop/orders/{o['id']}/parts/{o['parts'][0]['id']}/cancel"; ok(x.c.post(url, headers=x.buyer)); ok(x.c.post(url, headers=x.buyer)); assert left(x, x.rice)["free"] == 5
    ok(put(x, x.rice, 1)); o = buy(x); do(x, o["parts"][0]["id"], "accept"); assert x.c.post(f"/shop/orders/{o['id']}/parts/{o['parts'][0]['id']}/cancel", headers=x.buyer).status_code == 409

def test_price_changed_and_sold_out(shop):
    x = shop; ok(put(x, x.rice, 1)); c = ok(x.c.get("/shop/cart", headers=x.buyer)); ok(x.c.patch(f"/shop/stores/{x.sid}/products/{x.rice}", headers=x.seller, json={"price": 6000}))
    r = x.c.post("/shop/orders", headers=x.buyer, json={"key": k(), "payWay": "cash", "mark": c["mark"]}); assert r.status_code == 409 and r.json()["detail"]["code"] == "changed" and r.json()["detail"]["cart"]["total"] == 6000
    ok(put(x, x.rice, 9)); r = x.c.post("/shop/orders", headers=x.buyer, json={"key": k(), "payWay": "cash", "mark": ""}); assert r.json()["detail"]["code"] == "sold_out"
    assert x.c.post("/shop/checkout", headers=x.buyer, json={"payWay": "upi"}).status_code == 409      # no online way is open

def test_two_people_and_the_last_piece(shop):
    x = shop; p = x_add(x, "Last one", 1000, stock=1); got = []
    for h in (x.buyer, x.other): ok(put(x, p, 1, h))
    marks = {id(h): ok(x.c.get("/shop/cart", headers=h))["mark"] for h in (x.buyer, x.other)}
    ts = [threading.Thread(target=lambda h=h: got.append(x.c.post("/shop/orders", headers=h, json={"key": k(), "payWay": "cash", "mark": marks[id(h)]}).status_code)) for h in (x.buyer, x.other)]
    for t in ts: t.start()
    for t in ts: t.join()
    assert sorted(got) == [200, 409] and left(x, p)["onHand"] == 0

def test_a_code_works_once_for_one_person(shop):
    """Typed again: refused. Cancelled: it can be used again. Two orders at the same moment: one of them gets it."""
    x = shop; c = "ONCE" + k()[-6:]; url = f"/shop/stores/{x.sid}/offers"; o = ok(x.c.post(url, headers=x.seller, json={"name": "Ten off", "code": c, "rule": {"amount": 1000}}))
    assert x.c.post(url, headers=x.seller, json={"name": "None", "code": c + "0", "rule": {"amount": 1000, "perPerson": 0}}).status_code == 422
    ok(x.c.post(f"/admin/shop/desks/offers/{o['id']}", headers=x.admin, json={"action": "yes", "reason": "looks right"}))
    def use(h, want=200): return ok(x.c.put("/shop/cart", headers=h, json={"offer": c}), want)
    ok(put(x, x.dal, 1)); assert use(x.buyer)["total"] == 7000; one = buy(x)
    ok(put(x, x.dal, 1)); assert "already used" in use(x.buyer, 409)["detail"] and all(i["id"] != o["id"] for i in ok(x.c.get("/shop/offers", headers=x.buyer)))
    ok(put(x, x.dal, 1, x.other)); assert use(x.other)["total"] == 7000      # somebody else still can
    ok(x.c.post(f"/shop/orders/{one['id']}/parts/{one['parts'][0]['id']}/cancel", headers=x.buyer, json={"reason": "changed my mind"})); assert use(x.buyer)["total"] == 7000
    with SessionLocal() as a, SessionLocal() as b:
        from app import shop_cart as C
        who = a.scalar(select(S.ShopOrder.buyer_id).where(S.ShopOrder.id == one["id"])); got = []
        def go(db, key):
            m = db.get(M.User, who); ln = [{"id": "l" + key, "productId": x.dal, "variantId": "", "qty": 1, "seen": None}]; ad = db.scalar(select(S.ShopAddress).where(S.ShopAddress.user_id == who))
            try: OR.make(db, m, key=key, lines=ln, ways={}, addr=ad, offer=c, pay_way="cash", mark=None, no_return_ok=True); db.commit(); got.append("yes")
            except Exception as e: db.rollback(); got.append(getattr(e, "detail", {"message": repr(e)})["message"])
        real = C.build; gate = threading.Barrier(2, timeout=20)
        def both(*p, **q):      # both have read the cart before either of them orders
            r = real(*p, **q); gate.wait(); return r
        C.build = both
        try:
            ts = [threading.Thread(target=go, args=(d, k())) for d in (a, b)]
            for t in ts: t.start()
            for t in ts: t.join()
        finally: C.build = real
        assert sorted(got) == ["You have already used this offer", "yes"], got
    with SessionLocal() as db: assert db.get(S.ShopOffer, o["id"]).used == 1

def test_only_the_ways_to_pay_that_are_open(shop, monkeypatch):
    """Owner, 17 Dec: online first, cash only when the admin switched it on; LoopVib's own fee is not seen while its payment is off; an order made with cash is finished."""
    from app import money_pauses as MP, shop_pay as SP
    x = shop; open_, most = set(), [0]; monkeypatch.setattr(MP, "shown", lambda db, u, kind: kind in open_, raising=False); monkeypatch.setattr(MP, "cash", lambda db, u, what, amount=0: 0 < most[0] and amount <= most[0], raising=False)
    for f in ("shopUpi", "shopCards"): monkeypatch.setitem(BASE["features"], f, True)
    with SessionLocal() as db: r = S.ShopFeeRule(kind="buyer_fee", rule={"on": True, "scope": {}, "amount": 700}, from_at=1, by_id="t"); db.add(r); db.commit(); rid = r.id
    try:
        ways = lambda: [w["id"] for w in ok(x.c.get("/shop/pay-ways", headers=x.buyer))]; cart = lambda: ok(x.c.get("/shop/cart", headers=x.buyer))      # noqa: E731
        ok(put(x, x.dal, 1)); assert ways() == [] and cart()["total"] == 8000; refused = buy(x, code=409)["detail"]["code"]; assert refused == "pay_closed"
        most[0] = 7999; assert ways() == []; buy(x, code=409); most[0] = 8000; assert ways() == ["cash"]; o = buy(x)
        most[0] = 0; do(x, o["parts"][0]["id"], "accept")      # agreed before: it goes on
        open_ |= {"shop_order", "shop_fee"}; ok(put(x, x.dal, 1)); assert ways() == ["upi", "cards"] and cart()["total"] == 8700 and buy(x, code=409)["detail"]["code"] == "pay_closed"
        with SessionLocal() as db:
            uid = db.scalar(select(S.ShopOrder.buyer_id).where(S.ShopOrder.id == o["id"])); monkeypatch.setattr(SP, "settings", lambda db: {**{k: v[0] for k, v in SP.SET.items()}, "needPlanDriver": True, "stopOwing": False}); assert SP.may_work(db, uid) == "Choose a plan first"; open_.clear(); assert SP.may_work(db, uid) is None      # nobody must buy what can't be bought
    finally:
        with SessionLocal() as db: db.get(S.ShopFeeRule, rid).until_at = 2; db.commit()

def test_the_clock(shop, monkeypatch):
    x = shop; ok(put(x, x.rice, 2)); p = buy(x)["parts"][0]["id"]; now = M.now_ms()
    with SessionLocal() as db: assert OR.sweep(db)["unanswered"] == 0; db.get(S.ShopOrderPart, p).answer_by = now - 1; db.commit(); assert OR.sweep(db)["unanswered"] == 1
    assert left(x, x.rice)["free"] == 5; ok(put(x, x.rice, 1)); q = buy(x)["parts"][0]["id"]; ok(x.c.post(f"/shop/stores/{x.sid}/pause", headers=x.seller))
    with SessionLocal() as db: assert OR.sweep(db)["unanswered"] == 1 and db.get(S.ShopOrderPart, q).steps[-1]["who"] == "T"      # a Quick order of a store that closed

def test_online_payment_holds_and_comes_late(shop, monkeypatch):
    """The gateway part is vibeloop5's; here only what paid() and failed() do."""
    x = shop; monkeypatch.setitem(BASE["features"], "shopUpi", True); monkeypatch.setitem(OR.PAY, "upi", lambda db, u, o: {"test": True}); ok(put(x, x.rice, 5))
    c = ok(x.c.post("/shop/checkout", headers=x.buyer, json={"payWay": "upi"})); assert left(x, x.rice)["held"] == 5 and put(x, x.rice, 1, x.other).json()["parts"][0]["lines"][0]["problem"] == "Sold out"
    o = ok(x.c.post("/shop/orders", headers=x.buyer, json={"key": c["key"], "payWay": "upi", "mark": c["cart"]["mark"]})); assert o["payState"] == "waiting" and o["pay"] and ok(x.c.get(f"/shop/stores/{x.sid}/orders", headers=x.seller))["items"] == []
    with SessionLocal() as db:
        db.execute(S.ShopHold.__table__.update().values(until=1)); db.commit(); OR.sweep(db); assert left(x, x.rice)["free"] == 5      # the bank is slow: the hold ended, but nobody took them
        assert OR.paid(db, o["id"], "pay_1") and OR.paid(db, o["id"], "pay_1"); db.commit()
    assert left(x, x.rice)["onHand"] == 0 and ok(x.c.get(f"/shop/stores/{x.sid}/orders", headers=x.seller))["items"]
    ok(x.c.post(f"/shop/stores/{x.sid}/stock", headers=x.seller, json={"productId": x.rice, "kind": "in", "qty": 1, "key": k()})); ok(put(x, x.rice, 1)); o2 = buy(x, payWay="upi")
    with SessionLocal() as db:
        db.execute(S.ShopHold.__table__.update().values(until=1)); db.commit(); OR.sweep(db)
    ok(x.c.post(f"/shop/stores/{x.sid}/stock", headers=x.seller, json={"productId": x.rice, "kind": "fixed", "qty": 0, "key": k()}))
    with SessionLocal() as db: assert OR.paid(db, o2["id"], "pay_2") is False and db.get(S.ShopOrder, o2["id"]).pay_state == "back_all"; db.commit()

def test_sizes_combos_bulk_and_stock_lines(shop):
    x = shop; url = f"/shop/stores/{x.sid}/products"; v = ok(x.c.put(f"{url}/{x.dal}/variants", headers=x.seller, json={"variants": [{"name": "1 kg", "price": 9000, "stock": 2}, {"name": "5 kg", "price": 40000}]}))["variants"]
    assert put(x, x.dal, 1).status_code == 400 and ok(put(x, x.dal, 1, variantId=v[0]["id"]))["total"] == 9000; ok(put(x, x.dal, 0, variantId=v[0]["id"]))
    b = x_add(x, "Meal box", 12000, combo=[{"productId": x.rice, "qty": 2}, {"productId": x.dal, "variantId": v[0]["id"], "qty": 1}]); assert ok(x.c.get(f"/shop/products/{b}", headers=x.buyer))["stock"] == 2
    ok(put(x, b, 2)); buy(x); assert left(x, x.rice)["free"] == 1 and ok(x.c.get(f"/shop/products/{b}", headers=x.buyer))["stock"] == 0
    ok(x.c.patch(f"{url}/{b}", headers=x.seller, json={"combo": [{"productId": b, "qty": 1}]}), 422)
    s = x_add(x, "Soap", 3000, bulk=[{"from": 10, "price": 2500}]); assert ok(put(x, s, 9))["total"] == 27000 and ok(put(x, s, 10))["total"] == 25000
    body = {"productId": x.rice, "kind": "in", "qty": 4, "key": k()}; su = f"/shop/stores/{x.sid}/stock"; assert ok(x.c.post(su, headers=x.seller, json=body))["onHand"] == 5 == ok(x.c.post(su, headers=x.seller, json=body))["onHand"]
    many = ok(x.c.post(url + "/many", headers=x.seller, json={"key": k(), "items": [{"name": "Salt", "price": 100}, {"name": "x"}, {"name": "Oil", "price": 100, "was": 5}]}))["items"]; assert [m["ok"] for m in many] == [True, False, False]

def test_every_week_asks_before_a_higher_price(shop):
    x = shop; a = ok(x.c.get("/shop/addresses", headers=x.buyer))[0]["id"]; r = ok(x.c.post("/shop/repeats", headers=x.buyer, json={"lines": [{"productId": x.rice, "qty": 1}], "every": "week", "days": [0, 3], "minute": 420, "addressId": a}))
    def due():
        with SessionLocal() as db: db.get(S.ShopRepeat, r["id"]).next_at = M.now_ms() - 1; db.commit(); OR.sweep(db); OR.sweep(db)
        return ok(x.c.get("/shop/orders", headers=x.buyer))["items"], ok(x.c.get("/shop/repeats", headers=x.buyer))[0]
    os, now = due(); assert len(os) == 1 and now["state"] == "on" and now["nextAt"] > M.now_ms()
    ok(x.c.patch(f"/shop/stores/{x.sid}/products/{x.rice}", headers=x.seller, json={"price": 7000})); os, now = due(); assert len(os) == 1 and now["state"] == "paused"
    url = f"/shop/repeats/{r['id']}"; assert x.c.patch(url, headers=x.buyer, json={"state": "on"}).status_code == 409; ok(x.c.patch(url, headers=x.buyer, json={"state": "on", "pricesOk": True})); assert len(due()[0]) == 2
    ok(x.c.delete(f"/shop/addresses/{a}", headers=x.buyer)); assert ok(x.c.get("/shop/repeats", headers=x.buyer))[0]["state"] == "paused"

def test_other_pages_and_straight_to_the_store(shop):
    from app.kvutil import kv_put
    x = shop; bad = x.c.patch(f"/shop/stores/{x.sid}/products/{x.dal}", headers=x.seller, json={"url": "https://shoes.example/one"}); assert bad.status_code == 409 and bad.json()["detail"]["code"] == "ask"      # not on the list of the staff
    with SessionLocal() as db: kv_put(db, "shoplinkhost", "shoes.example", {"state": "on", "name": "Shoes"}); db.commit()
    p = x_add(x, "Shoes", 99900, url="https://shoes.example/one", orderWays=["outside"])
    assert ok(x.c.get("/shop/search?q=shoes", headers=x.buyer))["items"][0]["way"] == "online" and put(x, p, 1).status_code == 409; assert ok(x.c.post(f"/shop/products/{p}/open", headers=x.buyer))["host"] == "shoes.example"
    o = ok(x.c.post("/shop/orders/outside", headers=x.buyer, json={"productId": p})); assert o["way"] == "outside" and ok(x.c.get(f"/shop/stores/{x.sid}/orders", headers=x.seller))["items"] == []
    ok(put(x, x.rice, 1)); c = ok(x.c.get("/shop/cart?way=store", headers=x.buyer)); o = ok(x.c.post("/shop/orders", headers=x.buyer, json={"key": k(), "payWay": "cash", "mark": c["mark"], "way": "store"})); assert o["payWay"] == "store" and ok(x.c.get(f"/shop/stores/{x.sid}/orders", headers=x.seller))["items"][0]["way"] == "store"
    with SessionLocal() as db: kv_put(db, "shoplinkhost", "shoes.example", {"state": "never", "name": "Shoes"}); db.commit()
    assert x.c.post(f"/shop/products/{p}/open", headers=x.buyer).status_code == 404      # taken off the list: not opened any more

def test_collect_needs_the_code_and_roles_are_narrow(shop):
    x = shop; ok(put(x, x.rice, 1)); ok(x.c.put("/shop/cart", headers=x.buyer, json={"ways": {x.sid: "collect"}})); o = buy(x); p = o["parts"][0]["id"]; assert o["address"] is None; do(x, p, "accept"); do(x, p, "packed", media=[photo(x.c, x.seller)])
    do(x, p, "delivered", 400, media=[photo(x.c, x.seller)]); do(x, p, "delivered", code=ok(x.c.get(f"/shop/orders/{o['id']}", headers=x.buyer))["parts"][0]["collect"]["code"])
    me = ok(x.c.get("/me", headers=x.other))["id"]
    with SessionLocal() as db: db.add(S.ShopStaff(store_id=x.sid, user_id=me, role="stock")); db.commit()
    assert x.c.get(f"/shop/stores/{x.sid}/stock", headers=x.other).status_code == 200 and x.c.get(f"/shop/stores/{x.sid}/orders", headers=x.other).status_code == 404 and x.c.post(f"/shop/stores/{x.sid}/close", headers=x.other).status_code == 404
    ok(x.c.delete(f"/shop/stores/{x.sid}/staff/{me}", headers=x.other)); assert x.c.get(f"/shop/stores/{x.sid}/stock", headers=x.other).status_code == 404

def test_desks_kinds_and_numbers(shop):
    x = shop; R = "from the accountant"; url = "/admin/shop/desks/kinds"; ok(x.c.put(url, headers=x.admin, json={"values": {"add": "grocery = Groceries"}, "reason": R})); ok(x.c.put(url, headers=x.admin, json={"values": {"add": "grocery.milk = Milk"}, "reason": R}))
    ok(x.c.post(url + "/grocery.milk", headers=x.admin, json={"action": "change", "reason": R, "values": {"gstBps": 500}})); ok(x.c.post(url + "/grocery.milk", headers=x.admin, json={"action": "change", "reason": R, "values": {"gstBps": -1}}), 422)
    assert [c["name"] for c in ok(x.c.get("/shop/kinds", headers=x.buyer))[0]["children"]] == ["Milk"]
    ok(x.c.put("/admin/shop/desks/rules", headers=x.admin, json={"values": {"holdMin": 999}, "reason": R}), 422); ok(x.c.put("/admin/shop/desks/rules", headers=x.admin, json={"values": {"cartMost": 5}, "reason": R}))
    from app.shop_base import setting
    with SessionLocal() as db: assert setting(db, "cartMost") == 5 and setting(db, "holdMin") == 10

def test_a_leaving_buyer_with_an_open_order(shop):
    x = shop; ok(put(x, x.rice, 2)); o = buy(x); me = ok(x.c.get("/me", headers=x.buyer))["id"]
    from app import shop_erase
    with SessionLocal() as db: shop_erase.erase(db, me); db.commit()
    r = ok(x.c.get(f"/shop/stores/{x.sid}/orders/{o['parts'][0]['id']}", headers=x.seller)); assert r["address"] is None and r["total"] == 10000

def test_tell_me_when_it_is_back(shop):
    x = shop; url = f"/shop/products/{x.rice}/tell"; st = f"/shop/stores/{x.sid}/stock"; ok(x.c.post(st, headers=x.seller, json={"productId": x.rice, "kind": "fixed", "qty": 0, "key": k()}))
    for _ in range(2): ok(x.c.put(url, headers=x.buyer))
    ok(x.c.put(url, headers=x.other)); ok(x.c.delete(url, headers=x.other)); assert ok(x.c.get("/shop/search?q=rice", headers=x.buyer))["items"][0]["tell"]
    def run():
        with SessionLocal() as db: return OR.tell_back(db)
    assert run() == 0; ok(x.c.post(st, headers=x.seller, json={"productId": x.rice, "kind": "in", "qty": 2, "key": k()})); ok(x.c.post(f"/shop/stores/{x.sid}/pause", headers=x.seller)); assert run() == 0
    ok(x.c.put(f"/shop/stores/{x.sid}/tell", headers=x.other)); ok(x.c.post(f"/shop/stores/{x.sid}/open", headers=x.seller)); assert run() == 2 and run() == 0
    with SessionLocal() as db: n = db.scalar(select(M.Notice).where(M.Notice.title == "It is back")); assert (n.route, n.params) == ("ShopProduct", {"id": x.rice})

def test_hours_holidays_and_midnight():
    from datetime import datetime
    from app import shop_base as B
    at = lambda s: int(datetime.fromisoformat(s + "+05:30").timestamp() * 1000)  # noqa: E731
    s = S.ShopStore(state="open", hours={"wed": [["18:00", "02:00"]], "fri": [["09:00", "21:00"]]}, settings={"holidays": [{"from": "2026-12-18", "to": "2026-12-18"}]})
    o = B.open_now(s, at("2026-12-16T23:00")); assert o["open"] and o["until"] == "02:00"; assert B.open_now(s, at("2026-12-17T01:59"))["open"]; o = B.open_now(s, at("2026-12-17T02:00")); assert not o["open"] and o["opensAt"] == at("2026-12-23T18:00")      # Friday is a holiday
    s.paused_until = at("2026-12-23T19:00"); assert B.open_now(s, at("2026-12-17T02:00"))["opensAt"] == s.paused_until

def test_food_needs_fssai_and_a_person(shop):
    from app.trust_models import TrustDoc
    from app import shop_needs as N
    x = shop; s = ok(x.c.post("/shop/stores", headers=x.seller, json={"name": "Amma Kitchen", "kind": "food", "address": "2 Road", "pin": "560001", "hours": ALWAYS, "services": ["collect"]}))["id"]; url = f"/shop/stores/{s}"
    r = x.c.post(url + "/send", headers=x.seller); assert r.status_code == 409 and r.json()["detail"]["paper"] == "fssai"; p = ok(x.c.get(url + "/papers", headers=x.seller)); assert [(i["paper"], i["how"]) for i in p["papers"]] == [("fssai", "needed"), ("gstin", "optional")]
    me = ok(x.c.get("/me", headers=x.seller))["id"]
    with SessionLocal() as db: d = TrustDoc(user_id=me, kind="fssai", files_enc=[], valid_until=M.now_ms() + 5 * 86_400_000); db.add(d); db.flush(); did = d.id; N.said(db, me, "fssai", did, True); db.commit()
    assert ok(x.c.post(url + "/send", headers=x.seller))["state"] == "waiting"; desk = f"/admin/shop/desks/sellers/{s}"; yes = {"action": "yes", "reason": "papers are right"}; assert x.c.post(desk, headers=x.admin, json=yes).status_code == 409      # RAJI's word is not enough for food
    with SessionLocal() as db: db.get(TrustDoc, did).status = "accepted"; db.commit()
    ok(x.c.post(desk, headers=x.admin, json=yes)); assert "Amma Kitchen" in str(ok(x.c.get("/admin/shop/desks/sellers?tab=open", headers=x.admin))) and [i for i in ok(x.c.get("/shop/mine", headers=x.seller))["items"] if i["id"] == s][0]["open"]
    with SessionLocal() as db: assert N.sweep(db)["told"] == 1 and N.sweep(db)["told"] == 0; db.get(TrustDoc, did).valid_until = 1; db.commit(); assert N.sweep(db)["stopped"] == 1
    assert not [i for i in ok(x.c.get("/shop/mine", headers=x.seller))["items"] if i["id"] == s][0]["open"]
    assert ok(x.c.post("/shop/stores", headers=x.seller, json={"name": "Pills", "kind": "medicine", "address": "2 Road", "pin": "560001", "hours": ALWAYS, "services": ["collect"]}))["state"] == "draft"

def test_food_in_a_grocery_and_a_kind_that_is_closed(shop):
    x = shop; R = "rule of the owner"; url = "/admin/shop/desks/kinds"
    for a in ("grocery = Groceries", "grocery.snacks = Snacks", "medicine = Medicine"): ok(x.c.put(url, headers=x.admin, json={"values": {"add": a}, "reason": R}))
    ok(x.c.post(url + "/grocery.snacks", headers=x.admin, json={"action": "change", "reason": R, "values": {"needs": "fssai, gstin?"}})); ok(x.c.post(url + "/grocery.snacks", headers=x.admin, json={"action": "change", "reason": R, "values": {"needs": "moon"}}), 422)
    for kind, why in (("grocery.snacks", "FSSAI"), ("medicine", "isn't open yet")):
        p = x_add(x, f"One {kind}", 500, live=False, kindId=kind); r = x.c.post(f"/admin/shop/desks/products/{p}", headers=x.admin, json={"action": "yes", "reason": "looks right"}); assert r.status_code == 409 and why in r.text
    ok(x.c.post(url + "/medicine", headers=x.admin, json={"action": "change", "reason": R, "values": {"closed": 0, "needs": "regulator_licence"}}))
    from app import shop_needs as N
    with SessionLocal() as db: r = N.rule(db, "medicine"); assert r["closed"] is False and r["papers"]["regulator_licence"] == "needed" and r["by"] == "person"

def test_questions_to_the_database_do_not_grow_with_products(shop):
    from app.db import engine
    x = shop; n = []
    def count(*a): n.append(a[2])
    def cost(f):
        n.clear(); count_on(engine, count)
        try: f()
        finally: count_off(engine, count)
        return len(n)
    home = lambda: ok(x.c.get("/shop/home", headers=x.buyer)); find = lambda: ok(x.c.get("/shop/search", headers=x.buyer)); home(); least = lambda f: min(cost(f), cost(f)); a = least(home), least(find)  # noqa: E731
    for i in range(12): x_add(x, f"Thing {i}", 1000 + i, stock=3)
    home(); b = least(home), least(find); ok(put(x, x.rice, 1)); c = cost(lambda: buy(x)); print("COUNT", a, b, c); assert b[0] <= a[0] + 2 and b[1] <= a[1] + 2

def test_the_order_list_asks_the_same_for_two_and_for_eight(shop):
    from tests.test_conv_list_perf import count_queries
    x = shop; see = lambda: ok(x.c.get("/shop/orders", headers=x.buyer))["items"]; asked = lambda: min(count_queries(see) for _ in range(3))  # noqa: E731
    def more(n):
        for _ in range(n): ok(put(x, x.dal, 1)); buy(x)
    more(2); had = len(see()); few = asked(); more(6); assert len(see()) == had + 6 and asked() == few, (few, asked())
    assert see()[0] == ok(x.c.get(f"/shop/orders/{see()[0]['id']}", headers=x.buyer))

def test_an_order_keeps_the_days_it_was_placed_with(shop):
    """The admin changes the days to report from 7 to 1: an order from before keeps 7, the next one has 1."""
    from app.kvutil import kv_put
    x = shop; ok(put(x, x.dal, 1)); old = buy(x)
    with SessionLocal() as db: was = (r := db.get(M.KV, ("shop", "settings"))) and r.value; kv_put(db, "shop", "settings", {**(was or {}), "reportDays": 1}); db.commit()
    try:
        ok(put(x, x.dal, 1)); new = buy(x)
        with SessionLocal() as db:
            for o in (old, new): p = db.get(S.ShopOrderPart, o["parts"][0]["id"]); p.state = "delivered"; p.state_at = M.now_ms() - 3 * 86_400_000
            db.commit()
        assert [ok(x.c.get(f"/shop/orders/{o['id']}", headers=x.buyer))["parts"][0]["canReport"] for o in (old, new)] == [True, False]
        say = lambda o: x.c.post(f"/shop/orders/{o['id']}/parts/{o['parts'][0]['id']}/problem", headers=x.buyer, json={"what": "wrong", "want": "money"}).status_code  # noqa: E731
        assert (say(old), say(new)) == (200, 409)
    finally:
        with SessionLocal() as db: kv_put(db, "shop", "settings", was or {}); db.commit()

@pytest.mark.parametrize("part,way", [("shopOnLoopvib", "loopvib"), ("shopToStore", "store")])
def test_the_ways_to_order_follow_their_switches(shop, monkeypatch, part, way):
    """27 Dec: both switches stood in the admin and nothing asked them."""
    x = shop; ways = lambda: ok(x.c.get(f"/shop/products/{x.rice}", headers=x.buyer))["orderWays"]  # noqa: E731
    before = ways(); assert way in before
    monkeypatch.setitem(BASE["features"], part, False); assert ways() == [w for w in before if w != way]

def test_lines_keep_the_cart_order(shop):
    """The lines of an order come back as they were put into the cart, not by a random id: the line id carries the place (models_shop.line_id)."""
    x = shop; atta = x_add(x, "Atta", 6000); word = {x.dal: "Dal", x.rice: "Rice", atta: "Atta"}
    for seq in ((x.dal, x.rice, atta), (atta, x.rice, x.dal)):
        for pid in seq: ok(put(x, pid, 1))
        o = buy(x, key=k()); want = [word[p] for p in seq]
        assert [l["name"] for l in ok(x.c.get(f"/shop/orders/{o['id']}", headers=x.buyer))["parts"][0]["lines"]] == want
        assert [l["name"] for l in ok(x.c.get(f"/shop/stores/{x.sid}/orders/{o['parts'][0]['id']}", headers=x.seller))["lines"]] == want      # the store's page too
