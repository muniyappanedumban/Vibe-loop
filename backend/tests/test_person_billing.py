"""R67 one person's billing: finance staff only, OFF by default, only that person's records, no payment links or tip words, looking is audited."""
from app import models as M, models_recon as R
from app.db import SessionLocal
from tests.conftest import login


def _seed():
    with SessionLocal() as db:
        now = M.now_ms()
        for oid, uid, amt, st, test, at in [("ord_pb1", "u4", 19900, "paid", False, 5), ("ord_pb2", "u4", 5000, "paid", True, 4), ("ord_pb3", "u4", 900, "created", False, 3), ("ord_pb4", "u3", 70000, "paid", False, 2)]:
            db.merge(M.Order(id=oid, user_id=uid, kind="tip", ref_id="x", amount=amt, provider="razorpay", status=st, test_mode=test, at=now + at, paid_at=now if st == "paid" else None, note="my private words", pay_url="https://pay.example/secret-link"))
        db.flush(); db.merge(R.Refund(id="rfd_pb1", order_id="ord_pb1", amount=9900, reason="late", status="processed", requested_by="@x"))
        db.merge(R.Refund(id="rfd_pb4", order_id="ord_pb4", amount=70000, reason="other person", status="processed", requested_by="@x"))
        p = M.Plan(id="plan_pb", name="Pass PB", prices={"IN": 19900}); db.merge(p); db.merge(M.Subscription(id="sub_pb", user_id="u4", plan_id="plan_pb", renews_at=now + 9_000_000, order_id="ord_pb1")); db.commit()


def test_one_persons_billing(client, admin, riya):
    _seed(); url = "/admin/users/u4/billing"
    assert client.get(url).status_code in (401, 403) and client.get(url, headers=riya).status_code == 403 and client.get(url, headers=admin).status_code == 404
    assert client.put("/admin/config/base", headers=admin, json={"features": {"personBilling": True}}).status_code == 200
    r = client.get(url, headers=admin); assert r.status_code == 200, r.text
    d = r.json(); ids = [o["id"] for o in d["orders"]]
    assert ids[:3] == ["ord_pb1", "ord_pb2", "ord_pb3"] and "ord_pb4" not in r.text and "other person" not in r.text
    assert "private words" not in r.text and "secret-link" not in r.text
    inr = next(t for t in d["totals"] if t["currency"] == "INR"); assert inr["refunded"] == 9900 and inr["paid"] == sum(o["amount"] for o in d["orders"] if o["paidAt"] and not o["testMode"])
    assert any(s["id"] == "sub_pb" and s["plan"] == "Pass PB" for s in d["subscriptions"]) and [x["id"] for x in d["refunds"]] == ["rfd_pb1"]
    assert d["orders"][0]["receipt"] and d["orders"][2]["receipt"] is None
    with SessionLocal() as db: assert db.query(M.Audit).filter(M.Audit.action == "billing.view", M.Audit.detail == "u4").count() == 1
    o = d["orders"][0]; more = client.get(f"{url}?before={o['at']}:{o['id']}", headers=admin).json()
    assert [x["id"] for x in more["orders"]][:2] == ["ord_pb2", "ord_pb3"] and "subscriptions" not in more
    assert client.get(f"{url}?before=999999999999999:z", headers=admin).json()["orders"][0]["id"] == "ord_pb1"
    with SessionLocal() as db: assert db.query(M.Audit).filter(M.Audit.action == "billing.view", M.Audit.detail == "u4").count() == 3      # later pages are recorded too
    assert client.get("/admin/users/nobody/billing", headers=admin).status_code == 404
