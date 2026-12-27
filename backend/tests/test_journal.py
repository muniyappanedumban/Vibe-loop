import pytest
from app.db import SessionLocal
from app import models as M
from app import journal as J
from app.routes_money import mark_paid
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")   # who buys and sells here is an adult; the seed's people have no date


def money(c, admin):
    verified_kyc()
    c.put("/admin/money/settings", json={"money": True, "tips": True, "subscriptions": True, "ads": True, "platformFees": True, "feePercent": 8.0, "holdDays": 0, "reason": "test setup"}, headers=admin)

def paid(kind="tip", creator="usr_riya", amount=10000, ref="x", test_mode=False):
    db = SessionLocal(); o = M.Order(id=M.nid("ord"), user_id="u4", kind=kind, ref_id=ref, creator_id=creator, amount=amount, provider="razorpay", test_mode=test_mode)
    db.add(o); db.commit(); mark_paid(db, o.id, "razorpay"); db.commit(); oid = o.id; db.close(); return oid

def tb(c, admin, test=False): return c.get(f"/admin/journal/trial-balance?includeTest={str(test).lower()}", headers=admin).json()
def bal(c, admin, test=False): return {r["account"]: r["balance"] for r in tb(c, admin, test)["rows"]}


def test_post_rejects_unbalanced_and_bad_accounts(client):
    db = SessionLocal()
    with pytest.raises(J.Unbalanced): J.post(db, "x", [("bank", None, 100), ("revenue_ads", None, -99)], idem="t1")
    with pytest.raises(ValueError): J.post(db, "x", [("nope", None, 1), ("bank", None, -1)], idem="t2")
    with pytest.raises(ValueError): J.post(db, "x", [("creator_payable", None, 1), ("bank", None, -1)], idem="t3")  # needs a party
    assert J.post(db, "x", [("bank", None, 5), ("revenue_ads", None, -5)], idem="t4") is not None
    assert J.post(db, "x", [("bank", None, 5), ("revenue_ads", None, -5)], idem="t4") is None  # idempotent
    db.rollback(); db.close()


def test_sale_refund_adjustment_payout_flow_balances(client, admin, riya):
    money(client, admin)
    oid = paid(amount=10000)  # 8% fallback fee → creator 9200, platform 800
    b = bal(client, admin)
    assert b == {"gateway_clearing": 10000, "creator_payable": -9200, "revenue_commission": -800}
    r = client.post("/admin/money/refunds", json={"orderId": oid, "amount": 5000}, headers=admin).json()
    client.put(f"/admin/money/refunds/{r['id']}", json={"status": "processed", "providerRef": "rf"}, headers=admin)
    page = client.get("/admin/money/refunds?limit=1", headers=admin).json(); assert len(page) == 1 and page[0]["id"] == r["id"]      # newest first, a page at a time
    assert r["id"] not in {x["id"] for x in client.get(f"/admin/money/refunds?before={r['at']}", headers=admin).json()} and client.get("/admin/money/refunds?before=0", headers=admin).status_code == 422
    b = bal(client, admin)
    assert b["gateway_clearing"] == 5000 and b["creator_payable"] == -4600 and b["revenue_commission"] == -400
    client.post("/admin/ledger/adjustments", json={"creatorId": "usr_riya", "amount": 1000, "reason": "goodwill", "idempotencyKey": "jr-adj-0001"}, headers=admin)
    t = client.post("/approvals", headers=riya, json={"action": "payout", "payload": "50"}).json()["token"]
    client.put("/admin/money/settings", json={"minPayout": 1000}, headers=admin)
    p = client.post("/payouts", headers=riya, json={"amount": 50, "approvalToken": t}).json()
    assert bal(client, admin).get("bank", 0) == 0  # a request moves no money
    at = client.post("/admin/approvals", headers=admin, json={"action": "payout", "payload": f"decide:{p['id']}:approved"}).json()["token"]
    client.post(f"/admin/payouts/{p['id']}/decide", headers=admin, json={"decision": "approved", "approvalToken": at})
    client.post(f"/admin/payouts/{p['id']}/paid", headers=admin, json={"reference": "UTR1"})
    b = bal(client, admin)
    assert b["bank"] == -5000 and b["creator_payable"] == -4600 - 1000 + 5000 and b["adjustments_expense"] == 1000
    t2 = tb(client, admin)
    assert t2["balanced"] and t2["totalDebit"] == t2["totalCredit"]
    assert client.get("/admin/journal/integrity", headers=admin).json() == {"ok": True, "issues": []}
    client.post(f"/admin/payouts/{p['id']}/failed", headers=admin, json={"reason": "bounced"})
    assert bal(client, admin)["bank"] == 0


