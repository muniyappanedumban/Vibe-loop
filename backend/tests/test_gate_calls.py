"""Every place that asks for a second person is really called once, with the allowed case: a wrong argument there is a crash only when the line runs."""
import ast, inspect, pathlib
import pytest
import app
from app import makerchecker as MC
from app.db import SessionLocal
pytestmark = pytest.mark.usefixtures("dated")   # payouts are for known adults (39 sweep); the seed people have no date

def _calls():
    for p in pathlib.Path(app.__file__).parent.rglob("*.py"):
        for n in ast.walk(ast.parse(p.read_text())):
            f = getattr(n, "func", None)
            if isinstance(n, ast.Call) and ((isinstance(f, ast.Attribute) and f.attr == "gate" and getattr(f.value, "id", "") in ("MC", "_MC", "makerchecker")) or (p.name == "makerchecker.py" and getattr(f, "id", "") == "gate")): yield p.name, n
def test_every_call_binds_to_the_signature():
    found = list(_calls()); assert len(found) >= 12
    for f, n in found:
        try: inspect.signature(MC.gate).bind(*[0] * len(n.args), **{k.arg: 0 for k in n.keywords})
        except TypeError as e: raise AssertionError(f"{f}:{n.lineno} {e}")
TARGETS = {n.args[3].value for _, n in _calls() if len(n.args) > 3 and isinstance(n.args[3], ast.Constant)}

@pytest.fixture()
def asked(monkeypatch):
    out, real = [], MC.gate
    def spy(db, who, action, target, *a, **k): out.append(target); return real(db, who, action, target, *a, **k)
    monkeypatch.setattr(MC, "gate", spy); return out

def test_every_route_behind_it_works_when_no_second_person_is_needed(client, admin, riya, asked, monkeypatch):
    from app import sandbox
    from app import models_ads as A
    from tests.test_ledger import money_on, _order, _pay
    from tests.test_payouts_kyc import KYC, approve, request_payout, setup
    def ok(r): assert r.status_code == 200, r.text; return r.json()
    P = lambda u, b=None: ok(client.post(u, json=b, headers=admin))  # noqa: E731
    U = lambda u, b: ok(client.put(u, json=b, headers=admin))  # noqa: E731
    money_on(client, admin); P("/admin/commission/defaults"); U("/admin/approvals/settings", {"expiryHours": 48})
    P("/admin/commission/rules/" + P("/admin/commission/rules", {"scope": "global", "creatorSharePct": 70})["id"] + "/end")
    P("/admin/ledger/adjustments", {"creatorId": "usr_riya", "amount": 100, "reason": "test", "idempotencyKey": "gate-calls-1"})
    U("/admin/rights/settings", {"strikeLimit": 20}); U("/admin/promotions/settings", {"nonSkippable": True}); P("/admin/promotions/kill"); P("/admin/promotions/unkill"); U("/admin/gst/settings", {"enabled": False})
    with SessionLocal() as db: x = A.Advertiser(owner_id="u3", business_name="B", email="a@b.co", category="food", status="verified"); db.add(x); db.commit(); aid = x.id
    U(f"/admin/advertisers/{aid}/credit", {"creditLimit": 1000, "reason": "test"})
    from app import disputes as D
    od = _order(amount=10000); _pay(od)
    with SessionLocal() as db: i = D.open_dispute(db, "razorpay", "gate_1", od, 100, "", "t")["id"]; cid = D._creator(db, D._get(db, i).value); db.commit()
    assert client.post("/admin/ledger/holds", json={"creatorId": cid, "hold": False, "reason": "test"}, headers=admin).status_code == 202   # always a second person
    P(f"/admin/money/disputes/{i}/resolve", {"outcome": "won", "note": "test"})
    o = _order(amount=10000); _pay(o); P("/admin/money/refunds", {"orderId": o, "reason": "test"})
    from app import routes_recon as RC
    with SessionLocal() as db: x = RC.R.Refund(order_id=o, amount=100, status="processing", requested_by="t"); db.add(x); db.commit(); rid = x.id
    monkeypatch.setattr(RC, "_clearly_failed", lambda db, rid: None); assert client.put(f"/admin/money/refunds/{rid}", json={"status": "failed"}, headers=admin).status_code == 202   # always a second person
    setup(client, admin); client.put("/me/kyc", json=KYC, headers=riya); client.post("/admin/kyc/usr_riya", json={"status": "verified"}, headers=admin)
    pid = request_payout(client, riya).json()["id"]; approve(client, admin, pid); P(f"/admin/payouts/{pid}/paid", {"reference": "UTR1"}); P(f"/admin/payouts/{pid}/failed", {"reason": "bounced"})
    ps = request_payout(client, riya).json()["id"]; approve(client, admin, ps); monkeypatch.setattr(sandbox, "SANDBOX_MONEY", True); ok(client.post(f"/admin/payouts/{ps}/send", json={"provider": "sandbox"}, headers=admin))
    client.put("/admin/approvals/settings", json={"enabled": True}, headers=admin); client.put("/admin/approvals/settings", json={"enabled": False}, headers=admin)
    assert TARGETS - set(asked) == set()
