"""Leaving, silence and a second account never help anybody, and a game never waits for somebody who has gone."""
import pytest
from fastapi import HTTPException
from app import chat_games as G, competitions as C, models as M
from app.db import SessionLocal


def table(game, players, moved=True, conv="match:x", **state):
    g = M.GameSession(id=M.nid("gm"), conv_id=conv, game=game, players=list(players), turn=players[0], created_by=players[0], version=3, status="open",
                      state={**G.new_state(game, players), **({"_moved": True} if moved else {}), **state}, expires_at=M.now_ms() + 3_600_000)
    return g


def goes(g, uid): g.players = [p for p in g.players if p != uid]; g.version += 1; G.left(g, uid)


def test_leaving_a_game_under_way_loses_it():
    g = table("chess", ["a", "b"]); goes(g, "a")
    res = dict(g.state["result"]); sig = res.pop("sig")
    assert g.status == "done" and res["winner"] == "b" and G._GR.verify_result(g.id, g.version, res, sig)
    g = table("chess", ["a", "b"], moved=False); goes(g, "a"); assert g.status == "done" and not g.state.get("result")      # nobody had begun


@pytest.mark.parametrize("game,move", [("ludo", {"roll": True}), ("snakeladder", {"roll": True})])
def test_three_play_on_when_one_leaves(game, move, monkeypatch):
    monkeypatch.setattr(G._GR.ServerRNG, "randint", lambda self, a, b: 2)
    g = table(game, ["a", "b", "c"]); goes(g, "b"); assert g.status == "open" and g.turn == "a"
    G._rules(g, "a", move); assert g.turn == g.state["turn"] == "c"      # past the empty seat
    G._rules(g, "c", move); assert g.turn == "a"
    goes(g, "a"); assert g.status == "done" and g.state["result"]["winner"] == "c"


def test_a_roll_of_somebody_who_left_is_not_played_by_the_next():
    g = table("ludo", ["a", "b", "c"], pending=6, sixes=1); goes(g, "a")
    assert (g.turn, g.state["turn"], g.state["pending"], g.state["sixes"]) == ("b", "b", None, 0)
    g = table("ludo", ["a", "b", "c"], moved=False); goes(g, "a"); assert g.state["players"] == ["b", "c"] and g.turn == "b"


def test_silence_loses_a_competition_match(client, monkeypatch):
    lost = []; monkeypatch.setattr(C, "forfeit", lambda db, g, who: lost.append((g.id, who)))
    with SessionLocal() as db:
        late = table("chess", ["u1", "u2"], conv="comp:c1:m1"); late.turn = "u2"; late.expires_at = M.now_ms() - 5
        live = table("chess", ["u1", "u2"], conv="comp:c1:m2"); db.add_all([late, live]); db.commit(); a, b = late.id, live.id
        G.sweep(db); assert lost == [(a, "u2")] and db.get(M.GameSession, a).status == "expired" and db.get(M.GameSession, b).status == "open"
        G.sweep(db); assert len(lost) == 1
        for i in (a, b): db.delete(db.get(M.GameSession, i))
        db.commit()


def test_one_place_per_person_also_with_two_accounts(monkeypatch):
    U = lambda i: M.User(id=i, email="x@x.in")   # noqa: E731
    monkeypatch.setattr(C, "_member_of", lambda db, cid, uid: uid == "first")
    monkeypatch.setattr("app.signup_proof.theirs", lambda db, email: [U("first"), U("second")])
    with pytest.raises(HTTPException) as e: C._one_each(None, "c", U("second"))
    assert e.value.status_code == 409
    C._one_each(None, "c", U("stranger"))      # typed the address, never proved it: neither kept out nor keeping anybody out


def test_erasing_a_player_leaves_no_name_in_a_judged_game(client):
    from app.erase_extra import _games
    with SessionLocal() as db:
        g = table("ludo", ["u1", "u2", "u3"]); db.add(g); db.commit(); gid = g.id
        _games(db, "u2"); db.commit(); g = db.get(M.GameSession, gid)
        assert "u2" not in str(g.state) and g.players == ["u1", "u3"] and g.state["players"] == ["u1", "gone1", "u3"] and g.status == "open"
        db.delete(g); db.commit()


def test_carrom_takes_a_shot_and_never_a_claim():
    from app.game_rules import Illegal, carrom
    st = carrom.start(["a", "b"])
    with pytest.raises(Illegal, match="update VibeLoop"): carrom.check(st, "a", {"pocketed": ["w"] * 6})
    new, _, res = carrom.check(st, "a", {"x": 0.5, "angle": -1.57, "power": 1.0}); assert res is None and new["log"][-1]["by"] == "a"


def test_a_carrom_match_from_before_is_known_by_its_state():
    g = table("carrom", ["a", "b"]); assert not G.outdated(g)
    g.state = {**g.state, "v": 1}; assert G.outdated(g)
    assert not G.outdated(table("chess", ["a", "b"])) and "carrom" in C.GAMES


def test_who_loses_a_match_whose_time_ran_out(monkeypatch):
    from types import SimpleNamespace
    g = table("carrom", ["a", "b"]); assert G.overdue(g) == "a"
    g.state = {**g.state, "v": 1}; assert G.overdue(g) is None      # it could not be played on: staff decide
    live = M.GameSession(game="badminton", players=["a", "b"], turn="a", state={}); monkeypatch.setattr(G, "REFEREES", {}, raising=False); assert G.overdue(live) is None
    monkeypatch.setattr(G, "REFEREES", {"badminton": SimpleNamespace(absent=lambda st: "b")}, raising=False); assert G.overdue(live) == "b"
