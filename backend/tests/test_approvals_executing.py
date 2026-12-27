"""An approval is carried out once; one that broke off says so and never comes back as pending."""
import threading
import pytest
from app import models as M, makerchecker as MC
from app.db import SessionLocal
from tests.test_admin_roles import as_role
from tests.turns import blocked
pytestmark = pytest.mark.usefixtures("dated")   # payouts are for known adults (39 sweep); the seed people have no date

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
    u = threading.Thread(target=lambda: out.append(decide(rid))); u.start(); blocked(u); go.set(); t.join(10); u.join(10); assert sorted(out, key=str) == [409, "executed"] and len(n) == 1
def test_one_approver_is_enough_and_the_result_is_kept(client, monkeypatch):
    monkeypatch.setitem(MC.EXECUTORS, "test.x", lambda db, p, w: {"done": 1}); rid = approval(); assert decide(rid) == "executed"
    with SessionLocal() as db: assert db.get(MC.ApprovalRequest, rid).result == {"done": 1}
@pytest.mark.parametrize("code,want", [(400, "failed"), (409, "failed"), (502, "unclear"), (503, "unclear"), (None, "unclear")])
def test_refused_is_failed_and_no_clear_answer_is_unclear(client, monkeypatch, code, want):
    from fastapi import HTTPException
    def fn(db, p, w): raise HTTPException(code, "x") if code else RuntimeError("x")
    monkeypatch.setitem(MC.EXECUTORS, "test.x", fn); rid = approval(); decide(rid); assert stored(rid).status == want
@pytest.mark.parametrize("code", [200, 202, 302])
def test_a_page_instead_of_a_result_is_not_executed(client, monkeypatch, code):
    from fastapi.responses import JSONResponse
    monkeypatch.setitem(MC.EXECUTORS, "test.x", lambda db, p, w: JSONResponse({}, code)); rid = approval(); assert decide(rid) == "unclear"
@pytest.mark.parametrize("res", [{"a": 1}, [1], None])
def test_a_plain_result_is_executed(client, monkeypatch, res): monkeypatch.setitem(MC.EXECUTORS, "test.x", lambda db, p, w: res); assert decide(approval()) == "executed"

def stored(rid):
    with SessionLocal() as db: return db.get(MC.ApprovalRequest, rid)
def put(rid, **kw):
    with SessionLocal() as db:
        r = db.get(MC.ApprovalRequest, rid)
        for k, v in kw.items(): setattr(r, k, v)
        db.commit()
OLD = lambda: M.now_ms() - MC.STUCK_MS - 60_000  # noqa: E731
def test_cancel_waits_for_a_decision_and_changes_nothing(client, monkeypatch):
    from app.makerchecker import cancel
    rid = approval(); a = SessionLocal(); r = a.get(MC.ApprovalRequest, rid, with_for_update=True); r.status = "executing"; a.flush(); out = []
    def go():
        with SessionLocal() as db:
            try: cancel(rid, db.get(M.User, "usr_riya"), db)
            except Exception as e: out.append(e.status_code)
    t = threading.Thread(target=go); t.start(); assert blocked(t); a.commit(); a.close(); t.join(10); assert out == [409] and stored(rid).status == "executing"
def test_expiring_does_not_write_over_a_decision(client):
    rid = approval(); put(rid, at=1); a = SessionLocal(); r = a.get(MC.ApprovalRequest, rid, with_for_update=True); r.status = "executing"; a.flush()
    def go():
        with SessionLocal() as db: had = db.get(MC.ApprovalRequest, rid); MC.expire_old(db); db.commit()
    t = threading.Thread(target=go); t.start(); assert blocked(t); a.commit(); a.close(); t.join(10); assert stored(rid).status == "executing"
def test_an_old_pending_one_expires(client):
    rid = approval(); put(rid, at=1)
    with SessionLocal() as db: MC.expire_old(db); db.commit()
    assert stored(rid).status == "expired"

@pytest.mark.parametrize("kw,told", [({"status": "executing"}, 1), ({"status": "unclear"}, 1), ({"status": "failed"}, 0), ({"status": "pending"}, 0), ({"status": "closed"}, 0)])
def test_owners_are_told_once(client, kw, told):
    rid = approval(); put(rid, decided_at=OLD(), **kw)
    with SessionLocal() as db: assert [MC.alert_stuck(db), MC.alert_stuck(db)] == [told, 0] and bool(db.query(M.Notice).filter_by(title="An approved action needs checking").count()) is bool(told)
def test_one_that_may_still_run_is_not_reported(client):
    rid = approval(); put(rid, status="executing", decided_at=M.now_ms())
    with SessionLocal() as db: assert MC.alert_stuck(db) == 0
def test_the_count_staff_see(client, admin):
    for kw in ({"status": "executing", "decided_at": OLD()}, {"status": "executing", "decided_at": M.now_ms()}, {"status": "unclear"}, {"status": "failed"}): put(approval(), **kw)
    assert client.get("/admin/approvals/attention", headers=admin).json() == {"stuck": 1, "unclear": 1}
