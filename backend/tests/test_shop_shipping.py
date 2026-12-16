"""Owner decision 5: delivery of a chat order (/biz-orders/{id}/address|shipped|received). OFF: 404. The shop ships only after its PAN,
GSTIN or Udyam was accepted; only the buyer gives the address and says it arrived; nobody else sees it."""
from app.db import SessionLocal
from app.trust_models import TrustDoc
from tests.conftest import login
from tests.test_adworks import business, on as ads_on
from tests.test_biz_tools import parts, pytestmark  # noqa: F401


def test_delivery(client, admin, riya, monkeypatch):
    ads_on(client, admin); business(client, admin, riya); client.put("/admin/money/settings", json={"store": True}, headers=admin)
    parts(monkeypatch, "bizCatalog")
    pid = client.post("/store/products", headers=riya, json={"title": "Kolhapuri chappal", "price": 89900, "kind": "physical", "stock": 5}).json()["id"]
    u1 = login(client, "u1@demo.vibeloop.app")
    client.put("/businesses/usr_riya/cart", headers=u1, json={"items": [{"productId": pid, "qty": 1}]})
    oid = client.post("/businesses/usr_riya/cart/order", headers=u1).json()["orderId"]
    addr = {"name": "Asha", "phone": "9876543210", "address": "12 Gandhi Road, Kolhapur, Maharashtra 416001"}
    assert client.put(f"/biz-orders/{oid}/address", headers=u1, json=addr).status_code == 404       # OFF
    parts(monkeypatch, "bizCatalog", "shopShipping")
    assert client.put(f"/biz-orders/{oid}/address", headers=riya, json=addr).status_code == 403    # the shop doesn't give the buyer's address
    assert client.put(f"/biz-orders/{oid}/address", headers=u1, json={**addr, "address": "no pin"}).status_code == 422
    assert client.put(f"/biz-orders/{oid}/address", headers=u1, json=addr).json()["state"] == "address"
    ship = lambda: client.post(f"/biz-orders/{oid}/shipped", headers=riya, json={"courier": "India Post", "tracking": "EE123456789IN"})   # noqa: E731
    assert client.get(f"/biz-orders/{oid}", headers=riya).json()["moves"] == ["accepted", "cancelled"] and client.get(f"/biz-orders/{oid}", headers=u1).json()["role"] == "buyer"
    assert client.get(f"/biz-orders/{oid}", headers=login(client, "u2@demo.vibeloop.app")).status_code == 404
    client.post(f"/biz-orders/{oid}/status", headers=riya, json={"status": "accepted"})
    assert ship().status_code == 403                                                                # no verified business proof yet
    with SessionLocal() as db: db.add(TrustDoc(user_id="usr_riya", kind="gstin", last4="1Z5", status="accepted")); db.commit()
    assert client.post(f"/biz-orders/{oid}/received", headers=u1).status_code == 409                # not shipped yet
    assert ship().json()["state"] == "shipped" and ship().status_code == 409                        # once
    assert client.get(f"/biz-orders/{oid}/delivery", headers=login(client, "u2@demo.vibeloop.app")).status_code == 404
    assert client.post(f"/biz-orders/{oid}/received", headers=u1).json()["state"] == "received"
    assert client.get(f"/biz-orders/{oid}/delivery", headers=u1).json()["sellerVerified"] is True


def test_admin_settings(client, admin, riya):
    r = client.get("/admin/shop-shipping/settings", headers=admin).json()
    assert r["kycRequired"] is True and r["couriers"] == []
    assert client.put("/admin/shop-shipping/settings", headers=admin, json={"kycKinds": ["aadhaar"]}).status_code == 400
    w = client.put("/admin/shop-shipping/settings", headers=admin, json={"kycRequired": True, "kycKinds": ["gstin"], "couriers": ["India Post", " "]}).json()
    assert w["couriers"] == ["India Post"] and w["kycKinds"] == ["gstin"]
    assert client.get("/admin/shop-shipping/settings", headers=riya).status_code in (401, 403)


def test_review_fee_words_are_the_admins(client, admin):
    from app.user_app import setting
    from app.db import SessionLocal
    with SessionLocal() as db: assert "refunded" in setting(db, "fees.companyReviewRefundText", None)


def test_the_shop_sees_the_address_only_while_it_needs_it():
    from app.shop_shipping import view
    v = {"shop": "s", "buyer": "b", "status": "accepted", "delivery": {"state": "address", "phone": "9876543210", "address": "7 Lake Road", "name": "Anu"}}
    assert view(v, "s")["phone"] and view(v, "x") == {}
    for over in ({"status": "done"}, {"status": "cancelled"}, {"delivery": {**v["delivery"], "state": "received", "tracking": "EA1234"}}):
        o = {**v, **over}; got = view(o, "s"); assert got["state"] and not {"phone", "address", "name"} & set(got) and view(o, "b")["phone"]
