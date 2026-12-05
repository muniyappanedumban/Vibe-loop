"""L282 / L1499: churn and ARPU for staff, counts only; test payments never count."""
from app import models as M
from app.activity import ActiveDay
from app.db import SessionLocal
import datetime as dt


def test_churn_counts_who_stopped_and_arpu_counts_only_real_payments(client, admin, riya):
    assert client.get("/admin/pulse/churn", headers=riya).status_code == 403
    ist = dt.timezone(dt.timedelta(hours=5, minutes=30)); d = lambda n: (dt.datetime.now(ist) - dt.timedelta(days=n)).strftime("%Y-%m-%d")  # noqa: E731
    with SessionLocal() as db:
        for uid, n in (("u1", 40), ("u2", 40), ("u2", 3)): db.merge(ActiveDay(user_id=uid, day=d(n)))
        db.add(M.Order(id="ord_gm1", user_id="u2", kind="tip", ref_id="x", amount=50_000, provider="razorpay", status="paid", test_mode=True, paid_at=M.now_ms()))
        db.commit()
    c = client.get("/admin/pulse/churn?window=30", headers=admin).json()
    assert c["churned"] >= 1 and c["activeBefore"] >= 2 and 0 < c["churnRate"] <= 1 and c["winBackGroup"] >= 1 and "u1" not in str(c)
    a = client.get("/admin/pulse/arpu?months=1", headers=admin).json()
    assert a["months"][0]["revenuePaise"] == 0      # a test-mode payment never counts as revenue
