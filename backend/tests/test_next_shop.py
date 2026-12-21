"""Next phase shop lane (owner 21 Dec): starter list, helper record, trusted nearby, group buy. All OFF; no prices in the starter list; no money in group buy."""
from app.config_resolver import BASE
from tests.test_shop_orders import shop, ok, k  # noqa: F401, F811


def test_starter_list_off_admin_and_store(shop, monkeypatch):
    x = shop; u = f"/shop/stores/{x.sid}/starter-list"
    assert x.c.get(u, headers=x.seller).status_code == 404      # OFF
    body = {"items": [{"name": "Toor dal", "unit": "1 kg"}, {"name": "toor dal"}, {"name": "Sugar", "unit": "1 kg"}], "was": 0, "reason": "first list"}
    assert x.c.put("/admin/shop/starter-list", headers=x.buyer, json=body).status_code in (401, 403)
    got = ok(x.c.put("/admin/shop/starter-list", headers=x.admin, json=body)); assert [i["name"] for i in got["items"]] == ["Toor dal", "Sugar"] and got["v"] == 1
    assert x.c.put("/admin/shop/starter-list", headers=x.admin, json=body).status_code == 409      # stale
    monkeypatch.setitem(BASE["features"], "kiranaCatalogue", True)
    ok(x.c.post(f"/shop/stores/{x.sid}/products", headers=x.seller, json={"name": "Sugar", "price": 5000, "pictures": [x.pic], "key": k()}))
    assert [i["name"] for i in ok(x.c.get(u, headers=x.seller))["items"]] == ["Toor dal"]      # what the store has is left out
    assert x.c.get(u, headers=x.other).status_code in (403, 404)


def test_group_buy_counts_and_closes(shop, monkeypatch):
    x = shop; u = f"/shop/stores/{x.sid}/group-buys"
    body = {"productId": x.rice, "need": 3, "hours": 24, "key": "grp-key-0001"}
    assert x.c.post(u, headers=x.buyer, json=body).status_code == 404      # OFF
    monkeypatch.setitem(BASE["features"], "groupBuy", True)
    g = ok(x.c.post(u, headers=x.buyer, json=body)); assert ok(x.c.post(u, headers=x.buyer, json=body))["id"] == g["id"] and g["have"] == 1
    assert x.c.post(u, headers=x.buyer, json={**body, "productId": "prd_none", "key": "grp-key-0002"}).status_code == 404
    assert ok(x.c.post(f"{u}/{g['id']}/join", headers=x.other, json={"qty": 1}))["state"] == "open"
    assert ok(x.c.post(f"{u}/{g['id']}/leave", headers=x.other))["have"] == 1
    assert ok(x.c.post(f"{u}/{g['id']}/join", headers=x.other, json={"qty": 2}))["state"] == "full"
    assert x.c.post(f"{u}/{g['id']}/join", headers=x.seller, json={"qty": 1}).status_code == 409      # closed
    assert ok(x.c.get(u, headers=x.buyer))["items"][0]["mine"] == 1


def test_helper_trust_off_and_unknown(shop, monkeypatch):
    x = shop
    assert x.c.get(f"/home/helpers/{x.sid}/trust", headers=x.buyer).status_code == 404      # not a helper, and OFF
