"""R77: a game in game_rules.RULES is judged move by move (illegal → 400, server-made state, signed result); with no rules package nothing changes."""
import json, types
from app import config, chat_games as G
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M


class Illegal(Exception): pass


def _fake():
    def start(players, rng): return {"v": 1, "players": players, "n": 0}
    def check(st, by, move):
        if move.get("n") != st["n"] + 1: raise Illegal("count up by one")
        n = st["n"] + 1; ps = st["players"]
        return {**st, "n": n}, ps[(ps.index(by) + 1) % len(ps)], ({"winner": by, "draw": False} if n >= 3 else None)
    return types.SimpleNamespace(start=start, check=check, public=lambda st, me: {k: v for k, v in st.items() if k != "secret"})


def test_judged_game_through_the_hook(client, riya, monkeypatch):
    from tests.conftest import login
    gr = types.SimpleNamespace(Illegal=Illegal, sign_result=lambda gid, v, r: f"sig:{gid}:{v}", RULES={})
    monkeypatch.setattr(G, "_GR", gr); monkeypatch.setitem(G.RULES, "chess", _fake())
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "chatGames", True); monkeypatch.setitem(BASE["features"], "game_chess", True)
    cid = client.post("/conv", headers=riya, json={"members": ["u2"]}).json()["id"]; two = login(client, "u2@demo.vibeloop.app")
    g = client.post(f"/conv/{cid}/games", headers=riya, json={"game": "chess"}).json(); assert g["judged"] is True and g["state"]["n"] == 0
    g = client.post(f"/games/{g['id']}/join", headers=two).json(); assert len(g["state"]["players"]) == 2      # rules re-seated
    assert client.post(f"/games/{g['id']}/move", headers=riya, json={"version": g["version"], "move": {"n": 5}}).status_code == 400
    v = g["version"]
    for who, n in ((riya, 1), (two, 2), (riya, 3)):
        r = client.post(f"/games/{g['id']}/move", headers=who, json={"version": v, "move": {"n": n, "uci": "e2e4"}}); assert r.status_code == 200, r.text; v = r.json()["version"]
    j = r.json(); assert j["status"] == "done" and j["state"]["result"]["sig"].startswith("sig:") and "_moved" not in j["state"]
    with SessionLocal() as db: db.query(M.GameSession).filter(M.GameSession.id == g["id"]).delete(); db.commit()


def test_without_rules_nothing_is_judged():
    assert all(G.engine(x) != "rules" for x in G.REG if x not in G.RULES)


def test_real_rules_moksha_patam_waits_then_plays(client, riya, monkeypatch):
    from tests.conftest import login
    if not G.RULES: return
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "chatGames", True); monkeypatch.setitem(BASE["features"], "game_snakeladder", True)
    cid = client.post("/conv", headers=riya, json={"members": ["u2"]}).json()["id"]; two = login(client, "u2@demo.vibeloop.app")
    g = client.post(f"/conv/{cid}/games", headers=riya, json={"game": "mokshapatam"}); assert g.status_code == 200, g.text; g = g.json()
    assert client.post(f"/games/{g['id']}/move", headers=riya, json={"version": g["version"], "move": {"roll": True}}).status_code == 409   # 1 of 2–4
    g = client.post(f"/games/{g['id']}/join", headers=two).json()
    assert client.post(f"/games/{g['id']}/move", headers=riya, json={"version": g["version"], "move": {"roll": 6}}).status_code == 400      # no chosen dice
    r = client.post(f"/games/{g['id']}/move", headers=riya, json={"version": g["version"], "move": {"roll": True}}); assert r.status_code == 200, r.text
    assert len(r.json()["state"]["rolls"]) == 1 and r.json()["turn"] != "usr_riya"
    with SessionLocal() as db: db.query(M.GameSession).filter(M.GameSession.id == g["id"]).delete(); db.commit()


def test_chess_against_the_computer(client, riya, monkeypatch):
    if "chess" not in G.RULES: return
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "chatGames", True); monkeypatch.setitem(BASE["features"], "game_chess", True)
    import sys, types as _t
    monkeypatch.setitem(sys.modules, "app.games_tuning", _t.SimpleNamespace(tuning=lambda db, g: {"timeBudgetMs": 200}))
    g = client.post("/games/computer", headers=riya, json={"game": "chess", "level": 1}); assert g.status_code == 200, g.text; g = g.json()
    assert g["players"][1] == "computer" and g["convId"].startswith("solo:") and "level" not in str(g)
    r = client.post(f"/games/{g['id']}/move", headers=riya, json={"version": g["version"], "move": {"uci": "e2e4"}}); assert r.status_code == 200, r.text
    j = r.json(); assert j["turn"] == "usr_riya" and j["state"]["log_n"] == 2                     # the computer answered at once
    from tests.conftest import login
    assert client.get(f"/games/{g['id']}", headers=login(client, "u2@demo.vibeloop.app")).status_code == 404
    with SessionLocal() as db: db.query(M.GameSession).filter(M.GameSession.id == g["id"]).delete(); db.commit()


def test_the_thinking_time_never_reaches_the_app(client, riya):
    j = client.get("/app-config", headers=riya).json(); j["motion"].pop("effects", None)      # the effects engine's own "strength" is how far a movement goes (motion.effects)
    t = json.dumps(j); assert not any(k in t for k in ("chessComputerMs", "timeBudgetMs", "strength", "difficulty"))


def test_a_second_start_resumes_the_open_computer_game(client, riya, monkeypatch):
    """vibeloop7: an app that lost the game id was locked out for up to 24 h (409). Starting again now returns the open game, same shape, same id."""
    if "chess" not in G.RULES: return
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "chatGames", True); monkeypatch.setitem(BASE["features"], "game_chess", True)
    a = client.post("/games/computer", headers=riya, json={"game": "chess"}); assert a.status_code == 200, a.text
    b = client.post("/games/computer", headers=riya, json={"game": "chess"}); assert b.status_code == 200, b.text
    assert b.json()["id"] == a.json()["id"] and set(b.json()) == set(a.json())
    with SessionLocal() as db: g = db.get(M.GameSession, a.json()["id"]); g.game = "othergame"; db.commit()
    assert client.post("/games/computer", headers=riya, json={"game": "chess"}).status_code == 409      # an open game of another kind is never handed back as chess
    with SessionLocal() as db: g = db.get(M.GameSession, a.json()["id"]); g.game = "chess"; g.status = "done"; db.commit()
    c = client.post("/games/computer", headers=riya, json={"game": "chess"}); assert c.status_code == 200 and c.json()["id"] != a.json()["id"]   # finished: a new one
    with SessionLocal() as db: db.query(M.GameSession).filter(M.GameSession.id.in_([a.json()["id"], c.json()["id"]])).delete(synchronize_session=False); db.commit()
