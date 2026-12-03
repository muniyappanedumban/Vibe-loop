"""LEDGER-audit regressions: webhook replay with a swapped event-id header, refund-splitting past the maker-checker
threshold, reversing a paid payout without four eyes."""
import hashlib, hmac, json
from app.db import SessionLocal
from app import models as M
from tests.test_makerchecker import on, finance_staff, paid
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # adults' features; the seed's people have no date


def test_razorpay_replay_with_new_event_id_is_duplicate(client, admin, monkeypatch):
    from app.providers import cashfree, razorpay
    for g in (razorpay, cashfree): monkeypatch.setattr(g, "link_paid", lambda cfg, ref: 10**9)   # the gateway is asked before an order is paid; never over the network
    from tests.test_v3 import _order
    client.put("/admin/integrations", json={"razorpay": {"keyId": "k", "keySecret": "s", "webhookSecret": "whsec_r"}}, headers=admin)
    oid = _order()
    body = json.dumps({"event": "payment_link.paid", "payload": {"payment_link": {"entity": {"reference_id": oid}}}}).encode()
    sig = hmac.new(b"whsec_r", body, hashlib.sha256).hexdigest()
    assert client.post("/webhooks/razorpay", content=body, headers={"X-Razorpay-Signature": sig, "X-Razorpay-Event-Id": "evt_a"}).json().get("duplicate") is None
    # the event-id header isn't covered by the signature: a replay that changes it must still be caught
    assert client.post("/webhooks/razorpay", content=body, headers={"X-Razorpay-Signature": sig, "X-Razorpay-Event-Id": "evt_b"}).json()["duplicate"] is True
    assert client.post("/webhooks/razorpay", content=body, headers={"X-Razorpay-Signature": "0" * 64}).status_code == 401


def test_split_refunds_cant_dodge_threshold(client, admin):
    on(client, admin, refundAbove=5000)
    oid = paid(10000)
    assert client.post("/admin/money/refunds", json={"orderId": oid, "amount": 4000}, headers=admin).status_code == 200
    second = client.post("/admin/money/refunds", json={"orderId": oid, "amount": 4000}, headers=admin)
    assert second.status_code == 202 and second.json()["approvalRequired"]  # 8000 total on the order ≥ 5000


def test_reversing_a_paid_payout_needs_approval(client, admin, riya):
    on(client, admin, payoutAbove=1000)
    fin = finance_staff(client)
    client.put("/admin/money/settings", json={"holdDays": 0, "minPayout": 1000}, headers=admin)
    db = SessionLocal(); from app import ledger; ledger.adjust(db, "usr_riya", 100000, "seed for test", "la-seed-0001", "t"); db.commit(); db.close()
    t = client.post("/approvals", headers=riya, json={"action": "payout", "payload": "100"}).json()["token"]
    p = client.post("/payouts", headers=riya, json={"amount": 100, "approvalToken": t}).json()
    at = client.post("/admin/approvals", headers=admin, json={"action": "payout", "payload": f"decide:{p['id']}:approved"}).json()["token"]
    client.post(f"/admin/payouts/{p['id']}/decide", headers=admin, json={"decision": "approved", "approvalToken": at})
    req = client.post(f"/admin/payouts/{p['id']}/paid", json={"reference": "UTR88"}, headers=admin).json()
    client.post(f"/admin/approvals/requests/{req['request']['id']}/approve", headers=fin)
    bal = client.get("/admin/ledger/creators/usr_riya", headers=admin).json()["available"]
    r = client.post(f"/admin/payouts/{p['id']}/failed", json={"reason": "bounced?"}, headers=admin)
    assert r.status_code == 202 and r.json()["approvalRequired"]
    db = SessionLocal(); assert db.get(M.Payout, p["id"]).status == "paid"; db.close()
    assert client.get("/admin/ledger/creators/usr_riya", headers=admin).json()["available"] == bal  # nothing moved
    assert client.post(f"/admin/approvals/requests/{r.json()['request']['id']}/approve", headers=admin).status_code == 403
    done = client.post(f"/admin/approvals/requests/{r.json()['request']['id']}/approve", headers=fin).json()
    assert done["status"] == "executed" and done["result"]["status"] == "failed"
