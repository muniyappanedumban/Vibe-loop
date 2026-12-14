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
    assert len(reg) == len(REGISTRY) >= 41 and reg["footballmatch"]["open"] is False and reg["memory"]["open"] is False      # the 30 plus games16.json (a new game there adds one) and reg["memory"]["mine"] is False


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
    r = mv(u2, 2, {"end": True, "winner": "u2"}).json(); assert r["status"] == "done" and r["state"]["claim"] == {"by": "u2", "winner": "u2"}


def test_the_judged_games_map_to_the_server_engines(client, riya, chat, monkeypatch):
    monkeypatch.setitem(BASE["features"], "game_tictactoe", True)
    g = client.post(f"/conv/{chat}/games", headers=riya, json={"game": "tictactoe"}).json()
    assert g["judged"] is True and g["state"] == {"cells": [None] * 9}


def test_reads_are_closed_when_the_game_is_off(client, riya, chat, monkeypatch):
    """vibeloop5 HIGH: a game switched OFF (admin or the person's own) isn't readable either."""
    monkeypatch.setitem(BASE["features"], "game_quizduel", True)
    g = client.post(f"/conv/{chat}/games", headers=riya, json={"game": "quizduel"}).json()
    assert client.get(f"/games/{g['id']}", headers=riya).status_code == 200
    client.put("/me/games/quizduel", headers=riya, json={"on": False})
    assert client.get(f"/games/{g['id']}", headers=riya).status_code == 403 and client.get(f"/conv/{chat}/games", headers=riya).json() == []
    client.put("/me/games/quizduel", headers=riya, json={"on": True}); monkeypatch.setitem(BASE["features"], "game_quizduel", False)
    assert client.get(f"/games/{g['id']}", headers=riya).status_code == 403


@pytest.mark.parametrize("move", [{"a" * 20: 1}, {"x": {"deep": 1}}, {"x": "y" * 81}, {"x": [1.5]}, {f"k{i}": 1 for i in range(9)}, {}])
def test_odd_moves_are_refused(client, riya, chat, monkeypatch, move):
    from tests.conftest import login
    monkeypatch.setitem(BASE["features"], "game_quizduel", True)
    g = client.post(f"/conv/{chat}/games", headers=riya, json={"game": "quizduel"}).json()
    client.post(f"/games/{g['id']}/join", headers=login(client, "u2@demo.vibeloop.app"))
    assert client.post(f"/games/{g['id']}/move", headers=riya, json={"version": 1, "move": move}).status_code in (400, 422)


def test_stale_turn_claim_and_leaving_below_the_minimum(client, riya, chat, monkeypatch):
    from tests.conftest import login
    monkeypatch.setitem(BASE["features"], "game_quizduel", True)
    g = client.post(f"/conv/{chat}/games", headers=riya, json={"game": "quizduel"}).json(); u2 = login(client, "u2@demo.vibeloop.app")
    client.post(f"/games/{g['id']}/join", headers=u2)
    mv = lambda h, v, m: client.post(f"/games/{g['id']}/move", headers=h, json={"version": v, "move": m})
    assert mv(u2, 1, {"a": 1}).status_code == 409 and mv(riya, 0, {"a": 1}).status_code == 409      # not their turn; stale version
    r = mv(riya, 1, {"end": True, "winner": "usr_riya"}).json()
    assert r["status"] == "done" and r["state"]["claim"] == {"by": "usr_riya", "winner": "usr_riya"} and "winner" not in r["state"]   # a claim, not the server's word


def test_join_never_across_a_block(client, riya, monkeypatch):
    from tests.conftest import login
    from app.db import SessionLocal
    from app import models as M
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "chatGames", True); monkeypatch.setitem(BASE["features"], "game_drawguess", True)
    cid = client.post("/conv", headers=riya, json={"members": ["u2", "u3"], "title": "g"}).json()["id"]
    with SessionLocal() as db: c = db.get(M.Conv, cid); c.state = {k: {} for k in c.members}; db.commit()
    g = client.post(f"/conv/{cid}/games", headers=riya, json={"game": "drawguess"}).json()
    u3 = login(client, "u3@demo.vibeloop.app")
    assert client.post("/edges/block/u3", headers=riya, json={"on": True}).status_code == 200
    assert client.post(f"/games/{g['id']}/join", headers=u3).status_code == 403


def test_erasing_a_player_takes_their_games_and_words():
    from app.erase_extra import _games
    from app.db import SessionLocal
    from app import models as M
    with SessionLocal() as db:
        db.add_all([M.GameSession(id="gm_e1", conv_id="c", game="quizduel", players=["u7", "u8"], state={"log": []}, created_by="u7", expires_at=M.now_ms() + 3_600_000),
                    M.GameSession(id="gm_e2", conv_id="c", game="quizduel", players=["u8", "u7"], state={"log": [{"by": "u7", "m": {"text": "secret"}, "at": 1}], "claim": {"by": "u7", "winner": "u7"}}, created_by="u8", expires_at=M.now_ms() + 3_600_000)])
        db.commit()
    with SessionLocal() as db: _games(db, "u7"); db.commit()
    with SessionLocal() as db:
        assert db.get(M.GameSession, "gm_e1") is None
        g = db.get(M.GameSession, "gm_e2"); assert g.players == ["u8"] and g.state["log"][0]["m"] == {} and "claim" not in g.state


def test_a_player_who_left_is_scrubbed_on_erasure_too():
    """vibeloop5: an erasure leaves nothing that names the person, also in a game they left before."""
    from app.erase_extra import _games
    from app.db import SessionLocal
    from app import models as M
    with SessionLocal() as db:
        db.add(M.GameSession(id="gm_left", conv_id="c", game="quizduel", players=["u8"], created_by="u8", expires_at=M.now_ms() + 3_600_000,
                             state={"log": [{"by": "u9", "m": {"text": "bye"}, "at": 1}, {"by": "u8", "m": {"a": 1}, "at": 2}]})); db.commit()
    with SessionLocal() as db: _games(db, "u9"); db.commit()
    with SessionLocal() as db:
        log = db.get(M.GameSession, "gm_left").state["log"]; assert log[0] == {"by": "gone", "m": {}, "at": 1} and log[1]["by"] == "u8"


def test_old_games_go_a_week_after_their_end():
    from app.chat_games import sweep
    from app.db import SessionLocal
    from app import models as M
    with SessionLocal() as db:
        db.add(M.GameSession(id="gm_old", conv_id="c", game="guess", players=["u8"], state={}, created_by="u8", expires_at=M.now_ms() - 8 * 86_400_000)); db.commit()
        sweep(db)
    with SessionLocal() as db: assert db.get(M.GameSession, "gm_old") is None
