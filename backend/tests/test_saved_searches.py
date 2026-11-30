"""ONE LIST 923 saved searches: off by default, per person and per module, normalised, capped, never visible to others."""
import pytest
from app.config_resolver import BASE
from app import routes_saved_search
from tests.conftest import login


@pytest.fixture()
def on(monkeypatch): monkeypatch.setitem(BASE["features"], "savedSearches", True)


def test_off_by_default(client, riya):
    assert client.get("/me/saved-searches", headers=riya).status_code == 403
    assert client.post("/me/saved-searches", headers=riya, json={"q": "coffee"}).status_code == 403


def test_save_list_move_to_top_remove(client, riya, on):
    assert client.post("/me/saved-searches", headers=riya, json={"q": "  Filter   Coffee "}).json()["items"][0]["q"] == "filter coffee"
    client.post("/me/saved-searches", headers=riya, json={"q": "#salem"})
    items = client.post("/me/saved-searches", headers=riya, json={"q": "filter coffee"}).json()["items"]
    assert [x["q"] for x in items] == ["filter coffee", "#salem"]                       # again = to the top, no duplicate
    assert client.get("/me/saved-searches?module=hush", headers=riya).json()["items"] == []   # Glow and Hush apart
    assert [x["q"] for x in client.delete("/me/saved-searches?q=FILTER%20coffee", headers=riya).json()["items"]] == ["#salem"]
    assert client.post("/me/saved-searches", headers=riya, json={"q": "   "}).status_code == 400


def test_cap_and_isolation(client, riya, on, monkeypatch):
    monkeypatch.setattr(routes_saved_search, "MAX", 2)
    client.post("/me/saved-searches", headers=riya, json={"q": "a"}); client.post("/me/saved-searches", headers=riya, json={"q": "b"})
    assert client.post("/me/saved-searches", headers=riya, json={"q": "c"}).status_code == 409
    other = login(client, "u4@demo.vibeloop.app")
    assert client.get("/me/saved-searches", headers=other).json()["items"] == []        # nobody else sees my list


def test_signed_out(client):
    assert client.get("/me/saved-searches").status_code == 401
