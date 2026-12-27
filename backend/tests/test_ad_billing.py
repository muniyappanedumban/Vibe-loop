import pytest
from sqlalchemy import select, update
from app.db import SessionLocal
from app import models as M
from app import models_ads as A
from app import journal as J
from app import gst
from app.routes_money import mark_paid
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")   # who buys and sells here is an adult; the seed's people have no date

DAY = 86_400_000
PREV = "2026-10"   # a month that has ended


@pytest.fixture(autouse=True)
def fake_provider(monkeypatch):
    from app.providers import razorpay
    monkeypatch.setattr(razorpay, "create_link", lambda cfg, **k: {"ref": "pl_" + k["order_id"], "url": "https://rzp.example/x"})

def in_prev():
    from app.routes_advertisers import month_range
    s, _, _ = month_range(PREV); return s + 3 * DAY

def setup(c, admin):
    c.put("/admin/money/settings", json={"money": True, "ads": True, "reason": "test setup"}, headers=admin)
    c.put("/admin/integrations", json={"razorpay": {"keyId": "rzp_test_x", "keySecret": "s", "webhookSecret": "w"}}, headers=admin)
    c.put("/admin/ads/policy", json={"maxPerUserDay": 50, "maxPerSession": 20}, headers=admin)

def advertiser(c, admin, h, topup=500000):
    a = c.post("/business/account", json={"businessName": "Biz", "email": "a@b.co", "category": "food"}, headers=h).json()
    c.post(f"/admin/advertisers/{a['id']}/verify", json={"status": "verified"}, headers=admin)
    if topup:
        o = c.post("/business/wallet/topup", json={"amount": topup}, headers=h).json()
        db = SessionLocal(); mark_paid(db, o["orderId"], "razorpay"); db.commit(); db.close()
    return a

def campaign(c, admin, h, maxbid=30000, budget=300000):
    pid = c.post("/posts", json={"kind": "thought", "text": "ad"}, headers=h).json()["id"]
    now = M.now_ms()
    cp = c.post("/business/campaigns", json={"name": "Camp", "postId": pid, "budget": budget, "startAt": now - 1000, "endAt": now + 7 * DAY}, headers=h).json()
    c.put(f"/business/campaigns/{cp['id']}/bid", json={"bidType": "cpm", "maxBid": maxbid}, headers=h)
    c.post(f"/business/campaigns/{cp['id']}/submit", headers=h); c.post(f"/admin/campaigns/{cp['id']}/review", json={"action": "approve"}, headers=admin)
    return cp

def impressions(c, cid, n):
    out = []
    for i in range(n):
        v = login(c, f"u{5 + i}@demo.vibeloop.app")
        s = c.get("/ads/slot?place=feed", headers=v).json()["ad"]
        if not s: out.append(None); continue
        out.append(c.post(f"/ads/campaigns/{cid}/event", json={"type": "impression", "token": s["token"]}, headers=v).json())
    return out


def test_billing_profile_gstin_and_spend_limit(client, admin, riya):
    setup(client, admin)
    a = advertiser(client, admin, riya)
    assert client.put("/business/billing", json={"gstin": "BAD"}, headers=riya).status_code == 400
    b = client.put("/business/billing", json={"gstin": "29abcde1234f1z5", "spendLimitMonth": 5}, headers=riya).json()
    assert b["gstin"] == "29ABCDE1234F1Z5" and b["stateCode"] == "29" and b["limitLeft"] == 5
    cp = campaign(client, admin, riya)   # ₹300 CPM bid
    r = impressions(client, cp["id"], 2)
    assert r[0]["counted"] and r[0]["cost"] == 5  # sole bidder pays the floor (₹50 CPM)
    assert r[1] is None  # monthly spend limit reached → not eligible any more (campaign stays active)
    db = SessionLocal(); assert db.get(A.Campaign, cp["id"]).status == "active"; db.close()
    client.put("/business/billing", json={"gstin": "29ABCDE1234F1Z5", "spendLimitMonth": None}, headers=riya)
    assert impressions(client, cp["id"], 2)[1]["counted"]


