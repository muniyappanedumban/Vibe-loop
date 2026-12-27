from app.db import SessionLocal
from app import models as M
from app import journal as J
from app import deferral as DF
from app import ledger as L

DAY = 86_400_000


def sub_order(db, amount=30000, days=30, paid_ago_days=0, test_mode=False):
    paid = M.now_ms() - paid_ago_days * DAY
    o = M.Order(user_id="u4", creator_id=None, kind="subscription", ref_id="plus", amount=amount, currency="INR", provider="razorpay", note="",
                status="paid", test_mode=test_mode, paid_at=paid)
    db.add(o); db.flush()
    db.add(M.Subscription(user_id="u4", plan_id="plus", status="active", renews_at=paid + days * DAY, order_id=o.id)); db.flush()
    L.record_paid_order(db, o); db.commit()  # ledger + journal, as the webhook does
    return o


def test_sale_goes_to_deferred_and_releases_straight_line(client):
    db = SessionLocal()
    o = sub_order(db, 30000, days=30)
    b = J.balances(db, include_test=True)
    assert b["deferred_revenue"] == -30000 and "revenue_subscription" not in b
    s = db.get(DF.DeferralSchedule, o.id)
    assert DF.release_due(db, s.start_at + 10 * DAY)["released"] == 10000; db.commit()
    assert DF.release_due(db, s.start_at + 10 * DAY + 60_000)["released"] == 0   # once per day
    DF.release_due(db, s.start_at + 20 * DAY); DF.release_due(db, s.start_at + 40 * DAY); db.commit()
    b = J.balances(db, include_test=True)
    assert b.get("deferred_revenue", 0) == 0 and b["revenue_subscription"] == -30000   # lands exactly on the amount
    assert DF.release_due(db, s.start_at + 50 * DAY)["released"] == 0
    assert J.trial_balance(db, include_test=True)["balanced"]
    db.close()


def test_refund_takes_unreleased_first(client):
    db = SessionLocal()
    o = sub_order(db, 30000, days=30)
    s = db.get(DF.DeferralSchedule, o.id)
    DF.release_due(db, s.start_at + 10 * DAY); db.commit()                       # 10000 earned, 20000 deferred
    L.record_refund(db, db.get(M.Order, o.id), "rf_sub", 25000); db.commit()
    b = J.balances(db, include_test=True)
    assert b.get("deferred_revenue", 0) == 0 and b["revenue_subscription"] == -5000
    assert db.get(DF.DeferralSchedule, o.id).unreleased == 0
    assert J.trial_balance(db, include_test=True)["balanced"]
    db.close()


def test_switch_off_and_reports(client, admin):
    assert client.put("/admin/finance/deferred/settings", json={"enabled": False}, headers=admin).json() == {"enabled": False}
    db = SessionLocal(); sub_order(db, 11800); b = J.balances(db, include_test=True); db.close()
    assert b["revenue_subscription"] == -11800 and "deferred_revenue" not in b      # off: booked when paid (old behaviour)
    client.put("/admin/finance/deferred/settings", json={"enabled": True}, headers=admin)
    db = SessionLocal(); o = sub_order(db, 30000, days=30, paid_ago_days=15); db.close()
    r = client.post("/admin/finance/deferred/release", headers=admin).json()
    assert 14900 <= r["released"] <= 15100
    rep = client.get("/admin/finance/deferred", headers=admin).json()
    assert 14900 <= rep["balance"] <= 15100 and rep["schedules"][0]["orderId"] == o.id and rep["releasedByMonth"]
    import datetime as dt
    from app.activity import IST
    m = dt.datetime.now(IST).strftime("%Y-%m")
    a = (dt.datetime.now(IST) - dt.timedelta(days=15)).strftime("%Y-%m")      # the month it was paid in: until the 15th that is the month before
    pos = client.get(f"/admin/finance/position?from={a}&to={m}", headers=admin).json()
    assert pos["atEnd"]["deferred"]["subscriptions"] == rep["balance"] and pos["period"]["deferredBilled"] == 30000
