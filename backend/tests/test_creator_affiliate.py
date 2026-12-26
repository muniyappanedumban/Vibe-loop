"""L1495 creator affiliate links: OFF by default; seller opt-in; no self-earning; only real paid orders inside the window count;
the commission % changes only with a second finance person; nothing here pays anybody."""
import pytest
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login


@pytest.fixture()
def on(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "creatorAffiliate", True)


def product(owner="usr_riya"):
    with SessionLocal() as db:
        p = M.Product(creator_id=owner, title="Recipe book", price=50000); db.add(p); db.commit(); return p.id


def order(buyer, pid, status="paid", test=False, seller="usr_riya"):
    with SessionLocal() as db:
        db.add(M.Order(user_id=buyer, kind="product", ref_id=pid, creator_id=seller, amount=50000, provider="payu", status=status, test_mode=test, at=M.now_ms() + 1000)); db.commit()


def test_off_by_default(client, riya, admin):
    assert BASE["features"]["creatorAffiliate"] is False
    assert client.get("/affiliate/links", headers=riya).status_code == 404
    assert client.post("/affiliate/links", headers=riya, json={"productId": "x"}).status_code == 404
    assert client.get("/admin/affiliate/settings", headers=admin).json()["payouts"] is False


def test_links_count_only_real_paid_orders(client, riya, admin, on):
    pid = product(); meera, rohan = login(client, "u3@demo.vibeloop.app"), login(client, "u5@demo.vibeloop.app")
    assert client.post("/affiliate/links", headers=meera, json={"productId": pid}).status_code == 403      # seller has not allowed it
    assert client.post(f"/affiliate/products/{pid}", headers=meera, json={"on": True}).status_code == 403   # only the seller
    assert client.post(f"/affiliate/products/{pid}", headers=riya, json={"on": True}).status_code == 200
    assert [(x["id"], x["on"]) for x in client.get("/affiliate/products", headers=riya).json()["items"] if x["id"] == pid] == [(pid, True)]
    assert client.post("/affiliate/links", headers=riya, json={"productId": pid}).status_code == 400         # not on your own product
    r = client.post("/affiliate/links", headers=meera, json={"productId": pid}).json(); code = r["code"]
    assert client.post("/affiliate/links", headers=meera, json={"productId": pid}).json() == {"code": code, "productId": pid, "existing": True}
    assert client.post("/affiliate/open", headers=meera, json={"code": code}).status_code == 200            # own open is not recorded
    order("u3", pid)                                                                                         # own purchase
    o = client.post("/affiliate/open", headers=rohan, json={"code": code}).json(); assert o["productId"] == pid and "commission" in o["disclosure"]
    order("u5", pid, status="created"); order("u5", pid, test=True)                                          # unpaid and test: never count
    x = client.get("/affiliate/links", headers=meera).json()["items"][0]
    assert (x["opens"], x["paidOrders"], x["commission"]) == (1, 0, 0)
    order("u5", pid)
    x = client.get("/affiliate/links", headers=meera).json()["items"][0]
    assert (x["paidOrders"], x["paidAmount"], x["commission"]) == (1, 50000, 2500) and x["payout"].startswith("none")
    assert client.post(f"/admin/affiliate/links/{code}/pause", headers=riya, json={"paused": True, "reason": "looks odd"}).status_code == 403
    assert client.post(f"/admin/affiliate/links/{code}/pause", headers=admin, json={"paused": True, "reason": "looks odd"}).json()["paused"] is True
    assert client.post("/affiliate/open", headers=rohan, json={"code": code}).status_code == 404
    assert client.get("/admin/affiliate/links", headers=admin).json()["items"][0]["code"] == code


def test_commission_needs_a_second_person(client, admin, riya, on):
    from tests.test_makerchecker import finance_staff
    body = {"percent": 8, "windowDays": 10, "linksPerDay": 20}
    assert client.put("/admin/affiliate/settings", headers=riya, json=body).status_code == 403
    assert client.put("/admin/affiliate/settings", headers=admin, json={**body, "percent": 80}).status_code == 422
    r = client.put("/admin/affiliate/settings", headers=admin, json=body); assert r.status_code == 202
    assert client.get("/admin/affiliate/settings", headers=admin).json()["percent"] == 5.0
    rid = r.json()["request"]["id"]
    assert client.post(f"/admin/approvals/requests/{rid}/approve", headers=admin, json={}).status_code in (400, 403, 409)      # not the asker
    assert client.post(f"/admin/approvals/requests/{rid}/approve", headers=finance_staff(client), json={}).json()["status"] == "executed"
    assert client.get("/admin/affiliate/settings", headers=admin).json()["percent"] == 8


def test_upi_direct_seller_pays_creator(client, riya, on, monkeypatch):
    """Idea 11: seller pays the creator by UPI directly; LoopVib only shows the amount and keeps what the seller typed."""
    assert client.get("/affiliate/owed", headers=riya).status_code == 404                                  # affiliateUpiDirect is off
    assert client.get("/affiliate/upi", headers=riya).status_code == 404
    monkeypatch.setitem(BASE["features"], "affiliateUpiDirect", True)
    pid = product(); meera, rohan = login(client, "u3@demo.vibeloop.app"), login(client, "u5@demo.vibeloop.app")
    client.post(f"/affiliate/products/{pid}", headers=riya, json={"on": True}); code = client.post("/affiliate/links", headers=meera, json={"productId": pid}).json()["code"]
    client.post("/affiliate/open", headers=rohan, json={"code": code}); order("u5", pid)
    assert client.get("/affiliate/upi", headers=meera).json() == {"upiId": ""}
    assert client.put("/affiliate/upi", headers=meera, json={"upiId": "not a vpa"}).status_code == 400
    assert client.put("/affiliate/upi", headers=meera, json={"upiId": "meera@okbank"}).json()["upiId"] == "meera@okbank"
    assert client.get("/affiliate/upi", headers=meera).json() == {"upiId": "meera@okbank"} and client.get("/affiliate/upi", headers=rohan).json() == {"upiId": ""}   # each person sees only their own
    x = client.get("/affiliate/owed", headers=riya).json()["items"][0]
    assert (x["commission"], x["left"], x["upiId"]) == (2500, 2500, "meera@okbank") and x["pay"].startswith("upi://pay?pa=meera%40okbank") and "am=25.00" in x["pay"]
    assert client.post(f"/affiliate/owed/{code}/paid", headers=meera, json={"amount": 2500}).status_code == 404   # only the seller
    assert client.post(f"/affiliate/owed/{code}/paid", headers=riya, json={"amount": 2500, "utr": "12"}).status_code == 400
    assert client.post(f"/affiliate/owed/{code}/paid", headers=riya, json={"amount": 2500, "utr": "123456789012"}).json()["paid"] == 2500
    x = client.get("/affiliate/owed", headers=riya).json()["items"][0]; assert (x["left"], x["pay"]) == (0, None)
    assert client.get("/affiliate/links", headers=meera).json()["items"][0]["sellerNotedPaid"] == 2500
