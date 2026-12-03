import base64, hashlib, hmac, json, time
import httpx
import pytest
from app.db import SessionLocal
from app import models as M
from app import ledger as L
from app.routes_money import mark_paid


class FakeResp:
    def __init__(self, code, body): self.status_code, self._b = code, body
    def json(self): return self._b

@pytest.fixture()
def provider(monkeypatch):
    """Mocked Razorpay + Cashfree HTTP. calls records every request; state drives refund statuses."""
    state = {"rzp_refund_status": "processed", "cf_refund_status": "PENDING", "calls": []}
    def get(url, **k):
        state["calls"].append(("GET", url))
        if "/payment_links/" in url: return FakeResp(200, {"payments": [{"payment_id": "pay_123", "status": "captured"}]})
        if "/links/" in url and url.endswith("/orders"): return FakeResp(200, [{"order_id": "cf_order_1", "order_status": "PAID"}])
        if "/refunds/rfnd_" in url: return FakeResp(200, {"status": state["rzp_refund_status"]})
        if "/refunds/" in url: return FakeResp(200, {"refund_status": state["cf_refund_status"]})
        return FakeResp(404, {})
    def post(url, json=None, **k):
        state["calls"].append(("POST", url, json))
        if url.endswith("/payments/pay_123/refund"): return FakeResp(200, {"id": "rfnd_abc", "status": "pending"})
        if url.endswith("/orders/cf_order_1/refunds"): return FakeResp(200, {"cf_refund_id": "cfr_9", "refund_status": state["cf_refund_status"]})
        return FakeResp(400, {"message": "bad"})
    from app.providers import razorpay, cashfree
    monkeypatch.setattr(razorpay.httpx, "get", get); monkeypatch.setattr(razorpay.httpx, "post", post)
    monkeypatch.setattr(cashfree.httpx, "get", get); monkeypatch.setattr(cashfree.httpx, "post", post)
    return state

def setup(c, admin):
    c.put("/admin/money/settings", json={"money": True, "tips": True, "platformFees": True}, headers=admin)
    c.put("/admin/integrations", json={"razorpay": {"keyId": "rzp_test_x", "keySecret": "s", "webhookSecret": "rzp_wh"},
                                       "cashfree": {"appId": "a", "secretKey": "k", "webhookSecret": "cf_wh"}}, headers=admin)

def paid(provider="razorpay", amount=10000):
    db = SessionLocal(); o = M.Order(id=M.nid("ord"), user_id="u4", kind="tip", ref_id="x", creator_id="usr_riya", amount=amount, provider=provider,
                                     provider_ref="plink_1" if provider == "razorpay" else "link_1", test_mode=True)
    db.add(o); db.commit(); mark_paid(db, o.id, provider); db.commit(); oid = o.id; db.close(); return oid

def refund_row(rid):
    db = SessionLocal(); from app import models_recon as R; r = db.get(R.Refund, rid); out = (r.status, r.provider_ref); db.close(); return out


def test_razorpay_send_then_webhook_settles(client, admin, riya, provider):
    setup(client, admin); oid = paid()
    r = client.post("/admin/money/refunds", json={"orderId": oid}, headers=admin).json()
    assert client.post(f"/admin/money/refunds/{r['id']}/send", headers=riya).status_code == 403
    s = client.post(f"/admin/money/refunds/{r['id']}/send", headers=admin).json()
    assert s["status"] == "processing" and s["providerRef"] == "rfnd_abc"
    post = next(c for c in provider["calls"] if c[0] == "POST")
    assert post[2]["amount"] == 10000 and post[2]["notes"]["refundId"] == r["id"]
    assert client.post(f"/admin/money/refunds/{r['id']}/send", headers=admin).status_code == 409  # no double send
    # webhook: bad signature rejected, good one settles; replay is a no-op
    ev = json.dumps({"event": "refund.processed", "payload": {"refund": {"entity": {"id": "rfnd_abc", "notes": {"refundId": r["id"]}}}}}).encode()
    assert client.post("/webhooks/razorpay", content=ev, headers={"X-Razorpay-Signature": "nope"}).status_code == 401
    good = {"X-Razorpay-Signature": hmac.new(b"rzp_wh", ev, hashlib.sha256).hexdigest(), "X-Razorpay-Event-Id": "evt_r1"}
    assert client.post("/webhooks/razorpay", content=ev, headers=good).json()["status"] == "processed"
    assert client.post("/webhooks/razorpay", content=ev, headers=good).json()["duplicate"] is True
    assert refund_row(r["id"])[0] == "processed"
    db = SessionLocal()
    assert db.get(M.Order, oid).status == "refunded"
    assert db.query(L.LedgerEntry).filter_by(order_id=oid, kind="refund").count() == 2
    assert db.query(M.Notice).filter_by(user_id="u4", title="Refund processed").count() == 1
    db.close()


