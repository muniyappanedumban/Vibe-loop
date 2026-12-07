"""R77: the new 16 join the ONE registry (OFF), realtime ticks are fanned out not stored, the host's snapshot, matchmaking with blocks and teen bands."""
import json, pathlib
from app import config, chat_games as G, game_play as P
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M


def test_registry_has_the_new_games_off_and_equal_to_the_app():
    here = json.loads((pathlib.Path(__file__).parents[1] / "app/data/games16.json").read_text(encoding="utf-8"))
    app_file = pathlib.Path(__file__).parents[2] / "mobile/src/lib/games16.json"
    if app_file.exists(): assert here == json.loads(app_file.read_text(encoding="utf-8"))
    for g in here:
        assert G.REG[g["id"]] == g and BASE["features"][f"game_{g['id']}"] is False and g["play"] in ("turn", "realtime")
    old = json.loads((pathlib.Path(__file__).parents[1] / "app/data/games30.json").read_text(encoding="utf-8"))
    assert all(G.REG[g["id"]] == g for g in old) and not ({g["id"] for g in old} & {g["id"] for g in here})   # old ids kept as they were
    assert G.play("carrom") == "realtime" and G.play("chess") == "turn" and G.play("kabaddi2") == "realtime"


def _adults(mp): mp.setattr(P, "_band", lambda db, u: "adult")


def _on(mp, *games):
    mp.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); mp.setitem(BASE["features"], "chatGames", True); mp.setitem(BASE["features"], "gameMatch", True)
    for g in games: mp.setitem(BASE["features"], f"game_{g}", True)


def test_match_then_ticks_and_snapshot(client, riya, monkeypatch):
    from tests.conftest import login
    _on(monkeypatch, "badminton"); _adults(monkeypatch); two = login(client, "u2@demo.vibeloop.app")
    sent = []; monkeypatch.setattr("app.realtime.publish", lambda uids, evt: sent.append((list(uids), evt)))
    assert client.post("/games/match", headers=riya, json={"game": "badminton"}).json()["status"] == "waiting"
    r = client.post("/games/match", headers=two, json={"game": "badminton"}).json(); assert r["status"] == "matched"
    g = r["game"]; assert g["convId"].startswith("match:") and len(g["players"]) == 2
    t = client.post(f"/games/{g['id']}/tick", headers=two, json={"seq": 1, "m": {"x": 10, "y": 20}}); assert t.status_code == 200
    evt = sent[-1][1]; assert evt == {"type": "game.tick", "gid": g["id"], "seq": 1, "from": evt["from"], "m": {"x": 10, "y": 20}} and evt["from"] not in sent[-1][0]
    assert client.post(f"/games/{g['id']}/tick", headers=two, json={"seq": 2, "m": {"say": "hi"}}).status_code == 400          # no words
    assert client.post(f"/games/{g['id']}/tick", headers=two, json={"seq": 2, "m": {"p": list(range(64)), "q": list(range(64)), "r": list(range(64))}}).status_code == 400  # > 512 bytes
    host = riya if g["players"][0] == "usr_riya" else two; guest = two if host is riya else riya
    assert client.put(f"/games/{g['id']}/snapshot", headers=guest, json={"version": g["version"], "state": {"x": 1}}).status_code == 403
    s = client.put(f"/games/{g['id']}/snapshot", headers=host, json={"version": g["version"], "state": {"x": 1}}); assert s.status_code == 200
    assert client.get(f"/games/{g['id']}", headers=guest).json()["state"]["snap"] == {"x": 1}
    v = client.get(f"/games/{g['id']}", headers=host).json()["version"]
    for bad in ({"a": {"b": "free text here"}}, {"a": ["hello there"]}, {"a": float("nan")}):
        import json as _j
        r = client.put(f"/games/{g['id']}/snapshot", headers={**host, "content-type": "application/json"}, content=_j.dumps({"version": v, "state": bad}))
        assert r.status_code in (400, 422), bad
    third = login(client, "u3@demo.vibeloop.app") if True else None
    assert client.get(f"/games/{g['id']}", headers=third).status_code == 404                                                     # not a player
    with SessionLocal() as db: db.query(M.GameSession).filter(M.GameSession.id == g["id"]).delete(); db.commit()


