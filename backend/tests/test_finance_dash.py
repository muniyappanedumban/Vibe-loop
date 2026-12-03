import pytest
from app.db import SessionLocal
from app import models as M
from app import journal as J
from app.routes_money import mark_paid
from app.routes_finance_dash import month_start, next_month
from tests.conftest import login


@pytest.fixture(autouse=True)
def fake_provider(monkeypatch):
    from app.providers import razorpay
    monkeypatch.setattr(razorpay, "create_link", lambda cfg, **k: {"ref": "pl_" + k["order_id"], "url": "https://rzp.example/x"})

def this_month():
    import datetime as dt
    return (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=5, minutes=30)).strftime("%Y-%m")      # India's month

def paid(db, **kw):
    o = M.Order(currency="INR", provider="razorpay", note="", status="created", test_mode=False, **kw); db.add(o); db.commit()
    mark_paid(db, o.id, "razorpay"); db.commit(); return o


def test_overview_billings_recognised_deferred_and_settlement(client, admin):
    client.put("/admin/money/settings", json={"money": True, "tips": True, "ads": True, "platformFees": True, "feePercent": 20, "reason": "test setup"}, headers=admin)
    db = SessionLocal()
    paid(db, user_id="u1", creator_id="u2", kind="tip", ref_id="u2", amount=100000)                  # ₹1000 tip: ₹200 commission
    from app import models_ads as A
    adv = A.Advertiser(owner_id="u3", business_name="B", email="a@b.co", category="food", status="verified"); db.add(adv); db.commit()
    paid(db, user_id="u3", creator_id=None, kind="ad_topup", ref_id=adv.id, amount=50000)              # prepaid: deferred, not revenue
    db.close()
    m = this_month()
    r = client.get(f"/admin/finance/position?from={m}&to={m}", headers=admin).json()
    p, e = r["period"], r["atEnd"]
    assert p["billings"] == 150000 and p["refunds"] == 0 and p["settled"] == 0
    assert p["recognised"]["commission"] == 20000 and p["recognised"]["ads"] == 0 and p["recognised"]["total"] == 20000
    assert e["inClearing"] == 150000 and e["creatorPayable"] == 80000 and e["deferred"]["adWallets"] == 50000 and e["receivable"] == 0
    assert r["trialBalanced"] and len(r["months"]) == 1
    s = client.post("/admin/finance/settlements", json={"amount": 120000, "provider": "razorpay", "reference": "setl_001"}, headers=admin).json()
    assert s["inClearing"] == 30000
    assert client.post("/admin/finance/settlements", json={"amount": 120000, "provider": "razorpay", "reference": "setl_001"}, headers=admin).json()["duplicate"]
    assert client.post("/admin/finance/settlements", json={"amount": 999999, "provider": "razorpay", "reference": "setl_002"}, headers=admin).status_code == 400
    r = client.get(f"/admin/finance/position?from={m}&to={m}", headers=admin).json()
    assert r["period"]["settled"] == 120000 and r["atEnd"]["inClearing"] == 30000 and r["atEnd"]["bank"] == 120000 and r["trialBalanced"]
    assert client.get(f"/admin/finance/position?from={m}&to={m}", headers=login(client, "u5@demo.vibeloop.app")).status_code == 403


def test_test_mode_excluded_and_deferred_subscription_estimate(client, admin):
    db = SessionLocal()
    o = M.Order(user_id="u4", creator_id=None, kind="subscription", ref_id="plus", amount=30000, currency="INR", provider="razorpay", note="",
                status="paid", test_mode=False, paid_at=M.now_ms() - 10 * 86_400_000)
    db.add(o); db.flush()
    db.add(M.Subscription(user_id="u4", plan_id="plus", status="active", renews_at=o.paid_at + 30 * 86_400_000, order_id=o.id)); db.flush()
    J.on_platform_sale(db, o, "subscription"); db.commit()
    from app import deferral; deferral.release_due(db)  # LS-5: 10 of 30 days earned
    t = M.Order(user_id="u4", creator_id=None, kind="subscription", ref_id="plus", amount=99900, currency="INR", provider="razorpay", note="", status="paid", test_mode=True)
    db.add(t); db.flush(); J.on_platform_sale(db, t, "subscription"); db.commit(); db.close()
    m = this_month()
    r = client.get(f"/admin/finance/position?from={m}&to={m}", headers=admin).json()
    assert r["period"]["billings"] == 30000  # only the real sale; test-mode sale hidden
    assert 19000 <= r["atEnd"]["deferred"]["subscriptions"] <= 20100  # ~20 of 30 days left of ₹300
    assert client.get(f"/admin/finance/position?from={m}&to={m}&includeTest=true", headers=admin).json()["period"]["billings"] == 129900
    assert client.get("/admin/finance/position?from=2026-05&to=2026-01", headers=admin).status_code == 400
    assert next_month("2026-12") == "2027-01" and month_start("2026-01") < month_start("2026-02")


def test_settlement_books_gateway_fees_and_input_gst(client, admin):
    client.put("/admin/money/settings", json={"money": True, "tips": True, "platformFees": True, "feePercent": 20}, headers=admin)
    db = SessionLocal(); paid(db, user_id="u1", creator_id="u2", kind="tip", ref_id="u2", amount=100000); db.close()
    url = "/admin/finance/settlements"
    assert client.post(url, json={"amount": 1000, "fees": 900, "feeTax": 200, "provider": "razorpay", "reference": "setl_bad"}, headers=admin).status_code == 400
    s = client.post(url, json={"amount": 100000, "fees": 2000, "feeTax": 360, "provider": "razorpay", "reference": "setl_fee1"}, headers=admin).json()
    assert s["toBank"] == 97640 and s["inClearing"] == 0
    m = this_month()
    r = client.get(f"/admin/finance/position?from={m}&to={m}", headers=admin).json()
    p, e = r["period"], r["atEnd"]
    assert p["gatewayFees"] == 2000 and p["gatewayFeeTax"] == 360 and p["effectiveMdrBps"] == 200 and p["settled"] == 97640
    assert p["recognisedAfterFees"] == 20000 - 2000
    assert e["bank"] == 97640 and e["gstInputCredit"] == 360 and e["inClearing"] == 0 and r["trialBalanced"]


def test_what_is_never_income(client, admin):
    """Ad wallet money, a creator's share, GST, an agency's credit and test payments."""
    m = this_month(); see = lambda: client.get(f"/admin/finance/position?from={m}&to={m}", headers=admin).json()["period"]["recognised"]["total"]  # noqa: E731
    was = see()
    with SessionLocal() as db:
        J.post(db, "ad_topup", [("gateway_clearing", None, 500), ("advertiser_wallet", "adv_income", -500)], idem="inc:topup")
        J.post(db, "adjustment", [("adjustments_expense", None, 700), ("advertiser_wallet", "adv_income", -700)], idem="inc:credit")
        J.post(db, "platform_sale", [("gateway_clearing", None, 118), ("tax_payable", None, -18), ("creator_payable", "u2", -100)], idem="inc:gst")
        J.post(db, "sale", [("gateway_clearing", None, 900), ("revenue_commission", None, -900)], idem="inc:test", test_mode=True); db.commit()
    assert see() == was

def test_india_months():
    import datetime as dt
    assert month_start("2026-04") == int(dt.datetime(2026, 3, 31, 18, 30, tzinfo=dt.timezone.utc).timestamp() * 1000)
