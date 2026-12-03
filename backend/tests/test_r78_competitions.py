"""R78: competitions OFF by default; staff create/open/start with a reason; a solo bracket of 2 played with REAL chess rules ends with the
signed result moving the bracket on and verified badges; byes advance; passport visibility; nobody grants themselves a badge."""
import pytest
from app import config, competitions as C
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M
import pytest


def _on(mp):
    mp.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("competitions", "gamingPassport", "chatGames", "game_chess"): mp.setitem(BASE["features"], k, True)
    mp.setattr("app.adult.is_known_adult", lambda u: True); mp.setattr("app.adult.is_minor", lambda u: False)


def test_off_by_default(client, riya):
    assert client.get("/competitions", headers=riya).status_code == 404 and client.get("/me/passport", headers=riya).status_code == 404


def test_a_bracket_played_with_real_chess(client, riya, admin, monkeypatch):
    from tests.conftest import login
    from app import chat_games as G
    if "chess" not in G.RULES: return
    _on(monkeypatch); two = login(client, "u2@demo.vibeloop.app")
    assert client.post("/admin/competitions", headers=riya, json={"game": "chess", "title": "Cup", "reason": "weekly cup"}).status_code == 403
    for g in ("football", "cricket"):   # judged, but timed on the phone: never for a prize
        assert client.post("/admin/competitions", headers=admin, json={"game": g, "title": "Cup", "reason": "weekly cup"}).status_code == 422
    c = client.post("/admin/competitions", headers=admin, json={"game": "chess", "title": "Chennai Chess Cup", "entryMax": 8, "reason": "first weekly cup"}).json()
    assert client.post(f"/competitions/{c['id']}/entries", headers=riya, json={}).status_code == 404          # still a draft
    assert client.post(f"/admin/competitions/{c['id']}/open", headers=admin, json={"reason": "entries open"}).json()["status"] == "open"
    assert client.post(f"/competitions/{c['id']}/entries", headers=riya, json={}).status_code == 200
    assert client.post(f"/competitions/{c['id']}/entries", headers=riya, json={}).status_code == 409
    assert client.post(f"/competitions/{c['id']}/entries", headers=two, json={}).status_code == 200
    assert client.post(f"/admin/competitions/{c['id']}/start", headers=admin, json={"reason": "go"}).status_code == 422          # a reason is needed
    assert client.post(f"/admin/competitions/{c['id']}/start", headers=admin, json={"reason": "cup starts now"}).json()["status"] == "running"
    one = client.get(f"/competitions/{c['id']}", headers=riya).json(); m = one["matches"][0]; sid = m["sessionId"]; assert sid
    g = client.get(f"/games/{sid}", headers=riya).json(); white = riya if g["players"][0] == "usr_riya" else two; black = two if white is riya else riya
    v = g["version"]
    for who, mv in ((white, "f2f3"), (black, "e7e5"), (white, "g2g4"), (black, "d8h4")):                 # fool's mate: black wins
        r = client.post(f"/games/{sid}/move", headers=who, json={"version": v, "move": {"uci": mv}}); assert r.status_code == 200, r.text; v = r.json()["version"]
    done = client.get(f"/competitions/{c['id']}", headers=riya).json()
    assert done["status"] == "done" and done["matches"][0]["winner"]
    loser_me = white is riya
    p = client.get("/me/passport", headers=riya).json()
    assert p["competitions"]["finished"] == 1 and p["competitions"]["won"] == (0 if loser_me else 1) and all(b["verified"] for b in p["badges"])
    assert client.get("/users/usr_riya/passport", headers=two).status_code == 404                        # private by default
    assert client.put("/me/passport", headers=riya, json={"visibility": "public"}).status_code == 200
    assert client.get("/users/usr_riya/passport", headers=two).status_code == 200
    with SessionLocal() as db:
        for T in (C.Badge, C.CompetitionMatch, C.CompetitionEntry, C.Competition): db.query(T).delete()
        db.query(M.GameSession).filter(M.GameSession.id == sid).delete(); db.commit()