def test_a_missed_event_costs_nobody_their_game(client, riya, monkeypatch):
    from tests.conftest import login
    _on(monkeypatch, "football"); _adults(monkeypatch); two = login(client, "u2@demo.vibeloop.app")
    ask = lambda h: client.get("/games/match/football", headers=h).json(); find = lambda h: client.post("/games/match", headers=h, json={"game": "football"})
    assert ask(riya) == {"status": "none"} and find(riya).json()["status"] == "waiting" and ask(riya) == {"status": "waiting"}
    g = find(two).json()["game"]; assert ask(riya)["game"]["id"] == g["id"] == ask(two)["game"]["id"]
    m = client.post(f"/games/{g['id']}/move", headers=riya, json={"version": g["version"], "move": {"col": 2, "row": 2, "power": 0.85}})
    assert m.status_code == 200 and m.json()["state"]["kicks"][0][0]["result"] == "goal" and m.json()["turn"] != "usr_riya"
    with SessionLocal() as db: db.get(M.GameSession, g["id"]).status = "done"; db.commit()
    assert ask(riya) == {"status": "none"}
    monkeypatch.setitem(BASE["features"], "gameMatch", False); assert find(riya).status_code == 403 and client.get("/games/match/football", headers=riya).status_code == 403
    with SessionLocal() as db: db.query(M.GameSession).filter(M.GameSession.id == g["id"]).delete(); db.query(M.KV).filter(M.KV.ns.in_((P.QNS, P.FOUND))).delete(); db.commit()


def test_play_again_needs_both(client, riya, monkeypatch):
    from tests.conftest import login
    _on(monkeypatch, "football"); _adults(monkeypatch); two = login(client, "u2@demo.vibeloop.app"); third = login(client, "u3@demo.vibeloop.app")
    client.post("/games/match", headers=riya, json={"game": "football"}); g = client.post("/games/match", headers=two, json={"game": "football"}).json()["game"]
    again = lambda h, gid=g["id"]: client.post(f"/games/{gid}/again", headers=h)
    assert again(riya).status_code == 409                                                                                         # still being played
    with SessionLocal() as db: db.get(M.GameSession, g["id"]).status = "done"; db.commit()
    u2 = next(p for p in g["players"] if p != "usr_riya")
    with SessionLocal() as db: db.merge(M.Edge(user_id="usr_riya", kind="block", target=u2)); db.commit()
    assert again(two).status_code == 403 and client.get(f"/games/{g['id']}", headers=riya).json()["again"] is None                  # blocked: not asked, not told
    with SessionLocal() as db: db.query(M.Edge).filter(M.Edge.user_id == "usr_riya", M.Edge.kind == "block", M.Edge.target == u2).delete(); db.commit()
    n = again(riya).json(); assert n["players"] == ["usr_riya"] and again(riya).json()["id"] == n["id"]                                # one new game, only who asked
    assert client.get(f"/games/{g['id']}", headers=two).json()["again"] == n["id"] and again(third).status_code == 404
    j = again(two).json(); assert j["id"] == n["id"] and len(j["players"]) == 2 and j["state"]["kicks"] == [[], []] and j["turn"] == "usr_riya"
    assert client.get("/games/match/football", headers=two).json()["game"]["id"] == n["id"]
    with SessionLocal() as db: o = db.get(M.GameSession, g["id"]); o.players = ["usr_riya"]; db.commit()
    assert again(riya).status_code == 409                                                                                         # the other one left
    with SessionLocal() as db: db.query(M.GameSession).filter(M.GameSession.id.in_([g["id"], n["id"]])).delete(); db.query(M.KV).filter(M.KV.ns.in_((P.QNS, P.FOUND))).delete(); db.commit()


def test_searching_again_after_nobody_came_and_no_game_offered_across_a_block(client, riya, monkeypatch):
    from tests.conftest import login
    _on(monkeypatch, "football"); _adults(monkeypatch); two = login(client, "u2@demo.vibeloop.app")
    find = lambda h: client.post("/games/match", headers=h, json={"game": "football"}).json(); ask = lambda h: client.get("/games/match/football", headers=h).json()
    find(riya)
    with SessionLocal() as db: db.get(M.KV, (P.QNS, "usr_riya")).value = {"game": "football", "at": M.now_ms() - P.WAIT_MS - 1000}; db.commit()
    assert ask(riya) == {"status": "none"}
    assert find(riya)["status"] == "waiting" and ask(riya) == {"status": "waiting"}                       # the old wait is renewed, so others see this person again
    g = find(two)["game"]; assert ask(riya)["game"]["id"] == g["id"]; other = next(p for p in g["players"] if p != "usr_riya")
    with SessionLocal() as db: db.merge(M.Edge(user_id=other, kind="block", target="usr_riya")); db.commit()
    try: assert ask(riya) == {"status": "none"} == ask(two)
    finally:
        with SessionLocal() as db:
            db.query(M.Edge).filter(M.Edge.user_id == other, M.Edge.kind == "block", M.Edge.target == "usr_riya").delete()
            db.query(M.GameSession).filter(M.GameSession.id == g["id"]).delete(); db.query(M.KV).filter(M.KV.ns.in_((P.QNS, P.FOUND))).delete(); db.commit()


