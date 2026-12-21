"""Suppliers, stock orders and return pickup (owner 20 Dec): shopSuppliers and shopReturnPickup OFF; keys count once; restock only when fine."""
from sqlalchemy import select
from app import models_shop as S
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import shop, ok, k, put, buy, do  # noqa: F401, F811
from tests.test_v6 import upload_png as photo


def _free(sid, item):
    with SessionLocal() as db:
        pid = db.get(S.ShopItem, item).product_id
        r = db.scalar(select(S.ShopStock).where(S.ShopStock.store_id == sid, S.ShopStock.product_id == pid)); return r.on_hand - r.held if r else 0


def test_supplier_order_and_receive(shop, monkeypatch):
    x = shop; u = f"/shop/stores/{x.sid}"
    assert x.c.get(f"{u}/supply", headers=x.seller).status_code == 404      # OFF
    monkeypatch.setitem(BASE["features"], "shopSuppliers", True)
    p = ok(x.c.post(f"{u}/products", headers=x.seller, json={"name": "Dal 1 kg", "price": 14000, "pictures": [x.pic], "key": k(), "sku": "DAL1", "stock": 2}))
    sup = ok(x.c.put(f"{u}/suppliers", headers=x.seller, json={"items": [{"name": "Ravi Traders", "phone": "+919800000001"}]}))["suppliers"][0]
    assert x.c.post(f"{u}/supply-orders", headers=x.seller, json={"supplier": "sup_none", "lines": [{"sku": "DAL1", "qty": 5}], "key": "po-key-0001"}).status_code == 404
    assert x.c.post(f"{u}/supply-orders", headers=x.seller, json={"supplier": sup["id"], "lines": [{"sku": "NOPE", "qty": 5}], "key": "po-key-0001"}).status_code == 404
    body = {"supplier": sup["id"], "lines": [{"sku": "DAL1", "qty": 5, "cost": 9000}], "key": "po-key-0001"}
    po = ok(x.c.post(f"{u}/supply-orders", headers=x.seller, json=body)); assert ok(x.c.post(f"{u}/supply-orders", headers=x.seller, json=body))["id"] == po["id"]
    rc = {"lines": [{"sku": "DAL1", "qty": 3}], "key": "rc-key-0001"}
    ok(x.c.post(f"{u}/supply-orders/{po['id']}/receive", headers=x.seller, json=rc)); ok(x.c.post(f"{u}/supply-orders/{po['id']}/receive", headers=x.seller, json=rc))      # once
    assert _free(x.sid, p["id"]) == 5
    assert x.c.post(f"{u}/supply-orders/{po['id']}/receive", headers=x.seller, json={"lines": [{"sku": "DAL1", "qty": 3}], "key": "rc-key-0002"}).status_code == 409      # only 2 more
    done = ok(x.c.post(f"{u}/supply-orders/{po['id']}/receive", headers=x.seller, json={"lines": [{"sku": "DAL1", "qty": 2}], "key": "rc-key-0003"})); assert done["state"] == "received"
    assert x.c.post(f"{u}/supply-orders/{po['id']}/cancel", headers=x.seller).status_code == 409
    assert x.c.get(f"{u}/supply", headers=x.other).status_code in (403, 404)


def test_return_pickup_and_restock(shop, monkeypatch):
    x = shop; ok(put(x, x.rice, 1)); o = buy(x); p = o["parts"][0]["id"]
    do(x, p, "accept"); do(x, p, "packed", media=[photo(x.c, x.seller)]); do(x, p, "picked_up")
    code = ok(x.c.get(f"/shop/orders/{o['id']}", headers=x.buyer))["parts"][0]["doorCode"]; do(x, p, "delivered", code=code)
    with SessionLocal() as db: line = db.scalar(select(S.ShopOrderLine.id).where(S.ShopOrderLine.part_id == p))
    monkeypatch.setitem(BASE["features"], "shopReturns", True)
    ok(x.c.post(f"/shop/orders/{o['id']}/parts/{p}/problem", headers=x.buyer, json={"what": "unwanted", "want": "money", "lineId": line}))
    with SessionLocal() as db: rid = db.scalar(select(S.ShopProblem.id).where(S.ShopProblem.part_id == p))
    base = f"/shop/stores/{x.sid}/orders/{p}/problem/{rid}"
    assert x.c.post(f"{base}/pickup", headers=x.seller, json={"how": "store_collects"}).status_code == 404      # OFF
    monkeypatch.setitem(BASE["features"], "shopReturnPickup", True)
    assert x.c.post(f"{base}/pickup", headers=x.seller, json={"how": "store_collects"}).status_code == 409      # not agreed yet
    ok(x.c.post(f"{base}/answer", headers=x.seller, json={"text": "Yes, we take it back", "agree": True}))
    ok(x.c.post(f"{base}/pickup", headers=x.seller, json={"how": "store_collects"}))
    before = _free(x.sid, x.rice)
    body = {"fine": True, "key": "ret-key-0001"}
    ok(x.c.post(f"{base}/received", headers=x.seller, json=body)); ok(x.c.post(f"{base}/received", headers=x.seller, json=body))      # once
    assert _free(x.sid, x.rice) == before + 1
    assert x.c.post(f"{base}/received", headers=x.other, json=body).status_code in (403, 404)