def test_a_ludo_match_between_two_phones(client, riya, admin, monkeypatch):
    """The server rolls; only the person whose turn it is plays; the last piece home moves the bracket on."""
    from tests.conftest import login
    _on(monkeypatch); monkeypatch.setitem(BASE["features"], "game_ludo", True); two = login(client, "u2@demo.vibeloop.app")
    for g in ("ludo", "mokshapatam"): assert client.post("/admin/competitions", headers=admin, json={"game": g, "title": "Dice Cup", "reason": "weekly cup"}).status_code == 422      # dice: no competitions
    monkeypatch.setattr(C, "GAMES", {"ludo"})                        # the match itself works, for when it is allowed
    r = client.post("/admin/competitions", headers=admin, json={"game": "ludo", "title": "Ludo Cup", "reason": "weekly cup"}); assert r.status_code == 200, r.text; cid = r.json()["id"]
    client.post(f"/admin/competitions/{cid}/open", headers=admin, json={"reason": "entries open"})
    for h in (riya, two): assert client.post(f"/competitions/{cid}/entries", headers=h, json={}).status_code == 200
    assert client.post(f"/admin/competitions/{cid}/start", headers=admin, json={"reason": "starts now"}).status_code == 200
    sid = client.get(f"/competitions/{cid}", headers=riya).json()["matches"][0]["sessionId"]; g = client.get(f"/games/{sid}", headers=riya).json()
    first = g["players"][0]; a, b = (riya, two) if first == "usr_riya" else (two, riya); play = lambda h, v, mv: client.post(f"/games/{sid}/move", headers=h, json={"version": v, "move": mv})   # noqa: E731
    assert play(b, g["version"], {"roll": True}).status_code == 409 and play(a, g["version"], {"roll": 6}).status_code != 200        # not their turn; nobody names their own roll
    r = play(a, g["version"], {"roll": True}); assert r.status_code == 200 and r.json()["state"]["rolls"][-1] in range(1, 7)
    with SessionLocal() as db:                                       # one step from winning
        x = db.get(M.GameSession, sid); x.state = {**x.state, "turn": first, "pending": 1, "steps": {**x.state["steps"], first: [57, 57, 57, 56]}}; x.turn = first; v = x.version; db.commit()
    r = play(a, v, {"token": 3}); assert r.status_code == 200 and r.json()["state"]["result"]["winner"] == first, r.text
    done = client.get(f"/competitions/{cid}", headers=riya).json(); assert done["status"] == "done" and done["matches"][0]["winner"]
    with SessionLocal() as db:
        for T in (C.Badge, C.CompetitionMatch, C.CompetitionEntry, C.Competition): db.query(T).delete()
        db.query(M.GameSession).filter(M.GameSession.id == sid).delete(); db.commit()


def test_three_entries_one_bye(client, admin, monkeypatch):
    _on(monkeypatch)
    with SessionLocal() as db:
        c = C.Competition(game="chess", title="t", created_by="x", status="open"); db.add(c); db.flush()
        for i, uid in enumerate(("usr_riya", "u2", "u3")): db.add(C.CompetitionEntry(competition_id=c.id, name=f"e{i}", captain_id=uid, members=[uid]))
        db.commit(); cid = c.id
    assert client.post(f"/admin/competitions/{cid}/start", headers=admin, json={"reason": "go now"}).status_code == 200
    with SessionLocal() as db:
        ms = db.query(C.CompetitionMatch).filter(C.CompetitionMatch.competition_id == cid).all()
        assert len([m for m in ms if m.round == 1]) == 2 and sum(1 for m in ms if m.round == 1 and m.session_id) == 1    # one played, one bye
        r2 = [m for m in ms if m.round == 2]; assert r2 and (r2[0].a_entry or r2[0].b_entry)                             # the bye went through
        for T in (C.CompetitionMatch, C.CompetitionEntry, C.Competition): db.query(T).delete()
        db.query(M.GameSession).filter(M.GameSession.conv_id.like("comp:%")).delete(synchronize_session=False); db.commit()


