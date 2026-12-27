"""Owner decisions 42 and 44 (29 Nov, OWNER_DECISIONS_2026-11-29b): an approved payout waits during a hold or dispute; ending a dispute's hold by hand
needs a reason and a second person, always."""
import threading
import pytest
from app import models as M, ledger as L, disputes as D, payouts as P
from app.db import SessionLocal
from app.providers import razorpayx
from tests.test_admin_roles import as_role
from tests.test_ledger import _order, _pay
from tests.test_payouts_kyc import KYC, approve, request_payout, setup
from tests.turns import blocked
pytestmark = pytest.mark.usefixtures("dated")   # payouts are for known adults (39 sweep); the seed people have no date
C = "usr_riya"; H = "/admin/ledger/holds"

@pytest.fixture(autouse=True)
def lock_order_is_checked(monkeypatch):
    from app import locks
    monkeypatch.setattr(locks, "CHECK", True)
@pytest.fixture(autouse=True)
def sent(monkeypatch):
    n = []; monkeypatch.setattr(razorpayx, "send", lambda cfg, **k: n.append(k["payout_id"]) or {"ref": "pout_1", "status": "processing"}); return n
@pytest.fixture()
def pid(client, admin, riya):
    setup(client, admin); client.put("/me/kyc", json=KYC, headers=riya); client.post(f"/admin/kyc/{C}", json={"status": "verified"}, headers=admin)
    return request_payout(client, riya).json()["id"]
def st(pid):
    with SessionLocal() as db: return db.get(M.Payout, pid).status
def hold(on=True, cid=C):
    with SessionLocal() as db: L.set_hold(db, cid, on, "staff", "t"); db.commit()
def held(cid=C):
    with SessionLocal() as db: h = db.get(L.PayoutHold, cid); return h.reason if h else None
def dispute(ref="d1", cid=C):
    with SessionLocal() as db:
        o = M.Order(id=M.nid("ord"), user_id="u3", kind="tip", ref_id="", creator_id=cid, amount=10000, provider="razorpay", provider_ref="pl_x", status="paid", note=""); db.add(o); db.flush()
        d = D.open_dispute(db, "razorpay", ref, o.id, 4000, "card", "t"); db.commit(); return d["id"]
def close(client, admin, i, outcome="won"): return client.post(f"/admin/money/disputes/{i}/resolve", json={"outcome": outcome, "note": "letter"}, headers=admin)
def decide(c, admin, pid, what="approved"):
    t = c.post("/admin/approvals", headers=admin, json={"action": "payout", "payload": f"decide:{pid}:{what}"}).json()["token"]
    return c.post(f"/admin/payouts/{pid}/decide", headers=admin, json={"decision": what, "approvalToken": t})
def send(c, h, pid): return c.post(f"/admin/payouts/{pid}/send", headers=h, json={"provider": "razorpayx"})
def why(kind):
    if kind == "hold": hold()
    elif kind == "dispute": dispute()
    elif kind == "dispute without its hold": dispute(); hold(False)
    elif kind == "another creator's": hold(cid="u4"); dispute(cid="u4")

# ---------- 42 ----------
CASES = [("hold", False), ("dispute", False), ("dispute without its hold", False), ("another creator's", True), ("nothing", True)]
@pytest.mark.parametrize("kind,goes", CASES)
def test_approving(client, admin, pid, kind, goes):
    why(kind); r = decide(client, admin, pid); assert r.status_code == (200 if goes else 409) and st(pid) == ("approved" if goes else "pending_review")
    assert goes or "It waits" in r.json()["detail"]
@pytest.mark.parametrize("kind,goes", CASES)
def test_sending(client, admin, pid, sent, kind, goes):
    approve(client, admin, pid); why(kind); r = send(client, admin, pid)
    assert r.status_code == (200 if goes else 409) and len(sent) == int(goes) and st(pid) == ("processing" if goes else "approved")