@pytest.mark.parametrize("status,age,code", [("executing", "old", 200), ("unclear", "new", 200), ("executing", "new", 409), ("pending", "old", 409), ("executed", "old", 409), ("failed", "old", 409), ("closed", "old", 409)])
def test_a_person_closes_it_without_carrying_it_out(client, admin, monkeypatch, status, age, code):
    n = []; monkeypatch.setitem(MC.EXECUTORS, "test.x", lambda *a: n.append(1)); rid = approval(); put(rid, status=status, decided_at=OLD() if age == "old" else M.now_ms())
    r = client.post(f"/admin/approvals/requests/{rid}/close", json={"note": "checked the dashboard: not sent"}, headers=admin); assert r.status_code == code and n == [] and stored(rid).status == ("closed" if code == 200 else status)
    if code == 200: assert stored(rid).result["was"] == status
def test_closing_needs_a_reason_and_finance(client, admin, riya):
    rid = approval(); put(rid, status="unclear"); U = f"/admin/approvals/requests/{rid}/close"
    assert client.post(U, json={"note": "ok"}, headers=admin).status_code == 422 and client.post(U, json={"note": "checked the dashboard"}, headers=riya).status_code == 403 and client.post(U, json={"note": "checked the dashboard"}).status_code == 401 and stored(rid).status == "unclear"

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

@pytest.mark.parametrize("how,later", [("ok", "executed"), ("409", "failed"), ("503", "unclear"), ("page", "unclear"), ("boom", "unclear")])
def test_one_closed_while_it_still_ran_stays_closed_and_gets_the_outcome(client, admin, monkeypatch, how, later):
    from fastapi import HTTPException
    from fastapi.responses import JSONResponse
    def fn(db, p, w):
        put(rid, decided_at=OLD()); r = client.post(f"/admin/approvals/requests/{rid}/close", json={"note": "checked: looked stuck"}, headers=admin); assert r.status_code == 200
        if how in ("409", "503"): raise HTTPException(int(how), "x")
        if how == "boom": raise RuntimeError("x")
        return JSONResponse({}, 202) if how == "page" else {"did": 1}
    rid = approval(); monkeypatch.setitem(MC.EXECUTORS, "test.x", fn); decide(rid); r = stored(rid)
    assert bool(told()) and r.status == "closed" and r.result["cameLater"] == later and r.result["closedNote"] == "checked: looked stuck" and (how != "ok" or r.result["outcome"] == {"did": 1})
def test_the_last_write_waits_for_a_close_that_is_on_its_way(client, monkeypatch):
    a, out = SessionLocal(), []
    def fn(db, p, w): r = a.get(MC.ApprovalRequest, rid, with_for_update=True); r.status, r.result = "closed", {"closedNote": "n"}; a.flush(); return {"did": 1}
    rid = approval(); monkeypatch.setitem(MC.EXECUTORS, "test.x", fn); t = threading.Thread(target=lambda: out.append(decide(rid))); t.start(); assert blocked(t); a.commit(); a.close(); t.join(10)
    assert out == ["closed"] and stored(rid).result["outcome"] == {"did": 1} and stored(rid).result["closedNote"] == "n"
def payout(status):
    with SessionLocal() as db: p = M.Payout(creator_id="usr_riya", amount=100, token_id="t", status=status); db.add(p); db.commit(); return p.id
@pytest.mark.parametrize("code,mark,state,want", [(502, "payout_refused", "approved", "failed"), (502, "payout_refused", "paid", "unclear"), (502, "payout_refused", "processing", "unclear"), (502, "payout_refused", None, "unclear"),
    (503, "payouts_stopped", "approved", "failed"), (502, "", "approved", "unclear"), (503, "", "approved", "unclear"), (502, "other", "approved", "unclear"), (409, "", "paid", "failed")])
def test_only_our_own_marked_no_counts_and_only_if_the_payout_agrees(client, monkeypatch, code, mark, state, want):
    from app.pay_orders import PayError
    from fastapi import HTTPException
    def fn(db, p, w): raise PayError(code, "x", mark) if mark else HTTPException(code, "x")
    monkeypatch.setitem(MC.EXECUTORS, "payout.send", fn); rid = approval(); put(rid, target="payout.send", payload={"pid": payout(state)} if state else {}); decide(rid); assert stored(rid).status == want
@pytest.mark.parametrize("target,res,want", [("payout.send", {"status": "failed"}, "failed"), ("payout.send", {"status": "processing"}, "executed"), ("payout.send", {"status": "paid"}, "executed"), ("test.x", {"status": "failed"}, "executed")])
def test_a_payout_the_provider_failed_at_once_is_not_carried_out(client, monkeypatch, target, res, want):
    monkeypatch.setitem(MC.EXECUTORS, target, lambda db, p, w: res); rid = approval(); put(rid, target=target); assert decide(rid) == want

def told():
    with SessionLocal() as db: return db.query(M.Notice).filter_by(title="An action finished after it was closed").count()
