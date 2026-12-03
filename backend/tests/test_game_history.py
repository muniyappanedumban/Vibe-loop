"""R78 part 3: match history and pairing by how well people play. Both OFF unless the admin turns them on."""
from app import config, chat_games as G, game_history as H, game_play as P, models as M
from app.config_resolver import BASE
from app.db import SessionLocal


def _g(game, players, state, status="done", conv="match:x"): return M.GameSession(id="g", conv_id=conv, game=game, players=players, state=state, status=status)


def _end(by, **k): return {"log": [{"by": by, "m": {"end": True, **k}}]}


def test_who_won():
    o = lambda *a, **k: H.outcome(_g(*a, **k))   # noqa: E731
    assert o("chess", ["a", "b"], {"result": {"winner": "a", "draw": False}}) == ({"a"}, False) and o("chess", ["a", "b"], {"result": {"winner": None, "draw": True}}) == (set(), True)
    assert o("badminton", ["a", "b"], _end("a")) == ({"b"}, False) and o("volleyball4", list("abcd"), _end("c")) == ({"a", "b"}, False)       # whoever gives it up has lost, with their partner
    assert o("badminton", ["a", "b"], {**_end("a"), "claim": {"by": "a", "winner": "a"}}) == (set(), False)                                      # saying so is not enough
    assert o("badminton", ["a", "b"], _end("a"), status="open") is None and o("badminton", ["a"], {"log": []}) == (set(), False)


def test_people_who_play_as_well_meet_first():
    assert H.near(1000, 1090, 0) and not H.near(1000, 1300, 0) and H.near(1000, 1300, 14_000) and not H.near(1000, 2500, 19_000) and H.near(1000, 2500, 20_000)


def _on(mp):
    mp.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); mp.setattr(P, "_band", lambda db, u: "adult")
    for k in ("chatGames", "gameMatch", "game_badminton", "gameHistory", "gameSkill"): mp.setitem(BASE["features"], k, True)


def _clean():
    with SessionLocal() as db: db.query(M.GameSession).filter(M.GameSession.conv_id.like("match:%")).delete(); db.query(M.KV).filter(M.KV.ns.in_((P.QNS, P.FOUND, H.NS))).delete(); db.commit()


def test_off_by_default(client, riya): assert client.get("/me/games/history", headers=riya).status_code == 404 and BASE["features"]["gameSkill"] is False


def test_a_kept_number_can_be_deleted_whatever_the_switches(client, riya):
    with SessionLocal() as db: db.merge(M.KV(ns=H.NS, key="usr_riya", value={"s": {"chess": 1016}})); db.commit()
    assert client.delete("/me/games/history", headers=riya).json() == {"ok": True}
    with SessionLocal() as db: assert db.get(M.KV, (H.NS, "usr_riya")) is None


def test_a_match_is_remembered_for_both_and_can_be_forgotten(client, riya, monkeypatch):
    from tests.conftest import login
    _on(monkeypatch); _clean(); two = login(client, "u2@demo.vibeloop.app"); find = lambda h, **k: client.post("/games/match", headers=h, json={"game": "badminton", **k}).json()   # noqa: E731
    find(riya); g = find(two)["game"]; assert client.post(f"/games/{g['id']}/move", headers=two, json={"version": g["version"], "move": {"end": True}}).status_code == 200
    mine, theirs = (client.get("/me/games/history", headers=h).json() for h in (riya, two))
    assert mine["games"] == [{"game": "badminton", "name": "Badminton", "played": 1, "won": 1, "drawn": 0}] and theirs["games"][0]["won"] == 0
    assert mine["last"][0]["result"] == "won" and theirs["last"][0]["result"] == "lost" and set(mine["last"][0]) == {"game", "name", "at", "result", "against"}      # nobody else is named
    with SessionLocal() as db: assert H.skill(db, "usr_riya", "badminton") == 1016 and H.skill(db, g["players"][1], "badminton") == 984
    assert client.delete("/me/games/history", headers=riya).status_code == 200 and client.get("/me/games/history", headers=riya).json() == {"games": [], "last": []}
    monkeypatch.setitem(BASE["features"], "gameHistory", False); monkeypatch.setitem(BASE["features"], "gameSkill", False)
    find(riya); g = find(two)["game"]; client.post(f"/games/{g['id']}/move", headers=two, json={"version": g["version"], "move": {"end": True}})
    with SessionLocal() as db: assert db.get(M.KV, (H.NS, "usr_riya")) is None                        # OFF: nothing is kept
    _clean()


def test_a_beginner_meets_an_expert_only_after_a_wait(client, riya, monkeypatch):
    from tests.conftest import login
    _on(monkeypatch); _clean(); two = login(client, "u2@demo.vibeloop.app"); find = lambda h, **k: client.post("/games/match", headers=h, json={"game": "badminton", **k}).json()   # noqa: E731
    with SessionLocal() as db: db.merge(M.KV(ns=H.NS, key="usr_riya", value={"s": {"badminton": 1800}})); db.commit()
    assert find(riya)["status"] == "waiting" and find(two)["status"] == "waiting" and find(two, more=True)["status"] == "waiting"
    with SessionLocal() as db: r = db.get(M.KV, (P.QNS, "usr_riya")); r.value = {**r.value, "at": r.value["at"] - 21_000}; db.commit()
    g = find(two, more=True); assert g["status"] == "matched" and find(riya, more=True)["game"]["id"] == g["game"]["id"]      # asking again never starts a second search
    with SessionLocal() as db: assert db.get(M.KV, (P.QNS, "usr_riya")) is None
    _clean()