def test_an_unanswered_rematch_never_blocks_a_new_search(client, riya, monkeypatch):
    from tests.conftest import login
    _on(monkeypatch, "football"); _adults(monkeypatch); two, third = login(client, "u2@demo.vibeloop.app"), login(client, "u3@demo.vibeloop.app")
    find = lambda h: client.post("/games/match", headers=h, json={"game": "football"}).json(); ask = lambda h: client.get("/games/match/football", headers=h).json()
    find(riya); g = find(two)["game"]
    with SessionLocal() as db: db.get(M.GameSession, g["id"]).status = "done"; db.commit()
    n = client.post(f"/games/{g['id']}/again", headers=riya).json(); assert ask(riya)["game"]["id"] == n["id"]                         # asked, no answer
    assert find(riya)["status"] == "waiting" and ask(riya) == {"status": "waiting"}                                                # not sent back to the empty game
    new = find(third)["game"]; assert ask(riya)["game"]["id"] == new["id"] not in (g["id"], n["id"])
    with SessionLocal() as db: db.query(M.GameSession).filter(M.GameSession.id.in_([g["id"], n["id"], new["id"]])).delete(); db.query(M.KV).filter(M.KV.ns.in_((P.QNS, P.FOUND))).delete(); db.commit()


def test_turn_game_in_a_match_and_no_match_across_a_block_or_bands(client, riya, monkeypatch):
    from tests.conftest import login
    _on(monkeypatch, "chess"); _adults(monkeypatch); two = login(client, "u2@demo.vibeloop.app")
    with SessionLocal() as db:
        u2 = db.scalar(__import__("sqlalchemy").select(M.User).where(M.User.email == "u2@demo.vibeloop.app"))
        db.merge(M.Edge(user_id="usr_riya", kind="block", target=u2.id)); db.commit(); u2id = u2.id
    assert client.post("/games/match", headers=riya, json={"game": "chess"}).json()["status"] == "waiting"
    assert client.post("/games/match", headers=two, json={"game": "chess"}).json()["status"] == "waiting"                    # blocked: never paired
    with SessionLocal() as db:
        db.query(M.Edge).filter(M.Edge.user_id == "usr_riya", M.Edge.kind == "block").delete(); db.commit()
    monkeypatch.setattr(P, "_band", lambda db, u: "teen" if u.id == "usr_riya" else "adult")
    assert client.post("/games/match", headers=riya, json={"game": "chess"}).json()["status"] == "waiting"                   # teen ≠ adult
    assert client.post("/games/match", headers=two, json={"game": "chess"}).json()["status"] == "waiting"
    monkeypatch.setattr(P, "_band", lambda db, u: "adult")
    r = client.post("/games/match", headers=riya, json={"game": "chess"}).json(); assert r["status"] == "matched"
    g = r["game"]; first = riya if g["players"][0] == "usr_riya" else two
    assert client.post(f"/games/{g['id']}/tick", headers=first, json={"seq": 1, "m": {"a": 1}}).status_code == 400          # turn game: no ticks
    assert client.post(f"/games/{g['id']}/move", headers=first, json={"version": g["version"], "move": {"uci": "e2e4"} if G.judged("chess") else {"from": 12, "to": 28}}).status_code == 200
    assert client.delete("/games/match/chess", headers=riya).status_code == 200
    with SessionLocal() as db:
        db.query(M.GameSession).filter(M.GameSession.id == g["id"]).delete(); db.query(M.KV).filter(M.KV.ns == P.QNS).delete(); db.commit()
    from app import erase_extra as E; assert P.QNS in E.BY_PERSON and u2id


def test_off_by_default(client, riya):
    assert client.post("/games/match", headers=riya, json={"game": "carrom"}).status_code == 403


