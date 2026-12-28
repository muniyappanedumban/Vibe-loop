"""Release gate LV-G01 (owner's checklist, 28 Dec): ONE new person, the whole way in one run, each step from what the step before gave:
sign-up, sign-in, the first pages, search, the cart, the order, paying (test money only), the store's steps as the buyer reads them, the door, the bill, the review.
Every part has its own file with the corners (test_signup_phone_first, test_search_all, test_shop_orders, test_order_path, test_shop_reviews); this one holds the joins between them.
No real money, no SMS and no e-mail leave the test: the codes are caught in SENT, the payment is the test way of test_shop_orders."""
import pytest
from sqlalchemy import select
from app import models as M, models_shop as S, shop_orders as OR
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import do, left, ok, photo, put, shop      # noqa: F401  shop is the fixture
from tests.test_signup_phone_first import DEV, SENT, _capture, prove      # noqa: F401  _capture catches the codes

PHONE, MAIL = "98222 33445", "meena.new@example.com"

def test_a_new_person_from_sign_up_to_the_review(shop, monkeypatch):      # noqa: F811
    x = shop; c = x.c
    for p in ("shopUpi", "shopReviews"): monkeypatch.setitem(BASE["features"], p, True)
    monkeypatch.setitem(OR.PAY, "upi", lambda db, u, o: {"test": True})

    # 1 sign-up: the number, its code, the details, the code to the address
    v = prove(c, PHONE); assert v["signup"] is True and v["phoneProof"]
    j = ok(c.post("/auth/register", headers=DEV, json={"handle": "meena.new", "name": "Meena", "email": MAIL, "phone": PHONE, "birthDate": "1996-03-09", "phoneProof": v["phoneProof"]}))
    done = ok(c.post("/auth/register/verify", headers=DEV, json={"email": MAIL, "emailCode": SENT[-1][2], "ticket": j["signupTicket"]})); assert done["done"] is True and done["user"]["handle"] == "@meena.new"

    # 2 sign-in through the same door; a wrong code gives nothing
    c.post("/auth/phone/start", json={"phone": PHONE}, headers=DEV); code = SENT[-1][2]
    assert "token" not in c.post("/auth/phone/verify", json={"phone": PHONE, "code": "000000" if code != "000000" else "111111"}, headers=DEV).json()
    s = ok(c.post("/auth/phone/verify", json={"phone": PHONE, "code": code}, headers=DEV)); assert s["user"]["handle"] == "@meena.new" and "phoneProof" not in s
    me = {"Authorization": f"Bearer {s['token']}", **DEV}; uid = ok(c.get("/me", headers=me))["id"]
    assert c.get("/me").status_code == 401

    # 3 the first pages: the feed answers a person with nothing yet, the shop shows the store near them
    assert c.get("/feed/v2?mode=fresh", headers=me).status_code == 200
    home = ok(c.post("/shop/addresses", headers=me, json={"label": "Home", "name": "Meena", "phone": "9822233445", "text": "4 Tank Street", "pin": "560001", "lat": 12.98, "lng": 77.6}))["id"]
    assert ok(c.get("/shop/home", headers=me))["near"] and len(ok(c.get("/shop/near?km=5", headers=me))["items"]) == 1

    # 4 search: found by its name, nothing for a word nobody sells, and the app's own search answers too
    f = ok(c.get("/shop/search?q=rice", headers=me)); assert [i["name"] for i in f["items"]] == ["Rice"] and f["items"][0]["stock"] == 5
    assert ok(c.get("/shop/search?q=zzzqqq", headers=me))["items"] == [] and c.get("/search/v2?q=selvi&type=people", headers=me).status_code == 200
    assert c.get("/search/all", headers=me, params={"q": "rice"}).status_code == 404      # the one-box search ships OFF (unifiedSearch): the new person meets the search that is on
    assert ok(c.get(f"/shop/products/{x.rice}", headers=me))["name"] == "Rice"

    # 5 the cart and the order: two rice and one dal, to the address just written
    ok(put(x, x.rice, 2, me)); cart = ok(put(x, x.dal, 1, me)); assert cart["total"] == 18000 and cart["mark"]
    ok(c.put("/shop/cart", headers=me, json={"addressId": home}))
    k = ok(c.post("/shop/checkout", headers=me, json={"payWay": "upi"})); assert left(x, x.rice)["held"] == 2
    o = ok(c.post("/shop/orders", headers=me, json={"key": k["key"], "payWay": "upi", "mark": k["cart"]["mark"]})); oid = o["id"]; assert o["total"] == 18000 and o["payState"] == "waiting" and o["pay"]
    assert ok(c.post("/shop/orders", headers=me, json={"key": k["key"], "payWay": "upi", "mark": "x"}))["id"] == oid      # the same tap twice is the same order
    assert ok(c.get(f"/shop/stores/{x.sid}/orders", headers=x.seller))["items"] == []                                       # the store hears nothing before the money is there

    # 6 paying (test money): the bank's word comes twice and counts once
    with SessionLocal() as db: assert OR.paid(db, oid, "pay_journey_1") and OR.paid(db, oid, "pay_journey_1"); db.commit()

    # 7 the order stands: paid for the buyer, one order for the store, the stock taken once, nobody else can open it
    mine = ok(c.get(f"/shop/orders/{oid}", headers=me)); p = mine["parts"][0]["id"]; assert mine["payState"] == "paid" and mine["total"] == 18000
    assert [i["id"] for i in ok(c.get(f"/shop/stores/{x.sid}/orders", headers=x.seller))["items"]] == [p] and left(x, x.rice)["onHand"] == 3
    assert c.get(f"/shop/orders/{oid}", headers=x.other).status_code == 404 and ok(c.get("/shop/cart", headers=me))["count"] == 0
    assert [i["id"] for i in ok(c.get("/shop/orders", headers=me))["items"]] == [oid]

    # 8 following it: each step of the store is the next line the buyer reads
    steps = lambda: [t["state"] for t in ok(c.get(f"/shop/orders/{oid}", headers=me))["parts"][0]["steps"]]      # noqa: E731
    do(x, p, "accept"); assert steps()[-1] == "accepted"
    do(x, p, "packed", media=[photo(c, x.seller)]); assert steps()[-1] == "packed"
    do(x, p, "picked_up"); assert steps()[-1] == "picked_up"; door = ok(c.get(f"/shop/orders/{oid}", headers=me))["parts"][0]["doorCode"]; assert door

    # 9 the door: only the buyer's code ends it; then the bill is the order's money and the code is gone
    do(x, p, "delivered", 400, code="0000" if door != "0000" else "1111"); assert do(x, p, "delivered", code=door)["state"] == "delivered"
    e = ok(c.get(f"/shop/orders/{oid}", headers=me))["parts"][0]; assert steps() == ["placed", "accepted", "packed", "picked_up", "delivered"] and e["doorCode"] is None and e["lines"][0]["canReview"] is True
    assert sum(b["total"] for b in ok(c.get(f"/shop/orders/{oid}/bill", headers=me))["papers"]) == 18000
    with SessionLocal() as db: told = [n.title for n in db.scalars(select(M.Notice).where(M.Notice.user_id == uid, M.Notice.kind == "orders"))]; assert told.count("Delivered") == 1

    # 10 the review: only now, once, and it counts in the product's stars
    url = f"/shop/products/{x.rice}/reviews"; assert c.post(url, headers=x.other, json={"stars": 5}).status_code == 403
    r = ok(c.post(url, headers=me, json={"stars": 5, "kind": "full", "text": "Soft and fresh"})); assert r["mine"]
    with SessionLocal() as db: i = db.get(S.ShopItem, x.rice); assert (i.stars_sum, i.stars_n) == (5, 1)
    d = ok(c.get(url, headers=me)); assert d["count"] == 1 and d["own"]["stars"] == 5 and {l["productId"]: l["canReview"] for l in ok(c.get(f"/shop/orders/{oid}", headers=me))["parts"][0]["lines"]} == {x.rice: False, x.dal: True}      # by product: the lines come in the order of their ids, not of the cart
