from app.db import SessionLocal
from app import models as M

def test_monthly_real_orders_only(client, admin, riya):
    db = SessionLocal(); now = M.now_ms()
    db.add_all([M.Order(user_id="usr_riya", kind="tip", ref_id="x", amount=50000, fee=4000, provider="razorpay", status="paid", test_mode=False, paid_at=now),
                M.Order(user_id="usr_riya", kind="tip", ref_id="y", amount=9900, provider="razorpay", status="paid", test_mode=True, paid_at=now),
                M.Order(user_id="usr_riya", kind="tip", ref_id="z", amount=77700, provider="razorpay", status="created", test_mode=False)]); db.commit(); db.close()
    r = client.get("/admin/revenue/monthly?months=3", headers=admin).json()
    cur = r["months"][-1]; assert r["currency"] == "INR" and len(r["months"]) == 3
    assert cur["gross"] >= 50000 and cur["fees"] >= 4000 and cur["testGross"] >= 9900
    assert client.get("/admin/revenue/monthly", headers=riya).status_code == 403
