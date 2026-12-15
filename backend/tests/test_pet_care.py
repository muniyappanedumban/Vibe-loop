"""Pets, part 1 (owner 15 Dec 2026): OFF by default, only the owner sees a pet's care, guesses are guesses, health and food wait for a vet's check."""
import pytest
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_raji_zero import ask, raji  # noqa: F401
KEYS = ("petMood", "petHealth", "petFood", "rajiPets")

@pytest.fixture
def pet(client, riya):
    p = client.post("/addons/b12/pets", headers=riya, json={"name": "Bruno", "species": "dog"}).json(); yield p["id"]
    client.delete(f"/addons/b12/pets/{p['id']}", headers=riya)
@pytest.fixture
def on(monkeypatch):
    for k in KEYS: monkeypatch.setitem(BASE["features"], k, True)
@pytest.fixture
def checked(client, admin):
    r = client.put("/admin/pets/care", headers=admin, json={"vetName": "Dr Test", "vetSource": "Test vet clinic notes", "foods": []}); assert r.status_code == 200 and r.json()["vet"]["name"] == "Dr Test"; yield
    client.put("/admin/pets/care", headers=admin, json={"vetName": "", "foods": []})

def test_off_by_default(client, riya, pet):
    from app import feature_registry as FR
    from app.feature_center import switch_lines
    for k in KEYS: assert BASE["features"][k] is False and k in FR.META and switch_lines()[k]["line"]
    assert client.get(f"/pets/care/{pet}", headers=riya).status_code == 404 and client.get("/pets/food", headers=riya).status_code == 404
    assert client.post(f"/pets/care/{pet}/understand", headers=riya, json={"sound": "purr"}).status_code == 404 and client.post(f"/pets/care/{pet}/moods", headers=riya, json={"mood": "calm"}).status_code == 404 and client.post(f"/pets/care/{pet}/health", headers=riya, json={}).status_code == 404
    assert client.get("/admin/pets/care", headers=riya).status_code == 403

def test_a_guess_needs_two_clues_that_agree(client, riya, pet, on):
    g = lambda **c: client.post(f"/pets/care/{pet}/understand", headers=riya, json=c)
    assert g(sound="short_high", look="ears_up", now="food_time").json() == {"mood": "playful", "agree": 2, "of": 3, "guess": True}
    assert g(sound="short_high").json()["mood"] is None and g(sound="whine", look="teeth", now="resting").json()["mood"] is None
    assert g(sound="nonsense").status_code == 422 and g().status_code == 422

def test_the_diary_is_the_owners_only_and_goes_with_the_pet(client, riya, admin, pet, on, monkeypatch):
    assert client.post(f"/pets/care/{pet}/moods", headers=riya, json={"mood": "happy"}).json()["moods"][0]["mood"] == "happy"
    assert client.post(f"/pets/care/{pet}/moods", headers=riya, json={"mood": "rich"}).status_code == 422
    assert client.get(f"/pets/care/{pet}", headers=admin).status_code in (403, 404) and client.post(f"/pets/care/{pet}/moods", headers=admin, json={"mood": "sad"}).status_code in (403, 404)
    monkeypatch.setitem(BASE["features"], "petMood", False); r = client.delete(f"/pets/care/{pet}/moods", headers=riya); assert r.json() == {"moods": []}      # deleting stays open
    monkeypatch.setitem(BASE["features"], "petMood", True); client.post(f"/pets/care/{pet}/moods", headers=riya, json={"mood": "calm"}); client.delete(f"/addons/b12/pets/{pet}", headers=riya)
    with SessionLocal() as db: assert not [k for k in db.query(M.KV).filter(M.KV.ns == "petcare").all() if k.key.endswith(pet)]

def test_health_and_food_wait_for_the_vet(client, riya, admin, pet, on):
    assert client.get("/pets/food", headers=riya).status_code == 404 and client.get(f"/pets/care/{pet}", headers=riya).json()["parts"] == {"mood": True, "health": False, "food": False, "raji": False}      # RAJI itself is off here
    put = lambda **b: client.put("/admin/pets/care", headers=admin, json=b).json()
    try:
        assert put(vetName="Dr Test")["vet"] is None      # a name alone no longer opens health or food
        assert put(vetName="Dr Test", vetSource="Clinic notes", checkedOn="2026-12-15")["vet"]["on"] == "2026-12-15"; h = lambda *s: client.post(f"/pets/care/{pet}/health", headers=riya, json={"signs": list(s)}).json()
        assert h()["level"] == "fine" and h("scratching")["level"] == "watch" and h("breath")["level"] == "vet" and h("tired", "eating", "vomit")["level"] == "vet" and "not a diagnosis" in h()["note"] and h()["checked"] == {"by": "Dr Test", "on": "2026-12-15", "source": "Clinic notes"}
        f = client.get("/pets/food?species=dog", headers=riya).json()["foods"]; assert f[0]["verdict"] == "never" and {"Chocolate", "Carrot"} <= {x["name"] for x in f}
        new = [{"name": "Mango", "words": ["mango"], "verdicts": {"dog": "little"}}]
        assert put(vetName="Dr Test", vetSource="Clinic notes", foods=new)["vet"] is None and client.get("/pets/food", headers=riya).status_code == 404      # changed after the check: closed again
        assert put(vetName="Dr Test", vetSource="Clinic notes", checkedOn="2026-12-16", foods=new)["vet"]["name"] == "Dr Test" and "Mango" in {x["name"] for x in client.get("/pets/food", headers=riya).json()["foods"]}
    finally: put(vetName="", foods=[])

def test_raji_answers_only_from_the_checked_list(client, riya, pet, raji, on, checked, monkeypatch):  # noqa: F811
    r = ask(client, riya, "Can Bruno eat grapes?").json(); assert r["kind"] == "pet" and r["verdict"] == "never" and "Dangerous" in r["say"]
    assert ask(client, riya, "can my cat eat chicken").json()["verdict"] == "fine" and ask(client, riya, "can my dog eat jackfruit").json()["verdict"] == "unknown"
    for q in ("can my dog eat chicken bones", "can my dog eat rice with garlic", "can my cat eat chicken and onion"):      # two foods named: the dangerous one counts
        r = ask(client, riya, q).json(); assert r["verdict"] == "never" and "Dangerous" in r["say"], q
    r = ask(client, riya, "my dog is breathing hard").json(); assert r["level"] == "vet" and "Call a vet now" in r["say"]
    assert raji == []      # none of these reached a model
    for q in ("a dog bit me and I am bleeding", "does this collar fit my dog", "what is the capital of France"): assert ask(client, riya, q).json()["kind"] != "pet", q
    client.put("/admin/pets/care", headers={**riya}, json={}); monkeypatch.setitem(BASE["features"], "petFood", False)
    r = ask(client, riya, "can my dog eat grapes").json(); assert "verdict" not in r and "ask a vet" in r["say"]
    monkeypatch.setitem(BASE["features"], "rajiPets", False); assert ask(client, riya, "my dog is breathing hard").json()["kind"] != "pet"
