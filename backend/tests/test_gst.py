import pytest
from sqlalchemy import select
from app.db import SessionLocal
from app import models as M
from app import gst
from app import journal as J
from app.routes_money import mark_paid
from tests.conftest import login

GSTIN_TN = "33ABCDE1234F1Z5"


@pytest.fixture(autouse=True)
def fake_provider(monkeypatch):
    from app.providers import razorpay
    monkeypatch.setattr(razorpay, "create_link", lambda cfg, **k: {"ref": "pl_" + k["order_id"], "url": "https://rzp.example/x"})

def money_on(c, admin):
    c.put("/admin/money/settings", json={"money": True, "tips": True, "platformFees": True, "feePercent": 20}, headers=admin)
    c.put("/admin/integrations", json={"razorpay": {"keyId": "rzp_test_x", "keySecret": "s", "webhookSecret": "w"}}, headers=admin)

def gst_on(c, admin, **kw):
    r = c.put("/admin/gst/settings", json={"enabled": True, "gstin": GSTIN_TN, "stateCode": "33", "rateBps": 1800, **kw}, headers=admin)
    assert r.status_code == 200, r.text
    return r.json()


def test_split_inclusive_and_fy():
    assert gst.split_inclusive(11800, 1800) == (10000, 1800)
    t, x = gst.split_inclusive(100, 1800); assert t + x == 100 and x == 15  # 15.25 → 15
    assert gst.split_inclusive(0, 1800) == (0, 0)
    assert gst.fy_of(1711929600000) == "2024-25"   # 2024-04-01
    assert gst.fy_of(1711843200000) == "2023-24"   # 2024-03-31
    assert gst.valid_gstin(GSTIN_TN) and not gst.valid_gstin("33ABCDE1234F1X5") and not gst.valid_gstin("")


def test_settings_validation_and_off_by_default(client, admin):
    assert client.get("/admin/gst/settings", headers=admin).json()["on"] is False
    assert client.put("/admin/gst/settings", json={"enabled": True, "gstin": "nope"}, headers=admin).status_code == 400
    assert client.put("/admin/gst/settings", json={"enabled": True, "gstin": GSTIN_TN, "stateCode": "29"}, headers=admin).status_code == 400
    assert gst_on(client, admin)["on"] is True


def test_creator_sale_commission_taxed_and_refund_credit_note(client, admin, riya):
    money_on(client, admin); gst_on(client, admin)
    db = SessionLocal()
    # tip of ₹1000 to creator u2 (Karnataka) → 20% commission ₹200 incl. GST → IGST (inter-state)
    cr = db.get(M.User, "u2"); cr.profile = {**(cr.profile or {}), "state": "Karnataka"}
    o = M.Order(user_id="u1", creator_id="u2", kind="tip", ref_id="u2", amount=100000, currency="INR", provider="razorpay", note="", status="created")
    db.add(o); db.commit(); oid = o.id
    mark_paid(db, oid, "razorpay"); db.commit()
    snap = db.scalar(select(gst.TaxSnapshot).where(gst.TaxSnapshot.ref == f"sale:{oid}"))
    assert snap.source == "commission" and snap.gross == 20000 and snap.igst == 3051 and snap.cgst == 0 and snap.place_of_supply == "29"
    b = J.balances(db, include_test=True)
    assert b["tax_payable"] == -3051 and b["revenue_commission"] == -(20000 - 3051) and b["creator_payable"] == -80000
    assert J.trial_balance(db, include_test=True)["balanced"]
    # refund half → credit note takes back half the tax at the original rate/place
    o = db.get(M.Order, oid)
    from app import ledger as L
    L.record_refund(db, o, "rf_half", 50000); db.commit()
    cn = db.scalar(select(gst.TaxSnapshot).where(gst.TaxSnapshot.ref == "refund:rf_half"))
    assert cn.source == "refund" and cn.gross == -10000 and cn.igst == -1525 and cn.place_of_supply == "29"
    assert J.balances(db, include_test=True)["tax_payable"] == -(3051 - 1525)
    assert J.trial_balance(db, include_test=True)["balanced"]
    db.close()


