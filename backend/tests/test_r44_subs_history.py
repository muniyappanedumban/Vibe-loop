"""R44 item 1: a person sees all their own subscriptions with their events; nobody else's; staff names aren't in it; looking changes nothing."""
from app.db import SessionLocal
from app import models as M
from app.routes_subs import SubEvent
from tests.conftest import login


def test_own_history_only_and_read_only(client, riya):
    with SessionLocal() as db:
        plan = db.scalars(__import__("sqlalchemy").select(M.Plan)).first()
        pid = plan.id if plan else "pl_hist"
        if not plan: db.add(M.Plan(id=pid, name="Hist", price=0, period="month")); db.flush()
        for sid, uid, st in (("sub_h1", "usr_riya", "expired"), ("sub_h2", "usr_riya", "active"), ("sub_h3", "u2", "active")):
            db.add(M.Subscription(id=sid, user_id=uid, plan_id=pid, status=st, renews_at=M.now_ms() + 10**9, order_id="o_" + sid, at=M.now_ms() - (1 if sid == "sub_h2" else 99)))
        db.add(SubEvent(sub_id="sub_h1", kind="cancel", detail="at period end", by="admin@vibeloop.app")); db.commit()
    r = client.get("/me/subscriptions/history", headers=riya); assert r.status_code == 200
    j = r.json(); ids = [x["id"] for x in j]
    assert ids[:2] == ["sub_h2", "sub_h1"] and "sub_h3" not in ids
    ev = next(x for x in j if x["id"] == "sub_h1")["events"]; assert ev and ev[0]["kind"] == "cancel" and "by" not in ev[0]
    with SessionLocal() as db: assert db.get(M.Subscription, "sub_h2").status == "active"
    assert client.get("/me/subscriptions/history").status_code == 401
