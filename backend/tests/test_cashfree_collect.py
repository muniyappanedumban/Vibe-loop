"""Collecting a payment through Cashfree from start to finish, against a fake gateway (no network): the order is made with Cashfree's link,
a signed event marks it paid only after the gateway is asked, the same event counts once, a bad signature counts never, and an unclear
answer leaves the order to the re-check. Keys come only from admin Integrations (test mode); live keys come from the owner later."""
import json, time
import pytest
from app import models as M
from app.db import SessionLocal
from app.providers import cashfree
from app.providers.common import ProviderError
from tests.conftest import login
from tests.test_earn import adult
pytestmark = pytest.mark.usefixtures("dated")
PAID = {}


@pytest.fixture()
def gateway(monkeypatch):
    from app import routes_money
    monkeypatch.setattr(routes_money, "payer_phone", lambda u: "9876500000")      # Cashfree needs a number; who has none is tested in test_pay_activate.py
    monkeypatch.setattr(cashfree, "create_link", lambda cfg, **k: {"ref": "cf_" + k["order_id"], "url": "https://payments-test.cashfree.example/" + k["order_id"]})
    monkeypatch.setattr(cashfree, "link_paid", lambda cfg, ref: PAID.get(ref, 0) if PAID.get(ref) != "down" else (_ for _ in ()).throw(ProviderError("down")))
    monkeypatch.setattr(cashfree, "find_links", lambda cfg, oid: [{"ref": "cf_" + oid, "url": "u", "amount": 5000, "paid": PAID.get("cf_" + oid) if isinstance(PAID.get("cf_" + oid), int) else 0, "currency": "INR",
                                                                     "state": "paid" if isinstance(PAID.get("cf_" + oid), int) else "open"}])
    PAID.clear(); yield PAID

def setup(c, admin):
    c.put("/admin/money/settings", json={"money": True, "tips": True, "platformFees": True, "holdDays": 0}, headers=admin)
    assert c.put("/admin/integrations", json={"cashfree": {"appId": "TEST_app", "secretKey": "TEST_secret", "webhookSecret": "cf_wh"}}, headers=admin).status_code == 200
    c.post("/admin/commission/defaults", headers=admin)

def event(oid, ts=None):
    body = json.dumps({"type": "PAYMENT_LINK_EVENT", "data": {"link_status": "PAID", "link_id": "cf_" + oid, "link_notes": {"orderId": oid}, "event_time": time.time()}}).encode()
    ts = ts or str(int(time.time())); return body, {"x-webhook-timestamp": ts, "x-webhook-signature": cashfree.hmac_b64("cf_wh", ts.encode() + body), "content-type": "application/json"}

def status(oid):
    with SessionLocal() as db: return db.get(M.Order, oid, populate_existing=True).status


def test_a_tip_is_collected_through_cashfree_once(client, admin, riya, gateway):
    setup(client, admin); adult("usr_riya"); fan = login(client, "u4@demo.vibeloop.app")
    r = client.post("/money/tips", json={"to": "usr_riya", "amount": 5000, "provider": "cashfree"}, headers=fan).json()
    oid = r["orderId"]; assert r["payUrl"].startswith("https://payments-test.cashfree.example/") and r["testMode"] is True and status(oid) == "created"
    body, h = event(oid)
    assert client.post("/webhooks/cashfree", content=body, headers={**h, "x-webhook-signature": "forged"}).status_code == 401 and status(oid) == "created"
    assert client.post("/webhooks/cashfree", content=body, headers=h).status_code == 200 and status(oid) == "created"      # signed, but the gateway says not paid: nothing
    gateway["cf_" + oid] = 5000; body, h = event(oid)
    assert client.post("/webhooks/cashfree", content=body, headers=h).json()["status"] == "paid"
    assert client.post("/webhooks/cashfree", content=body, headers=h).json().get("duplicate") is True
    with SessionLocal() as db: assert db.query(M.Order).filter_by(id=oid, status="paid").count() == 1


def test_an_unclear_gateway_leaves_it_to_the_re_check(client, admin, riya, gateway):
    setup(client, admin); adult("usr_riya"); fan = login(client, "u4@demo.vibeloop.app")
    oid = client.post("/money/tips", json={"to": "usr_riya", "amount": 5000, "provider": "cashfree"}, headers=fan).json()["orderId"]
    gateway["cf_" + oid] = "down"; body, h = event(oid)
    client.post("/webhooks/cashfree", content=body, headers=h); assert status(oid) != "paid"
    gateway["cf_" + oid] = 5000
    from app import pay_orders as PO
    with SessionLocal() as db: PO.check(db, oid, "test"); db.commit()
    assert status(oid) == "paid"


def test_a_short_payment_through_cashfree_never_pays(client, admin, riya, gateway):
    setup(client, admin); adult("usr_riya"); fan = login(client, "u4@demo.vibeloop.app")
    oid = client.post("/money/tips", json={"to": "usr_riya", "amount": 5000, "provider": "cashfree"}, headers=fan).json()["orderId"]
    gateway["cf_" + oid] = 100; body, h = event(oid); client.post("/webhooks/cashfree", content=body, headers=h); assert status(oid) != "paid"
