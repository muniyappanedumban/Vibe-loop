"""Quick checkout (shopQuickCheckout, OFF): only for somebody who ordered before, only when all of it is still possible; it orders nothing by itself."""
from app.config_resolver import BASE
from tests.test_shop_orders import buy, ok, put, shop, x_add  # noqa: F401

def test_as_last_time(shop, monkeypatch):  # noqa: F811
    x = shop; q = lambda h=None: x.c.get("/shop/quick", headers=h or x.buyer); no = {"ready": False, "payWay": None}; assert q().status_code == 404; monkeypatch.setitem(BASE["features"], "shopQuickCheckout", True)
    assert ok(q()) == no; ok(put(x, x.dal, 1)); assert ok(q()) == no      # never ordered before
    buy(x); assert ok(q()) == no      # the cart is empty
    ok(put(x, x.dal, 1)); assert ok(q()) == {"ready": True, "payWay": "cash"} and ok(x.c.get("/shop/cart", headers=x.buyer))["count"] == 1; ok(put(x, x.dal, 1, x.other)); assert ok(q(x.other)) == no      # each person for themselves
    monkeypatch.setitem(BASE["features"], "shopCash", False); assert ok(q()) == no; monkeypatch.setitem(BASE["features"], "shopCash", True)
    ok(x.c.patch(f"/shop/stores/{x.sid}/products/{x.dal}", headers=x.seller, json={"noReturn": True})); assert ok(q()) == no      # something has to be confirmed first
    ok(x.c.patch(f"/shop/stores/{x.sid}/products/{x.dal}", headers=x.seller, json={"noReturn": False})); ok(x.c.post(f"/shop/stores/{x.sid}/pause", headers=x.seller)); assert ok(q()) == no