def test_cashfree_send_sync_and_failed(client, admin, provider):
    setup(client, admin); oid = paid("cashfree", 20000)
    r = client.post("/admin/money/refunds", json={"orderId": oid, "amount": 5000}, headers=admin).json()
    s = client.post(f"/admin/money/refunds/{r['id']}/send", headers=admin).json()
    body = next(c for c in provider["calls"] if c[0] == "POST")[2]
    assert s["status"] == "processing" and body["refund_id"] == r["id"] and body["refund_amount"] == 50.0
    assert client.post("/admin/money/refunds/sync", headers=admin).json() == {"checked": 1, "settled": 0, "errors": 0}
    provider["cf_refund_status"] = "SUCCESS"
    assert client.post("/admin/money/refunds/sync", headers=admin).json()["settled"] == 1
    assert refund_row(r["id"])[0] == "processed"
    # a second refund fails at the provider via webhook → amount is refundable again
    r2 = client.post("/admin/money/refunds", json={"orderId": oid, "amount": 5000}, headers=admin).json()
    provider["cf_refund_status"] = "PENDING"; client.post(f"/admin/money/refunds/{r2['id']}/send", headers=admin)
    ts = str(int(time.time())); ev = json.dumps({"type": "REFUND_STATUS_WEBHOOK", "data": {"refund": {"refund_id": r2["id"], "refund_status": "FAILED", "cf_refund_id": "cfr_10"}}}).encode()
    sig = base64.b64encode(hmac.new(b"cf_wh", ts.encode() + ev, hashlib.sha256).digest()).decode()
    assert client.post("/webhooks/cashfree", content=ev, headers={"x-webhook-timestamp": ts, "x-webhook-signature": sig}).json()["status"] == "failed"
    assert client.post("/admin/money/refunds", json={"orderId": oid}, headers=admin).json()["amount"] == 15000


def test_provider_error_and_manual_path(client, admin, provider):
    setup(client, admin)
    db = SessionLocal(); o = M.Order(id="ord_noref", user_id="u4", kind="tip", ref_id="x", creator_id="usr_riya", amount=1000, provider="razorpay", test_mode=True)
    db.add(o); db.commit(); mark_paid(db, o.id, "razorpay"); db.commit(); db.close()
    r = client.post("/admin/money/refunds", json={"orderId": "ord_noref"}, headers=admin).json()
    assert client.post(f"/admin/money/refunds/{r['id']}/send", headers=admin).status_code == 409  # no provider ref
    assert client.put(f"/admin/money/refunds/{r['id']}", json={"status": "processed", "providerRef": "manual_1"}, headers=admin).json()["status"] == "processed"


def test_scheduled_recon_settings_and_run(client, admin, riya, provider):
    setup(client, admin); paid()
    assert client.put("/admin/money/recon/settings", json={"hourUtc": 25}, headers=admin).status_code == 400
    assert client.put("/admin/money/recon/settings", json={"hourUtc": 3}, headers=admin).json()["hourUtc"] == 3
    assert client.post("/admin/money/recon/run-now", headers=riya).status_code == 403
    r = client.post("/admin/money/recon/run-now", headers=admin).json()
    assert r["summary"]["refundSync"] == {"checked": 0, "settled": 0, "errors": 0}
    runs = client.get("/admin/money/reconcile/runs", headers=admin).json()
    assert runs[0]["kind"] == "scheduled"
    from app.routes_recon import scheduled_run
    db = SessionLocal(); assert scheduled_run(db) is None; db.close()  # not the configured hour / already ran today


def test_money_comes_back_while_every_purchase_is_stopped(client, admin, provider, monkeypatch):
    """Audit C-62: the money switch off, NO_PAYMENTS, and the emergency off, all at once: nothing new can be bought, and a refund still goes out and settles."""
    from tests.conftest import login
    setup(client, admin); oid = paid(); fan = login(client, "u4@demo.vibeloop.app")
    client.put("/admin/money/settings", json={"money": False}, headers=admin); monkeypatch.setenv("NO_PAYMENTS", "1")
    with SessionLocal() as db: db.merge(M.KV(ns="connect", key="global", value={"emergencyOff": True, "reason": "test"})); db.commit()
    from app.cache import cache; cache.clear()
    assert client.post("/money/tips", json={"to": "usr_riya", "amount": 5000}, headers=fan).status_code >= 400 and provider["calls"] == []
    q = client.post("/me/refund-requests", headers=fan, json={"orderId": oid, "reason": "accidental"}); assert q.status_code == 200, q.text
    a = client.post(f"/admin/money/refund-requests/{q.json()['id']}/approve", headers=admin, json={}).json(); rid = a["refund"]["id"]
    s = client.post(f"/admin/money/refunds/{rid}/send", headers=admin); assert s.status_code == 200 and s.json()["status"] == "processing", s.text
    ev = json.dumps({"event": "refund.processed", "payload": {"refund": {"entity": {"id": "rfnd_abc", "notes": {"refundId": rid}}}}}).encode()
    h = {"X-Razorpay-Signature": hmac.new(b"rzp_wh", ev, hashlib.sha256).hexdigest(), "X-Razorpay-Event-Id": "evt_r62"}
    assert client.post("/webhooks/razorpay", content=ev, headers=h).json()["status"] == "processed" and refund_row(rid)[0] == "processed"
    assert client.get("/me/refund-requests", headers=fan).json()[0]["status"] == "refunded"