def test_one_that_ends_normally_tells_nobody(client, monkeypatch): monkeypatch.setitem(MC.EXECUTORS, "test.x", lambda db, p, w: {}); decide(approval()); assert told() == 0
@pytest.mark.parametrize("action,mine,code", [("refund", True, 403), ("payout_paid", True, 403), ("adjustment", True, 403), ("commission", True, 403), ("refund", False, 200), ("policy", True, 200), ("policy", False, 200)])
def test_who_asked_for_money_may_not_close_it(client, admin, action, mine, code):
    rid = approval(); put(rid, status="unclear", action=action, requested_by="usr_admin" if mine else "usr_riya")
    assert client.post(f"/admin/approvals/requests/{rid}/close", json={"note": "checked the dashboard"}, headers=admin).status_code == code and stored(rid).status == ("closed" if code == 200 else "unclear")
@pytest.mark.parametrize("on", [True, False])
def test_the_payout_list_shows_a_hold_and_approving_waits(client, admin, riya, on):
    from app import ledger as L
    from tests.test_payouts_kyc import KYC, approve, request_payout, setup
    setup(client, admin); client.put("/me/kyc", json=KYC, headers=riya); client.post("/admin/kyc/usr_riya", json={"status": "verified"}, headers=admin); pid = request_payout(client, riya).json()["id"]
    if on:
        with SessionLocal() as db: L.set_hold(db, "usr_riya", True, "card dispute", "@x"); db.commit()
    row = lambda: next(p for p in client.get("/admin/payouts", headers=admin).json() if p["id"] == pid)  # noqa: E731
    h = row()["hold"]; assert (h and (h["reason"], h["by"])) == (("card dispute", "@x") if on else None); t = client.post("/admin/approvals", headers=admin, json={"action": "payout", "payload": f"decide:{pid}:approved"}).json()["token"]
    r = client.post(f"/admin/payouts/{pid}/decide", headers=admin, json={"decision": "approved", "approvalToken": t}); assert (r.status_code, row()["status"]) == ((409, "pending_review") if on else (200, "approved"))   # owner decision 42

@pytest.mark.parametrize("first,code,state", [("nothing", 502, "approved"), ("paid", 503, "paid"), ("failed", 503, "failed"), ("ref", 503, "processing")])
def test_a_refusal_is_clear_only_if_nothing_came_before_it(client, admin, riya, monkeypatch, first, code, state):
    """A webhook, or a reference, that arrived while the provider was being asked."""
    from app import payouts as P
    from app.providers.common import ProviderRefused
    from tests.test_payout_safety import audits, fake, hook, send, st
    from tests.test_payouts_kyc import KYC, approve, request_payout, setup
    setup(client, admin); client.put("/me/kyc", json=KYC, headers=riya); client.post("/admin/kyc/usr_riya", json={"status": "verified"}, headers=admin); pid = request_payout(client, riya).json()["id"]; approve(client, admin, pid)
    def f(k):
        if first == "paid": hook(client, pid)
        elif first == "failed": hook(client, pid, "payout.failed", "failed")
        elif first == "ref":
            with SessionLocal() as db: db.get(P.PayoutTransfer, pid).ref = "pout_9"; db.commit()
        raise ProviderRefused("no")
    fake(monkeypatch, f); r = send(client, admin, pid); assert r.status_code == code and r.json().get("code") == ("payout_refused" if first == "nothing" else None) and st(pid)[0] == state and audits("payout.alert", pid) == (0 if first == "nothing" else 1)

@pytest.mark.parametrize("role", ["finance_admin", "super_admin", "support_agent"])
def test_the_live_check_switch_is_the_owners_through_the_finance_door(client, admin, role):
    from app.main import app
    from app.routes_money import owner_finance
    U = "/admin/money/recheck-live"; assert client.put(U, json={"on": True}, headers=as_role(client, role)).status_code == 403 and client.put(U, json={"on": True}, headers=admin).status_code == 200
    def flat(rs):   # included routers stay nested in newer FastAPI: app.routes alone is a small part of the app
        for r in rs:
            if hasattr(r, "effective_candidates"): c = r.effective_candidates; yield from flat(c() if callable(c) else c)
            else: yield r
    found = [r for r in flat(app.routes) if getattr(r, "path", "") == U and "PUT" in (getattr(r, "methods", None) or ())]
    assert len(found) == 1 and any(d.call is owner_finance for d in found[0].dependant.dependencies)

def test_the_stop_says_so_in_the_body(client, admin, riya):
    from tests.test_payouts_kyc import KYC, approve, request_payout, setup
    setup(client, admin); client.put("/me/kyc", json=KYC, headers=riya); client.post("/admin/kyc/usr_riya", json={"status": "verified"}, headers=admin); pid = request_payout(client, riya).json()["id"]; approve(client, admin, pid)
    with SessionLocal() as db: db.merge(M.KV(ns="kill", key="payouts", value={"on": True})); db.commit()
    r = client.post(f"/admin/payouts/{pid}/send", headers=admin, json={"provider": "razorpayx"}); assert r.status_code == 503 and r.json()["code"] == "payouts_stopped" and isinstance(r.json()["detail"], str)