# ---- vibeloop5's read: each case below was red on 9bd72f1e ----
def _comp(db, n, kind="solo"):
    c = C.Competition(game="chess", title="t", created_by="x", status="open", kind=kind); db.add(c); db.flush()
    us = []
    for i in range(n):
        uid = f"usr_cp{i}"
        if not db.get(M.User, uid): db.add(M.User(id=uid, email=f"{uid}@x.co", handle=f"@{uid}", name=uid, password_hash="!", role="creator", profile={}, settings={}))
        us.append(uid)
    db.flush()
    for uid in us: db.add(C.CompetitionEntry(competition_id=c.id, name=uid, captain_id=uid, members=[uid]))
    db.commit(); return c.id, us


def _clean(db):
    for T in (C.Badge, C.CompetitionMatch, C.CompetitionEntry, C.Competition): db.query(T).delete()
    db.query(M.GameSession).filter(M.GameSession.conv_id.like("comp:%")).delete(synchronize_session=False)
    db.query(M.Edge).filter(M.Edge.kind == "block", M.Edge.user_id.like("usr_cp%")).delete(synchronize_session=False); db.commit()


def _finish(db, cid, winner_side="a"):
    """Ends every playable match by the rules' own signed result (as chat_games does after a final move)."""
    from app import chat_games as G
    for _ in range(20):
        m = db.query(C.CompetitionMatch).filter(C.CompetitionMatch.competition_id == cid, C.CompetitionMatch.session_id.isnot(None), C.CompetitionMatch.winner_entry.is_(None)).first()
        if not m: return
        g = db.get(M.GameSession, m.session_id); w = g.players[0 if winner_side == "a" else 1]
        res = {"winner": w, "draw": False, "scores": {}}; g.version += 1
        g.state = {**g.state, "result": {**res, "sig": G._GR.sign_result(g.id, g.version, res)}}; g.status = "done"
        C.on_result(db, g); db.commit()


def test_critical_a_bye_never_wins_before_anyone_plays(client, admin, monkeypatch):
    _on(monkeypatch)
    from app import chat_games as G
    if "chess" not in G.RULES: return
    with SessionLocal() as db: cid, us = _comp(db, 5)
    assert client.post(f"/admin/competitions/{cid}/start", headers=admin, json={"reason": "go now"}).status_code == 200
    with SessionLocal() as db:
        c = db.get(C.Competition, cid); assert c.status == "running"                                    # not "done" after the draw
        assert not db.query(C.Badge).filter(C.Badge.code == "comp_winner").count()
        assert db.query(C.CompetitionMatch).filter(C.CompetitionMatch.competition_id == cid).count() == 7   # 4 + 2 + 1 created up front
        _finish(db, cid)
        c = db.get(C.Competition, cid); assert c.status == "done"
        assert db.query(C.Badge).filter(C.Badge.code == "comp_winner").count() == 1
        assert db.query(C.CompetitionMatch).filter(C.CompetitionMatch.competition_id == cid, C.CompetitionMatch.session_id.isnot(None)).count() == 4   # 5 players → 4 real games
        _clean(db)


def test_a_forged_result_moves_nothing(client, admin, monkeypatch):
    _on(monkeypatch)
    from app import chat_games as G
    if "chess" not in G.RULES: return
    with SessionLocal() as db: cid, us = _comp(db, 2)
    client.post(f"/admin/competitions/{cid}/start", headers=admin, json={"reason": "go now"})
    with SessionLocal() as db:
        m = db.query(C.CompetitionMatch).filter(C.CompetitionMatch.competition_id == cid).first(); g = db.get(M.GameSession, m.session_id)
        g.state = {**g.state, "result": {"winner": g.players[0], "draw": False, "sig": "0" * 64}}; g.status = "done"
        C.on_result(db, g); db.commit(); assert db.get(C.CompetitionMatch, m.id).winner_entry is None
        _clean(db)


