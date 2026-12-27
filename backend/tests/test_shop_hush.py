"""Ordering in a store's Hush chat (shop_hush.py, shopInHush OFF): only a chat opened from the store, today's price and stock, the shop's own cart, one card for one order, and nothing for anybody else."""
import pytest
from app import models as M, models_shop as S, shop_hush as X
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import buy, do, k, ok, put, shop      # noqa: F401
from tests.test_v6 import u


@pytest.fixture
def room(shop, monkeypatch):      # noqa: F811
    monkeypatch.setitem(BASE["features"], X.PART, True); monkeypatch.setitem(BASE["features"], "shopChatCard", True); shop.cid = ok(shop.c.post(f"/shop/stores/{shop.sid}/chat", headers=shop.buyer, json={}))["convId"]; return shop

def look(x, h=None, code=200): return ok(x.c.get(f"/conv/{x.cid}/shop", headers=h or x.buyer), code)
def bar(x, h, cid=None): return ok(x.c.get(f"/conv/{cid or x.cid}/business", headers=h))
def msgs(x, h, cid=None): r = ok(x.c.get(f"/conv/{cid or x.cid}/messages", headers=h)); return r["items"] if isinstance(r, dict) else r
def cards(x, h, kind): return [m for m in msgs(x, h) if (m.get("ref") or {}).get("k") == kind]
def send(x, ids, h=None): return x.c.post(f"/conv/{x.cid}/shop/row", headers=h or x.seller, json={"ids": ids})

def test_off_and_a_chat_that_is_not_a_stores(room, monkeypatch):
    x = room; st = bar(x, x.buyer)["shop"]["store"]; assert (st["id"], st["name"]) == (x.sid, "Selvi Foods") and [c["id"] for c in st["chips"]] == ["shop"] and bar(x, x.seller)["mine"]["storeCards"] == x.sid and bar(x, x.seller)["shop"] is None
    y = ok(x.c.post("/conv", headers=x.buyer, json={"members": ["u5"]}))["id"]; assert "store" not in (bar(x, x.buyer, y)["shop"] or {}) and x.c.get(f"/conv/{y}/shop", headers=x.buyer).status_code == 404
    assert x.c.get(f"/conv/{x.cid}/shop", headers=x.other).status_code in (403, 404) and send(x, [x.rice], x.other).status_code in (403, 404)
    m = ok(send(x, [x.rice])); monkeypatch.setitem(BASE["features"], X.PART, False); look(x, code=404); assert "store" not in (bar(x, x.buyer)["shop"] or {}) and "storeCards" not in (bar(x, x.seller)["mine"] or {}) and send(x, [x.rice]).status_code == 404
    r = next(i for i in msgs(x, x.buyer) if i["id"] == m["id"]); assert r["ref"] == X.GONE and r["text"] == "Selvi Foods: Rice"      # off, or an old app: plain words

def test_never_opened_from_the_store(shop, monkeypatch):      # noqa: F811
    monkeypatch.setitem(BASE["features"], X.PART, True); x = shop; x.cid = ok(x.c.post("/conv", headers=x.buyer, json={"members": ["usr_riya"]}))["id"]
    look(x, code=404); ok(put(x, x.rice, 1)); buy(x); assert not cards(x, x.buyer, "order")      # a friend who also has a store stays a friend

def test_a_row_as_it_is_now(room):
    x = room; assert {p["name"] for p in ok(x.c.get(f"/conv/{x.cid}/shop/products", headers=x.buyer))["items"]} == {"Rice", "Dal"}
    assert send(x, [x.rice], x.buyer).status_code == 403 and send(x, [x.rice, "sp_nope"]).status_code == 409 and send(x, []).status_code == 422
    ok(send(x, [x.rice, x.dal, x.rice])); r = cards(x, x.buyer, "row")[0]["ref"]; assert [(p["name"], p["price"], p["stock"]) for p in r["items"]] == [("Rice", 5000, 5), ("Dal", 8000, None)] and r["mine"] is False and "ids" not in r and "by" not in r
    ok(x.c.patch(f"/shop/stores/{x.sid}/products/{x.rice}", headers=x.seller, json={"price": 5500})); assert cards(x, x.buyer, "row")[0]["ref"]["items"][0]["price"] == 5500
    with SessionLocal() as db: db.get(S.ShopItem, x.rice).state = "blocked"; db.commit()
    assert [p["name"] for p in cards(x, x.buyer, "row")[0]["ref"]["items"]] == ["Dal"]

def test_cart_order_and_the_one_card(room):
    x = room; assert look(x)["cart"] is None and look(x)["order"] is None; ok(put(x, x.rice, 2)); c = look(x); assert c["cart"] == {"count": 2, "total": 10000, "others": False} and c["open"] is True and look(x, x.seller)["cart"] is None
    seen = lambda: {n["id"]: n["title"] for n in ok(x.c.get("/notices", headers=x.seller))["items"]}; was = seen(); key = k(); o = buy(x, key=key); again = ok(x.c.post("/shop/orders", headers=x.buyer, json={"key": key, "payWay": "cash", "mark": "x"})); assert again["id"] == o["id"]; p = o["parts"][0]["id"]
    a = cards(x, x.buyer, "order"); b = cards(x, x.seller, "order"); assert len(a) == len(b) == 1 and a[0]["text"] == f"Order {o['number']}: Selvi Foods" and (a[0]["ref"]["side"], b[0]["ref"]["side"]) == ("buyer", "store")
    r = a[0]["ref"]; assert r["lines"] == [{"name": "Rice", "variant": None, "qty": 2}] and r["total"] == 10000 and [s["state"] for s in r["steps"]] == ["placed"] and not {"doorCode", "collectCode", "address", "phone", "by"} & set(r) and "Lake" not in str(b) and "98765" not in str(b)
    assert [t for i, t in seen().items() if i not in was] == ["New order"]      # one notice for one order: the shop's own
    do(x, p, "accept"); r = cards(x, x.seller, "order"); assert len(r) == 1 and [s["state"] for s in r[0]["ref"]["steps"]] == ["placed", "accepted"]; s = look(x); assert s["cart"] is None and s["order"] == {"order": o["id"], "part": p}

