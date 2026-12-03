"""Owner decision 50 (29 Nov, OWNER_DECISIONS_2026-11-29b): a stop goes on with one person and at once; it comes off by the owner or by two people."""
import pytest
from app import models as M, promo_settings as PS, reach_stop as RS, makerchecker as MCm
from app.db import SessionLocal
from tests.test_admin_roles import as_role

KEYS = ["publishing", "payouts", "ai_generation", "signups", "chat", "social", "otp"]
def on(key):
    with SessionLocal() as db: return bool(db.get(M.KV, ("kill", key)).value.get("on"))
def put(c, h, key, value): return c.put(f"/admin/kv/kill/{key}", headers=h, json=value)
def pressers(client):
    for role in ("ops_admin", "super_admin"):
        h = as_role(client, role)
        if put(client, h, "chat", {"on": True}).status_code == 200: return h
    pytest.fail("no staff role may press a stop")

@pytest.mark.parametrize("key", KEYS)
def test_on_is_one_person_at_once(client, admin, key): h = pressers(client); assert put(client, h, key, {"on": True}).status_code == 200 and on(key)
@pytest.mark.parametrize("key", KEYS)
@pytest.mark.parametrize("mc", [True, False])
def test_off_needs_two(client, admin, key, mc):
    h = pressers(client); put(client, h, key, {"on": True}); client.put("/admin/approvals/settings", headers=admin, json={"enabled": mc})
    r = put(client, h, key, {"on": False}); assert r.status_code == 202 and on(key)
    q = client.post(f"/admin/approvals/requests/{r.json()['request']['id']}/approve", headers=admin); assert q.json()["status"] == "executed" and not on(key)
@pytest.mark.parametrize("key", KEYS)
def test_the_owner_alone_may(client, admin, key): put(client, admin, key, {"on": True}); assert put(client, admin, key, {"on": False}).status_code == 200 and not on(key)
@pytest.mark.parametrize("value", [{}, {"on": None}, {"on": 0}, {"on": ""}, {"off": True}])
def test_no_way_round_by_an_odd_value(client, admin, value):
    """7328ed47 (vibeloop3): an odd value is refused (400) before any approval is asked, so it can't start one either; the stop stays on."""
    h = pressers(client); put(client, h, "payouts", {"on": True})
    with SessionLocal() as db: before = db.query(MCm.ApprovalRequest).count()
    assert put(client, h, "payouts", value).status_code == 400 and on("payouts")
    with SessionLocal() as db: assert db.query(MCm.ApprovalRequest).count() == before
def test_pressing_it_again_changes_nothing(client, admin): h = pressers(client); put(client, h, "payouts", {"on": True}); assert put(client, h, "payouts", {"on": True, "note": "x"}).status_code == 200 and on("payouts")
def test_off_when_it_was_off_asks_nobody(client, admin): h = pressers(client); assert put(client, h, "payouts", {"on": False}).status_code == 200
def test_a_rejected_request_leaves_it_on(client, admin):
    h = pressers(client); r = put(client, h, "chat", {"on": False}); client.post(f"/admin/approvals/requests/{r.json()['request']['id']}/reject", headers=admin, json={"note": "not yet"}); assert on("chat")
def test_other_settings_ask_nobody(client, admin): h = pressers(client); assert client.put("/admin/kv/flag/x", headers=h, json={"on": False}).status_code == 200

def stopped():
    with SessionLocal() as db: return RS.stopped(db), bool(PS.settings(db)["killedAt"])
@pytest.mark.parametrize("who", ["owner", "staff"])
def test_reach(client, admin, who):
    from tests.test_campaigns import mkt
    h = admin if who == "owner" else mkt(client); assert client.post("/admin/reach/stop", headers=h, json={"reason": "bad wave"}).status_code == 200 and stopped()[0]
    r = client.post("/admin/reach/resume", headers=h); assert r.status_code == (200 if who == "owner" else 202) and stopped()[0] is (who != "owner")
    if who == "staff": assert client.post(f"/admin/approvals/requests/{r.json()['request']['id']}/approve", headers=admin).json()["status"] == "executed" and not stopped()[0]
def test_an_old_approval_does_not_end_a_later_reach_stop(client, admin):
    from tests.test_campaigns import mkt
    h = mkt(client); client.post("/admin/reach/stop", headers=h, json={"reason": "one"}); r = client.post("/admin/reach/resume", headers=h)
    client.post("/admin/reach/resume", headers=admin); client.post("/admin/reach/stop", headers=h, json={"reason": "two"})
    assert client.post(f"/admin/approvals/requests/{r.json()['request']['id']}/approve", headers=admin).json()["status"] == "failed" and stopped()[0]
@pytest.mark.parametrize("who", ["owner", "staff"])
def test_promotions(client, admin, who):
    from tests.test_campaigns import mkt
    h = admin if who == "owner" else mkt(client); client.post("/admin/promotions/kill", headers=h); assert stopped()[1]
    r = client.post("/admin/promotions/unkill", headers=h); assert r.status_code == (200 if who == "owner" else 202) and stopped()[1] is (who != "owner")
    if who == "staff": assert client.post(f"/admin/approvals/requests/{r.json()['request']['id']}/approve", headers=admin).json()["status"] == "executed" and not stopped()[1]
