"""Chat orders (shop_chat_order.py, all OFF, each under shopInHush): what is on in the bar, the card or its plain line, one chat for one order, the store's menu on hello."""
from sqlalchemy import func, select
from app import export_kv, models as M, shop_chat_order as X, shop_erase
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_hush import bar, cards, msgs, room      # noqa: F401
from tests.test_shop_orders import buy, do, ok, put, shop      # noqa: F401

def on(mp, *keys, v=True):
    for k in keys: mp.setitem(BASE["features"], k, v)
def store(x): return bar(x, x.buyer)["shop"]["store"]
def say(x, t, h=None): return x.c.post(f"/conv/{x.cid}/messages", headers=h or x.buyer, json={"text": t})
def menu(x, h=None, **b): return x.c.put(f"/shop/stores/{x.sid}/chat-menu", headers=h or x.seller, json=b)

def test_each_part_has_its_own_switch(room, monkeypatch):      # noqa: F811
    x = room; on(monkeypatch, X.CARD, v=False); s = store(x); assert (s["cart"], s["card"], s["raji"]) == (False, False, False)
    assert menu(x, on=True).status_code == 404 and x.c.get(f"/shop/stores/{x.sid}/chat-menu", headers=x.seller).status_code == 404
    on(monkeypatch, X.CART, X.RAJI); s = store(x); assert s["cart"] is True and s["raji"] is False; on(monkeypatch, "shopRaji"); s = store(x); assert s["raji"] is True and [c["id"] for c in s["chips"]] == ["shop", "help"]

def test_without_the_live_card_the_order_is_a_plain_line(room, monkeypatch):      # noqa: F811
    x = room; on(monkeypatch, X.CARD, v=False); ok(put(x, x.rice, 1)); o = buy(x); mine, theirs = (next(m for m in msgs(x, h) if m["text"].startswith(f"Order {o['number']}")) for h in (x.buyer, x.seller))
    assert mine["ref"]["order"] == o["id"] and "lines" not in mine["ref"] and "order" not in theirs["ref"] and theirs["ref"]["gone"] is True      # the buyer's way to the order; the store has its own page
    chip = next(c for c in store(x)["chips"] if c["id"] == "order"); assert (chip["orderId"], chip["partId"]) == (o["id"], o["parts"][0]["id"])

def test_one_chat_for_one_order(room, monkeypatch):      # noqa: F811
    x = room; on(monkeypatch, "shopOrderChat"); ok(put(x, x.rice, 1)); o = buy(x); p = o["parts"][0]["id"]; do(x, p, "accept"); assert len(cards(x, x.buyer, "order")) == 1
    with SessionLocal() as db: assert db.get(M.Conv, f"cvs_{p}"[:40]) is None      # told in the store's own chat, so shop_chat opens no second one

def test_the_menu_comes_once_a_day_when_the_store_turned_it_on(room, monkeypatch):      # noqa: F811
    x = room; on(monkeypatch, X.MENU); ok(say(x, "hi")); assert not cards(x, x.buyer, "row")      # not turned on by the store
    assert menu(x, x.buyer, on=True).status_code == 404 and menu(x, on=True, products=["not-mine"]).status_code == 422 and menu(x, on=True, greeting="Pay me at https://bad.example now").status_code == 422
    m = ok(menu(x, on=True, greeting="  Vanakkam!   Fresh rice today. ", products=[x.rice])); assert m["greeting"] == "Vanakkam! Fresh rice today." and m["count"] == 1
    ok(say(x, "We are here", x.seller)); assert not cards(x, x.buyer, "row")      # the store's own words bring nothing
    ok(say(x, "is rice there?")); ok(say(x, "one more question")); r = cards(x, x.buyer, "row"); assert len(r) == 1 and [p["name"] for p in r[0]["ref"]["items"]] == ["Rice"] and sum(t["text"] == "Vanakkam! Fresh rice today." for t in msgs(x, x.buyer)) == 1
    me = ok(x.c.get("/me", headers=x.buyer))["id"]
    with SessionLocal() as db:
        assert "Vanakkam" in str(export_kv.export(db, "usr_riya")[0]) and X.SENT_NS in str(export_kv.export(db, me)[0]); shop_erase.erase(db, me); shop_erase.erase(db, "usr_riya"); db.commit()
        assert not db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns.in_((X.MENU_NS, X.SENT_NS))))

def test_no_menu_in_a_friends_chat(shop, monkeypatch):      # noqa: F811
    x = shop; on(monkeypatch, "shopInHush", X.MENU); ok(menu(x, on=True)); x.cid = ok(x.c.post("/conv", headers=x.buyer, json={"members": ["usr_riya"]}))["id"]; ok(say(x, "hi")); assert not cards(x, x.buyer, "row")      # never opened from the store

def test_one_greeting_when_the_business_greets_too(room, monkeypatch):      # noqa: F811
    from app.routes_chat import add_message
    def hello(db, c, m, u): add_message(db, c, db.get(M.User, "usr_riya"), "text", "Welcome!", meta={"auto": "greeting"}); db.commit()
    x = room; on(monkeypatch, X.MENU); ok(menu(x, on=True, greeting="Vanakkam!", products=[x.rice])); monkeypatch.setattr("app.biz_tools.after_message", hello); ok(say(x, "hi"))
    t = [m["text"] for m in msgs(x, x.buyer)]; assert "Welcome!" in t and "Vanakkam!" not in t and len(cards(x, x.buyer, "row")) == 1
    with SessionLocal() as db: shop_erase.erase(db, "usr_riya"); db.flush(); assert not db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == X.SENT_NS)); db.rollback()      # the store's owner leaves: no row of its chats stays
