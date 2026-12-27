"""Chat orders (shop_chat_order.py, all OFF): order inside the store's chat, the live order card, the store's menu on hello, RAJI help in the chat."""
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import buy, do, ok, put, shop      # noqa: F401
from tests.test_shop_hush import chat_of, msgs, ref

def on(monkeypatch, *keys):
    for k in ("shopInHush", "shopOrderChat", *keys): monkeypatch.setitem(BASE["features"], k, True)

def store(x, cid, h=None): return ok(x.c.get(f"/conv/{cid}/business", headers=h or x.buyer))["shop"]["store"]

def test_all_off_shows_nothing_new(shop, monkeypatch):      # noqa: F811
    x = shop; on(monkeypatch); cid = chat_of(x); st = store(x, cid)
    assert st["cart"] is False and st["card"] is False and st["raji"] is False
    assert put(x, x.rice, 1).status_code == 200; o = buy(x, fromChat=cid)
    line = next(m for m in msgs(x, x.buyer, cid) if ref(m, "order") == o["id"]); assert ref(line, "shopOrder") is None
    assert x.c.get(f"/conv/{cid}/shop/orders/{o['id']}", headers=x.buyer).status_code == 404
    assert x.c.get(f"/shop/stores/{x.sid}/chat-menu", headers=x.seller).status_code == 404
    assert x.c.put(f"/shop/stores/{x.sid}/chat-menu", headers=x.seller, json={"on": True}).status_code == 404

def test_the_live_order_card_follows_each_step_for_the_two_of_them_only(shop, monkeypatch):      # noqa: F811
    x = shop; on(monkeypatch, "shopChatCard", "shopChatCart"); cid = chat_of(x); st = store(x, cid)
    assert st["cart"] is True and st["card"] is True
    assert put(x, x.rice, 2).status_code == 200; o = buy(x, fromChat=cid)
    line = next(m for m in msgs(x, x.buyer, cid) if ref(m, "order") == o["id"]); assert ref(line, "shopOrder") == o["id"]
    c = ok(x.c.get(f"/conv/{cid}/shop/orders/{o['id']}", headers=x.buyer))
    assert c["number"] == o["number"] and c["buyer"] is True and c["items"][0]["qty"] == 2 and c["state"] == "placed"
    assert [s["key"] for s in c["steps"]] == ["placed", "accepted", "packed", "picked_up", "delivered"] and c["steps"][0]["now"] is True
    p = o["parts"][0]["id"]; do(x, p, "accept")
    c = ok(x.c.get(f"/conv/{cid}/shop/orders/{o['id']}", headers=x.seller)); assert c["buyer"] is False and c["state"] == "accepted"
    assert [s["done"] for s in c["steps"]] == [True, True, False, False, False]
    assert x.c.get(f"/conv/{cid}/shop/orders/{o['id']}", headers=x.other).status_code in (403, 404)      # not one of the two people of this chat
    chips = store(x, cid)["chips"]; mine = next(ch for ch in chips if ch["id"] == "order"); assert mine["partId"] == p      # Help knows which order

def test_the_store_menu_comes_once_a_day_only_when_the_store_turned_it_on(shop, monkeypatch):      # noqa: F811
    x = shop; on(monkeypatch, "shopChatMenu"); cid = chat_of(x)
    say = lambda t: x.c.post(f"/conv/{cid}/messages", headers=x.buyer, json={"text": t})      # noqa: E731
    autos = lambda: [m for m in msgs(x, x.buyer, cid) if (m.get("meta") or {}).get("auto") == "shopMenu" or m.get("auto") == "shopMenu"]      # noqa: E731
    assert say("hi").status_code == 200 and not any(ref(m, "shopCards") for m in msgs(x, x.buyer, cid))      # the store hasn't turned it on
    assert x.c.put(f"/shop/stores/{x.sid}/chat-menu", headers=x.buyer, json={"on": True}).status_code == 404      # only the store's owner
    assert x.c.put(f"/shop/stores/{x.sid}/chat-menu", headers=x.seller, json={"on": True, "products": ["not-mine"]}).status_code == 422
    m = ok(x.c.put(f"/shop/stores/{x.sid}/chat-menu", headers=x.seller, json={"on": True, "greeting": "  Vanakkam!   Fresh rice today. "}))
    assert m["on"] is True and m["greeting"] == "Vanakkam! Fresh rice today." and m["cards"]
    assert say("hello, is rice there?").status_code == 200
    got = msgs(x, x.buyer, cid); cards = [g for g in got if ref(g, "shopCards")]
    assert any(g["text"] == "Vanakkam! Fresh rice today." for g in got) and cards and ref(cards[-1], "shopCards")["store"] == x.sid
    n = len(got); assert say("one more question").status_code == 200
    assert len([g for g in msgs(x, x.buyer, cid) if ref(g, "shopCards")]) == len(cards) and len(msgs(x, x.buyer, cid)) == n + 1      # once a day per buyer
    with SessionLocal() as db: assert db.get(M.KV, ("shopChatMenuSent", f"{x.sid}:{ok(x.c.get('/me', headers=x.buyer))['id']}")) is not None

def test_raji_help_in_the_chat_needs_both_switches(shop, monkeypatch):      # noqa: F811
    x = shop; on(monkeypatch, "shopChatRaji"); cid = chat_of(x)
    assert store(x, cid)["raji"] is False      # RAJI shop help (shopRaji) is off
    monkeypatch.setitem(BASE["features"], "shopRaji", True); assert store(x, cid)["raji"] is True
