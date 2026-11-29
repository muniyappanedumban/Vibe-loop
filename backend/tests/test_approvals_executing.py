"""An approval is carried out once; one that broke off says so and never comes back as pending."""
import threading
import pytest
from app import models as M, makerchecker as MC
from app.db import SessionLocal
from tests.test_admin_roles import as_role

# ---------- an approval is carried out once ----------
def approval():
    with SessionLocal() as db: r = MC.ApprovalRequest(action="policy", target="test.x", payload={}, requested_by="usr_riya", requested_handle="@r"); db.add(r); db.commit(); return r.id
def decide(rid):
    with SessionLocal() as db:
        try: return MC.decide(db, rid, db.get(M.User, "usr_admin"), True, "").status
        except Exception as e: return getattr(e, "status_code", repr(e))
@pytest.mark.parametrize("commits", [True, False])
def test_two_approvers_carry_it_out_once(client, monkeypatch, commits):
    n, inside, go = [], threading.Event(), threading.Event()
    def fn(db, p, who):
        n.append(1); commits and db.commit(); inside.set(); go.wait(5); return {"ok": 1}
    monkeypatch.setitem(MC.EXECUTORS, "test.x", fn); rid, out = approval(), []; t = threading.Thread(target=lambda: out.append(decide(rid))); t.start(); assert inside.wait(5)
    u = threading.Thread(target=lambda: out.append(decide(rid))); u.start(); u.join(1); go.set(); t.join(10); u.join(10); assert sorted(out, key=str) == [409, "executed"] and len(n) == 1
def test_one_approver_is_enough_and_the_result_is_kept(client, monkeypatch):
    monkeypatch.setitem(MC.EXECUTORS, "test.x", lambda db, p, w: {"done": 1}); rid = approval(); assert decide(rid) == "executed"
    with SessionLocal() as db: assert db.get(MC.ApprovalRequest, rid).result == {"done": 1}
@pytest.mark.parametrize("err,shown", [("http", "failed"), ("other", "RuntimeError('x')")])
def test_one_that_fails_is_failed_and_not_pending(client, monkeypatch, err, shown):
    from fastapi import HTTPException
    def fn(db, p, w): raise HTTPException(409, "no") if err == "http" else RuntimeError("x")
    monkeypatch.setitem(MC.EXECUTORS, "test.x", fn); rid = approval(); assert decide(rid) == shown
    with SessionLocal() as db: assert db.get(MC.ApprovalRequest, rid).status == "failed"

@pytest.mark.parametrize("status,free", [("pending", True), ("executing", False), ("executed", False), ("failed", False), ("rejected", False), ("expired", False)])
def test_only_a_pending_one_can_be_approved_rejected_or_cancelled(client, admin, monkeypatch, status, free):
    monkeypatch.setitem(MC.EXECUTORS, "test.x", lambda db, p, w: {"done": 1})
    for what, body in (("approve", {}), ("reject", {"note": "not now"})):
        rid = approval()
        with SessionLocal() as db: db.get(MC.ApprovalRequest, rid).status = status; db.commit()
        r = client.post(f"/admin/approvals/requests/{rid}/{what}", json=body, headers=admin); assert r.status_code == (200 if free else 409), r.text
    rid = approval(); h = as_role(client, "finance_admin")
    with SessionLocal() as db: x = db.get(MC.ApprovalRequest, rid); x.status, x.requested_by = status, "u5"; db.commit()
    assert client.post(f"/admin/approvals/requests/{rid}/cancel", headers=h).status_code == (200 if free else 409)
@pytest.mark.parametrize("age,stuck", [(0, False), (MC.STUCK_MS + 60_000, True)])
def test_staff_see_one_that_broke_off_with_what_to_check(client, admin, age, stuck):
    rid = approval()
    with SessionLocal() as db: r = db.get(MC.ApprovalRequest, rid); r.status, r.target, r.decided_at = "executing", "payout.send", M.now_ms() - age; db.commit()
    x = next(i for i in client.get("/admin/approvals/requests?status=executing", headers=admin).json() if i["id"] == rid); assert x["stuck"] is stuck and "provider" in x["look"]
    assert rid not in {i["id"] for i in client.get("/admin/approvals/requests", headers=admin).json()}
def test_others_carry_no_check_text(client, admin):
    rid = approval(); assert "look" not in next(i for i in client.get("/admin/approvals/requests", headers=admin).json() if i["id"] == rid)
def test_an_executing_one_never_expires(client, admin):
    rid = approval()
    with SessionLocal() as db: r = db.get(MC.ApprovalRequest, rid); r.status, r.at = "executing", 1; db.commit(); MC.expire_old(db); db.commit(); assert db.get(MC.ApprovalRequest, rid).status == "executing"
def test_every_executor_says_what_to_check(client): assert set(MC.EXECUTORS) - {"test.x"} <= set(MC.LOOK), set(MC.EXECUTORS) - set(MC.LOOK)
def test_the_approver_and_the_decision_are_stored_before_it_is_carried_out(client, monkeypatch):
    seen = []
    def fn(db, p, w):
        with SessionLocal() as o: r = o.query(MC.ApprovalRequest).filter_by(target="test.x").one(); seen.append((r.status, r.decided_by is not None))
    monkeypatch.setitem(MC.EXECUTORS, "test.x", fn); assert decide(approval()) == "executed" and seen == [("executing", True)]
