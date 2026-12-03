from app.db import SessionLocal
from app import models as M
from app.routes_money import mark_paid
from tests.conftest import login


def _orders():
    db = SessionLocal()
    old = M.now_ms() - 2 * 3_600_000
    for i, (st, prov) in enumerate([("paid", "razorpay"), ("created", "razorpay"), ("created", "cashfree")]):
        db.add(M.Order(id=f"ord_tx{i}", user_id="u4", kind="tip", ref_id="x", creator_id="u4", amount=1000 * (i + 1), provider=prov,
                       provider_ref=f"=cmd{i}" if i == 2 else f"sbx_ord_tx{i}", status="created", at=old))
    db.commit(); mark_paid(db, "ord_tx0", "razorpay"); db.commit(); db.close()

def test_search_health_and_export(client, admin):
    _orders()
    r = client.get("/admin/money/orders?provider=razorpay", headers=admin).json()
    assert r["total"] == 2 and {o["id"] for o in r["orders"]} == {"ord_tx0", "ord_tx1"}
    assert client.get("/admin/money/orders?q=ord_tx2", headers=admin).json()["orders"][0]["provider"] == "cashfree"
    assert client.get("/admin/money/orders?status=paid", headers=admin).json()["orders"][0]["sandbox"] is True
    h = client.get("/admin/money/health", headers=admin).json()["providers"]
    assert h["razorpay"]["paidRate"] == 0.5 and h["razorpay"]["stuck"] == 1 and h["cashfree"]["stuck"] == 1
    csv = client.get("/admin/money/orders.csv", headers=admin)
    assert csv.status_code == 200 and "'=cmd2" in csv.text  # formula-injection guard
    db = SessionLocal(); assert db.query(M.Audit).filter_by(action="money.orders.export").count() == 1; db.close()

def test_rbac(client, admin):
    db = SessionLocal(); u = db.get(M.User, "u5"); u.role = "moderator"; db.commit(); email = u.email; db.close()
    mod = login(client, email)
    for p in ("/admin/money/orders", "/admin/money/orders.csv", "/admin/money/health"):
        assert client.get(p, headers=mod).status_code == 403


def test_subscription_files(client, admin):
    """R67 section 16: by plan, by state, renewals and cancellations; test payments apart; nothing for staff without finance."""
    import csv, io
    from app.models_recon import Refund
    from app.routes_subs import SubEvent
    t = M.now_ms() - 60_000; at = f"&from={t - 1000}&to={M.now_ms() + 60_000}"
    with SessionLocal() as db:
        db.get(M.User, "u4").state = "TN"; db.get(M.User, "u5").state = None
        db.add(M.Plan(id="plan_f", name="=Gold", prices={"IN": 10000}))
        for i, (u, note, test) in enumerate([("u4", "", False), ("u4", "renewal:sub_f", False), ("u5", "", False), ("u5", "", True), ("u5", "demo plan", False), ("u5", "", False)]):
            db.add(M.Order(id=f"ord_f{i}", user_id=u, kind="subscription", ref_id="plan_f", amount=10000, provider="razorpay", status="paid", note=note, test_mode=test, at=t, paid_at=t))
        db.flush(); db.add(Refund(order_id="ord_f0", amount=2500, status="processed", requested_by="x")); db.add(Refund(order_id="ord_f1", amount=9999, status="requested", requested_by="x"))
        db.add(M.KV(ns="disputes", key="dsp_f", value={"id": "dsp_f", "orderId": "ord_f5", "status": "lost", "amount": 9000, "takenBack": 6000}))
        db.add(M.Subscription(id="sub_f", user_id="u4", plan_id="plan_f", renews_at=t, order_id="ord_f1"))
        for k in ("past_due", "cancel_scheduled", "renewal_due"): db.add(SubEvent(sub_id="sub_f", kind=k, detail="=1+1", at=t))
        db.commit()
    def get(by, more=""):
        r = client.get(f"/admin/money/plans.csv?by={by}{at}{more}", headers=admin); assert r.status_code == 200, r.text; return list(csv.DictReader(io.StringIO(r.text)))
    gold = next(x for x in get("plan") if x["plan"] == "'=Gold"); assert (gold["first payments"], gold["renewals"], gold["paid"], gold["refunded"], gold["lost disputes"], gold["kept"]) == ("3", "1", "400.00", "25.00", "60.00", "315.00")
    places = {x["state"]: x["paid"] for x in get("region")}; assert places["TN"] == "200.00" and places["not known"] == "200.00"
    assert sorted((x["result"], x["amount"]) for x in get("renewal")) == [("not paid", ""), ("paid", "100.00")]
    assert [(x["what"], x["note"]) for x in get("cancellation")] == [("cancelled, runs to the end", "'=1+1")]
    assert next(x for x in get("plan", "&testMode=true") if x["plan"] == "'=Gold")["paid"] == "100.00" and get("cancellation", "&testMode=true") == []
    assert client.get("/admin/money/plans.csv?by=plan&from=0&to=99999999999999", headers=admin).status_code == 400
    with SessionLocal() as db: assert db.query(M.Audit).filter_by(action="money.plans.export").count() == 6; db.get(M.User, "u5").role = "moderator"; db.commit(); email = db.get(M.User, "u5").email
    assert client.get(f"/admin/money/plans.csv?by=plan{at}", headers=login(client, email)).status_code == 403