def test_leaving_the_game_is_a_forfeit_and_erasure_is_a_walkover(client, admin, monkeypatch):
    _on(monkeypatch)
    from app import chat_games as G
    if "chess" not in G.RULES: return
    with SessionLocal() as db: cid, us = _comp(db, 4)
    client.post(f"/admin/competitions/{cid}/start", headers=admin, json={"reason": "go now"})
    with SessionLocal() as db:
        ms = db.query(C.CompetitionMatch).filter(C.CompetitionMatch.competition_id == cid, C.CompetitionMatch.round == 1).order_by(C.CompetitionMatch.slot).all()
        g = db.get(M.GameSession, ms[0].session_id); C.forfeit(db, g, g.players[0]); db.commit()
        assert db.get(C.CompetitionMatch, ms[0].id).result_sig == "forfeit"
        g2 = db.get(M.GameSession, ms[1].session_id); gone = g2.players[1]
        C.erase(db, gone); db.commit()
        g2.version += 1; res = {"winner": None, "draw": True, "scores": {}}
        g2.state = {**g2.state, "result": {**res, "sig": G._GR.sign_result(g2.id, g2.version, res)}}; g2.status = "done"
        C.on_result(db, g2); db.commit()
        assert db.get(C.CompetitionMatch, ms[1].id).result_sig == "walkover"                                # no crash, the other goes through
        _clean(db)


def test_blocked_people_are_kept_apart(client, admin, monkeypatch):
    _on(monkeypatch)
    from app import chat_games as G
    if "chess" not in G.RULES: return
    with SessionLocal() as db:
        cid, us = _comp(db, 2); db.add(M.Edge(user_id=us[0], kind="block", target=us[1])); db.commit()
    assert client.post(f"/admin/competitions/{cid}/start", headers=admin, json={"reason": "go now"}).status_code == 409      # no fair draw
    with SessionLocal() as db:
        cid2, us2 = None, None
        _clean(db)
    with SessionLocal() as db:
        cid, us = _comp(db, 4); db.add(M.Edge(user_id=us[0], kind="block", target=us[1])); db.commit()
    assert client.post(f"/admin/competitions/{cid}/start", headers=admin, json={"reason": "go now"}).status_code == 200
    with SessionLocal() as db:
        for m in db.query(C.CompetitionMatch).filter(C.CompetitionMatch.competition_id == cid, C.CompetitionMatch.round == 1):
            assert {db.get(C.CompetitionEntry, m.a_entry).captain_id, db.get(C.CompetitionEntry, m.b_entry).captain_id} != {us[0], us[1]}
        _clean(db)


def test_no_entry_gets_two_byes_and_decide_only_on_stuck_full_matches(client, admin, monkeypatch):
    _on(monkeypatch)
    from app import chat_games as G
    if "chess" not in G.RULES: return
    for _ in range(5):
        with SessionLocal() as db: cid, us = _comp(db, 5)
        client.post(f"/admin/competitions/{cid}/start", headers=admin, json={"reason": "go now"})
        with SessionLocal() as db:
            r1 = db.query(C.CompetitionMatch).filter(C.CompetitionMatch.competition_id == cid, C.CompetitionMatch.round == 1).all()
            assert sum(1 for m in r1 if bool(m.a_entry) != bool(m.b_entry)) == 3 and not any(not m.a_entry and not m.b_entry for m in r1)   # 3 byes, never 2 empties together
            r2 = db.query(C.CompetitionMatch).filter(C.CompetitionMatch.competition_id == cid, C.CompetitionMatch.round == 2).all()
            waiting = next(m for m in r2 if not m.session_id)
            if waiting.a_entry:                                                   # one side known, the other still playing: no deciding now
                r = client.post(f"/admin/competitions/{cid}/matches/{waiting.id}/decide", headers=admin, json={"winnerEntry": waiting.a_entry, "reason": "too early"})
                assert r.status_code == 409
            _clean(db)


def test_erasing_a_captain_mid_game_is_a_walkover(client, admin, monkeypatch):
    _on(monkeypatch)
    from app import chat_games as G
    if "chess" not in G.RULES: return
    with SessionLocal() as db: cid, us = _comp(db, 2)
    client.post(f"/admin/competitions/{cid}/start", headers=admin, json={"reason": "go now"})
    with SessionLocal() as db:
        m = db.query(C.CompetitionMatch).filter(C.CompetitionMatch.competition_id == cid).first(); g = db.get(M.GameSession, m.session_id)
        C.erase(db, g.players[0]); db.commit()
        assert db.get(C.CompetitionMatch, m.id).result_sig == "walkover" and db.get(C.Competition, cid).status == "done"
        _clean(db)


