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
    client.put("/admin/money/settings", json={"platformFees": True}, headers=admin)
    mc_on(client, admin); fin = finance_staff(client)
    r = client.put("/admin/money/settings", json={"feePercent": 15}, headers=fin)
    assert r.status_code == 202 and r.json()["approvalRequired"] and fee() == 8            # pending: nothing changed yet
    rid = r.json()["request"]["id"]
    assert client.post(f"/admin/approvals/requests/{rid}/approve", json={"note": "self"}, headers=fin).status_code == 403   # never your own
    assert client.post(f"/admin/approvals/requests/{rid}/approve", json={"note": "ok"}, headers=admin).status_code == 200
    assert fee() == 15
    assert client.put("/admin/money/settings", json={"money": True}, headers=fin).status_code == 200   # other switches don't wait


def test_rejected_fee_change_never_applies(client, admin):
    client.put("/admin/money/settings", json={"platformFees": True}, headers=admin)
    mc_on(client, admin); fin = finance_staff(client)
    rid = client.put("/admin/money/settings", json={"feePercent": 3}, headers=fin).json()["request"]["id"]
    assert client.post(f"/admin/approvals/requests/{rid}/reject", json={"note": "not approved: too low"}, headers=admin).status_code == 200 and fee() == 8


def test_the_three_switches_wait_for_a_second_person(client, admin):
    mc_on(client, admin); fin = finance_staff(client)
    with SessionLocal() as db:
        u = db.get(M.User, "u5"); u.role = "owner"; db.commit()           # config perm to reach /admin/kv; still a different person
    for k in ("publishing", "payouts", "ai_generation"):
        r = client.put(f"/admin/kv/kill/{k}", json={"on": True}, headers=fin)
        assert r.status_code == 202, (k, r.text)
        with SessionLocal() as db: assert not ((db.get(M.KV, ("kill", k)).value or {}).get("on"))
        rid = r.json()["request"]["id"]
        assert client.post(f"/admin/approvals/requests/{rid}/approve", json={"note": "ok"}, headers=admin).status_code == 200
        with SessionLocal() as db: assert db.get(M.KV, ("kill", k)).value["on"] is True
    assert client.put("/admin/kv/kill/chat", json={"on": True}, headers=fin).status_code == 200   # other switches unchanged
