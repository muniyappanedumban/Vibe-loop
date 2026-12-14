"""R167.11 VibeQuest missions (tab vibeloop4): staff set places, a person starts, check-ins after the start finish the steps; OFF, adults only."""
import pytest
from app import models as M
from app.db import SessionLocal
from tests.test_trust_safety import cfg
from tests.test_place_blinks import age

A, B = "Jayanagar, Bengaluru Urban", "Basavanagudi, Bengaluru Urban"
MISSION = {"items": [{"id": "south-blr", "title": "South Bengaluru walk", "steps": [{"name": A}, {"name": B}], "active": True}], "reason": "first test mission"}


@pytest.fixture()
def gate(monkeypatch):
    from app import location_gate as G
    monkeypatch.setattr(G, "allowed", lambda db, u: True)
    age("usr_riya", "1990-01-01", False)      # a known adult (the demo account has no date of birth)


def test_off_and_staff_only(client, admin, riya):
    assert client.get("/quests", headers=riya).status_code == 404
    assert client.put("/admin/quests", headers=riya, json=MISSION).status_code == 403
    assert client.put("/admin/quests", headers=admin, json={**MISSION, "items": [{**MISSION["items"][0], "steps": [{"name": "12.97, 77.59"}]}]}).status_code == 400


def test_a_mission_from_start_to_done(client, admin, riya, gate):
    cfg(client, admin, {"features": {"vibeQuest": True}})
    assert client.put("/admin/quests", headers=admin, json=MISSION).status_code == 200
    client.post("/quest/checkin", headers=riya, json={"place": A})                      # before starting: does not count
    [q] = client.get("/quests", headers=riya).json()["items"]
    assert q["started"] is None and q["done"] == [False, False]
    assert client.post("/quests/south-blr/start", headers=riya).json()["done"] == [False, False]
    uid = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as db:      # a check-in at A after the start (the real one is once per day, already taken before the start)
        from app.quest_checkin import _h
        db.merge(M.KV(ns="questci", key=f"{uid}:{_h(A)}:x", value={"owner": uid, "place": A.lower(), "name": A, "at": M.now_ms() + 1})); db.commit()
    client.post("/quest/checkin", headers=riya, json={"place": B})
    [q] = client.get("/quests", headers=riya).json()["items"]
    assert q["done"] == [True, True] and q["complete"] and q["completedAt"]
    cfg(client, admin, {"features": {"vibeQuest": False}})
    assert client.delete("/quests/south-blr/start", headers=riya).json() == {"ok": True}   # leaving always works


def test_never_under_18_and_own_off(client, admin, riya, gate, monkeypatch):
    cfg(client, admin, {"features": {"vibeQuest": True}}); uid = client.get("/me", headers=riya).json()["id"]
    from app import feature_center
    monkeypatch.setattr(feature_center, "may", lambda db, u, key, *a, **k: key != "vibeQuest")
    assert client.get("/quests", headers=riya).status_code == 404
    monkeypatch.undo(); cfg(client, admin, {"features": {"vibeQuest": True}}); age(uid, "2012-01-01", True)
    assert client.get("/quests", headers=riya).status_code == 403