def test_a_leaving_person_cant_enter_or_join(client, riya, admin, monkeypatch):
    """leaving.py: while a deletion waits nothing new starts. Entering and joining a team are refused; cancelling the deletion opens them again."""
    _on(monkeypatch)
    for kind in ("solo", "team"):
        c = client.post("/admin/competitions", headers=admin, json={"game": "chess", "title": f"Leave {kind}", "kind": kind, "entryMax": 8, "reason": "leaving test"}).json()
        client.post(f"/admin/competitions/{c['id']}/open", headers=admin, json={"reason": "entries open"})
        with SessionLocal() as db: u = db.get(M.User, "usr_riya"); u.settings = {**(u.settings or {}), "deleteAt": 2**45}; db.commit()
        assert client.post(f"/competitions/{c['id']}/entries", headers=riya, json={"name": "Team R"}).status_code == 403
        if kind == "team":
            e = client.post(f"/competitions/{c['id']}/entries", headers=admin, json={"name": "Team A"}).json()
            assert client.post(f"/competitions/{c['id']}/entries/{e['id']}/join", headers=riya, json={}).status_code == 403
        with SessionLocal() as db: u = db.get(M.User, "usr_riya"); s = dict(u.settings); s.pop("deleteAt"); u.settings = s; db.commit()
        assert client.post(f"/competitions/{c['id']}/entries", headers=riya, json={"name": "Team R"}).status_code == 200


def test_the_lists_the_screens_need(client, riya, admin, monkeypatch):
    """Staff see drafts and the entries' ids; a person finds a team to join, never one with somebody they blocked."""
    from tests.conftest import login
    _on(monkeypatch); two = login(client, "u2@demo.vibeloop.app"); me2 = client.get("/me", headers=two).json()["id"]
    assert client.get("/admin/competitions", headers=riya).status_code == 403
    c = client.post("/admin/competitions", headers=admin, json={"game": "chess", "title": "Team cup", "kind": "team", "teamMin": 1, "teamMax": 3, "reason": "a team cup"}).json()
    assert [x["status"] for x in client.get("/admin/competitions", headers=admin).json()["items"] if x["id"] == c["id"]] == ["draft"]
    assert client.get("/admin/competitions/nope", headers=admin).status_code == 404
    client.post(f"/admin/competitions/{c['id']}/open", headers=admin, json={"reason": "entries open"})
    t = client.post(f"/competitions/{c['id']}/entries", headers=two, json={"name": "Night owls"}).json()
    one = lambda who: client.get(f"/competitions/{c['id']}", headers=who).json()
    assert one(riya)["teams"] == [{"id": t["id"], "name": "Night owls", "members": 1, "mine": False}] and one(riya)["in"] is False
    assert client.post(f"/competitions/{c['id']}/entries/{t['id']}/join", headers=riya).status_code == 200
    assert one(riya)["in"] is True and one(riya)["myName"] == "Night owls"
    assert client.delete(f"/competitions/{c['id']}/entries/mine", headers=riya).status_code == 200
    client.post(f"/edges/block/{me2}", headers=riya); assert one(riya)["teams"] == []; client.post(f"/edges/block/{me2}", headers=riya)
    client.post(f"/admin/competitions/{c['id']}/cancel", headers=admin, json={"reason": "test is over"})
    with SessionLocal() as db:
        for T in (C.CompetitionMatch, C.CompetitionEntry, C.Competition): db.query(T).delete()
        db.commit()


