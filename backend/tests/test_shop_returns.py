"""Returns without a fault (owner 19 Dec): shopReturns OFF; one product with a return, within its days."""
from sqlalchemy import select, update
from app import models_shop as S
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import shop, ok, put, buy, do  # noqa: F401
from tests.test_v6 import upload_png as photo


def test_return_unwanted(shop, monkeypatch):
    x = shop; ok(put(x, x.rice, 1)); o = buy(x); p = o["parts"][0]["id"]
    do(x, p, "accept"); do(x, p, "packed", media=[photo(x.c, x.seller)]); do(x, p, "picked_up")
    code = ok(x.c.get(f"/shop/orders/{o['id']}", headers=x.buyer))["parts"][0]["doorCode"]; do(x, p, "delivered", code=code)
    with SessionLocal() as db: line = db.scalar(select(S.ShopOrderLine.id).where(S.ShopOrderLine.part_id == p))
    u_ = f"/shop/orders/{o['id']}/parts/{p}/problem"
    assert x.c.post(u_, headers=x.buyer, json={"what": "unwanted", "want": "money", "lineId": line}).status_code == 404      # OFF
    monkeypatch.setitem(BASE["features"], "shopReturns", True)
    assert x.c.post(u_, headers=x.buyer, json={"what": "unwanted", "want": "money"}).status_code == 422      # which product?
    with SessionLocal() as db: db.execute(update(S.ShopOrderLine).where(S.ShopOrderLine.id == line).values(no_return=True)); db.commit()
    assert x.c.post(u_, headers=x.buyer, json={"what": "size", "want": "new", "lineId": line}).status_code == 409
    with SessionLocal() as db: db.execute(update(S.ShopOrderLine).where(S.ShopOrderLine.id == line).values(no_return=False)); db.commit()
    r = ok(x.c.post(u_, headers=x.buyer, json={"what": "unwanted", "want": "money", "lineId": line}))["parts"][0]; assert r["problem"]["state"] == "open"
