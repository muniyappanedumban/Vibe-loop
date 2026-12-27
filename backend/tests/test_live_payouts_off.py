"""Owner decision 48 (29 Nov, OWNER_DECISIONS_2026-11-29b): the server refuses to send real money to creators until the owner allows it. Default off."""
import threading
import pytest
from app import models as M
from app.db import SessionLocal
from app.providers import cashfree_payouts, razorpayx
from tests.test_admin_roles import as_role
from tests.test_payouts_kyc import KYC, approve, request_payout, setup
from tests.turns import blocked
U = "/admin/payouts/live"
pytestmark = pytest.mark.usefixtures("dated")   # payouts are for adults (adult.need_adult); the seed's people have no date, as in test_payouts_kyc

@pytest.fixture(autouse=True)
def sent(monkeypatch):
    n = []
    for mod in (razorpayx, cashfree_payouts): monkeypatch.setattr(mod, "send", lambda cfg, **k: n.append(k["payout_id"]) or {"ref": "pout_1", "status": "processing"})
    return n
@pytest.fixture()
def pid(client, admin, riya):
    setup(client, admin); client.put("/me/kyc", json=KYC, headers=riya); client.post("/admin/kyc/usr_riya", json={"status": "verified"}, headers=admin)
    p = request_payout(client, riya).json()["id"]; approve(client, admin, p); return p
def config(client, admin, prov, live): client.put("/admin/integrations", json={prov: {"keyId": "rzp_live_x" if live else "rzp_test_x"} if prov == "razorpayx" else {"mode": "live" if live else "sandbox"}}, headers=admin)
def allow(client, h, on=True): return client.put(U, json={"on": on}, headers=h)
def send(c, h, pid, prov="razorpayx"): return c.post(f"/admin/payouts/{pid}/send", headers=h, json={"provider": prov})
def st(pid):
    with SessionLocal() as db: return db.get(M.Payout, pid).status

@pytest.mark.parametrize("prov", ["razorpayx", "cashfreePayouts"])
@pytest.mark.parametrize("live,allowed,goes", [(True, None, False), (True, False, False), (True, True, True), (False, None, True)])
def test_sending(client, admin, pid, sent, prov, live, allowed, goes):
    config(client, admin, prov, live)
    if allowed is not None: allow(client, admin, allowed)
    r = send(client, admin, pid, prov); assert r.status_code == (200 if goes else 409) and len(sent) == int(goes) and st(pid) == ("processing" if goes else "approved"), r.text
    assert goes or "Live payouts are off" in r.json()["detail"]
@pytest.mark.parametrize("value", [{}, {"on": "true"}, {"on": 1}, [], "on", None])
def test_only_a_real_yes_counts(client, admin, pid, sent, value):
    config(client, admin, "razorpayx", True)
    with SessionLocal() as db: db.merge(M.KV(ns="money", key="livePayouts", value=value)); db.commit()
    assert send(client, admin, pid).status_code == 409 and sent == []
def test_the_screens_switch_allows_nothing(client, admin, pid, sent):
    config(client, admin, "razorpayx", True); client.put("/admin/payouts/send-screen", json={"on": True}, headers=admin); assert send(client, admin, pid).status_code == 409 and sent == []
@pytest.mark.parametrize("role,on,code", [("owner", True, 200), ("finance_admin", True, 403), ("super_admin", True, 403), ("support_agent", True, 403), ("owner", False, 200), ("finance_admin", False, 200), ("support_agent", False, 403)])
def test_who(client, admin, pid, role, on, code):
    allow(client, admin, not on); h = admin if role == "owner" else as_role(client, role)
    assert allow(client, h, on).status_code == code and client.get("/admin/payouts/send-screen", headers=admin).json()["live"] is (on if code == 200 else not on)
def test_it_is_audited(client, admin, pid):
    allow(client, admin); allow(client, admin, False)
    with SessionLocal() as db: assert [x.detail for x in db.query(M.Audit).filter_by(action="payout.live").order_by(M.Audit.id)] == ["True", "False"]
@pytest.mark.parametrize("removed_content", [True, False])
def test_removed_content_between_the_request_and_the_approval(client, admin, pid, sent, removed_content):
    config(client, admin, "razorpayx", True); allow(client, admin); client.put("/admin/approvals/settings", json={"enabled": True}, headers=admin)
    r = send(client, admin, pid); assert r.status_code == 202
    if removed_content: allow(client, admin, False)
    q = client.post(f"/admin/approvals/requests/{r.json()['request']['id']}/approve", headers=as_role(client, "finance_admin")).json()
    assert q["status"] == ("failed" if removed_content else "executed") and len(sent) == int(not removed_content)
def test_removed_content_while_the_send_waits_for_the_row(client, admin, pid, sent):
    config(client, admin, "razorpayx", True); allow(client, admin); a, out = SessionLocal(), []; a.get(M.Payout, pid, with_for_update=True)
    t = threading.Thread(target=lambda: out.append(send(client, admin, pid).status_code)); t.start(); assert blocked(t)
    with SessionLocal() as db: db.merge(M.KV(ns="money", key="livePayouts", value={"on": False})); db.commit()
    a.rollback(); a.close(); t.join(10); assert out == [409] and sent == []
