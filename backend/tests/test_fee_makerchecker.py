"""R29 + vibeloop1 (1 Dec): the platform fee and the publishing / payouts / AI-generation switches go through maker-checker exactly
like the other money actions: with maker-checker on, one finance user's change stays pending until a different one approves.
With it off (one-owner install) they apply at once, as before. Saved values still survive start-up (test_fee_survives_restart)."""
from app.db import SessionLocal
from app import models as M
from app.routes_money import settings
from tests.test_makerchecker import finance_staff, verified_kyc  # noqa: F401


def mc_on(client, admin):
    verified_kyc()
    r = client.put("/admin/approvals/settings", json={"enabled": True}, headers=admin); assert r.status_code == 200, r.text


def fee():
    with SessionLocal() as db: return settings(db)["feePercent"]


def test_off_by_default_the_fee_applies_at_once(client, admin):
    assert client.put("/admin/money/settings", json={"platformFees": True, "feePercent": 12}, headers=admin).status_code == 200 and fee() == 12


def test_fee_change_waits_for_a_second_person(client, admin):
    client.put("/admin/money/settings", json={"platformFees": True, "feePercent": 8}, headers=admin)   # the default is 0 (spec §13, 317694a5); the owner set 8
    mc_on(client, admin); fin = finance_staff(client)
    r = client.put("/admin/money/settings", json={"feePercent": 15}, headers=fin)
    assert r.status_code == 202 and r.json()["approvalRequired"] and fee() == 8            # pending: nothing changed yet
    rid = r.json()["request"]["id"]
    assert client.post(f"/admin/approvals/requests/{rid}/approve", json={"note": "self"}, headers=fin).status_code == 403   # never your own
    assert client.post(f"/admin/approvals/requests/{rid}/approve", json={"note": "ok"}, headers=admin).status_code == 200
    assert fee() == 15
    assert client.put("/admin/money/settings", json={"money": True}, headers=fin).status_code == 200   # other switches don't wait


def test_rejected_fee_change_never_applies(client, admin):
    client.put("/admin/money/settings", json={"platformFees": True, "feePercent": 8}, headers=admin)   # the default is 0 (spec §13, 317694a5); the owner set 8
    mc_on(client, admin); fin = finance_staff(client)
    rid = client.put("/admin/money/settings", json={"feePercent": 3}, headers=fin).json()["request"]["id"]
    assert client.post(f"/admin/approvals/requests/{rid}/reject", json={"note": "not approved: too low"}, headers=admin).status_code == 200 and fee() == 8


def test_stopping_never_waits_but_resuming_does(client, admin):
    """vibeloop2 M1: in an incident one person stops publishing / payouts / AI at once; switching a stop OFF needs a second person."""
    mc_on(client, admin); fin = finance_staff(client)
    with SessionLocal() as db:
        u = db.get(M.User, "u5"); u.role = "owner"; db.commit()           # can reach /admin/kv; still a different person
    for k in ("publishing", "payouts", "ai_generation"):
        assert client.put(f"/admin/kv/kill/{k}", json={"on": True}, headers=fin).status_code == 200        # stop: immediate
        with SessionLocal() as db: assert db.get(M.KV, ("kill", k)).value["on"] is True
        r = client.put(f"/admin/kv/kill/{k}", json={"on": False}, headers=fin)                              # resume: pending
        assert r.status_code == 202, (k, r.text)
        with SessionLocal() as db: assert db.get(M.KV, ("kill", k)).value["on"] is True
        rid = r.json()["request"]["id"]
        assert client.post(f"/admin/approvals/requests/{rid}/approve", json={"note": "ok"}, headers=admin).status_code == 200
        with SessionLocal() as db: assert db.get(M.KV, ("kill", k)).value["on"] is False
    assert client.put("/admin/kv/kill/chat", json={"on": False}, headers=fin).status_code == 200   # other switches unchanged


def test_only_ops_decides_resuming_publishing_and_finance_decides_payouts(client, admin):
    from app.makerchecker import approver_perm, ApprovalRequest
    assert approver_perm(ApprovalRequest(target="kill.switch", payload={"key": "publishing"})) == "ops.write"
    assert approver_perm(ApprovalRequest(target="kill.switch", payload={"key": "ai_generation"})) == "ops.write"
    assert approver_perm(ApprovalRequest(target="kill.switch", payload={"key": "payouts"})) == "finance.write"
    assert approver_perm(ApprovalRequest(target="money.settings", payload={})) == "finance.write"
    mc_on(client, admin)
    with SessionLocal() as db:
        u = db.get(M.User, "u5"); u.role = "owner"; db.commit()
    fin_owner = finance_staff_login(client)
    client.put("/admin/kv/kill/publishing", json={"on": True}, headers=fin_owner)
    rid = client.put("/admin/kv/kill/publishing", json={"on": False}, headers=fin_owner).json()["request"]["id"]
    with SessionLocal() as db:
        x = db.get(M.User, "u4"); x.role = "finance_admin"; db.commit(); email = x.email
    from tests.conftest import login
    fin_only = login(client, email)
    assert client.post(f"/admin/approvals/requests/{rid}/approve", json={"note": "ok"}, headers=fin_only).status_code == 403   # finance can't resume publishing


def finance_staff_login(client):
    from tests.conftest import login
    with SessionLocal() as db: email = db.get(M.User, "u5").email
    return login(client, email)
