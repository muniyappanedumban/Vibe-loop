"""Ways around the shop's checks that were found by reading it (16 Dec): each stays closed."""
from app import models as M, models_shop as S
from app.db import SessionLocal
from tests.test_shop_orders import do, k, ok, put, shop, x_add      # noqa: F401
from tests.test_v6 import upload_png as photo

def patch(x, pid, **b): return ok(x.c.patch(f"/shop/stores/{x.sid}/products/{pid}", headers=x.seller, json=b))["state"]

def test_a_draft_cannot_hide_and_come_back_live(shop):
    x = shop; p = ok(x.c.post(f"/shop/stores/{x.sid}/products", headers=x.seller, json={"name": "Ghee", "price": 60000, "pictures": [x.pic], "state": "draft", "key": k()}))["id"]
    assert patch(x, p, state="hidden") == "draft" and patch(x, p, state="live") == "waiting" and patch(x, p, state="draft") == "draft" and patch(x, p, state="hidden") == "draft" and patch(x, p, state="live") == "waiting"
    assert x.c.get(f"/shop/products/{p}", headers=x.buyer).status_code == 404
    assert patch(x, x.rice, state="hidden") == "hidden" and patch(x, x.rice, state="live") == "live"      # seen by staff: the store may hide it and show it again

def test_what_staff_look_at_again(shop):
    from app import shop_brands as BR; from app.kvutil import kv_put      # noqa: E702
    x = shop
    with SessionLocal() as db: kv_put(db, BR.NS, BR._key(x.sid, "Homely"), {"brand": "Homely", "storeId": x.sid, "userId": "", "as": "seller", "state": "yes", "attachments": [], "why": "", "at": 1}); db.commit()
    for kid in ("fashion", "fashion.shirts"): ok(x.c.put("/admin/shop/desks/kinds", headers=x.admin, json={"values": {"add": f"{kid} = Clothes"}, "reason": "for the test"}))
    x_add(x, "Packed salt", 2000, brand="Other name")      # groceries don't wait for a brand's paper
    bad = x_add(x, "Copied shirt", 60000, live=False, brand="Other name", kindId="fashion.shirts"); assert x.c.post(f"/admin/shop/desks/products/{bad}", headers=x.admin, json={"action": "yes", "reason": "looks right"}).status_code == 409      # the brand's paper first
    ok(x.c.post("/admin/shop/desks/kinds/fashion", headers=x.admin, json={"action": "change", "values": {"brand": 0}, "reason": "for the test"})); ok(x.c.post(f"/admin/shop/desks/products/{bad}", headers=x.admin, json={"action": "yes", "reason": "looks right"}))
    with SessionLocal() as db: kv_put(db, BR.NS, BR._key(x.sid, "Third name"), {"brand": "Third name", "storeId": x.sid, "userId": "", "as": "seller", "state": "no", "attachments": [], "why": "copy", "at": 1}); db.commit()
    no = x_add(x, "Salt two", 2000, live=False, brand="Third name"); assert x.c.post(f"/admin/shop/desks/products/{no}", headers=x.admin, json={"action": "yes", "reason": "looks right"}).status_code == 409      # staff said no to it
    a = x_add(x, "Cooking wine", 60000, age18=True, brand="Homely"); assert patch(x, a, brand="homely", about="New words") == "live" and patch(x, a, age18=False) == "waiting"
    b = x_add(x, "Plain bag", 60000); assert patch(x, b, brand="Famous name") == "waiting"
    v = {"name": "Big", "price": 5000}; url = f"/shop/stores/{x.sid}/products/{x.dal}/variants"; assert ok(x.c.put(url, headers=x.seller, json={"variants": [v]}))["state"] == "live"
    assert ok(x.c.put(url, headers=x.seller, json={"variants": [{**v, "picture": photo(x.c, x.seller)}]}))["state"] == "waiting"

def test_a_set_with_something_for_adults(shop):
    x = shop; a = x_add(x, "Cooking wine", 60000); s = x_add(x, "Festival set", 64000, combo=[{"productId": a, "qty": 1}, {"productId": x.rice, "qty": 1}]); assert put(x, s, 1).status_code == 200
    with SessionLocal() as db:
        db.get(S.ShopItem, a).age18 = True; q = db.get(M.User, "u1"); q.profile = {**q.profile, "birthDate": "2012-01-01"}; db.commit()
    assert put(x, s, 1).status_code == 403; c = ok(x.c.get("/shop/cart", headers=x.buyer))
    assert x.c.post("/shop/orders", headers=x.buyer, json={"key": k(), "payWay": "cash", "mark": c["mark"]}).status_code == 403
    assert ok(x.c.post(f"/shop/stores/{x.sid}/products", headers=x.seller, json={"name": "Second set", "price": 1000, "combo": [{"productId": a, "qty": 1}], "key": k()}))["age18"] is True

def test_staff_never_decide_about_themselves(shop):
    x = shop; me = ok(x.c.get("/me", headers=x.admin))["id"]; p = x_add(x, "Ghee", 60000, live=False)
    with SessionLocal() as db: db.add(S.ShopStaff(store_id=x.sid, user_id=me, role="products")); db.commit()
    assert x.c.post(f"/admin/shop/desks/products/{p}", headers=x.admin, json={"action": "yes", "reason": "looks right"}).status_code == 403
    with SessionLocal() as db: db.get(S.ShopStaff, (x.sid, me)).role = "manager"; db.commit()
    put(x, x.dal, 1); c = ok(x.c.get("/shop/cart", headers=x.buyer)); o = ok(x.c.post("/shop/orders", headers=x.buyer, json={"key": k(), "payWay": "cash", "mark": c["mark"]}))
    assert x.c.post(f"/admin/shop/desks/orders/{o['parts'][0]['id']}", headers=x.admin, json={"action": "cancel", "reason": "my own store"}).status_code == 403
