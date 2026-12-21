"""Shop growth tools (owner growth spec 21 Dec): OFF by default; real numbers only; LoopVib's own Shop only."""
import pytest
from app import shop_growth as G
from app.config_resolver import BASE
from tests.test_shop_orders import shop, ok, put, buy, do, k  # noqa: F401, F811


@pytest.fixture(autouse=True)
def _on(monkeypatch):
    for p in G.PARTS: monkeypatch.setitem(BASE["features"], p, True)


def test_off_and_other_people(shop, monkeypatch):
    x = shop
    assert x.c.get(f"/shop/stores/{x.sid}/feed", headers=x.buyer).status_code == 404      # not this store's
    monkeypatch.setitem(BASE["features"], "shopFeed", False); assert x.c.get(f"/shop/stores/{x.sid}/feed", headers=x.seller).status_code == 404


def test_feed_json_csv(shop):
    x = shop; f = ok(x.c.get(f"/shop/stores/{x.sid}/feed", headers=x.seller))["items"]
    rice = next(i for i in f if i["id"] == x.rice); assert rice["price"] == 5000 and rice["stock"] == 5 and next(i for i in f if i["id"] == x.dal)["stock"] is None
    c = x.c.get(f"/shop/stores/{x.sid}/feed?format=csv", headers=x.seller); assert c.status_code == 200 and "Rice,50.00,INR,5" in c.text


def test_sales_and_funnel_from_a_real_order(shop):
    x = shop; ok(put(x, x.rice, 2)); o = buy(x, key=k()); p = o["parts"][0]["id"]
    ok(put(x, x.dal, 1, h=x.other))
    f = ok(x.c.get(f"/shop/stores/{x.sid}/funnel", headers=x.seller)); assert f["orders"] == 1 and f["cartsNow"] == 1 and f["delivered"] == 0 and f["deliveredShare"] == 0
    from tests.test_v6 import upload_png as photo
    do(x, p, "accept"); do(x, p, "packed", media=[photo(x.c, x.seller)]); do(x, p, "picked_up"); code = ok(x.c.get(f"/shop/orders/{o['id']}", headers=x.buyer))["parts"][0]["doorCode"]; do(x, p, "delivered", code=code)
    s = ok(x.c.get(f"/shop/stores/{x.sid}/sales?days=7", headers=x.seller)); assert s["orders"] == 1 and s["total"] == 10000 and s["top"][0]["qty"] == 2 and s["buyers"] == 1 and s["returning"] == 0 and len(s["byDay"]) == 7

