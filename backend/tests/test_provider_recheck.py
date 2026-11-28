"""Payments spec §4: a signed webhook alone does not activate an order; the provider is asked whether the link was paid in full."""
import hashlib, hmac, json
from app.db import SessionLocal
from app import models as M
from app.providers import razorpay
from app.providers.common import ProviderError
from tests.test_v3 import _status


def _order(ref, amount=49900):
    with SessionLocal() as db:
        o = M.Order(id=M.nid("ord"), user_id="usr_riya", kind="product", ref_id="prd_zine", creator_id="u4", amount=amount, provider="razorpay", provider_ref=ref)
        db.add(o); db.commit(); return o.id


def _hook(client, oid, n):
    body = json.dumps({"event": "payment_link.paid", "payload": {"payment_link": {"entity": {"reference_id": oid}}}, "n": n}).encode()
    return client.post("/webhooks/razorpay", content=body, headers={"X-Razorpay-Signature": hmac.new(b"whsec_r", body, hashlib.sha256).hexdigest()})


def test_webhook_needs_provider_confirmation(client, admin, monkeypatch):
    client.put("/admin/integrations", json={"razorpay": {"keyId": "k", "keySecret": "s", "webhookSecret": "whsec_r"}}, headers=admin)
    paid = {"plink_full": 49900, "plink_short": 100, "plink_none": 0}
    def fake(cfg, link):
        if link == "plink_down": raise ProviderError("down")
        return paid[link]
    monkeypatch.setattr(razorpay, "link_paid", fake)
    full, short, down = _order("plink_full"), _order("plink_short"), _order("plink_down")
    _hook(client, full, 1); _hook(client, short, 2); _hook(client, down, 3)
    assert _status(full)[0] == "paid" and _status(short)[0] != "paid" and _status(down)[0] != "paid"
    with SessionLocal() as db: assert db.query(M.Audit).filter_by(action="order.paid_unconfirmed").count() == 2
    assert client.post(f"/admin/money/orders/{down}/recheck", headers=admin).status_code == 503
    assert client.post(f"/admin/money/orders/{short}/recheck", headers=admin).status_code == 409
    paid["plink_down"] = 49900; monkeypatch.setattr(razorpay, "link_paid", lambda cfg, link: paid[link])
    assert client.post(f"/admin/money/orders/{down}/recheck", headers=admin).json()["status"] == "paid"


def test_recheck_is_finance_only(client, riya):
    assert client.post("/admin/money/orders/ord_x/recheck", headers=riya).status_code == 403
