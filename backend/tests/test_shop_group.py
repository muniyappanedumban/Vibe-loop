"""Order together at a LoopVib store (shop_group.py, shopGroupCart OFF): real products of one store, only people of the chat, one cart, one order, nothing counted twice."""
import pytest
from sqlalchemy import select
from app import models as M, models_shop as S, own_people as OP, shop_group as SG, shop_stock as K
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import k, left, ok, put, shop, x_add  # noqa: F401
URL = "/own-together/cv_grouptest"

@pytest.fixture
def group(shop, monkeypatch):  # noqa: F811
    assert SG.PART == "shopGroupCart"      # the name an admin's choice is stored under
    for p in (SG.PART, "shopMenu"): monkeypatch.setitem(BASE["features"], p, True)
    x = shop; x.on = monkeypatch; x.ids = [ok(x.c.get("/me", headers=h))["id"] for h in (x.buyer, x.other)]
    with SessionLocal() as db: db.add(M.Conv(id="cv_grouptest", title="Lunch", group=True, members=x.ids)); db.commit()
    yield x
    with SessionLocal() as db:
        for r in db.scalars(select(M.KV).where(M.KV.ns == OP.TO)): db.delete(r)
        db.delete(db.get(M.Conv, "cv_grouptest")); db.commit()
def start(x, h=None, code=200, **f): return ok(x.c.post(URL, headers=h or x.buyer, json={"app": "loopvib", "storeId": x.sid, **f}), code)
def add(x, *items, h=None, code=200): return ok(x.c.put(URL + "/mine", headers=h or x.buyer, json={"items": [{"productId": p, "qty": n, **f} for p, n, f in items]}), code)
def cart(x, h=None): return ok(x.c.get("/shop/cart", headers=h or x.buyer))
def order(x, code=200): return ok(x.c.post("/shop/orders", headers=x.buyer, json={"key": k(), "payWay": "cash", "mark": cart(x)["mark"]}), code)

def test_off(shop):  # noqa: F811
    x = shop; assert x.c.get(URL, headers=x.buyer).status_code == 404 and "group" not in cart(x)

def test_the_whole_way(group):
    x = group; assert x.c.get(URL, headers=x.seller).status_code == 404; o = start(x)["order"]; assert o["store"] == {"id": x.sid, "name": "Selvi Foods"} and o["open"]; start(x, h=x.other, code=409)
    add(x, (x.rice, 2, {}), (x.dal, 1, {})); d = add(x, (x.rice, 1, {}), h=x.other)["order"]; assert d["typed"] == 23000 and [r["amount"] for r in d["rows"]] and not d["mine"]
    with SessionLocal() as db: assert "Rice" not in str([r.value for r in db.scalars(select(M.KV).where(M.KV.ns == OP.TO))])      # sealed
    assert x.c.post(URL + "/cart", headers=x.other).status_code == 403 and cart(x, x.other)["count"] == 0; assert ok(x.c.post(URL + "/cart", headers=x.buyer))["order"]["open"] is False
    c = cart(x); assert c["total"] == 23000 and c["count"] == 4 and c["group"] == {"chat": "cv_grouptest", "store": x.sid} and all(l["group"] for l in c["parts"][0]["lines"]) and x.ids[1] not in str(c) and any(w["open"] for w in ok(x.c.get("/shop/pay-ways", headers=x.buyer)))
    add(x, (x.rice, 1, {}), h=x.other, code=409); done = order(x); assert done["total"] == 23000 and left(x, x.rice)["free"] == 2 and cart(x)["count"] == 0 and "group" not in cart(x)
    o = ok(x.c.get(URL, headers=x.other))["order"]; assert o["done"] and not o["open"] and done["number"] not in str(o); assert x.c.patch(URL, headers=x.buyer, json={"open": True}).status_code == 409 and x.c.post(URL + "/cart", headers=x.buyer).status_code == 409
    assert start(x, h=x.other)["order"]["rows"] == []      # the next one can begin

def test_only_what_this_store_sells(group):
    x = group; start(x); add(x, code=422); assert x.c.put(URL + "/mine", headers=x.buyer, json={"text": "a dosa"}).status_code == 422; add(x, ("prd_nothing", 1, {}), code=409); add(x, (x.rice, 1, {"variantId": "zz"}), code=404); add(x, (x.rice, 1, {"picks": ["zz"]}), code=409); add(x, (x.rice, 0, {}), code=422)
    assert x.c.post(URL + "/cart", headers=x.buyer).status_code == 409      # nobody added anything
    assert x.c.post(URL.replace("grouptest", "none"), headers=x.buyer, json={"app": "loopvib", "storeId": x.sid}).status_code == 404

def test_two_wishes_of_one_dish_and_the_last_pieces(group):
    x = group; more = ok(x.c.put(f"/shop/stores/{x.sid}/products/{x.rice}/more", headers=x.seller, json={"choices": [{"name": "Extra ghee", "price": 1000}]}))["choices"][0]["id"]; ok(x.c.post(f"/admin/shop/desks/products/{x.rice}", headers=x.admin, json={"action": "yes", "reason": "looks right"})); start(x); add(x, (x.rice, 3, {"picks": [more]})); add(x, (x.rice, 3, {}), h=x.other); ok(x.c.post(URL + "/cart", headers=x.buyer))
    ls = cart(x)["parts"][0]["lines"]; assert len(ls) == 2 and all("Only 5 left" == l["problem"] for l in ls)      # three and three of five: both lines say so
    ok(x.c.patch(URL, headers=x.buyer, json={"open": True})); assert cart(x)["count"] == 0; add(x, (x.rice, 2, {}), h=x.other); ok(x.c.post(URL + "/cart", headers=x.buyer)); o = order(x); assert o["total"] == 3 * 6000 + 2 * 5000 and left(x, x.rice)["free"] == 0 and {l["name"] for l in o["parts"][0]["lines"]} == {"Rice (Extra ghee)", "Rice"}

def test_the_most_in_one_order_counts_all_lines(group):
    x = group; ok(x.c.patch(f"/shop/stores/{x.sid}/products/{x.dal}", headers=x.seller, json={"mostPerOrder": 3})); ok(put(x, x.dal, 2)); start(x); add(x, (x.dal, 2, {}), h=x.other); ok(x.c.post(URL + "/cart", headers=x.buyer)); assert all(l["problem"] == "At most 3 in one order" for l in cart(x)["parts"][0]["lines"])
    c = ok(x.c.delete("/shop/cart/group", headers=x.buyer)); assert c["count"] == 2 and c["mark"] and len(ok(x.c.get(URL, headers=x.buyer))["order"]["rows"]) == 1      # my own stay, and the list too

def test_the_price_of_now_and_the_switch(group):
    x = group; start(x); add(x, (x.dal, 1, {})); ok(x.c.post(URL + "/cart", headers=x.buyer)); ok(x.c.patch(f"/shop/stores/{x.sid}/products/{x.dal}", headers=x.seller, json={"price": 9000})); c = cart(x); assert c["total"] == 9000 and c["parts"][0]["lines"][0]["priceWas"] == 8000
    x.on.setitem(BASE["features"], SG.PART, False); assert x.c.get(URL, headers=x.buyer).status_code == 404 and order(x)["total"] == 9000      # what lies in the cart goes on

def test_taken_away_leaves_the_cart_too(group):
    x = group; start(x); add(x, (x.dal, 1, {})); ok(x.c.post(URL + "/cart", headers=x.buyer)); assert ok(x.c.delete(URL, headers=x.buyer)) == {"order": None} and cart(x)["count"] == 0