def test_somebody_leaving_or_erased_is_not_named(client, riya, admin, monkeypatch):
    """A solo entry is called by the player's @ID: others see "Player" while they leave, and the saved name goes with the account."""
    _on(monkeypatch)
    with SessionLocal() as db: cid, us = _comp(db, 2)
    client.post(f"/admin/competitions/{cid}/start", headers=admin, json={"reason": "go now"})
    names = lambda: {m[k] for m in client.get(f"/competitions/{cid}", headers=riya).json()["matches"] for k in ("a", "b")}      # noqa: E731
    with SessionLocal() as db:
        x = db.get(M.User, us[0]); e = db.query(C.CompetitionEntry).filter_by(competition_id=cid, captain_id=x.id).one(); e.name = x.handle; h, old = x.handle, dict(x.settings or {}); db.commit()
    assert h in names()
    with SessionLocal() as db: db.get(M.User, us[0]).settings = {**old, "deleteAt": 2**45}; db.commit()
    try: assert h not in names() and "Player" in names()
    finally:
        with SessionLocal() as db: db.get(M.User, us[0]).settings = old; db.commit()
    with SessionLocal() as db:
        C.erase(db, us[0]); db.commit()
        assert h not in {e.name for e in db.query(C.CompetitionEntry).filter_by(competition_id=cid)}; _clean(db)


def _erased(uid):
    """The real account deletion, not only this module's part of it."""
    from app.routes_trust import purge_user
    with SessionLocal() as db: purge_user(db, db.get(M.User, uid), "test"); db.commit()


def test_a_deleted_captain_leaves_the_team_to_the_others(client, riya, admin, monkeypatch):
    _on(monkeypatch)
    with SessionLocal() as db:
        cid, us = _comp(db, 2, "team"); e = db.query(C.CompetitionEntry).filter_by(captain_id=us[0]).one()
        e.name, e.members = db.get(M.User, us[0]).handle, list(us); eid = e.id; db.query(C.CompetitionEntry).filter(C.CompetitionEntry.captain_id == us[1]).delete(); db.commit()
    _erased(us[0])
    with SessionLocal() as db:
        e = db.get(C.CompetitionEntry, eid); assert e and (e.captain_id, e.members, e.name, e.status) == (us[1], [us[1]], "Team", "in"); _clean(db)


def test_a_deleted_player_gives_the_other_the_match_and_no_name_stays(client, riya, admin, monkeypatch):
    _on(monkeypatch)
    from app import chat_games as G
    if "chess" not in G.RULES: return
    with SessionLocal() as db:
        cid, us = _comp(db, 2)
        for x in us: db.query(C.CompetitionEntry).filter_by(captain_id=x).one().name = db.get(M.User, x).handle
        db.commit()
    client.post(f"/admin/competitions/{cid}/start", headers=admin, json={"reason": "go now"})
    with SessionLocal() as db: h = db.get(M.User, us[0]).handle
    _erased(us[0])
    with SessionLocal() as db:
        es = {e.captain_id: e for e in db.query(C.CompetitionEntry).filter_by(competition_id=cid)}; m = db.query(C.CompetitionMatch).filter_by(competition_id=cid).one()
        assert (es[us[0]].name, es[us[0]].status, m.result_sig, m.winner_entry) == ("Player", "gone", "walkover", es[us[1]].id) and h not in {e.name for e in es.values()}; _clean(db)


