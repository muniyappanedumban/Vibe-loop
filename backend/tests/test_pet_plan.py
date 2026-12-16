"""Pets, part 2 (owner 15 Dec 2026): care list with reminders, weight log, Help now. OFF by default; only the owner opens a pet's plan."""
import pytest
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
KEYS = ("petRoutine", "petWeight", "petHelp")

@pytest.fixture
def pet(client, riya):
    p = client.post("/addons/b12/pets", headers=riya, json={"name": "Bruno", "species": "dog"}).json(); yield p["id"]
    client.delete(f"/addons/b12/pets/{p['id']}", headers=riya)
@pytest.fixture
def on(monkeypatch):
    for k in KEYS: monkeypatch.setitem(BASE["features"], k, True)

def test_off_by_default(client, riya, pet):
    from app import feature_registry as FR
    from app.feature_center import switch_lines
    for k in KEYS: assert BASE["features"][k] is False and k in FR.META and switch_lines()[k]["line"]
    assert client.get(f"/pets/plan/{pet}", headers=riya).status_code == 404
    assert client.post(f"/pets/plan/{pet}/care", headers=riya, json={"kind": "walk", "title": "Walk", "first": 1, "every": 1}).status_code == 404
    assert client.post(f"/pets/plan/{pet}/weights", headers=riya, json={"kg": 12}).status_code == 404 and client.post(f"/pets/help/{pet}/lost", headers=riya, json={}).status_code == 404

def test_only_the_owner(client, riya, admin, pet, on):
    assert client.get(f"/pets/plan/{pet}", headers=admin).status_code in (403, 404) and client.post(f"/pets/plan/{pet}/weights", headers=admin, json={"kg": 3}).status_code in (403, 404)

def test_care_done_moves_on_and_reminds_once(client, riya, pet, on):
    t = M.now_ms() - 1000
    c = client.post(f"/pets/plan/{pet}/care", headers=riya, json={"kind": "tablet", "title": "Tablet", "first": t, "every": 7}).json()["care"][0]
    once = client.post(f"/pets/plan/{pet}/care", headers=riya, json={"kind": "vaccine", "title": "Vaccine", "first": t + 5 * 86_400_000}).json()["care"][1]
    d = client.get(f"/pets/plan/{pet}", headers=riya).json(); assert [x["id"] for x in d["today"]] == [c["id"]]
    from app.pet_care import remind_due
    with SessionLocal() as db: assert remind_due(db) >= 1; assert remind_due(db) == 0
    with SessionLocal() as db: assert db.query(M.Notice).filter(M.Notice.route == "PetPlan", M.Notice.title == "Bruno: Tablet").count() == 1
    care = client.post(f"/pets/plan/{pet}/care/{c['id']}/done", headers=riya).json()["care"]
    assert care[0]["next"] > M.now_ms() + 6 * 86_400_000 and care[0]["last"]
    assert client.post(f"/pets/plan/{pet}/care/{once['id']}/done", headers=riya).json()["care"] == care[:1]
    got = client.delete(f"/pets/plan/{pet}/care/{c['id']}", headers=riya); assert got.json()["care"] == []

def test_weight_and_lost_notice(client, riya, pet, on):
    client.post(f"/pets/plan/{pet}/weights", headers=riya, json={"kg": 11.5, "at": 1000}); w = client.post(f"/pets/plan/{pet}/weights", headers=riya, json={"kg": 12}).json()["weights"]
    assert [x["kg"] for x in w] == [12, 11.5] and client.post(f"/pets/plan/{pet}/weights", headers=riya, json={"kg": 0}).status_code == 422
    n = client.post(f"/pets/help/{pet}/lost", headers=riya, json={"seen": "MG Road", "contact": "98xxxx"}).json()["text"]
    assert n.startswith("Lost dog: Bruno") and "MG Road" in n and "98xxxx" in n
    got = client.delete(f"/pets/plan/{pet}", headers=riya); assert got.json() == {"care": [], "weights": []}
