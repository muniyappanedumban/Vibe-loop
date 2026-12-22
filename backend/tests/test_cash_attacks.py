"""Z4 attack tests (vl8, 22 Dec): cash at the door and to a driver only with the main switch, its own switch and a highest amount; an order made with cash is finished as agreed."""
from app import money_pauses as MP, shop_pay as SP
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import shop, ok, put, buy, do, k  # noqa: F401, F811
from tests.test_v6 import upload_png as photo


def _most(monkeypatch, **m): monkeypatch.setattr(MP, "cash_most", lambda db: {x: m.get(x, 0) for x in MP.CASH})


def test_cash_above_the_most_is_refused_and_nothing_is_made(shop, monkeypatch):
    x = shop; _most(monkeypatch, delivery=10_000); ok(put(x, x.rice, 2)); ok(put(x, x.dal, 1))      # ₹180 in the cart, ₹100 allowed
    r = x.c.post("/shop/orders", headers=x.buyer, json={"key": k(), "payWay": "cash", "mark": ok(x.c.get("/shop/cart", headers=x.buyer))["mark"]})
    assert r.status_code != 200 and ok(x.c.get("/shop/cart", headers=x.buyer))["count"] == 3 and ok(x.c.get("/shop/orders", headers=x.buyer))["items"] == []


def test_cash_switch_off_or_no_most_is_no_cash(shop, monkeypatch):
    x = shop; ok(put(x, x.rice, 1))
    _most(monkeypatch, delivery=0); assert x.c.post("/shop/orders", headers=x.buyer, json={"key": k(), "payWay": "cash", "mark": ok(x.c.get("/shop/cart", headers=x.buyer))["mark"]}).status_code != 200
    _most(monkeypatch, delivery=10**9); monkeypatch.setitem(BASE["features"], "cashDelivery", False)
    assert x.c.post("/shop/orders", headers=x.buyer, json={"key": k(), "payWay": "cash", "mark": ok(x.c.get("/shop/cart", headers=x.buyer))["mark"]}).status_code != 200
    with SessionLocal() as db:
        assert SP.cash_ok(db, None, "delivery", 100) is False and SP.cash_ok(db, None, "driver", 10**10) is False      # driver: above any most


def test_an_order_made_with_cash_is_finished_after_cash_closes(shop, monkeypatch):
    x = shop; ok(put(x, x.rice, 1)); o = buy(x); p = o["parts"][0]["id"]
    monkeypatch.setitem(BASE["features"], "cashDelivery", False); _most(monkeypatch)      # cash closed after the order
    do(x, p, "accept"); do(x, p, "packed", media=[photo(x.c, x.seller)]); do(x, p, "picked_up")
    code = ok(x.c.get(f"/shop/orders/{o['id']}", headers=x.buyer))["parts"][0]["doorCode"]; assert do(x, p, "delivered", code=code)["state"] == "delivered"
