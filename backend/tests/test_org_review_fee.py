"""(/business/ routes via test_org.) ₹49 company review: needed when the fee switch is on; refunded only when no review happens (withdrawn, expired past
the SLA, staff unable); never on verified/rejected; one payment = one review."""
from app import models as M
from app.db import SessionLocal
from app.price_book import OrderLine
from app.routes_org import expire_unreviewed, FEE_CODE, REVIEW_SLA_DAYS
from tests.test_org import biz, LEGAL, me
from tests.test_v4 import upload, PNG
from tests.test_trust_safety import cfg

import pytest
pytestmark = pytest.mark.usefixtures("dated")      # a business account is for known adults

def paid_order(client, h) -> str:
    with SessionLocal() as db:
        o = M.Order(user_id=me(client, h)["id"], kind="service", ref_id="q_test", amount=4900, currency="INR", provider="sandbox", status="paid")
        db.add(o); db.flush()
        db.add(OrderLine(order_id=o.id, code=FEE_CODE, name="Company verification review", unit_price=4900, qty=1, amount=4900, refundable=True, status="paid"))
        db.commit(); return o.id

def refunds(oid):
    from app import models_recon as RR
    with SessionLocal() as db: return db.query(RR.Refund).filter(RR.Refund.order_id == oid).count()

def setup(client, admin, riya):
    biz(client, admin, riya); client.put("/org/legal", headers=riya, json=LEGAL)
    cfg(client, admin, {"fees": {"companyReviewFee": True}})
    return upload(client, riya, "gst.png", PNG)["url"]

def test_fee_required_and_withdraw_refunds(client, admin, riya):
    ev = setup(client, admin, riya)
    assert client.post("/org/verify", headers=riya, json={"evidence": [ev]}).status_code == 402
    oid = paid_order(client, riya)
    assert client.post("/org/verify", headers=riya, json={"evidence": [ev], "orderId": oid}).status_code == 200
    r = client.post("/org/verify/withdraw", headers=riya).json()
    assert r["verification"]["status"] == "closed_unreviewed" and r["refund"]["amount"] == 4900 and refunds(oid) == 1
    assert client.post("/org/verify", headers=riya, json={"evidence": [ev], "orderId": oid}).status_code == 409   # payment already used

def test_no_refund_on_decision_and_unable_refunds(client, admin, riya):
    ev = setup(client, admin, riya); oid = paid_order(client, riya)
    o = client.post("/org/verify", headers=riya, json={"evidence": [ev], "orderId": oid}).json()["orgId"]
    client.post(f"/admin/orgs/{o}/verify", headers=admin, json={"decision": "rejected", "note": "GST name mismatch"})
    assert refunds(oid) == 0                                                                # a review happened → no refund
    oid2 = paid_order(client, riya)
    client.post("/org/verify", headers=riya, json={"evidence": [ev], "orderId": oid2})
    r = client.post(f"/admin/orgs/{o}/verify", headers=admin, json={"decision": "unable", "note": "documents unreadable"}).json()
    assert r["status"] == "closed_unreviewed" and refunds(oid2) == 1

def test_expiry_refunds_once(client, admin, riya):
    ev = setup(client, admin, riya); oid = paid_order(client, riya)
    client.post("/org/verify", headers=riya, json={"evidence": [ev], "orderId": oid})
    with SessionLocal() as db:
        assert expire_unreviewed(db) == 0
        later = M.now_ms() + (REVIEW_SLA_DAYS + 1) * 86_400_000
        assert expire_unreviewed(db, later) == 1 and expire_unreviewed(db, later) == 0
    assert refunds(oid) == 1

def test_fee_off_keeps_free_review(client, admin, riya):
    biz(client, admin, riya); client.put("/org/legal", headers=riya, json=LEGAL)
    ev = upload(client, riya, "gst.png", PNG)["url"]
    assert client.post("/org/verify", headers=riya, json={"evidence": [ev]}).status_code == 200

def test_an_older_payment_never_buys_a_second_review(client, admin, riya):
    ev = setup(client, admin, riya); one, two = paid_order(client, riya), paid_order(client, riya)
    ask = lambda o: client.post("/org/verify", headers=riya, json={"evidence": [ev], "orderId": o})
    for o in (one, two):
        oid = ask(o).json()["orgId"]; assert client.post(f"/admin/orgs/{oid}/verify", headers=admin, json={"decision": "rejected", "note": "name mismatch"}).status_code == 200
    assert ask(one).status_code == 409 and ask(two).status_code == 409

def test_free_requests_dont_expire(client, admin, riya):
    test_fee_off_keeps_free_review(client, admin, riya)
    with SessionLocal() as db: assert expire_unreviewed(db, M.now_ms() + 90 * 86_400_000) == 0