def test_credit_line_lets_agency_spend_below_zero_with_maker_checker(client, admin, riya):
    setup(client, admin)
    a = advertiser(client, admin, riya, topup=0)
    pid = client.post("/posts", json={"kind": "thought", "text": "ad"}, headers=riya).json()["id"]
    now = M.now_ms()
    cp = client.post("/business/campaigns", json={"name": "Agency", "postId": pid, "budget": 50000, "startAt": now - 1000, "endAt": now + DAY}, headers=riya).json()
    assert client.post(f"/business/campaigns/{cp['id']}/submit", headers=riya).status_code == 402  # no wallet, no credit
    assert client.put(f"/admin/advertisers/{a['id']}/credit", json={"creditLimit": 100000, "reason": "agency terms"}, headers=riya).status_code == 403
    client.put("/admin/approvals/settings", json={"enabled": True}, headers=admin)
    r = client.put(f"/admin/advertisers/{a['id']}/credit", json={"creditLimit": 100000, "termsDays": 30, "reason": "agency terms"}, headers=admin)
    assert r.status_code == 202
    rid = r.json()["request"]["id"]
    assert client.post(f"/admin/approvals/requests/{rid}/approve", json={"note": "x"}, headers=admin).status_code == 403  # not your own
    db = SessionLocal(); u = db.get(M.User, "u3"); u.role = "finance_admin"; db.commit(); email = u.email; db.close()  # a second finance staff member
    other = login(client, email)
    assert client.post(f"/admin/approvals/requests/{rid}/approve", json={"note": "ok"}, headers=other).json()["status"] == "executed"
    b = client.get("/business/billing", headers=riya).json()
    assert b["creditLimit"] == 100000 and b["spendable"] == 100000
    assert client.post(f"/business/campaigns/{cp['id']}/submit", headers=riya).status_code == 200
    client.post(f"/admin/campaigns/{cp['id']}/review", json={"action": "approve"}, headers=admin)
    assert impressions(client, cp["id"], 1)[0]["counted"]
    assert client.get("/business/billing", headers=riya).json()["wallet"] == -5  # owed on credit terms


def test_low_balance_alert_and_recharge_link(client, admin, riya):
    setup(client, admin)
    a = advertiser(client, admin, riya, topup=50000)
    assert client.put("/business/billing", json={"rechargeOn": True, "rechargeBelow": 49990, "rechargeAmount": 100}, headers=riya).status_code == 400  # below min top-up
    client.put("/business/billing", json={"rechargeOn": True, "rechargeBelow": 49999, "rechargeAmount": 50000}, headers=riya)
    cp = campaign(client, admin, riya, budget=50000)
    impressions(client, cp["id"], 2)
    db = SessionLocal()
    n = db.scalars(select(M.Notice).where(M.Notice.user_id == a["ownerId"], M.Notice.title == "Ad balance is low")).all(); db.close()
    assert len(n) == 1  # once a day, not per impression
    r = client.post("/business/billing/recharge", headers=riya).json()
    assert r["orderId"] and r["payUrl"]


