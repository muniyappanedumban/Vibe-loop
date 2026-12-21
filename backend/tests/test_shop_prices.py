"""Gap part 11 priceHistory: real price changes only, a 90-day line, an alert told once; all OFF until the admin turns it on."""
from sqlalchemy import select
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import shop, ok  # noqa: F401  (the fixture)

def test_off_is_gone(shop):  # noqa: F811  (the fixture)
    x = shop; assert x.c.get(f"/shop/products/{x.rice}/alert", headers=x.buyer).status_code == 404
    ok(x.c.patch(f"/shop/stores/{x.sid}/products/{x.rice}", headers=x.seller, json={"price": 4000}))
    with SessionLocal() as db: assert db.scalar(select(M.Notice.id).where(M.Notice.title == "Price alert")) is None

def test_history_and_alert(shop, monkeypatch):  # noqa: F811  (the fixture)
    x = shop; monkeypatch.setitem(BASE["features"], "priceHistory", True); monkeypatch.setitem(BASE["features"], "shopPriceDrop", True)
    r = ok(x.c.get(f"/shop/products/{x.rice}/alert", headers=x.buyer)); assert r["now"] == 5000 and r["alert"] is None and r["high"] == 5000
    assert x.c.put(f"/shop/products/{x.rice}/alert", headers=x.buyer, json={"below": 5000}).status_code == 422      # must be below today's
    ok(x.c.put(f"/shop/products/{x.rice}/alert", headers=x.buyer, json={"below": 4500}))
    ok(x.c.patch(f"/shop/stores/{x.sid}/products/{x.rice}", headers=x.seller, json={"price": 4800}))
    r = ok(x.c.get(f"/shop/products/{x.rice}/alert", headers=x.buyer)); assert r["alert"] == 4500 and r["low"] == 4800 and r["high"] == 5000 and r["now"] == 4800
    with SessionLocal() as db: n0 = db.scalar(select(M.Notice.id).where(M.Notice.title == "Price alert"))
    assert n0 is None
    ok(x.c.patch(f"/shop/stores/{x.sid}/products/{x.rice}", headers=x.seller, json={"price": 4400}))
    with SessionLocal() as db: told = list(db.scalars(select(M.Notice).where(M.Notice.title == "Price alert")))
    assert len(told) == 1 and "Rice" in told[0].body
    assert ok(x.c.get(f"/shop/products/{x.rice}/alert", headers=x.buyer))["alert"] is None      # told once, then gone
    ok(x.c.patch(f"/shop/stores/{x.sid}/products/{x.rice}", headers=x.seller, json={"price": 4300}))
    with SessionLocal() as db: assert len(list(db.scalars(select(M.Notice).where(M.Notice.title == "Price alert")))) == 1
    ok(x.c.delete(f"/shop/products/{x.rice}/alert", headers=x.buyer))