def test_no_age_no_strangers_and_one_wait_per_person(client, riya, monkeypatch):
    _on(monkeypatch, "carrom", "chess")
    monkeypatch.setattr(P, "_band", lambda db, u: None)
    assert client.post("/games/match", headers=riya, json={"game": "carrom"}).status_code == 403
    _adults(monkeypatch)
    assert client.post("/games/match", headers=riya, json={"game": "carrom"}).json()["status"] == "waiting"
    assert client.post("/games/match", headers=riya, json={"game": "chess"}).json()["status"] == "waiting"
    with SessionLocal() as db:
        rows = db.query(M.KV).filter(M.KV.ns == P.QNS).all(); assert [(r.key, r.value["game"]) for r in rows] == [("usr_riya", "chess")]
        db.query(M.KV).filter(M.KV.ns == P.QNS).delete(); db.commit()


def test_match_sweep_runs():
    with SessionLocal() as db: assert P.sweep(db) >= 0


def test_retired_games_stay_listed_but_closed(client, riya, monkeypatch):
    _on(monkeypatch, "kabaddi2", "gillidanda", "chess")
    reg = {x["id"]: x for x in client.get("/games/registry", headers=riya).json()}
    assert {"kabaddi", "gillidanda", "kabaddi2", "gillidanda2"} <= set(reg) and not reg["kabaddi2"]["open"] and reg["kabaddi2"]["retired"]
    assert reg["chess"]["open"] and not reg["chess"]["retired"]
    _adults(monkeypatch)
    assert client.post("/games/match", headers=riya, json={"game": "kabaddi2"}).status_code == 403


def test_badminton_doubles_is_four_people_behind_badmintons_own_switch(client, riya, monkeypatch):
    from tests.conftest import login
    assert all(f"game_{g}" not in BASE["features"] and G.seats(g) == G.min_players(g) == 4 and G.play(g) == "realtime" for g in ("badminton4", "volleyball4"))
    _on(monkeypatch); _adults(monkeypatch); find = lambda h: client.post("/games/match", headers=h, json={"game": "badminton4"})
    assert find(riya).status_code == 403                                                      # badminton is off
    _on(monkeypatch, "badminton")
    hs = [riya, *(login(client, f"u{i}@demo.vibeloop.app") for i in (2, 3, 4))]
    r = [find(h).json() for h in hs]; assert [x["status"] for x in r] == ["waiting"] * 3 + ["matched"]
    g = r[3]["game"]; assert len(g["players"]) == 4 and g["seats"] == 4
    sent = []; monkeypatch.setattr("app.realtime.publish", lambda uids, evt: sent.append((list(uids), evt)))
    assert client.post(f"/games/{g['id']}/tick", headers=riya, json={"seq": 1, "m": {"n": 1, "v": [0] * 18}}).status_code == 200 and len(sent[-1][0]) == 3
    assert client.post(f"/games/{g['id']}/move", headers=hs[2], json={"version": g["version"], "move": {"end": True}}).json()["status"] == "done"
    with SessionLocal() as db: db.query(M.GameSession).filter(M.GameSession.id == g["id"]).delete(); db.commit()


def test_leaving_before_everybody_has_come_does_not_end_it_for_the_others(client, riya):
    with SessionLocal() as db:
        g = M.GameSession(conv_id="match:t4", game="badminton4", players=["usr_x", "usr_riya"], state={"log": []}, turn="usr_x", created_by="usr_x", expires_at=M.now_ms() + 60_000); db.add(g); db.commit(); gid = g.id
    r = client.post(f"/games/{gid}/leave", headers=riya).json(); assert r["status"] == "open" and r["players"] == ["usr_x"]
    with SessionLocal() as db: db.query(M.GameSession).filter(M.GameSession.id == gid).delete(); db.commit()


def test_stopping_one_search_leaves_a_newer_one_for_another_game(client, riya, monkeypatch):
    _on(monkeypatch, "volleyball"); _adults(monkeypatch)
    for g in ("volleyball", "volleyball4"): assert client.post("/games/match", headers=riya, json={"game": g}).json()["status"] == "waiting"
    client.delete("/games/match/volleyball", headers=riya); assert client.get("/games/match/volleyball4", headers=riya).json()["status"] == "waiting"
    client.delete("/games/match/volleyball4", headers=riya); assert client.get("/games/match/volleyball4", headers=riya).json()["status"] == "none"
