"""The payout send screen: who may see and switch it, that it tells nothing about keys, and that the switch changes nothing on the server."""
import pytest
from app import models as M, ledger as L, disputes as D
from app.db import SessionLocal
from tests.test_admin_roles import as_role
from tests.test_ledger import _order
from tests.test_payouts_kyc import KYC, approve, request_payout, setup
pytestmark = pytest.mark.usefixtures("dated")   # payouts are for known adults (39 sweep); the seed people have no date

U = "/admin/payouts/send-screen"
@pytest.fixture()
def pid(client, admin, riya):
    setup(client, admin); client.put("/me/kyc", json=KYC, headers=riya); client.post("/admin/kyc/usr_riya", json={"status": "verified"}, headers=admin)
    p = request_payout(client, riya).json()["id"]; approve(client, admin, p); return p
def test_off_by_default(client, admin): assert client.get(U, headers=admin).json()["on"] is False
@pytest.mark.parametrize("role,read", [("finance_admin", True), ("support_agent", False), ("creator", False)])
def test_only_the_owner_switches_it(client, role, read):
    h = as_role(client, role); assert (client.get(U, headers=h).status_code == 200) is read and client.put(U, json={"on": True}, headers=h).status_code == 403
def test_the_owner_switches_it_audited(client, admin):
    for on in (True, False): assert client.put(U, json={"on": on}, headers=admin).json() == {"on": on} and client.get(U, headers=admin).json()["on"] is on
    with SessionLocal() as db: assert [x.detail for x in db.query(M.Audit).filter_by(action="payout.send_screen").order_by(M.Audit.id)] == ["True", "False"]
def test_signed_out_gets_nothing(client): assert client.get(U).status_code == 401 and client.put(U, json={"on": True}).status_code == 401
@pytest.mark.parametrize("cfg,mode", [({"keyId": "rzp_test_abc"}, "test"), ({"keyId": "rzp_live_abc"}, "live"), ({"keyId": "other"}, "live")])
def test_the_mode_and_nothing_of_the_keys(client, admin, pid, cfg, mode):
    client.put("/admin/integrations", json={"razorpayx": cfg}, headers=admin); t = client.get(U, headers=admin)
    x = next(p for p in t.json()["providers"] if p["name"] == "razorpayx"); assert x == {"name": "razorpayx", "configured": True, "mode": mode} and cfg["keyId"] not in t.text and "2323230000000000" not in t.text
def test_not_configured_says_so(client, admin): assert all(not p["configured"] and p["mode"] is None for p in client.get(U, headers=admin).json()["providers"] if p["name"] != "sandbox")
def test_one_payout_with_hold_dispute_and_no_transfer(client, admin, pid):
    o = _order(amount=10000, creator="usr_riya")
    with SessionLocal() as db: D.open_dispute(db, "razorpay", "dp_1", o, 4000, "x", "t"); L.set_hold(db, "usr_riya", True, "staff says", "@a"); db.commit()
    p = client.get(f"{U}?pid={pid}", headers=admin).json()["payout"]; assert p["status"] == "approved" and p["kyc"] == "verified" and p["hold"]["reason"] == "staff says" and p["dispute"]["id"] == "razorpay:dp_1" and p["transfer"] is None
def test_one_payout_without_any(client, admin, pid): p = client.get(f"{U}?pid={pid}", headers=admin).json()["payout"]; assert p["hold"] is None and p["dispute"] is None
def test_an_unknown_payout_is_404(client, admin): assert client.get(f"{U}?pid=nope", headers=admin).status_code == 404
@pytest.mark.parametrize("on", [True, False])
def test_the_switch_changes_nothing_on_the_server(client, admin, pid, monkeypatch, on):
    from app.providers import razorpayx
    n = []; monkeypatch.setattr(razorpayx, "send", lambda cfg, **k: n.append(1) or {"ref": "p", "status": "processing"})
    client.put(U, json={"on": on}, headers=admin); assert client.post(f"/admin/payouts/{pid}/send", json={"provider": "razorpayx"}, headers=admin).status_code == 200 and n == [1]
def test_the_switch_goes_through_the_finance_door(client):
    from app.main import app
    from app.payouts import FIN
    def flat(rs):   # included routers stay nested in newer FastAPI: app.routes alone is a small part of the app
        for r in rs:
            if hasattr(r, "effective_candidates"): c = r.effective_candidates; yield from flat(c() if callable(c) else c)
            else: yield r
    found = [r for r in flat(app.routes) if getattr(r, "path", "") == U and "PUT" in (getattr(r, "methods", None) or ())]
    assert len(found) == 1 and any(d.call is FIN for d in found[0].dependant.dependencies)