def test_monthly_tax_invoice_numbering_journal_and_credit_note(client, admin, riya):
    setup(client, admin)
    client.put("/admin/gst/settings", json={"enabled": True, "gstin": "33ABCDE1234F1Z5", "stateCode": "33", "rateBps": 1800}, headers=admin)
    a = advertiser(client, admin, riya)
    client.put("/business/billing", json={"gstin": "29ABCDE1234F1Z5"}, headers=riya)
    client.put("/admin/ads/policy", json={"floorCpm": 1180000}, headers=admin)  # sole bidder pays the floor: ₹11.80 per impression
    cp = campaign(client, admin, riya, maxbid=1500000)
    assert all(x["cost"] == 1180 for x in impressions(client, cp["id"], 2))
    db = SessionLocal()
    db.execute(update(A.AdWalletEntry).where(A.AdWalletEntry.advertiser_id == a["id"], A.AdWalletEntry.kind == "spend").values(at=in_prev()))
    db.commit()
    spent = -sum(e.amount for e in db.scalars(select(A.AdWalletEntry).where(A.AdWalletEntry.advertiser_id == a["id"], A.AdWalletEntry.kind == "spend")))
    db.close()
    assert spent > 0
    assert client.post("/admin/ads/invoices/run?month=2999-01", headers=admin).status_code == 400  # not ended
    r = client.post(f"/admin/ads/invoices/run?month={PREV}", headers=admin).json()
    inv = r["issued"][0]
    taxable, tax = gst.split_inclusive(spent, 1800)
    assert inv["kind"] == "invoice" and inv["number"].startswith("VL/2026-27/A/") and inv["gross"] == spent
    assert inv["igst"] == tax and inv["cgst"] == 0 and inv["taxable"] == taxable and inv["placeOfSupply"] == "29" and inv["taxInvoice"]
    assert client.post(f"/admin/ads/invoices/run?month={PREV}", headers=admin).json()["issued"] == []  # idempotent
    full = client.get(f"/business/invoices/{inv['id']}", headers=riya).json()
    assert full["seller"]["gstin"] == "33ABCDE1234F1Z5" and full["buyer"]["gstin"] == "29ABCDE1234F1Z5" and full["sac"] == "998365"
    assert client.get(f"/business/invoices/{inv['id']}", headers=login(client, "u4@demo.vibeloop.app")).status_code in (403, 404)
    db = SessionLocal()
    b = J.balances(db, include_test=True)
    assert b["tax_payable"] == -tax and b["revenue_ads"] == -(spent - tax) and J.trial_balance(db, include_test=True)["balanced"]
    db.close()
    # a refund of last month's spend booked this month → next month gets a credit note
    rr = client.post(f"/admin/campaigns/{cp['id']}/refund", json={"amount": spent, "reason": "invalid traffic", "idempotencyKey": "rf-invalid-1"}, headers=admin)
    assert rr.status_code == 200
    db = SessionLocal(); A_ = A.AdWalletEntry
    from app.routes_advertisers import month_range
    s2, _, _ = month_range("2026-11")  # pretend the refund landed in the following (ended) month
    db.execute(update(A_).where(A_.advertiser_id == a["id"], A_.kind == "refund").values(at=s2 + DAY)); db.commit(); db.close()
    from app.routes_ad_billing import issue
    db = SessionLocal(); adv = db.get(A.Advertiser, a["id"]); cn = issue(db, adv, "2026-11", "test"); db.commit()
    assert cn.kind == "credit_note" and cn.number.startswith("VL/2026-27/C/") and cn.igst == tax
    b = J.balances(db, include_test=True)
    assert b.get("tax_payable", 0) == 0 and J.trial_balance(db, include_test=True)["balanced"]
    db.close()


def test_months_are_indias_and_nothing_is_billed_twice():
    """Invoices made before the change cover UTC months: the next one starts where they stop."""
    from app.routes_ad_billing import AdInvoice, _span
    from app.routes_advertisers import month_range
    H = 3_600_000; jan, feb, _ = month_range("2031-01"); assert jan == 1924972200000      # 1 January 2031, 00:00 in India
    with SessionLocal() as db:
        if r := db.get(M.KV, ("money", "adUtcMonths")): db.delete(r); db.flush()
        db.execute(AdInvoice.__table__.delete()); assert _span(db, "2031-01") == (jan, feb)
        db.get(M.KV, ("money", "adUtcMonths")).value = {"last": "2031-01"}; db.flush()
        old, nxt = _span(db, "2031-01"), _span(db, "2031-02")
        assert old == (jan + 5.5 * H, feb + 5.5 * H) and nxt[0] == old[1] and _span(db, "2031-03")[0] == nxt[1]
        db.rollback()
