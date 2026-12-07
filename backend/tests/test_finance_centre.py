# Financial control centre: revenue, commissions, refunds, settlements and creator liabilities in one call.
from app import models as M, models_recon as R
from app.db import SessionLocal
from tests.test_admin_roles import as_role
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # adults' features; the seed's people have no date

def seed_money():
    db = SessionLocal(); t = M.now_ms()
    db.add_all([
        M.Order(id="ord_tip1", user_id="u1", kind="tip", ref_id="usr_riya", creator_id="usr_riya", amount=10000, provider="razorpay", status="paid", fee=800, test_mode=False, paid_at=t),
        M.Order(id="ord_shop1", user_id="u2", kind="product", ref_id="prd1", creator_id="usr_riya", amount=50000, provider="cashfree", status="paid", fee=4000, test_mode=False, paid_at=t),
        M.Order(id="ord_plan1", user_id="u3", kind="subscription", ref_id="plan_pro", creator_id=None, amount=19900, provider="razorpay", status="paid", fee=0, test_mode=False, paid_at=t),
        M.Order(id="ord_test", user_id="u3", kind="tip", ref_id="usr_riya", creator_id="usr_riya", amount=99999, provider="razorpay", status="paid", fee=0, test_mode=True, paid_at=t),
        R.Refund(id="rfd_1", order_id="ord_shop1", amount=25000, status="processed", requested_by="x"),
        R.Refund(id="rfd_2", order_id="ord_tip1", amount=1000, status="requested", requested_by="x"),
        M.Payout(id="po_1", creator_id="usr_riya", amount=100.0, status="approved", token_id="t"),
        M.Payout(id="po_2", creator_id="usr_riya", amount=50.0, status="pending_review", token_id="t"),
        R.ReconRun(id="rec_s1", by="fin", kind="settlement", summary={"provider": "razorpay", "rows": 2, "matched": 2, "issues": 0, "errors": 0}, issues=[]),
    ]); db.commit(); db.close()

def test_finance_overview_numbers(client, admin):
    from sqlalchemy import select
    db = SessionLocal(); base = {st: round(sum(p.amount for p in db.scalars(select(M.Payout).where(M.Payout.creator_id == "usr_riya")) if (p.status == "pending_review") == (st == "pending")) * 100)
                                 for st in ("pending", "paid")}; base["paid"] -= round(sum(p.amount for p in db.scalars(select(M.Payout).where(M.Payout.creator_id == "usr_riya", M.Payout.status == "rejected"))) * 100); db.close()
    seed_money()
    r = client.get("/admin/finance/overview", headers=admin); assert r.status_code == 200, r.text
    d = r.json()
    assert d["revenue"]["gross"] == 79900 and d["revenue"]["paidOrders"] == 3          # test-mode order excluded
    assert d["revenue"]["net"] == 79900 - 25000
    assert d["revenue"]["platform"] == 800 + 4000 + 19900                              # fees + platform plan
    assert d["commissions"]["fees"] == 4800 and d["refunds"]["processed"]["amount"] == 25000 and d["refunds"]["requested"]["count"] == 1
    assert d["settlements"]["providers"]["razorpay"]["matched"] == 2 and d["settlements"]["providers"]["cashfree"] is None
    riya = next(x for x in d["liabilities"]["top"] if x["creatorId"] == "usr_riya")
    # share: tip 9200 + shop (46000 − half refunded 23000) = 32200; paid out ₹100, pending ₹50
    assert riya["earned"] == 32200 and riya["paidOut"] == base["paid"] + 10000 and riya["pendingPayout"] == base["pending"] + 5000   # seed payouts are pre-existing
    assert riya["owed"] == 32200 - riya["paidOut"] - riya["pendingPayout"]

def test_started_payments_and_gst_are_shown_apart(client, admin):
    from app import journal as J
    see = lambda: client.get("/admin/finance/overview", headers=admin).json()["revenue"]  # noqa: E731
    was = see()
    with SessionLocal() as db:
        db.add(M.Order(user_id="u1", kind="tip", ref_id="usr_riya", creator_id="usr_riya", amount=700, provider="razorpay", status="created", test_mode=False))
        J.post(db, "platform_sale", [("gateway_clearing", None, 18), ("tax_payable", None, -18)], idem="fc:gst"); db.commit()
    now = see(); assert now["pending"]["amount"] - was["pending"]["amount"] == 700 and now["tax"] - was["tax"] == 18 and now["gross"] == was["gross"] and now["platform"] == was["platform"]

def test_finance_overview_needs_finance(client):
    assert client.get("/admin/finance/overview", headers=as_role(client, "moderator")).status_code == 403
    assert client.get("/admin/finance/overview", headers=as_role(client, "finance_admin")).status_code == 200
