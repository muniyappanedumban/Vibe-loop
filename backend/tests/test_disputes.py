"""A15 chargebacks: dispute → payout hold → won (nothing reversed) / lost (ledger reversal like a refund); webhooks; unmatched."""
import hashlib, hmac, json
from app.db import SessionLocal
from app import models as M, ledger as L
from tests.test_ledger import money_on, _order, _pay


def _hook(client, body):
    raw = json.dumps(body).encode()
    return client.post("/webhooks/razorpay", content=raw, headers={"X-Razorpay-Signature": hmac.new(b"whsec_r", raw, hashlib.sha256).hexdigest()}).json()


def _net(oid):
    with SessionLocal() as db: return {a: sum(e.net for e in db.query(L.LedgerEntry).filter_by(order_id=oid, account=a)) for a in ("creator", "platform")}


def test_manual_dispute_lost_reverses_and_won_does_not(client, admin, riya):
    money_on(client, admin); client.post("/admin/commission/defaults", headers=admin)
    lost, won = _order(amount=10000), _order(amount=10000); _pay(lost); _pay(won)
    assert client.post("/admin/money/disputes", json={"orderId": lost, "amount": 10000, "providerRef": "dp_1", "reason": "card holder dispute"}, headers=riya).status_code == 403
    d1 = client.post("/admin/money/disputes", json={"orderId": lost, "amount": 10000, "providerRef": "dp_1", "reason": "card holder dispute"}, headers=admin).json()
    assert d1["status"] == "open"
    with SessionLocal() as db: assert L.held(db, "u4")                                         # creator payouts held
    client.post(f"/admin/money/disputes/{d1['id']}/resolve", json={"outcome": "lost", "note": "bank letter"}, headers=admin)
    assert _net(lost) == {"creator": 0, "platform": 0}                                         # fully reversed
    with SessionLocal() as db: assert db.get(M.Order, lost).status == "chargeback" and not L.held(db, "u4")
    d2 = client.post("/admin/money/disputes", json={"orderId": won, "amount": 10000, "providerRef": "dp_2", "reason": "fraud claim"}, headers=admin).json()
    before = _net(won); client.post(f"/admin/money/disputes/{d2['id']}/resolve", json={"outcome": "won", "note": "bank letter"}, headers=admin)
    assert _net(won) == before                                                                   # won: nothing moves
    run = client.post("/admin/money/reconcile", headers=admin).json()
    assert not [i for i in run["issues"] if i.get("severity") == "error"], run["issues"]


def test_dispute_webhooks_and_unmatched(client, admin):
    money_on(client, admin); client.post("/admin/commission/defaults", headers=admin)
    client.put("/admin/integrations", json={"razorpay": {"keyId": "k", "keySecret": "s", "webhookSecret": "whsec_r"}}, headers=admin)
    oid = _order(amount=5000); _pay(oid)
    ev = lambda phase, notes: {"event": f"payment.dispute.{phase}", "payload": {"dispute": {"entity": {"id": "disp_9", "amount": 5000}}, "payment": {"entity": {"notes": notes}}}}  # noqa: E731
    r = _hook(client, ev("created", {"orderId": oid})); assert r["status"] == "open"
    r = _hook(client, {**ev("lost", {"orderId": oid}), "n": 2}); assert r["status"] == "lost"
    assert _net(oid) == {"creator": 0, "platform": 0}
    u = _hook(client, {"event": "payment.dispute.created", "payload": {"dispute": {"entity": {"id": "disp_x", "amount": 700}}, "payment": {"entity": {"notes": {}}}}})
    assert u["status"] == "unmatched"                                                            # never guessed
    assert client.post("/admin/money/disputes/razorpay:disp_x/resolve", json={"outcome": "lost", "note": "bank letter"}, headers=admin).status_code == 409
    other = _order(amount=5000); _pay(other)
    assert client.post("/admin/money/disputes/razorpay:disp_x/link", json={"orderId": other}, headers=admin).json()["status"] == "open"