def test_subscription_intra_state_cgst_sgst_and_report(client, admin):
    money_on(client, admin); gst_on(client, admin)
    db = SessionLocal()
    u = db.get(M.User, "u3"); u.profile = {**(u.profile or {}), "state": "TN"}
    o = M.Order(user_id="u3", creator_id=None, kind="subscription", ref_id="plus", amount=11800, currency="INR", provider="razorpay", note="", status="created")
    db.add(o); db.commit(); oid = o.id
    J.on_platform_sale(db, db.get(M.Order, oid), "subscription"); db.commit()
    s = db.scalar(select(gst.TaxSnapshot).where(gst.TaxSnapshot.ref == f"sale:{oid}"))
    assert (s.source, s.taxable, s.cgst, s.sgst, s.igst) == ("subscription", 10000, 900, 900, 0)
    assert J.balances(db, include_test=True)["deferred_revenue"] == -10000  # LS-5: net of GST, earned over the period
    db.close()
    import time; m = time.strftime('%Y-%m', time.gmtime(time.time() + 19_800))      # India's month
    r = client.get(f"/admin/gst/report?from={m}&to={m}&includeTest=true", headers=admin).json()
    assert r["bySource"]["subscription"]["cgst"] == 900 and r["byPlaceOfSupply"]["33"]["count"] >= 1
    csv = client.get(f"/admin/gst/report.csv?from={m}&to={m}&includeTest=true", headers=admin)
    assert csv.status_code == 200 and "subscription" in csv.text and "9.00" in csv.text
    assert client.get(f"/admin/gst/report?from={m}&to={m}", headers=login(client, "u5@demo.vibeloop.app")).status_code == 403


def test_months_and_dates_are_indias(client, admin):
    """1 February 2025, 00:30 in India is still 31 January in UTC: it belongs to February."""
    db = SessionLocal(); at = 1738350000000
    db.add(gst.TaxSnapshot(source="subscription", ref="sale:ist", party_id="u3", place_of_supply="33", gross=11800, taxable=10000, rate_bps=1800, cgst=900, sgst=900, igst=0, test_mode=False, at=at)); db.commit(); db.close()
    n = lambda m: client.get(f"/admin/gst/report?from={m}&to={m}", headers=admin).json()["totals"]["count"]
    assert (n("2025-01"), n("2025-02")) == (0, 1)
    assert "2025-02-01,,subscription,,sale:ist" in client.get("/admin/gst/report.csv?from=2025-02&to=2025-02", headers=admin).text


def test_gst_off_changes_nothing(client, admin):
    money_on(client, admin)
    db = SessionLocal()
    o = M.Order(user_id="u3", creator_id=None, kind="subscription", ref_id="plus", amount=11800, currency="INR", provider="razorpay", note="", status="created")
    db.add(o); db.commit()
    J.on_platform_sale(db, o, "subscription"); db.commit()
    assert db.scalar(select(gst.TaxSnapshot.id)) is None
    b = J.balances(db, include_test=True)
    assert b["deferred_revenue"] == -11800 and "tax_payable" not in b
    db.close()


def test_tax_settings_go_through_maker_checker(client, admin):
    client.put("/admin/approvals/settings", json={"enabled": True}, headers=admin)
    r = client.put("/admin/gst/settings", json={"enabled": True, "gstin": GSTIN_TN, "stateCode": "33", "rateBps": 1800}, headers=admin)
    assert r.status_code == 202 and r.json()["approvalRequired"]
    assert client.get("/admin/gst/settings", headers=admin).json()["on"] is False


def test_csv_has_invoice_no_sac_and_no_formulas(client, admin):
    """Launch gap: the CSV carries the invoice number and SAC, and a text cell never runs as a spreadsheet formula."""
    db = SessionLocal(); at = 1740800000000      # March 2025
    db.add(gst.TaxSnapshot(source="ad_spend", ref="=HYPERLINK(1)", party_id="@x", place_of_supply="33", gross=-11800, taxable=-10000, rate_bps=1800, cgst=-900, sgst=-900, igst=0, test_mode=False, at=at))
    db.add(M.KV(ns="gstno", key="=HYPERLINK(1)", value={"no": "INV/24-25/7"})); db.commit(); db.close()
    t = client.get("/admin/gst/report.csv?from=2025-03&to=2025-03", headers=admin).text
    assert t.splitlines()[0].startswith("date,invoice_no,source,sac,ref")
    assert ",INV/24-25/7,ad_spend,998365,'=HYPERLINK(1),'@x," in t and ",-118.00,-100.00," in t
