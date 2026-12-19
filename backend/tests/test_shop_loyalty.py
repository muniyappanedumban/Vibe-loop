"""Owner 19 Dec: loyalty points. OFF -> 404; store opts in; delivered order earns once (cap); spending makes a code only the spender can use."""
from tests.test_shop_orders import shop, put, buy, do, ok, photo      # noqa: F401  (fixture)
from app.config_resolver import BASE


def test_earn_and_spend(shop, monkeypatch):
    x = shop
    assert x.c.put(f"/shop/stores/{x.sid}/loyalty", headers=x.seller, json={"on": True}).status_code == 404
    for f in ("shopRewards", "shopLoyalty"): monkeypatch.setitem(BASE["features"], f, True)
    from app.cache import cache; cache.clear()
    ok(x.c.put("/admin/shop/loyalty", headers=x.admin, json={"on": True, "per100": 5, "cap": 7, "days": 30, "worth": 100}))
    assert ok(x.c.put(f"/shop/stores/{x.sid}/loyalty", headers=x.seller, json={"on": True}))["loyalty"] is True
    assert x.c.put(f"/shop/stores/{x.sid}/loyalty", headers=x.buyer, json={"on": True}).status_code == 404
    ok(put(x, x.rice, 2)); ok(put(x, x.dal, 1)); o = buy(x); p = o["parts"][0]["id"]      # Rs 180: 5 a hundred -> 5, under the cap 7
    do(x, p, "accept"); do(x, p, "packed", media=[photo(x.c, x.seller)]); do(x, p, "picked_up")
    code = ok(x.c.get(f"/shop/orders/{o['id']}", headers=x.buyer))["parts"][0]["doorCode"]; do(x, p, "delivered", code=code)
    assert ok(x.c.get("/shop/points", headers=x.buyer))["points"] == 5
    assert [w["id"] for w in ok(x.c.get("/shop/points/stores", headers=x.buyer))["stores"]] == [x.sid] and ok(x.c.get("/shop/points/stores", headers=x.other))["stores"] == []
    assert x.c.post("/shop/points/spend", headers=x.buyer, json={"storeId": x.sid, "points": 6}).status_code == 409
    r = ok(x.c.post("/shop/points/spend", headers=x.buyer, json={"storeId": x.sid, "points": 3})); assert r["amount"] == 300 and r["points"] == 2
    ok(put(x, x.rice, 1, h=x.other)); assert x.c.put("/shop/cart", headers=x.other, json={"offer": r["code"]}).status_code == 404      # somebody else's points code
    ok(put(x, x.rice, 1)); c = ok(x.c.put("/shop/cart", headers=x.buyer, json={"offer": r["code"]}))
    assert next(k for k in c["costs"] if k["key"] == "offer")["amount"] == -300