@pytest.mark.parametrize("kind", ["hold", "dispute"])
def test_rejecting_goes_on(client, admin, pid, kind): why(kind); assert decide(client, admin, pid, "rejected").status_code == 200 and st(pid) == "rejected"
@pytest.mark.parametrize("over", [True, False])
def test_it_goes_when_the_dispute_is_over(client, admin, pid, sent, over):
    approve(client, admin, pid); i = dispute(); assert send(client, admin, pid).status_code == 409
    if over: assert close(client, admin, i).status_code == 200
    assert send(client, admin, pid).status_code == (200 if over else 409) and len(sent) == int(over)
@pytest.mark.parametrize("before", [True, False])
def test_a_second_persons_approval_given_before_the_hold_sends_nothing_after_it(client, admin, pid, sent, before):
    approve(client, admin, pid); client.put("/admin/approvals/settings", json={"enabled": True}, headers=admin)
    r = send(client, admin, pid); assert r.status_code == 202
    if before: hold()
    q = client.post(f"/admin/approvals/requests/{r.json()['request']['id']}/approve", headers=as_role(client, "finance_admin")).json()
    assert q["status"] == ("failed" if before else "executed") and len(sent) == int(not before) and st(pid) == ("approved" if before else "processing")
def test_a_hold_put_on_meanwhile_is_seen(client, admin, pid, sent):
    approve(client, admin, pid); a, out = SessionLocal(), []; L.set_hold(a, C, True, "staff", "t")
    t = threading.Thread(target=lambda: out.append(send(client, admin, pid).status_code)); t.start(); assert blocked(t)
    a.commit(); a.close(); t.join(10); assert out == [409] and sent == [] and st(pid) == "approved"
@pytest.mark.parametrize("first", ["dispute", "send"])
def test_a_dispute_opened_during_a_send(client, admin, pid, sent, monkeypatch, first):
    """Dispute first, uncommitted: the send waits and sends nothing. Send first (the provider is being asked): it goes, and the dispute holds what comes after."""
    approve(client, admin, pid)
    if first == "dispute":
        with SessionLocal() as db: o = M.Order(user_id="u3", kind="tip", ref_id="", creator_id=C, amount=10000, provider="razorpay", provider_ref="pl_x", status="paid", note=""); db.add(o); db.commit(); oid = o.id
        a, out = SessionLocal(), []; D.open_dispute(a, "razorpay", "d1", oid, 4000, "card", "t"); t = threading.Thread(target=lambda: out.append(send(client, admin, pid).status_code)); t.start(); assert blocked(t)
        a.commit(); a.close(); t.join(10); assert out == [409] and sent == [] and st(pid) == "approved"
    else:
        def f(cfg, **k): dispute(); sent.append(k["payout_id"]); return {"ref": "pout_1", "status": "processing"}
        monkeypatch.setattr(razorpayx, "send", f); assert send(client, admin, pid).status_code == 200 and st(pid) == "processing" and held() == "chargeback razorpay:d1"
@pytest.mark.parametrize("outcome", ["won", "lost"])
def test_two_open_disputes_the_first_resolved(client, admin, pid, sent, outcome):
    approve(client, admin, pid); i, j = dispute("d1"), dispute("d2"); assert close(client, admin, i, outcome).status_code == 200 and held() == f"chargeback {j}"
    assert send(client, admin, pid).status_code == 409 and sent == []; close(client, admin, j); assert held() is None and send(client, admin, pid).status_code == 200
@pytest.mark.parametrize("outcome", ["won", "lost"])
def test_a_staff_hold_is_never_released_by_a_dispute(client, admin, pid, sent, outcome):
    approve(client, admin, pid); hold(); i = dispute(); assert close(client, admin, i, outcome).status_code == 200 and held() == "staff" and send(client, admin, pid).status_code == 409 and sent == []
