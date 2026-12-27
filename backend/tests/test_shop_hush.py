"""Ordering inside the store's own Hush chat (shopInHush OFF; shop_hush.py and its hooks in biz_shop, routes_shop and shop_chat)."""
from app import models as M, shop_chat as X
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import buy, do, ok, put, shop      # noqa: F401

def chat_of(x): return ok(x.c.post(f"/shop/stores/{x.sid}/chat", headers=x.buyer, json={}))["convId"]
def msgs(x, h, cid): r = ok(x.c.get(f"/conv/{cid}/messages", headers=h)); return r["items"] if isinstance(r, dict) else r
def ref(m, k): return (m.get("ref") or {}).get(k)

def test_off_shows_no_store_and_links_nothing(shop):      # noqa: F811
    x = shop; cid = chat_of(x)
    assert (ok(x.c.get(f"/conv/{cid}/business", headers=x.buyer))["shop"] or {}).get("store") is None
    assert x.c.post(f"/conv/{cid}/shop/cards", headers=x.seller, json={"productIds": [x.rice]}).status_code == 404
    assert put(x, x.rice, 1).status_code == 200; o = buy(x, fromChat=cid)
    assert not any(ref(m, "order") == o["id"] for m in msgs(x, x.buyer, cid))
    with SessionLocal() as db: assert db.get(M.KV, ("shopInHush", o["id"])) is None

def test_the_chat_shows_the_store_its_cards_the_order_and_each_step(shop, monkeypatch):      # noqa: F811
    x = shop; monkeypatch.setitem(BASE["features"], "shopInHush", True); monkeypatch.setitem(BASE["features"], "shopOrderChat", True)
    cid = chat_of(x); st = ok(x.c.get(f"/conv/{cid}/business", headers=x.buyer))["shop"]
    assert st["store"]["id"] == x.sid and st["catalogue"] is False and st["store"]["chips"][0]["id"] == "shop"      # the Shop, never a second catalogue beside it
    assert ok(x.c.get(f"/conv/{cid}/business", headers=x.seller))["mine"]["storeCards"] == x.sid
    assert x.c.post(f"/conv/{cid}/shop/cards", headers=x.buyer, json={"productIds": [x.rice]}).status_code == 404      # only the store shares its own cards
    assert ok(x.c.post(f"/conv/{cid}/shop/cards", headers=x.seller, json={"productIds": [x.rice, "not-a-product"]}))["sent"] == 1
    card = next(ref(m, "shopCards") for m in msgs(x, x.buyer, cid) if ref(m, "shopCards"))
    assert card["store"] == x.sid and card["items"][0]["id"] == x.rice and card["items"][0]["price"] == 5000
    assert put(x, x.rice, 1).status_code == 200; o = buy(x, fromChat=cid)
    line = next(m for m in msgs(x, x.buyer, cid) if ref(m, "order") == o["id"]); assert o["number"] in line["text"]
    chips = ok(x.c.get(f"/conv/{cid}/business", headers=x.buyer))["shop"]["store"]["chips"]
    assert any(c["id"] == "order" and c["orderId"] == o["id"] for c in chips)
    p = o["parts"][0]["id"]; do(x, p, "accept")
    said = [m["text"] for m in msgs(x, x.seller, cid) if m["kind"] == "system"]
    assert said[-1] == f"{o['number']}: the store said yes."
    with SessionLocal() as db: assert X.chat(db, p) is None      # told in the chat it came from: no second chat for this order

def test_a_chat_that_isnt_with_this_store_links_nothing(shop, monkeypatch):      # noqa: F811
    x = shop; monkeypatch.setitem(BASE["features"], "shopInHush", True)
    assert put(x, x.rice, 1).status_code == 200; o = buy(x, fromChat="cvx_not_a_chat")      # the order itself is never refused for it
    with SessionLocal() as db: assert db.get(M.KV, ("shopInHush", o["id"])) is None
