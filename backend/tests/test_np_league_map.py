"""NP 36 creatorMap + NP 46 stateLeague (glow_lists.py). OFF by default; on = the same counted views as regional trends."""
import pytest
from app import glow_lists as G
from tests.test_glow_lists import on as _on_base  # noqa: F401  the shared rows (author u4, viewers in TN)

@pytest.fixture
def on(_on_base, monkeypatch):
    for k in ("stateLeague", "creatorMap"): monkeypatch.setitem(G.BASE["features"], k, True)

def test_off_by_default(client, riya):
    assert G.BASE["features"]["stateLeague"] is False and G.BASE["features"]["creatorMap"] is False
    assert client.get("/glow/league?state=TN", headers=riya).status_code == 404
    assert client.get("/glow/creator-map", headers=riya).status_code == 404

def test_league_ranks_creators_of_the_picked_state(on, client, riya):
    r = client.get("/glow/league?state=TN", headers=riya); assert r.status_code == 200, r.text
    assert [x["userId"] for x in r.json()["items"]] == ["u4"] and r.json()["items"][0]["rank"] == 1
    assert client.get("/glow/league?state=KA", headers=riya).json()["items"] == []
    assert client.get("/glow/league", headers=riya).json()["note"] == "Pick a state"

def test_creator_map_counts_only(on, client, riya):
    s = client.get("/glow/creator-map", headers=riya).json()["states"]
    assert {"state": "TN", "name": "Tamil Nadu", "creators": 1} in s and all(set(x) == {"state", "name", "creators"} for x in s)