def test_platform_sale_test_mode_and_reversal(client, admin, riya):
    money(client, admin)
    paid(kind="subscription", creator=None, amount=9900, ref="plan_backstage", test_mode=True)
    assert bal(client, admin) == {}  # test-mode payments are excluded unless asked
    assert bal(client, admin, test=True)["deferred_revenue"] == -9900  # LS-5
    e = client.get("/admin/journal?kind=platform_sale", headers=admin).json()["items"][0]
    assert e["lines"][0]["debit"] == 9900 and e["testMode"] is True
    assert client.post(f"/admin/journal/{e['id']}/reverse", json={"reason": "x"}, headers=admin).status_code == 422
    assert client.post(f"/admin/journal/{e['id']}/reverse", json={"reason": "duplicate booking"}, headers=riya).status_code == 403
    rv = client.post(f"/admin/journal/{e['id']}/reverse", json={"reason": "duplicate booking"}, headers=admin).json()
    assert rv["reversesId"] == e["id"] and bal(client, admin, test=True).get("deferred_revenue", 0) == 0
    assert client.post(f"/admin/journal/{e['id']}/reverse", json={"reason": "again please"}, headers=admin).status_code == 409
    assert client.post(f"/admin/journal/{rv['id']}/reverse", json={"reason": "undo the undo"}, headers=admin).status_code == 409


def test_ads_wallet_is_liability_until_spent(client, admin, riya, monkeypatch):
    from app.providers import razorpay
    monkeypatch.setattr(razorpay, "create_link", lambda cfg, **k: {"ref": "pl_" + k["order_id"], "url": "https://rzp.example/x"})
    money(client, admin)
    client.put("/admin/integrations", json={"razorpay": {"keyId": "rzp_test_x", "keySecret": "s", "webhookSecret": "w"}}, headers=admin)
    a = client.post("/business/account", json={"businessName": "Chai Co", "email": "a@b.co", "category": "food"}, headers=riya).json()
    client.post(f"/admin/advertisers/{a['id']}/verify", json={"status": "verified"}, headers=admin)
    o = client.post("/business/wallet/topup", json={"amount": 100000}, headers=riya).json()
    db = SessionLocal(); x = db.get(M.Order, o["orderId"]); x.test_mode = False; db.commit(); mark_paid(db, o["orderId"], "razorpay"); db.commit(); db.close()
    b = bal(client, admin)
    assert b == {"gateway_clearing": 100000, "advertiser_wallet": -100000}  # no revenue at top-up
    pid = client.post("/posts", json={"kind": "thought", "text": "ad"}, headers=riya).json()["id"]
    now = M.now_ms()
    c = client.post("/business/campaigns", json={"name": "Chai", "postId": pid, "budget": 60000, "startAt": now - 1000, "endAt": now + 86_400_000}, headers=riya).json()
    client.post(f"/business/campaigns/{c['id']}/submit", headers=riya); client.post(f"/admin/campaigns/{c['id']}/review", json={"action": "approve"}, headers=admin)
    viewer = login(client, "u4@demo.vibeloop.app")
    tok = client.get("/ads/slot?place=feed", headers=viewer).json()["ad"]["token"]
    p = client.post(f"/ads/campaigns/{c['id']}/event", json={"type": "impression", "token": tok}, headers=viewer).json()["cost"]
    b = bal(client, admin)
    assert p > 0 and b["revenue_ads"] == -p and b["advertiser_wallet"] == -100000 + p
    client.post(f"/admin/campaigns/{c['id']}/refund", json={"amount": p, "reason": "invalid", "idempotencyKey": "jr-adrf-01"}, headers=admin)
    assert bal(client, admin).get("revenue_ads", 0) == 0 and tb(client, admin)["balanced"]


def test_backfill_is_idempotent(client, admin):
    money(client, admin)
    paid(amount=2000)
    db = SessionLocal(); db.query(J.JournalLine).delete(); db.query(J.JournalEntry).delete(); db.commit(); db.close()
    assert bal(client, admin) == {}
    r1 = client.post("/admin/journal/backfill", headers=admin).json()
    assert r1["sales"] == 1
    assert client.post("/admin/journal/backfill", headers=admin).json()["sales"] == 0
    assert bal(client, admin)["creator_payable"] == -1840 and client.get("/admin/journal/integrity", headers=admin).json()["ok"]


def verified_kyc(uid="usr_riya"):
    """Payout requests need verified KYC (money/kyc.required)."""
    from app.payouts import CreatorKyc
    from app import crypto_store as C
    db = SessionLocal(); db.merge(CreatorKyc(creator_id=uid, legal_name="Test Creator", pan_enc=C.encrypt("ABCDE1234F"), vpa_enc=C.encrypt("test@upi"), status="verified")); db.commit(); db.close()
