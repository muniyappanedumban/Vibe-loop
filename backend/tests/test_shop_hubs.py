"""Quick-delivery hubs (owner 19 Dec): only a branch, stock per hub, moves by SKU with keys, admin list; OFF by default."""
from app.config_resolver import BASE
from tests.test_shop_orders import shop, ok, k, ALWAYS, PARTS  # noqa: F401


def test_hub_stock(shop, monkeypatch):
    x = shop
    assert x.c.put(f"/shop/stores/{x.sid}/hub", headers=x.seller, json={"on": True}).status_code == 404      # OFF
    monkeypatch.setitem(BASE["features"], "shopHubs", True); monkeypatch.setitem(BASE["features"], "shopBranches", True)
    assert x.c.put(f"/shop/stores/{x.sid}/hub", headers=x.seller, json={"on": True}).status_code == 409      # the main store is no branch
    b = ok(x.c.post("/shop/stores", headers=x.seller, json={"name": "Selvi Hub East", "kind": "grocery", "address": "9 Lake Road", "pin": "560002", "lat": 12.98, "lng": 77.6, "hours": ALWAYS, "services": ["quick"], "orderWays": ["loopvib"], "selfDelivery": True, "quickKm": 3}))
    ok(x.c.patch(f"/shop/stores/{b['id']}", headers=x.seller, json={"parentId": x.sid}))
    ok(x.c.put(f"/shop/stores/{b['id']}/hub", headers=x.seller, json={"on": True}))
    for sid, n in ((x.sid, 10), (b["id"], 0)):
        p = ok(x.c.post(f"/shop/stores/{sid}/products", headers=x.seller, json={"name": "Atta 5 kg", "price": 25000, "pictures": [x.pic], "key": k(), "sku": "ATTA5", **({"stock": n} if n else {})}))
    body = {"to": b["id"], "sku": "ATTA5", "qty": 4, "key": "move-0001"}
    ok(x.c.post(f"/shop/stores/{x.sid}/hub-move", headers=x.seller, json=body)); ok(x.c.post(f"/shop/stores/{x.sid}/hub-move", headers=x.seller, json=body))      # same key: once
    hub = next(h for h in ok(x.c.get("/admin/shop/hubs", headers=x.admin))["items"] if h["id"] == b["id"]); assert hub["units"] == 4
    assert x.c.post(f"/shop/stores/{x.sid}/hub-move", headers=x.other, json={**body, "key": "move-0002"}).status_code in (403, 404)
