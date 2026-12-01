"""R51: the 30-game registry is ONE list (the app's games30.json, copied here and kept equal), every game OFF until features.game_<id> is
exactly true, plus the person's own ON/OFF; registry games use game_sessions with min/max players and a rules version."""
import json, pathlib
import pytest
from app import config
from app.config_resolver import BASE
from app.chat_games import REGISTRY, REG, game_open


def test_the_registry_is_the_apps_list():
    here = json.loads((pathlib.Path(__file__).parents[1] / "app/data/games30.json").read_text(encoding="utf-8"))
    app_file = pathlib.Path(__file__).parents[2] / "mobile/src/lib/games30.json"
    if app_file.exists(): assert here == json.loads(app_file.read_text(encoding="utf-8")), "copy mobile/src/lib/games30.json to backend/app/data/"
    assert len(here) == 30 and len({g["id"] for g in here}) == 30 and all(1 <= g["min"] <= g["max"] and len(g["id"]) <= 30 for g in here)


def test_every_game_switch_is_known_and_off():
    from app.feature_registry import _known
    known = _known()
    assert all(f"game_{g['id']}" in known and BASE["features"][f"game_{g['id']}"] is False for g in REGISTRY)


@pytest.fixture()
def chat(client, riya, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "chatGames", True)
    return client.post("/conv", headers=riya, json={"members": ["u2"]}).json()["id"]


def test_a_registry_game_needs_its_switch_and_the_persons_yes(client, riya, chat, monkeypatch):
    assert client.post(f"/conv/{chat}/games", headers=riya, json={"game": "memory"}).status_code == 403          # switch missing: OFF
    monkeypatch.setitem(BASE["features"], "game_memory", True)
    g = client.post(f"/conv/{chat}/games", headers=riya, json={"game": "memory"}); assert g.status_code == 200, g.text
    j = g.json(); assert j["seats"] == REG["memory"]["max"] and j["minPlayers"] == REG["memory"]["min"] and j["rulesVersion"] and j["judged"] is False
    assert client.put("/me/games/memory", headers=riya, json={"on": False}).json() == {"game": "memory", "mine": False, "open": False}
    assert client.post(f"/conv/{chat}/games", headers=riya, json={"game": "memory"}).status_code == 403          # their own OFF
    assert client.post(f"/conv/{chat}/games", headers=riya, json={"game": "nosuchgame"}).status_code == 404
    reg = {x["id"]: x for x in client.get("/games/registry", headers=riya).json()}
    assert len(reg) == 30 and reg["memory"]["open"] is False and reg["memory"]["mine"] is False


def test_a_relayed_game_keeps_order_and_ends_when_told(client, riya, chat, monkeypatch):
    from tests.conftest import login
    monkeypatch.setitem(BASE["features"], "game_quizduel", True)
    g = client.post(f"/conv/{chat}/games", headers=riya, json={"game": "quizduel"}).json()
    u2 = login(client, "u2@demo.vibeloop.app")
    mv = lambda h, v, m: client.post(f"/games/{g['id']}/move", headers=h, json={"version": v, "move": m})
    assert mv(riya, 0, {"a": 1}).status_code == 409                                     # 2 needed
    g = client.post(f"/games/{g['id']}/join", headers=u2).json()
    assert mv(riya, 1, "text").status_code == 400                                       # a move is an object
    r = mv(riya, 1, {"a": 1}).json(); assert r["version"] == 2 and r["turn"] == "u2"
    r = mv(u2, 2, {"end": True, "winner": "u2"}).json(); assert r["status"] == "done" and r["state"]["winner"] == "u2"


def test_the_judged_games_map_to_the_server_engines(client, riya, chat, monkeypatch):
    monkeypatch.setitem(BASE["features"], "game_tictactoe", True)
    g = client.post(f"/conv/{chat}/games", headers=riya, json={"game": "tictactoe"}).json()
    assert g["judged"] is True and g["state"] == {"cells": [None] * 9}
