"""Cart reminder (owner 19 Dec): only who turned it on, once per cart, after the admin's hours, OFF by default."""
from sqlalchemy import select
from app import models as M, models_shop as S, shop_cart_remind as R
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import shop, ok, put  # noqa: F401

H = 3_600_000

def test_once_and_only_opted_in(shop, monkeypatch):
    x = shop; sent = []
    monkeypatch.setattr(R.B, "tell", lambda db, uid, *a: sent.append(uid))
    ok(put(x, x.rice, 1)); uid = x.c.get("/me", headers=x.buyer).json()["id"]
    with SessionLocal() as db: last = db.scalar(select(S.ShopCartLine.at).where(S.ShopCartLine.user_id == uid))
    with SessionLocal() as db: assert R.sweep(db, last + 7 * H) == 0      # switch OFF
    monkeypatch.setitem(BASE["features"], "shopCartRemind", True)
    with SessionLocal() as db: assert R.sweep(db, last + 7 * H) == 0      # the person didn't turn it on
    assert ok(x.c.get("/shop/me", headers=x.buyer))["parts"]["cartRemind"]["on"] is False
    ok(x.c.put("/shop/me", headers=x.buyer, json={"parts": {"cartRemind": True}}))
    with SessionLocal() as db: assert R.sweep(db, last + 2 * H) == 0      # too soon
    with SessionLocal() as db: db.execute(M.KV.__table__.delete().where(M.KV.ns == "shop_cart_remind")); db.commit()
    with SessionLocal() as db: assert R.sweep(db, last + 7 * H) == 1 and sent == [uid]
    with SessionLocal() as db: assert R.sweep(db, last + 8 * H) == 0      # once