def test_sent_on_blocked_and_shut(room):
    x = room; ok(put(x, x.rice, 1)); buy(x); m = cards(x, x.buyer, "order")[0]; y = ok(x.c.post("/conv", headers=x.buyer, json={"members": ["u5"]}))["id"]
    f = x.c.post(f"/messages/{m['id']}/forward", headers=x.buyer, json={"convId": y})
    if f.status_code == 200: assert "Rice" not in str(msgs(x, x.other, y))      # another chat never reads what was ordered
    with SessionLocal() as db: db.get(S.ShopStore, x.sid).state = "closed"; db.commit()
    look(x, code=404); assert "store" not in (bar(x, x.buyer)["shop"] or {}) and cards(x, x.buyer, "order") == [] and next(i for i in msgs(x, x.buyer) if i["id"] == m["id"])["ref"] == X.GONE
    with SessionLocal() as db: db.get(S.ShopStore, x.sid).state = "open"; db.commit()
    look(x); ok(x.c.post("/edges/block/usr_riya", headers=x.buyer)); look(x, code=404)

def test_nothing_in_a_sealed_or_secret_chat(room, monkeypatch):
    x = room; monkeypatch.setattr("app.routes_chat.conv_e2ee", lambda *a: True); look(x); monkeypatch.setitem(BASE["features"], "sealed", True); look(x, code=404); assert send(x, [x.rice]).status_code == 404
    monkeypatch.setitem(BASE["features"], "sealed", False)
    with SessionLocal() as db: c = db.get(M.Conv, x.cid); c.state = {**c.state, "_secret": {"by": "u1", "at": 1}}; db.commit()
    look(x, code=404); ok(put(x, x.rice, 1)); buy(x); assert not cards(x, x.buyer, "order")

def test_raji_knows_which_order(room, monkeypatch):
    x = room; monkeypatch.setitem(BASE["features"], "shopRaji", True); ok(put(x, x.rice, 1)); o = buy(x); r = ok(x.c.post("/shop/help/ask", headers=x.buyer, json={"text": "Where is my order?", "partId": o["parts"][0]["id"]})); assert r["rows"][0]["params"]["id"] == o["id"]
    assert "Selvi" not in ok(x.c.post("/shop/help/ask", headers=x.other, json={"text": "Where is my order?", "partId": o["parts"][0]["id"]}))["say"]

def test_an_order_is_made_even_when_its_card_fails(room, monkeypatch):
    x = room; ok(put(x, x.rice, 2))
    def broken(*a, **k): raise RuntimeError("no card today")
    monkeypatch.setattr("app.routes_chat.add_message", broken); o = buy(x); assert ok(x.c.get(f"/shop/orders/{o['id']}", headers=x.buyer))["number"] == o["number"] and look(x)["cart"] is None and not cards(x, x.buyer, "order")
    do(x, o["parts"][0]["id"], "accept"); assert not cards(x, x.buyer, "order")

def test_the_bar_counts_only_what_can_be_bought(room):
    x = room; ok(put(x, x.rice, 2)); ok(put(x, x.dal, 1)); assert look(x)["cart"] == {"count": 3, "total": 18000, "others": False}
    with SessionLocal() as db: db.get(S.ShopItem, x.rice).state = "blocked"; db.commit()
    assert look(x)["cart"] == {"count": 1, "total": 8000, "others": False}

def test_the_product_one_came_from(room, monkeypatch):
    """"Order in the shop's chat" on a product: that product is the buyer's own card in the chat, once in a row; an unknown id, the switch off, or an empty open puts nothing."""
    x = room; came = lambda about: ok(x.c.post(f"/shop/stores/{x.sid}/chat", headers=x.buyer, json={"about": about} if about else {}))["convId"]
    assert cards(x, x.buyer, "row") == [] and came(None) == x.cid
    for _ in range(2): assert came(x.rice) == x.cid
    r = cards(x, x.buyer, "row"); assert len(r) == 1 and r[0]["text"] == "Selvi Foods: Rice" and [(p["name"], p["price"]) for p in r[0]["ref"]["items"]] == [("Rice", 5000)] and r[0]["ref"]["mine"] is False
    assert cards(x, x.seller, "row")[0]["ref"]["mine"] is True
    came("sp_nope"); came(x.dal); came(x.rice); assert [p["ref"]["items"][0]["name"] for p in cards(x, x.buyer, "row")] == ["Rice", "Dal", "Rice"]
    monkeypatch.setitem(BASE["features"], X.PART, False); came(x.dal); monkeypatch.setitem(BASE["features"], X.PART, True); assert len(cards(x, x.buyer, "row")) == 3
