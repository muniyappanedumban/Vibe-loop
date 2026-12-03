"""Finding a Hood by topic, language and words, the welcome, and saved ones. Who may see a Hood is never widened. Off by default."""
import pytest
from app import config_resolver as R, models as M
from app.cache import cache
from app.db import SessionLocal
from tests.conftest import login

@pytest.fixture
def on(client, monkeypatch):
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(R.BASE["features"], "hoodFind", True); cache.clear(); yield; cache.clear()

@pytest.fixture
def hoods(client, riya, on):
    a = client.post("/towns", headers=riya, json={"name": "Dharmapuri Makers"}).json()["id"]; b = client.post("/towns", headers=riya, json={"name": "Secret Makers", "open": False}).json()["id"]
    for t in (a, b): r = client.put(f"/towns/{t}/meta", headers=riya, json={"tags": ["Wood  Work", "தமிழ்"], "language": "ta", "welcome": "Say hello first"}); assert r.status_code == 200, r.text
    return a, b

def found(client, h, **q): r = client.get("/towns/find", headers=h, params=q); assert r.status_code == 200, r.text; return [x["id"] for x in r.json()["items"]]

def test_off_by_default(client, riya): assert client.get("/towns/find", headers=riya).status_code == 404 and client.get("/me/saved-hoods", headers=riya).status_code == 404

def test_found_by_topic_language_and_words(client, riya, hoods):
    a, b = hoods; other = login(client, "u4@demo.vibeloop.app")
    for q in ({"tag": "wood work"}, {"tag": "தமிழ்"}, {"lang": "ta"}, {"q": "makers"}): assert found(client, other, **q) == [a] and set(found(client, riya, **q)) == {a, b}, q
    assert found(client, other, tag="wood") == [] and found(client, other, q="%") == [] and found(client, other, lang="hi") == []
    assert client.get("/towns/find?lang=xx", headers=other).status_code == 422

def test_who_may_change_and_read(client, riya, hoods):
    a, b = hoods; other = login(client, "u4@demo.vibeloop.app")
    assert client.put(f"/towns/{a}/meta", headers=other, json={"tags": []}).status_code == 404 and client.get(f"/towns/{a}/welcome", headers=other).status_code == 404
    client.post(f"/towns/{a}/join", headers=other); assert client.get(f"/towns/{a}/welcome", headers=other).json()["welcome"] == "Say hello first"
    assert client.put(f"/towns/{a}/meta", headers=other, json={"tags": []}).status_code == 403
    assert client.put(f"/towns/{a}/meta", headers=riya, json={"tags": ["a|b"]}).status_code == 400
    assert client.put(f"/towns/{a}/meta", headers=riya, json={"language": ""}).json() == {"tags": ["wood work", "தமிழ்"], "language": None, "welcome": "Say hello first"}

def test_saved_ones(client, riya, hoods):
    a, b = hoods; other = login(client, "u4@demo.vibeloop.app"); mine = lambda: [x["id"] for x in client.get("/me/saved-hoods", headers=other).json()["items"]]
    assert client.post(f"/me/saved-hoods/{b}", headers=other).status_code == 404      # closed: not even that it exists
    assert client.post(f"/me/saved-hoods/{a}", headers=other).json() == {"saved": True} and mine() == [a]
    with SessionLocal() as db: db.get(M.Town, a).open = False; db.commit()
    assert mine() == []                                                                # closed since
    with SessionLocal() as db: db.get(M.Town, a).open = True; db.commit()
    assert mine() == [a] and client.delete(f"/me/saved-hoods/{a}", headers=other).json() == {"saved": False} and mine() == []

@pytest.mark.parametrize("who", ["blocked by the owner", "blocks the owner", "banned"])
def test_never_shown_to(client, riya, hoods, who):
    a, _ = hoods; other = login(client, "u4@demo.vibeloop.app"); assert a in found(client, other)
    with SessionLocal() as db:
        db.add({"blocked by the owner": M.Edge(user_id="usr_riya", kind="block", target="u4"), "blocks the owner": M.Edge(user_id="u4", kind="block", target="usr_riya")}.get(who) or M.TownBan(town_id=a, user_id="u4", by="usr_riya")); db.commit()
    assert a not in found(client, other) and client.post(f"/me/saved-hoods/{a}", headers=other).status_code == 404
