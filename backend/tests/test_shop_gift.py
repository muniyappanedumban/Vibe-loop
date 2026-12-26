"""Gift cards (owner 19 Dec, item 7): OFF by default, verified payment only, pays a whole order, money back returns to the card."""
import pytest
from sqlalchemy import select
from app import models as M, shop_gift as G
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import shop, ok, put, buy, k  # noqa: F401
from tests.test_v6 import u


def test_off_by_default(client):
    h = u(client, "u2")
    assert client.get("/shop/gifts", headers=h).status_code == 404
    assert client.post("/shop/gifts", headers=h, json={"amount": 50000, "key": "giftkey-1"}).status_code == 404


def test_card_pays_and_comes_back(shop, monkeypatch):
    x = shop; monkeypatch.setitem(BASE["features"], "shopGifts", True)
    with SessionLocal() as db:
        uid = x.c.get("/me", headers=x.buyer).json()["id"]
        o = M.Order(id=M.nid("ord"), user_id=uid, kind="shop_wallet", ref_id=uid, amount=20000, currency="INR", status="paid", note=f"gift:{uid}:k1", test_mode=True)
        G.on_paid(db, o, f"{uid}:k1"); G.on_paid(db, o, f"{uid}:k1"); db.commit()      # twice: counted once
        assert G.left(db, uid) == 20000
    assert ok(x.c.get("/shop/gifts", headers=x.buyer))["left"] == 20000
    ok(put(x, x.rice, 1)); c = ok(x.c.get("/shop/cart", headers=x.buyer))
    o = ok(x.c.post("/shop/orders", headers=x.buyer, json={"key": k(), "payWay": "gift", "mark": c["mark"]}))
    with SessionLocal() as db: assert G.left(db, uid) == 20000 - o["total"]
    ok(x.c.post(f"/shop/orders/{o['id']}/parts/{o['parts'][0]['id']}/cancel", headers=x.buyer, json={"reason": "changed my mind"}))
    with SessionLocal() as db: assert G.left(db, uid) == 20000


def test_limits(shop, monkeypatch):
    x = shop; monkeypatch.setitem(BASE["features"], "shopGifts", True)
    assert x.c.post("/shop/gifts", headers=x.buyer, json={"amount": 5000, "key": "giftkey-2"}).status_code == 422      # under ₹100
    assert x.c.post("/shop/gifts", headers=x.buyer, json={"amount": 50000, "to": "@nobody_here", "key": "giftkey-3"}).status_code == 404


def test_receiver_hears_of_it_once(shop, monkeypatch):
    x = shop; monkeypatch.setitem(BASE["features"], "shopGifts", True); to = x.c.get("/me", headers=u(x.c, "u2")).json()["id"]
    heard = lambda db, who: len(db.scalars(select(M.Notice).where(M.Notice.user_id == who, M.Notice.route == "ShopGifts")).all())
    with SessionLocal() as db:
        uid = x.c.get("/me", headers=x.buyer).json()["id"]; assert uid != to; was, own = heard(db, to), heard(db, uid)
        for who, key in ((to, "k7"), (uid, "k8")):
            o = M.Order(id=M.nid("ord"), user_id=uid, kind="shop_wallet", ref_id=who, amount=30000, currency="INR", status="paid", note=f"gift:{who}:{key}", test_mode=True)
            G.on_paid(db, o, f"{who}:{key}"); G.on_paid(db, o, f"{who}:{key}")
        db.commit(); assert heard(db, to) == was + 1 and heard(db, uid) == own      # paid twice: told once; a card for oneself: no notice