@pytest.mark.parametrize("game,fast", [("badminton", 9), ("volleyball", 12)])
def test_a_live_competition_is_decided_by_the_referee(client, riya, admin, monkeypatch, game, fast):
    import json, pathlib
    from tests.conftest import login
    from app import chat_games as G
    _on(monkeypatch); monkeypatch.setitem(G.BASE["features"], f"game_{game}", True); two = login(client, "u2@demo.vibeloop.app"); who = {}
    c = client.post("/admin/competitions", headers=admin, json={"game": game, "title": "Shuttle Cup", "entryMax": 4, "reason": "weekly cup"}).json()
    client.post(f"/admin/competitions/{c['id']}/open", headers=admin, json={"reason": "entries open"})
    for h in (riya, two): assert client.post(f"/competitions/{c['id']}/entries", headers=h, json={}).status_code == 200
    assert client.post(f"/admin/competitions/{c['id']}/start", headers=admin, json={"reason": "cup starts now"}).json()["status"] == "running"
    gid = client.get(f"/competitions/{c['id']}", headers=riya).json()["matches"][0]["sessionId"]; g = client.get(f"/games/{gid}", headers=riya).json()
    for h in (riya, two): who[client.get("/me", headers=h).json()["id"]] = h
    ph = [who[p] for p in g["players"]]
    assert client.post(f"/games/{gid}/move", headers=ph[0], json={"version": g["version"], "move": {"end": True, "winner": g["players"][0]}}).status_code == 409    # nobody just claims it
    assert client.put(f"/games/{gid}/snapshot", headers=ph[0], json={"version": g["version"], "state": {"ref": 1}}).status_code == 400
    sent = []; monkeypatch.setattr("app.realtime.publish", lambda uids, evt: sent.append(evt))
    tick = lambda i, n, v: client.post(f"/games/{gid}/tick", headers=ph[i], json={"seq": n, "m": {"n": n, "v": v}}).status_code   # noqa: E731
    clock = [G.M.now_ms()]; monkeypatch.setattr(f"app.game_rules.{game}_ref.LATE", 60.0); base = clock[0] + 5000; monkeypatch.setattr("app.models.now_ms", lambda: clock[0])
    rallies = json.loads((pathlib.Path(__file__).parent / f"{game}_rallies.json").read_text()); bad = [*rallies[0][2]]; bad[fast] = 100
    clock[0] = base; assert tick(0, 1, bad) == 422 and not sent                                                       # refused, and the other phone never hears of it
    for n, (t, seat, v) in enumerate(rallies, 1): clock[0] = base + t; assert tick(seat, n, v) == 200, (n, v)
    end = client.get(f"/games/{gid}", headers=riya).json(); assert end["status"] == "done" and end["state"]["result"]["sig"]
    m = client.get(f"/competitions/{c['id']}", headers=riya).json(); assert m["status"] == "done" and m["matches"][0]["winner"]


def test_a_football_competition_is_played_by_the_server(client, riya, admin, monkeypatch):
    from tests.conftest import login
    from tests.test_football_ref import bot
    from app import chat_games as G
    _on(monkeypatch); monkeypatch.setitem(G.BASE["features"], "game_footballmatch", True); two = login(client, "u2@demo.vibeloop.app"); who = {}
    c = client.post("/admin/competitions", headers=admin, json={"game": "footballmatch", "title": "Five-a-side Cup", "entryMax": 4, "reason": "weekly cup"}).json()
    client.post(f"/admin/competitions/{c['id']}/open", headers=admin, json={"reason": "entries open"})
    for h in (riya, two): assert client.post(f"/competitions/{c['id']}/entries", headers=h, json={}).status_code == 200
    assert client.post(f"/admin/competitions/{c['id']}/start", headers=admin, json={"reason": "cup starts now"}).json()["status"] == "running"
    gid = client.get(f"/competitions/{c['id']}", headers=riya).json()["matches"][0]["sessionId"]; g = client.get(f"/games/{gid}", headers=riya).json()
    for h in (riya, two): who[client.get("/me", headers=h).json()["id"]] = h
    ph = [who[p] for p in g["players"]]; sent = []; monkeypatch.setattr("app.realtime.publish", lambda uids, evt: sent.append((list(uids), evt)))
    assert client.post(f"/games/{gid}/move", headers=ph[0], json={"version": g["version"], "move": {"end": True, "winner": g["players"][0]}}).status_code == 409
    tick = lambda i, m: client.post(f"/games/{gid}/tick", headers=ph[i], json={"seq": 1, "m": m})   # noqa: E731
    assert tick(0, {"v": [5, 0, 2, 0]}).status_code == 422 and tick(0, {"p": [1, 2]}).status_code == 422 and not sent     # no score and no place of a phone's own reaches anybody
    clock = [G.M.now_ms()]; monkeypatch.setattr("app.models.now_ms", lambda: clock[0])
    monkeypatch.setattr("app.game_rules.football_ref.HALF", 3.0); monkeypatch.setattr("app.game_rules.football_ref.LAST", 3.0); k = 0; done = False
    while not done and k < 400:
        k += 1; clock[0] += 250
        for i in (0, 1):
            with SessionLocal() as db: s = db.get(G.M.GameSession, gid); st, done = s.state, s.status == "done"
            if done: break
            r = tick(i, {"i": [k, *(bot(st, i) if st["ref"]["on"] else [0, 0, 0]), 0, 0]}); assert r.status_code == 200, r.text
            if k == 1: assert sent[-1][0] == [g["players"][1 - i]] and sent[-1][1]["m"]["s"] == r.json()["s"]
    end = client.get(f"/games/{gid}", headers=riya).json(); assert end["status"] == "done" and end["state"]["result"]["sig"]
    m = client.get(f"/competitions/{c['id']}", headers=riya).json(); assert m["status"] == "done" and m["matches"][0]["winner"]
    assert tick(0, {"i": [999, 0, 0, 0, 0, 0]}).status_code == 409


