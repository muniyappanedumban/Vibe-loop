"""vl8's 29 preview parts (owner yes 21 Dec): every one OFF by default; notes only, no money moves."""
from app.config_resolver import BASE
from app.more_parts import LIFT, SHOP
import pytest
from tests.test_shop_orders import shop, ok, buy, put  # noqa: F401, F811


@pytest.fixture(autouse=True)
def _on(monkeypatch):
    for p in (*SHOP, "shopWishes"): monkeypatch.setitem(BASE["features"], p, True)


def test_all_off_by_default():
    from app.shop_admin import PARTS
    from app.feature_registry import META
    assert all(k in PARTS and k in META for k in SHOP) and all(k in META for k in LIFT)
    assert not any(BASE["features"].get(k) for k in LIFT)


def test_off_is_404(shop, monkeypatch):
    x = shop
    for p in ("shopStory", "storeLevel", "sizePassport"): monkeypatch.setitem(BASE["features"], p, False)
    assert x.c.get(f"/shop/stores/{x.sid}/story", headers=x.buyer).status_code == 404
    assert x.c.get(f"/shop/stores/{x.sid}/badge", headers=x.buyer).status_code == 404
    assert x.c.get("/shop/me/sizes", headers=x.buyer).status_code == 404
    assert x.c.get("/lift/me/green", headers=x.buyer).status_code == 404
    assert x.c.get("/lift/queues", headers=x.buyer).status_code == 404


def test_khata_and_bottles_need_a_buyer(shop):
    x = shop; me = ok(x.c.get("/me", headers=x.buyer))["id"]
    r = x.c.post(f"/shop/stores/{x.sid}/khata", headers=x.seller, json={"buyer": me, "amount": 5000}); assert r.status_code == 422, r.text      # never bought here
    ok(put(x, x.rice, 1)); buy(x)
    assert ok(x.c.post(f"/shop/stores/{x.sid}/khata", headers=x.seller, json={"buyer": me, "amount": 5000, "note": "rice"}))["open"] == 5000
    assert x.c.post(f"/shop/stores/{x.sid}/khata", headers=x.seller, json={"buyer": me, "amount": -6000}).status_code == 409
    assert ok(x.c.get(f"/shop/stores/{x.sid}/khata/mine", headers=x.buyer))["open"] == 5000
    assert ok(x.c.get(f"/shop/stores/{x.sid}/khata", headers=x.seller))["raji"]
    assert x.c.get(f"/shop/stores/{x.sid}/khata", headers=x.buyer).status_code == 404      # the store's book only
    assert ok(x.c.post(f"/shop/stores/{x.sid}/bottles", headers=x.seller, json={"buyer": me, "amount": 2}))["open"] == 2


def test_story_match_pool_level(shop):
    x = shop
    ok(x.c.put(f"/shop/stores/{x.sid}/story", headers=x.seller, json={"text": "Rice 10% off today", "productId": x.rice}))
    assert ok(x.c.get(f"/shop/stores/{x.sid}/story", headers=x.buyer))["story"]["text"] == "Rice 10% off today"
    assert x.c.put(f"/shop/stores/{x.sid}/story", headers=x.buyer, json={"text": "hack"}).status_code == 404
    m = ok(x.c.post(f"/shop/stores/{x.sid}/match", headers=x.buyer, json={"lines": ["2 rice", "toothpaste"]}))["items"]
    assert m[0]["productId"] == x.rice and m[0]["qty"] == 2 and m[1]["productId"] is None
    assert ok(x.c.post(f"/shop/stores/{x.sid}/pool", headers=x.buyer, json={"pin": "560001"}))["count"] == 1
    assert ok(x.c.get(f"/shop/stores/{x.sid}/pool?pin=560001", headers=x.other))["count"] == 1
    assert ok(x.c.get(f"/shop/stores/{x.sid}/badge", headers=x.buyer))["level"] == "bronze"


def test_vibe_store_parts(shop):
    x = shop
    assert ok(x.c.put("/shop/me/sizes", headers=x.buyer, json={"sizes": {"shoe": "8", "top": "M"}}))["sizes"] == {"shoe": "8", "top": "M"}
    assert x.c.put("/shop/me/sizes", headers=x.buyer, json={"sizes": {"hat": "L"}}).status_code == 422
    t = ok(x.c.post(f"/shop/stores/{x.sid}/try", headers=x.buyer, json={"productIds": [x.rice], "day": "2099-01-01", "slot": "evening"}))
    assert ok(x.c.get(f"/shop/stores/{x.sid}/try", headers=x.seller))["staff"] is True
    assert ok(x.c.post(f"/shop/stores/{x.sid}/try/{t['id']}/answer", headers=x.seller, json={"yes": True}))["state"] == "yes"
    assert ok(x.c.get(f"/shop/stores/{x.sid}/try", headers=x.buyer))["items"][0]["state"] == "yes"
    lk = ok(x.c.post("/shop/me/looks", headers=x.buyer, json={"name": "Dinner", "productIds": [x.rice, x.dal]}))
    assert ok(x.c.get("/shop/me/looks", headers=x.buyer))["items"][0]["total"] == 13000
    ok(x.c.delete(f"/shop/me/looks/{lk['id']}", headers=x.buyer)); assert ok(x.c.get("/shop/me/looks", headers=x.buyer))["items"] == []
    ok(x.c.put(f"/shop/wishes/{x.rice}", headers=x.buyer))
    tok = ok(x.c.post("/shop/me/wishes/share", headers=x.buyer))["token"]
    assert [i["id"] for i in ok(x.c.get(f"/shop/wishes/{tok}", headers=x.other))["items"]] == [x.rice]
    ok(x.c.post("/shop/me/wishes/share?off=true", headers=x.buyer)); assert x.c.get(f"/shop/wishes/{tok}", headers=x.other).status_code == 404
    ok(x.c.put(f"/shop/stores/{x.sid}/maker", headers=x.seller, json={"on": True, "craft": "Pottery"}))
    assert [s["craft"] for s in ok(x.c.get("/shop/makers", headers=x.buyer))["items"]] == ["Pottery"]
    q = ok(x.c.get("/shop/me/quest", headers=x.buyer)); assert q["done"] == 0 and q["need"] >= 1


def test_home_parts_only_for_helpers_and_their_customers(shop):
    x = shop      # Riya's store is a grocery, not a helper: every home part answers the same 404
    for p in ("days?month=2026-12", "leave", "menu", "needs", "skills", "card", "gifts"):
        assert x.c.get(f"/home/helpers/{x.sid}/{p}", headers=x.buyer).status_code == 404, p
    assert x.c.get("/home/bookings/sbk_none/checklist", headers=x.buyer).status_code == 404
