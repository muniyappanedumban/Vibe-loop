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


def test_family_helps_with_one_pet(client, riya, admin, pet, on, monkeypatch):
    """petFamily (owner 16 Dec): asked, yes, sees only the care list, marks done, is reminded, leaves; OFF and a block close it at once."""
    from app.pet_care import remind_due
    P = f"/pets/plan/{pet}"; t = M.now_ms() - 1000
    with SessionLocal() as db:
        me, him = (client.get("/me", headers=h).json()["id"] for h in (riya, admin)); made = [(a, b) for a, b in ((me, him), (him, me)) if not db.get(M.Friend, (a, b))]
    client.post(f"{P}/weights", headers=riya, json={"kg": 12}); cid = client.post(f"{P}/care", headers=riya, json={"kind": "walk", "title": "Walk", "first": t, "every": 1}).json()["care"][0]["id"]
    ask = lambda: client.post(f"{P}/people", headers=riya, json={"userId": him})
    assert BASE["features"]["petFamily"] is False and ask().status_code == 404 and client.get(P, headers=riya).json()["parts"]["family"] is False
    monkeypatch.setitem(BASE["features"], "petFamily", True)
    try:
        if made:
            assert ask().status_code == 400      # not a friend
            with SessionLocal() as db: [db.add(M.Friend(user_id=a, friend_id=b)) for a, b in made]; db.commit()
        assert client.get(P, headers=admin).status_code == 403
        assert ask().json()["people"][0]["ok"] is False and len(ask().json()["people"]) == 1
        d = client.get(P, headers=admin).json(); assert d["helper"]["ok"] is False and d["care"] == [] and d["weights"] == [] and d["parts"]["routine"] is False      # nothing before the yes
        assert client.post(f"{P}/care/{cid}/done", headers=admin).status_code == 403
        assert client.post(f"{P}/people/answer", headers=admin, json={"yes": True}).json() == {"ok": True}
        d = client.get(P, headers=admin).json(); assert d["care"][0]["id"] == cid and d["weights"] == [] and "people" not in d
        for m, path, b in (("post", "/care", {"kind": "walk", "title": "x", "first": 1}), ("delete", f"/care/{cid}", None), ("post", "/weights", {"kg": 1}), ("post", "/people", {"userId": me}), ("delete", "", None)):
            assert client.request(m, P + path, headers=admin, json=b).status_code == 403, path
        with SessionLocal() as db: remind_due(db); assert db.query(M.Notice).filter(M.Notice.user_id == him, M.Notice.title == "Bruno: Walk").count() == 1
        assert client.post(f"{P}/care/{cid}/done", headers=admin).json()["care"][0]["next"] > M.now_ms()
        with SessionLocal() as db: assert db.query(M.Notice).filter(M.Notice.user_id == me, M.Notice.body.like("%marked this done")).count() == 1
        monkeypatch.setitem(BASE["features"], "petFamily", False); assert client.get(P, headers=admin).status_code == 403 and client.post(f"{P}/care/{cid}/done", headers=admin).status_code == 403
        assert client.post(f"{P}/people/answer", headers=admin, json={"yes": False}).json() == {"ok": False}      # leaving works while it is off
        monkeypatch.setitem(BASE["features"], "petFamily", True); ask(); left = client.delete(f"{P}/people/{him}", headers=riya).json(); assert left["people"] == []
        ask(); other = client.post("/addons/b12/pets", headers=riya, json={"name": "Momo", "species": "cat"}).json()["id"]; assert client.get(f"/pets/plan/{other}", headers=admin).status_code == 403      # one pet, not all
        client.delete(f"/addons/b12/pets/{other}", headers=riya); client.delete(f"/addons/b12/pets/{pet}", headers=riya)
        with SessionLocal() as db: assert not db.query(M.KV).filter(M.KV.ns == "petshare", M.KV.key.startswith(f"{me}:{pet}:")).count()
    finally:
        with SessionLocal() as db:
            for a, b in made:
                if r := db.get(M.Friend, (a, b)): db.delete(r)
            db.commit()
