"""R164 L1267 Finish My Line (features.finishMyLine OFF, on top of chatGames): friends add to one sentence in turn; it ends with . ! ? or after 30 parts."""
import pytest
from app import config
from app.config_resolver import BASE
from app.cache import cache
from tests.conftest import login


@pytest.fixture(autouse=True)
def games(monkeypatch): monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "chatGames", True); cache.clear()


def chat(client, h): return client.post("/conv", headers=h, json={"members": ["u2"]}).json()["id"]


def test_off_by_its_own_switch(client, riya):
    assert client.post(f"/conv/{chat(client, riya)}/games", headers=riya, json={"game": "finish"}).status_code == 403


def test_a_sentence_in_turns(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "finishMyLine", True); cache.clear()
    cid = chat(client, riya); u2 = login(client, "u2@demo.vibeloop.app")
    g = client.post(f"/conv/{cid}/games", headers=riya, json={"game": "finish"}).json()
    g = client.post(f"/games/{g['id']}/join", headers=u2).json()
    mv = lambda h, v, m: client.post(f"/games/{g['id']}/move", headers=h, json={"version": v, "move": m})  # noqa: E731
    assert mv(riya, g["version"], "x" * 41).status_code == 400
    r = mv(riya, g["version"], "Once upon a chai"); assert r.status_code == 200, r.text; v = r.json()["version"]
    assert mv(riya, v, "again").status_code in (409, 403)                       # not my turn
    r = mv(u2, v, "the train was late."); assert r.status_code == 200 and r.json()["status"] == "done"
