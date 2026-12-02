"""R44 item 8: free mini-games in a chat. OFF by default; members only; the server checks turn, version and legality; expiry."""
import pytest
from app import config
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M
from tests.conftest import login


@pytest.fixture(autouse=True)
def on(monkeypatch): monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "chatGames", True)


def chat(client, h): return client.post("/conv", headers=h, json={"members": ["u2"]}).json()["id"]


def test_off_by_default(client, riya, monkeypatch):
    monkeypatch.setitem(BASE["features"], "chatGames", False)
    assert client.post(f"/conv/{chat(client, riya)}/games", headers=riya, json={"game": "line3"}).status_code == 403


def test_line3_turns_versions_and_a_win(client, riya):
    cid = chat(client, riya); u2 = login(client, "u2@demo.vibeloop.app"); u5 = login(client, "u5@demo.vibeloop.app")
    g = client.post(f"/conv/{cid}/games", headers=riya, json={"game": "line3"}).json()
    assert client.get(f"/games/{g['id']}", headers=u5).status_code == 404                     # not in the chat
    mv = lambda h, v, m: client.post(f"/games/{g['id']}/move", headers=h, json={"version": v, "move": m})
    assert mv(riya, 0, 0).status_code == 409                                                     # waiting for a second player
    g = client.post(f"/games/{g['id']}/join", headers=u2).json(); assert g["version"] == 1
    assert mv(u2, 1, 4).status_code == 409                                                       # not u2's turn
    assert mv(riya, 0, 0).status_code == 409                                                     # stale version
    v = 1
    for h, m in ((riya, 0), (u2, 3), (riya, 1), (u2, 4)):
        r = mv(h, v, m); assert r.status_code == 200, r.text; v = r.json()["version"]
    assert mv(riya, v, 1).status_code == 409                                                     # taken
    r = mv(riya, v, 2).json(); assert r["status"] == "done" and r["state"]["winner"] == "usr_riya"


def test_guess_never_shows_the_number_until_the_end(client, riya):
    cid = chat(client, riya); g = client.post(f"/conv/{cid}/games", headers=riya, json={"game": "guess"}).json()
    assert "secret" not in g["state"] and g["minPlayers"] == 1 and g["seats"] == 1
    with SessionLocal() as db: s = db.get(M.GameSession, g["id"]).state["secret"]
    r = client.post(f"/games/{g['id']}/move", headers=riya, json={"version": 0, "move": s}).json()
    assert r["state"]["hint"] == "right" and r["status"] == "done" and r["state"]["answer"] == s and "secret" not in r["state"]


def test_chain_rules_and_expiry(client, riya):
    from app.chat_games import sweep
    cid = chat(client, riya); u2 = login(client, "u2@demo.vibeloop.app")
    g = client.post(f"/conv/{cid}/games", headers=riya, json={"game": "chain"}).json()
    client.post(f"/games/{g['id']}/join", headers=u2)
    mv = lambda h, v, m: client.post(f"/games/{g['id']}/move", headers=h, json={"version": v, "move": m})
    assert mv(riya, 1, "mango").status_code == 200
    assert mv(u2, 2, "apple").status_code == 400 and mv(u2, 2, "orange").status_code == 200
    assert mv(riya, 3, "eel").status_code == 200 and mv(u2, 4, "lemon").status_code == 200
    assert mv(riya, 5, "nmango").status_code == 200 and mv(u2, 6, "orange").status_code == 409    # used already
    with SessionLocal() as db: db.get(M.GameSession, g["id"]).expires_at = M.now_ms() - 1000; db.commit(); assert sweep(db) == 1   # just expired (expires_at=1 was also past the 7-day delete)
    assert client.get(f"/games/{g['id']}", headers=riya).json()["status"] == "expired"


def test_at_most_three_open_per_chat(client, riya):
    cid = chat(client, riya)
    for _ in range(3): assert client.post(f"/conv/{cid}/games", headers=riya, json={"game": "guess"}).status_code == 200
    assert client.post(f"/conv/{cid}/games", headers=riya, json={"game": "guess"}).status_code == 409
