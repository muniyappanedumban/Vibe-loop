"""R67 row 62: support ticket rules by age. OFF by default; a rule touches a ticket once; only support tickets."""
import pytest
from app import config, models as M, support_age as SA
from app.db import SessionLocal
from app.config_resolver import BASE

T = {"module": "glow", "category": "technical", "subject": "The app closes when I open Flicks", "details": "It closes every time I open the Flicks tab since this morning."}
H = SA.HOUR


@pytest.fixture()
def on(monkeypatch): monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "supportAgeRules", True)


def _sweep(later_h):
    db = SessionLocal()
    try: return SA.sweep(db, M.now_ms() + later_h * H)
    finally: db.close()


def test_off_by_default(client, admin):
    assert BASE["features"]["supportAgeRules"] is False
    assert client.get("/admin/support/age-rules", headers=admin).status_code == 404
    assert client.put("/admin/support/age-rules", headers=admin, json=[]).status_code == 404
    assert client.post("/admin/support/age-rules/run", headers=admin).status_code == 404
    assert SA.run_if_on() is None


def test_rules_are_checked(client, admin, riya, on):
    put = lambda r: client.put("/admin/support/age-rules", headers=admin, json=r).status_code
    assert client.get("/admin/support/age-rules", headers=riya).status_code in (401, 403)
    assert put([{"id": "a", "when": "unanswered", "afterHours": 0, "do": "raise"}]) == 422
    assert put([{"id": "a", "when": "unanswered", "afterHours": 4, "do": "close"}]) == 422       # an unanswered ticket is never closed by a rule
    assert put([{"id": "a", "when": "waiting", "afterHours": 4, "do": "raise"}]) == 422
    assert put([{"id": "a", "when": "unanswered", "afterHours": 4, "do": "raise"}] * 2) == 422   # the same id twice
    assert put([{"id": f"r{i}", "when": "waiting", "afterHours": 4, "do": "close"} for i in range(11)]) == 422
    assert put([{"id": "a", "when": "unanswered", "afterHours": 4, "do": "raise"}]) == 200
    assert client.get("/admin/support/age-rules", headers=admin).json() == [{"id": "a", "when": "unanswered", "afterHours": 4, "do": "raise", "on": True}]


def test_unanswered_is_raised_once_then_escalated(client, admin, riya, on):
    client.put("/admin/support/age-rules", headers=admin, json=[{"id": "up", "when": "unanswered", "afterHours": 4, "do": "raise"}, {"id": "esc", "when": "unanswered", "afterHours": 24, "do": "escalate"}])
    t = client.post("/support/tickets", headers=riya, json=T).json(); assert t["priority"] == "normal"
    assert _sweep(1) == {"raised": 0, "escalated": 0, "closed": 0}
    assert _sweep(5)["raised"] == 1 and _sweep(6)["raised"] == 0                                  # once per rule
    v = client.get(f"/admin/support/tickets/{t['id']}/view", headers=admin).json(); assert v["priority"] == "high" and v["status"] == "open"
    assert _sweep(25)["escalated"] == 1
    assert client.get(f"/admin/support/tickets/{t['id']}/view", headers=admin).json()["status"] == "escalated"
    mine = client.get(f"/support/tickets/{t['id']}", headers=riya).json()
    assert not any("priority" in (c.get("text") or "") for c in mine["conversation"])            # the staff note is not shown to the person


def test_an_answered_ticket_is_left_alone(client, admin, riya, on):
    client.put("/admin/support/age-rules", headers=admin, json=[{"id": "up", "when": "unanswered", "afterHours": 4, "do": "raise"}])
    t = client.post("/support/tickets", headers=riya, json=T).json()
    client.post(f"/admin/support/tickets/{t['id']}/reply", headers=admin, json={"text": "We are looking at it"})
    assert _sweep(48)["raised"] == 0


def test_waiting_is_closed_and_the_person_is_told_and_can_reopen(client, admin, riya, on):
    client.put("/admin/support/age-rules", headers=admin, json=[{"id": "bye", "when": "waiting", "afterHours": 72, "do": "close"}])
    t = client.post("/support/tickets", headers=riya, json=T).json()
    client.post(f"/admin/support/tickets/{t['id']}/reply", headers=admin, json={"text": "Which phone do you use?", "waitForUser": True})
    assert _sweep(71)["closed"] == 0 and _sweep(73)["closed"] == 1
    mine = client.get(f"/support/tickets/{t['id']}", headers=riya).json()
    assert mine["status"] == "closed"
    db = SessionLocal()
    try: assert "did not hear back" in db.query(M.Notice).filter_by(user_id="usr_riya").order_by(M.Notice.at.desc()).first().body
    finally: db.close()
    assert client.post(f"/support/tickets/{t['id']}/reopen", headers=riya).status_code == 200


def test_a_rule_that_is_off_and_other_tickets_are_not_touched(client, admin, riya, on):
    client.put("/admin/support/age-rules", headers=admin, json=[{"id": "up", "when": "unanswered", "afterHours": 1, "do": "raise", "on": False}])
    client.post("/support/tickets", headers=riya, json=T)
    assert _sweep(99) == {"raised": 0, "escalated": 0, "closed": 0}
    client.put("/admin/support/age-rules", headers=admin, json=[{"id": "up", "when": "unanswered", "afterHours": 1, "do": "raise"}])
    db = SessionLocal()
    try: db.add(M.Ticket(code="SU-AGE1", reporter_id="usr_riya", category="harassment", details="x", status="open", history=[{"at": 1, "status": "open"}])); db.commit()
    finally: db.close()
    assert _sweep(99)["raised"] == 1                                                              # the support ticket only
    db = SessionLocal()
    try: assert db.query(M.Ticket).filter_by(code="SU-AGE1").one().priority == "normal"
    finally: db.close()
    r = client.post("/admin/support/age-rules/run", headers=admin); assert r.status_code == 200 and r.json()["raised"] == 0
