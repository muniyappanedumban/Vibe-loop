import pytest
from sqlalchemy import select, update
from app.db import SessionLocal
from app import models as M
from app import models_ads as A
from app import journal as J
from app import gst
from app.routes_money import mark_paid
from tests.conftest import login

DAY = 86_400_000
PREV = "2026-10"   # a month that has ended
from app.ads_auction import AD_RATE_DEFAULTS
FLOOR = AD_RATE_DEFAULTS["cpmRate"] // 1000  # paise per impression at the floor CPM (pricing spec §7: ₹20 / 1,000)


@pytest.fixture(autouse=True)
def fake_provider(monkeypatch):
    from app.providers import razorpay
    monkeypatch.setattr(razorpay, "create_link", lambda cfg, **k: {"ref": "pl_" + k["order_id"], "url": "https://rzp.example/x"})

def in_prev():
    from app.routes_advertisers import month_range
    s, _, _ = month_range(PREV); return s + 3 * DAY

def setup(c, admin):
    c.put("/admin/money/settings", json={"money": True, "ads": True}, headers=admin)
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
    b = client.put("/business/billing", json={"gstin": "29abcde1234f1z5", "spendLimitMonth": FLOOR}, headers=riya).json()
    assert b["gstin"] == "29ABCDE1234F1Z5" and b["stateCode"] == "29" and b["limitLeft"] == FLOOR
    cp = campaign(client, admin, riya)   # ₹300 CPM bid
    r = impressions(client, cp["id"], 2)
    assert r[0]["counted"] and r[0]["cost"] == FLOOR  # sole bidder pays the floor (the §7 proposed CPM)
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
    assert client.get("/business/billing", headers=riya).json()["wallet"] == -FLOOR  # owed on credit terms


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
    client.put("/admin/gst/settings", json={"enabled": True, "gstin": "33ABCDE1234F1Z5", "stateCode": "33"}, headers=admin)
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


def test_budget_range_is_admin_controlled(client, admin, riya):
    """Owner decision 28 Nov (P-07): advertisers pick their own budget inside the admin's min–max; outside → 400."""
    setup(client, admin); advertiser(client, admin, riya)
    assert client.put("/admin/ads/policy", json={"minBudget": 50000, "maxBudget": 100000}, headers=admin).status_code == 200   # e.g. ₹500–₹1,000
    assert client.put("/admin/ads/policy", json={"maxBudget": 10000}, headers=admin).status_code == 400      # below the minimum
    assert client.put("/admin/ads/policy", json={"maxBudget": "lots"}, headers=admin).status_code == 400
    pid = client.post("/posts", json={"kind": "thought", "text": "range"}, headers=riya).json()["id"]
    now = M.now_ms()
    mk = lambda amt: client.post("/business/campaigns", json={"name": "Range", "postId": pid, "budget": amt, "startAt": now - 1000, "endAt": now + DAY}, headers=riya)
    assert mk(40000).status_code == 400 and mk(100001).status_code == 400
    assert mk(50000).status_code == 200 and mk(75000).status_code == 200 and mk(100000).status_code == 200
    client.put("/admin/ads/policy", json={"maxBudget": None}, headers=admin)
    assert mk(500000).status_code == 200                                                                  # no upper limit set


def test_rates_come_from_price_book_when_present(client, admin):
    """One rate card: owner-approved price-book SKUs win over ads policy; editing them in ads policy is refused."""
    import pytest
    PB = pytest.importorskip("app.price_book")
    if not hasattr(PB, "OWNER_APPROVED"): pytest.skip("price book without the approved rate card")
    from app.routes_advertisers import policy
    with SessionLocal() as db:
        PB.ensure(db); db.commit(); p = policy(db)
    assert p["cpmRate"] == PB.OWNER_APPROVED["ads.cpm_per_1000_valid_impressions"] and p["minBudget"] == PB.OWNER_APPROVED["ads.minimum_campaign_budget"]
    assert client.put("/admin/ads/policy", json={"cpmRate": 15000}, headers=admin).status_code == 409


def test_campaign_inspector_explains_eligibility(client, admin, riya):
    """Enterprise Ads §03: staff see every check that decides whether a campaign serves, and what decided it."""
    setup(client, admin); advertiser(client, admin, riya)
    cp = campaign(client, admin, riya)
    r = client.get(f"/admin/campaigns/{cp['id']}/inspect", headers=admin).json()
    checks = {c["check"]: c for c in r["checks"]}
    assert checks["advertiser verified"]["ok"] and "price" in checks and checks["budget left"]["ok"]
    assert checks["status"]["ok"] and r["eligible"] is True
    r = client.get(f"/admin/campaigns/{cp['id']}/inspect?place=explore", headers=admin).json()
    assert {c["check"]: c for c in r["checks"]}["placement"]["ok"] is False and r["eligible"] is False
    v = client.get(f"/admin/campaigns/{cp['id']}/inspect?uid=u4", headers=admin).json()
    assert any(c["check"] == "FINAL (eligible)" for c in v["checks"])
    assert client.get(f"/admin/campaigns/{cp['id']}/inspect", headers=riya).status_code == 403
    assert client.get("/admin/campaigns/nope/inspect", headers=admin).status_code == 404
