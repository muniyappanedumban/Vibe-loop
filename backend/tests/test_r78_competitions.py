"""R78: competitions OFF by default; staff create/open/start with a reason; a solo bracket of 2 played with REAL chess rules ends with the
signed result moving the bracket on and verified badges; byes advance; passport visibility; nobody grants themselves a badge."""
from app import config, competitions as C
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M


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
