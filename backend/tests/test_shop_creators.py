"""Buying from a post, and a creator's picks: OFF by default, only what the store allows, counted when delivered, never for oneself."""
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import buy, do, ok, put, shop      # noqa: F401  the store with rice and dal
from tests.test_v6 import u
import pytest

@pytest.fixture
def posts(shop, monkeypatch):      # noqa: F811
    from app.cache import cache
    for p in ("shopPosts", "shopCreators"): monkeypatch.setitem(BASE["features"], p, True)
    cache.clear(); shop.meena = u(shop.c, "u3"); return shop

def post(x, h, ids, code=200):
    p = ok(x.c.post("/posts", headers=h, json={"kind": "thought", "text": "Look what I cook with"})); r = ok(x.c.put(f"/posts/{p['id']}/products", headers=h, json={"productIds": ids}), code); return p["id"], r


def test_off_shows_nothing(shop):      # noqa: F811
    x = shop; pid, r = post(x, x.seller, [x.rice]) if BASE["features"].get("store") else (None, {"products": []})
    assert r["products"] == [] and ok(x.c.get("/shop/taggable", headers=x.seller)) == {"own": [], "picks": []} and x.c.get("/shop/corner/u3", headers=x.buyer).status_code == 404


def test_own_product_on_a_post(posts):
    x = posts; assert {c["id"] for c in ok(x.c.get("/shop/taggable", headers=x.seller))["own"]} == {x.rice, x.dal}
    pid, r = post(x, x.seller, [x.rice]); c = r["products"][0]; assert (c["shop"], c["price"]["amount"], c["stock"], c["store"]["id"]) == (True, 5000, 5, x.sid)
    assert ok(x.c.get(f"/posts/{pid}/products", headers=x.buyer))["products"][0]["id"] == x.rice
    assert ok(x.c.post(f"/posts/{pid}/products/{x.rice}/open", headers=x.buyer)) == {"id": x.rice} and x.c.post(f"/posts/{pid}/products/{x.dal}/open", headers=x.buyer).status_code == 404
    assert pid in [p["id"] for p in ok(x.c.get(f"/shop/products/{x.rice}/posts", headers=x.buyer))["items"]]
    from app.models_shop import ShopStore
    with SessionLocal() as db: db.get(ShopStore, x.sid).state = "closed"; db.commit()      # the store closed (a paused one is still shown): the post stays, the product is gone from it
    assert ok(x.c.get(f"/posts/{pid}/products", headers=x.buyer))["products"] == []


def test_a_pick_counts_when_delivered(posts):
    x = posts; h = x.meena; post(x, h, [x.rice], 403); assert x.c.put("/shop/corner/picks", headers=h, json={"productId": x.rice, "on": True}).status_code == 403      # the store hasn't allowed it
    ok(x.c.post(f"/affiliate/products/{x.rice}", headers=x.seller, json={"on": True})); ok(x.c.put("/shop/corner/picks", headers=h, json={"productId": x.rice, "on": True})); assert (ok(x.c.get(f"/shop/products/{x.rice}/posts", headers=h))["pick"], ok(x.c.get(f"/shop/products/{x.dal}/posts", headers=h))["pick"], ok(x.c.get(f"/shop/products/{x.rice}/posts", headers=x.seller))["pick"]) == (True, None, None)
    me = ok(x.c.get("/shop/corner/u3", headers=x.buyer)); assert [c["id"] for c in me["picks"]] == [x.rice] and not me["mine"] and "earn" in me["disclosure"]
    pid, r = post(x, h, [x.rice]); assert len(r["products"]) == 1; ok(x.c.post(f"/posts/{pid}/products/{x.rice}/open", headers=x.buyer)); ok(x.c.post(f"/posts/{pid}/products/{x.rice}/open", headers=x.buyer)); ok(x.c.post(f"/posts/{pid}/products/{x.rice}/open", headers=h))
    n = lambda: {k: v for k, v in ok(x.c.get("/affiliate/links", headers=h))["items"][0].items() if k in ("opens", "paidOrders", "paidAmount")}      # noqa: E731
    assert n() == {"opens": 1, "paidOrders": 0, "paidAmount": 0}
    ok(put(x, x.rice, 2)); o = buy(x); part = o["parts"][0]["id"] if "parts" in o else None
    with SessionLocal() as db:
        from app.models_shop import ShopOrder, ShopOrderPart
        p = db.get(ShopOrderPart, part) if part else db.query(ShopOrderPart).join(ShopOrder, ShopOrder.id == ShopOrderPart.order_id).filter(ShopOrder.buyer_id == "u1").order_by(ShopOrderPart.at.desc()).first(); part = p.id
    assert n()["paidOrders"] == 0      # ordered is not delivered
    with SessionLocal() as db: db.get(ShopOrderPart, part).state = "delivered"; db.commit()
    assert n() == {"opens": 1, "paidOrders": 1, "paidAmount": 10000}
    ok(x.c.put("/shop/corner/picks", headers=h, json={"productId": x.rice, "on": False})); assert ok(x.c.get("/shop/corner/u3", headers=h))["picks"] == [] and n()["paidOrders"] == 1
    ok(x.c.post(f"/affiliate/products/{x.rice}", headers=x.seller, json={"on": False})); post(x, h, [x.rice], 403)
