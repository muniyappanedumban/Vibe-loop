"""The money block of the main dashboard: real rows only, and only for staff who may see finance."""
from app import models as M
from app.db import SessionLocal
from app.money_now import _count
from tests.test_admin_roles import as_role


def test_the_dashboard_counts_plans_and_payments(client, admin, riya):
    def look():
        with SessionLocal() as db: return {**client.get("/admin/overview", headers=admin).json(), "money": _count(db)}      # _count: without the 30 seconds of rest
    before = look(); uid = client.get("/me", headers=riya).json()["id"]
    def order(status, kind="tip", test=False, paid=None):
        return M.Order(user_id=uid, kind=kind, ref_id="x", amount=4900, currency="INR", provider="razorpay", status=status, test_mode=test, at=M.now_ms(), paid_at=paid)
    with SessionLocal() as db:
        db.add_all([order("failed"), order("failed", test=True), order("created"), order("paid", "ad_topup", paid=M.now_ms()), M.Subscription(user_id=uid, plan_id="p", status="active", renews_at=M.now_ms() + 86_400_000, order_id="o"),
                    M.Subscription(user_id=uid, plan_id="p", status="expired", renews_at=1, order_id="o")]); db.commit()
    after = look(); d = lambda k: after["money"][k] - before["money"][k]
    assert (d("plansRunning"), d("plansEnded"), d("paymentsWaiting"), d("paymentsToCheck")) == (1, 1, 1, 0)
    day = lambda x, k: x["periods"]["day"][k]
    assert day(after, "failed") - day(before, "failed") == 1 and day(after, "adsPaise") - day(before, "adsPaise") == 4900


def test_staff_without_finance_see_no_money(client):
    seen = {role: client.get("/admin/overview", headers=as_role(client, role)).json() for role in ("moderator", "finance_admin")}
    assert seen["moderator"]["money"] is None and "failed" not in seen["moderator"]["periods"]["day"]
    assert seen["finance_admin"]["money"]["refundsWaiting"] == 0