def test_what_the_provider_already_has_goes_on(client, admin, pid, sent):
    approve(client, admin, pid); assert send(client, admin, pid).status_code == 200; hold()
    with SessionLocal() as db: P.settle(db, pid, "paid", "UTR1", "webhook:razorpayx"); db.commit()
    assert st(pid) == "paid"
@pytest.mark.parametrize("kind,goes", CASES)
def test_staff_see_that_it_waits(client, admin, pid, kind, goes):
    why(kind); assert client.get(f"/admin/payouts/send-screen?pid={pid}", headers=admin).json()["payout"]["waits"] is (not goes)

# ---------- 44 ----------
def unhold(c, h, reason="bank letter", cid=C): return c.post(H, json={"creatorId": cid, "hold": False, "reason": reason}, headers=h)
def second(c, rid, yes=True, h=None):
    return c.post(f"/admin/approvals/requests/{rid}/{'approve' if yes else 'reject'}", json={"note": "seen it"}, headers=h or as_role(c, "finance_admin"))
@pytest.mark.parametrize("mc", [True, False])
@pytest.mark.parametrize("yes", [True, False])
def test_a_second_person_ends_a_disputes_hold(client, admin, pid, sent, mc, yes):
    approve(client, admin, pid); i = dispute(); client.put("/admin/approvals/settings", json={"enabled": mc}, headers=admin)
    r = unhold(client, admin); assert r.status_code == 202 and held() == f"chargeback {i}"
    second(client, r.json()["request"]["id"], yes); assert (held() is None) is yes
    d = client.get(f"/admin/money/disputes/{i}", headers=admin).json(); assert d["status"] == "open" and bool(d["holdEnded"]) is yes
    if not mc: assert send(client, admin, pid).status_code == (200 if yes else 409) and len(sent) == int(yes)
def test_nobody_approves_their_own(client, admin, pid):
    dispute(); r = unhold(client, admin); assert second(client, r.json()["request"]["id"], True, admin).status_code == 403 and held()
@pytest.mark.parametrize("reason,code", [("", 400), ("  a ", 400), ("bank letter", 202)])
def test_a_reason_is_needed(client, admin, pid, reason, code): dispute(); assert unhold(client, admin, reason).status_code == code and held()
def test_a_persons_hold_still_ends_with_one(client, admin, pid): hold(); assert unhold(client, admin).status_code == 200 and held() is None
def test_no_way_round_through_a_persons_hold(client, admin, pid):
    i = dispute(); hold(); assert held() == "staff"; assert unhold(client, admin).status_code == 200 and held() == f"chargeback {i}"
def test_no_way_round_through_the_risk_desk(client, admin, pid):
    from app.routes_risk import _end_hold
    i = dispute()
    with SessionLocal() as db: _end_hold(db, C, "t"); db.commit()
    assert held() == f"chargeback {i}"
@pytest.mark.parametrize("change", ["another dispute", "dispute closed", "a person's hold", "nothing"])
def test_only_what_the_first_person_saw(client, admin, pid, change):
    i = dispute(); rid = unhold(client, admin).json()["request"]["id"]
    if change == "another dispute": dispute("d2")
    elif change == "dispute closed": close(client, admin, i)
    elif change == "a person's hold": hold()
    before = held(); q = second(client, rid).json(); ok = change == "nothing"; assert (q["status"] == "executed") is ok and held() == (None if ok else before)
@pytest.mark.parametrize("ended", [True, False])
def test_a_later_dispute_holds_again(client, admin, pid, ended):
    i = dispute()
    if ended: second(client, unhold(client, admin).json()["request"]["id"])
    j = dispute("d2"); assert held() == f"chargeback {i if not ended else j}"
    close(client, admin, j); assert held() == (None if ended else f"chargeback {i}")   # the first one's ended hold doesn't come back
def test_a_role_without_finance_cannot_ask(client, pid): dispute(); assert unhold(client, as_role(client, "support_agent")).status_code == 403 and held()
