"""The payouts kill switch stops new requests, approving and sending; nothing else."""
import threading
import pytest
from app import models as M, payouts as P, makerchecker as MC
from app.db import SessionLocal
from app.providers import razorpayx
from tests.test_payouts_kyc import KYC, approve, request_payout, setup
from tests.turns import blocked
pytestmark = pytest.mark.usefixtures("dated")   # payouts are for known adults (39 sweep); the seed people have no date

@pytest.fixture()
def pid(client, admin, riya, monkeypatch):
    setup(client, admin); client.put("/me/kyc", json=KYC, headers=riya); client.post("/admin/kyc/usr_riya", json={"status": "verified"}, headers=admin)
    return request_payout(client, riya).json()["id"]
@pytest.fixture()
def sent(monkeypatch):
    n = []; monkeypatch.setattr(razorpayx, "send", lambda cfg, **k: n.append(k["payout_id"]) or {"ref": "pout_1", "status": "processing"}); return n
def stop(on):
    with SessionLocal() as db: db.merge(M.KV(ns="kill", key="payouts", value={"on": on})); db.commit()
def st(pid):
    with SessionLocal() as db: return db.get(M.Payout, pid).status
def decide(c, admin, pid, what):
    t = c.post("/admin/approvals", headers=admin, json={"action": "payout", "payload": f"decide:{pid}:{what}"}).json()["token"]
    return c.post(f"/admin/payouts/{pid}/decide", headers=admin, json={"decision": what, "approvalToken": t})
def send(c, admin, pid, prov="razorpayx"): return c.post(f"/admin/payouts/{pid}/send", headers=admin, json={"provider": prov})

@pytest.mark.parametrize("on,code,after", [(True, 503, "pending_review"), (False, 200, "approved")])
def test_approving(client, admin, pid, on, code, after): stop(on); assert decide(client, admin, pid, "approved").status_code == code and st(pid) == after
@pytest.mark.parametrize("on", [True, False])
def test_rejecting_stays_possible(client, admin, pid, on): stop(on); assert decide(client, admin, pid, "rejected").status_code == 200 and st(pid) == "rejected"
@pytest.mark.parametrize("on,code,n", [(True, 503, 0), (False, 200, 1)])
def test_sending(client, admin, pid, sent, on, code, n):
    approve(client, admin, pid); stop(on); r = send(client, admin, pid); assert r.status_code == code and len(sent) == n and st(pid) == ("approved" if on else "processing")
    if on: assert "Nothing was sent" in r.json()["detail"]
@pytest.mark.parametrize("on,code", [(True, 503), (False, 200)])
def test_sending_in_the_sandbox(client, admin, pid, monkeypatch, on, code):
    from app import sandbox
    monkeypatch.setattr(sandbox, "SANDBOX_MONEY", True); approve(client, admin, pid); stop(on); assert send(client, admin, pid, "sandbox").status_code == code and st(pid) == ("approved" if on else "paid")
@pytest.mark.parametrize("on,n", [(True, 0), (False, 1)])
def test_an_approval_given_before_the_stop_sends_nothing_after_it(client, admin, pid, sent, on, n):
    approve(client, admin, pid); client.put("/admin/approvals/settings", json={"enabled": True}, headers=admin)
    r = send(client, admin, pid); assert r.status_code == 202; stop(on)
    from tests.test_admin_roles import as_role
    client.post(f"/admin/approvals/requests/{r.json()['request']['id']}/approve", headers=as_role(client, "finance_admin")); assert len(sent) == n and st(pid) == ("approved" if on else "processing")
@pytest.mark.parametrize("what", ["approve", "send"])
def test_thrown_while_the_request_waits_for_the_row(client, admin, pid, sent, what):
    if what == "send": approve(client, admin, pid)
    before = st(pid); a, out = SessionLocal(), []; a.get(M.Payout, pid, with_for_update=True)
    t = threading.Thread(target=lambda: out.append((decide(client, admin, pid, "approved") if what == "approve" else send(client, admin, pid)).status_code)); t.start(); assert blocked(t)
    stop(True); a.rollback(); a.close(); t.join(10); assert out == [503] and sent == [] and st(pid) == before
@pytest.mark.parametrize("on", [True, False])
def test_what_the_provider_already_has_goes_on(client, admin, pid, sent, on):
    approve(client, admin, pid); assert send(client, admin, pid).status_code == 200; stop(on)
    with SessionLocal() as db: P.settle(db, pid, "paid", "UTR1", "webhook:razorpayx"); db.commit()
    assert st(pid) == "paid"
@pytest.mark.parametrize("on,code", [(True, 503), (False, 200)])
def test_new_requests_as_before(client, admin, riya, pid, on, code): stop(on); assert request_payout(client, riya).status_code == code
@pytest.mark.parametrize("on", [True, False])
def test_reading_goes_on(client, admin, pid, on): stop(on); assert client.get("/admin/payouts", headers=admin).status_code == 200