def test_a_football_match_runs_in_redis_and_survives_losing_it(client, riya, admin, monkeypatch):
    """Two server processes and one Redis: one match. The database is written rarely, always for a goal; a lost Redis goes on from there."""
    from app import chat_games as G, game_play as P
    from app.cache import cache
    from app.game_rules import football_ref as F

    class Fake:                                                   # what the server uses of Redis
        def __init__(self): self.d, self.down, self.first = {}, False, None
        def get(self, k):
            if self.down: raise ConnectionError
            v = self.d.get(k)
            if self.first: f, self.first = self.first, None; f()      # another process is faster between my reading and my writing
            return v
        def eval(self, lua, n, k, old, new):
            old = old.encode() if isinstance(old, str) else old
            if self.d.get(k, b"") != old: return 0
            self.d[k] = new.encode(); return 1
    r = Fake(); monkeypatch.setattr(cache, "url", "redis://test"); monkeypatch.setattr(cache, "r", r)
    clock = [1_800_000_000_000]; monkeypatch.setattr("app.models.now_ms", lambda: clock[0]); saves = []; keep = P._keep; monkeypatch.setattr(P, "_keep", lambda db, g, st: (saves.append(st["ref"]["n"]), keep(db, g, st)))
    with SessionLocal() as db:
        g = G.M.GameSession(conv_id="comp:none:none", game="footballmatch", players=["usr_riya", "x"], state=F.start(["usr_riya", "x"], clock[0]), turn="x", created_by="usr_riya", expires_at=clock[0] + 10**9); db.add(g); db.commit(); gid = g.id
    def say(who, k, a=0):
        with SessionLocal() as db: return P._play(db, db.get(G.M.GameSession, gid), who, [k, 0, 0, a, 0, 0])
    say("usr_riya", 1); say("x", 1); k = 1
    for _ in range(100): k += 1; clock[0] += 100; say("usr_riya", k); say("x", k)
    assert len(saves) <= 4, saves                                 # 202 messages in 10 seconds
    r.first = lambda: say("x", 900); say("usr_riya", k + 1); ref = __import__("json").loads(r.d["vl:gm:" + gid])["ref"]; assert ref["did"] == [k + 1, 900]      # neither message is lost
    was = r.d["vl:gm:" + gid]; st = __import__("json").loads(was); st["ref"].update(has=None, ball=[0.5, 0.01], v=[0, -1.0], air=0, freeze=0); st["ref"]["pl"][5] = [0.9, 0.3]; r.d["vl:gm:" + gid] = __import__("json").dumps(st).encode()
    clock[0] += 100; say("usr_riya", k + 2)
    with SessionLocal() as db: assert db.get(G.M.GameSession, gid).state["ref"]["score"] == [1, 0]                  # a goal is written at once
    r.d.clear(); assert say("usr_riya", k + 3)[4:6] == [1, 0]                                                        # Redis forgot everything
    r.down = True
    with pytest.raises(G.HTTPException) as e: say("x", 901)
    assert e.value.status_code == 503                             # waits; never a second copy
    r.down = False; say("x", 902)
    with SessionLocal() as db: g = db.get(G.M.GameSession, gid); P._save(db, g, F.start(["usr_riya", "x"], 0)); assert db.get(G.M.GameSession, gid).state["ref"]["score"] == [1, 0]; db.delete(g); db.commit()
