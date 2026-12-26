"""The light games of 26 Dec (live_games.py) in a chat: OFF until their own switch is on, members only, never across a block, only what the server can check, and nothing left of somebody who leaves."""
import pytest
from app import config, live_games as L, models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login

RUN = {"s": 100, "x": [0] * L.GATES, "t": [100 + 110 * i for i in range(L.GATES)]}


@pytest.fixture(autouse=True)
def on(monkeypatch):
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "chatGames", True)
    for k in L.KINDS: monkeypatch.setitem(BASE["features"], k, True)

@pytest.fixture()
def two(client, riya):
    cid = client.post("/conv", headers=riya, json={"members": ["u2"]}).json()["id"]
    with SessionLocal() as db: db.query(M.GameSession).filter(M.GameSession.conv_id == cid).delete(); db.commit()
    return cid, riya, login(client, "u2@demo.vibeloop.app")

def begin(c, two, game, join=True):
    cid, a, b = two; r = c.post(f"/conv/{cid}/games", headers=a, json={"game": game}); assert r.status_code == 200, r.text; g = r.json()
    if join: r = c.post(f"/games/{g['id']}/join", headers=b); assert r.status_code == 200, r.text
    return g["id"]

def mv(c, h, gid, m, version=0): return c.post(f"/games/{gid}/move", headers=h, json={"version": version, "move": m})


def test_each_is_closed_without_its_switch_or_the_games_switch(client, two, monkeypatch):
    cid, a, _ = two; assert set(L.NAMES) == set(L.KINDS)
    for k in L.KINDS:
        gid = begin(client, two, k, join=False); monkeypatch.setitem(BASE["features"], k, False)
        assert client.post(f"/conv/{cid}/games", headers=a, json={"game": k}).status_code == 403 and client.get(f"/games/{gid}", headers=a).status_code == 403 and gid not in [g["id"] for g in client.get(f"/conv/{cid}/games", headers=a).json()]
        monkeypatch.setitem(BASE["features"], k, True); client.post(f"/games/{gid}/leave", headers=a)
    monkeypatch.setitem(BASE["features"], "chatGames", False); assert client.post(f"/conv/{cid}/games", headers=a, json={"game": "laserLine"}).status_code == 403


def test_strangers_to_the_chat_and_blocked_people_stay_out(client, two):
    cid, a, b = two; gid = begin(client, two, "ghostRun", join=False); u5 = login(client, "u5@demo.vibeloop.app")
    assert client.get(f"/games/{gid}", headers=u5).status_code == 404 and mv(client, u5, gid, RUN).status_code == 404 and client.post(f"/games/{gid}/join", headers=u5).status_code == 404
    assert mv(client, b, gid, RUN).status_code == 403                                                      # not a player yet
    assert mv(client, a, gid, RUN).status_code == 200; client.post(f"/games/{gid}/join", headers=b); assert len(client.get(f"/games/{gid}", headers=b).json()["state"]["runs"]) == 1
    with SessionLocal() as db:
        db.add(M.Edge(kind="block", user_id="usr_riya", target="u2")); db.commit()
    try:
        r = client.get(f"/games/{gid}", headers=b); assert r.status_code in (403, 404) or r.json()["state"]["runs"] == []
    finally:
        with SessionLocal() as db: db.query(M.Edge).filter(M.Edge.kind == "block", M.Edge.target == "u2").delete(); db.commit()


def test_a_run_is_shown_to_players_only_and_can_be_taken_back(client, two):
    _, a, b = two; gid = begin(client, two, "ghostRun", join=False); r = mv(client, a, gid, RUN).json(); assert r["state"]["runs"][0]["x"] == RUN["x"] and "secret" not in r["state"]
    s = client.get(f"/games/{gid}", headers=b).json()["state"]; assert s["runs"] == [] and s["count"] == 1
    client.post(f"/games/{gid}/join", headers=b); assert mv(client, b, gid, {**RUN, "s": 120}).status_code == 200                                      # no turns, no version to be late for
    assert mv(client, a, gid, {"drop": True}).status_code == 200; assert [x["by"] for x in client.get(f"/games/{gid}", headers=b).json()["state"]["runs"]] == ["u2"]
    client.post(f"/games/{gid}/leave", headers=b); assert client.get(f"/games/{gid}", headers=a).json()["state"]["runs"] == []
    for bad in ({**RUN, "s": 900}, {**RUN, "x": [0] * 5}, {**RUN, "x": [99] * L.GATES}, {**RUN, "t": [100 + i for i in range(L.GATES)]}, {"s": 100}, {"s": True, "x": RUN["x"], "t": RUN["t"]}): assert mv(client, a, gid, bad).status_code == 400, bad


def test_a_door_opens_only_when_all_rings_are_set_by_their_owners(client, two):
    _, a, b = two; gid = begin(client, two, "secretDoor", join=False); assert mv(client, a, gid, {"ring": 0, "at": 0}).status_code == 409                # nobody opens it alone
    client.post(f"/games/{gid}/join", headers=b); at = client.get(f"/games/{gid}", headers=a).json()["state"]["at"]; assert len(at) == 4 and all(60 <= abs(q) <= 170 for q in at)
    assert mv(client, b, gid, {"say": "mine"}).status_code == 403 and mv(client, a, gid, {"say": "x" * 27}).status_code == 400 and mv(client, a, gid, {"say": 5}).status_code == 400
    r = mv(client, a, gid, {"say": "Lake house, Saturday"}).json(); assert r["state"]["said"] is True and "Lake" not in str(r)
    assert mv(client, a, gid, {"ring": 1, "at": 0}).status_code == 403 and mv(client, a, gid, {"ring": 9, "at": 0}).status_code == 400 and mv(client, a, gid, {"ring": 0, "at": 999}).status_code == 400
    for h, i in ((a, 0), (b, 1), (a, 2)): assert mv(client, h, gid, {"ring": i, "at": 0}).json()["status"] == "open"
    assert "Lake" not in client.get(f"/games/{gid}", headers=b).text; r = mv(client, b, gid, {"ring": 3, "at": 2}).json(); assert r["status"] == "done" and r["state"]["open"] and r["state"]["found"] == "Lake house, Saturday"
    assert mv(client, a, gid, {"ring": 0, "at": 50}).status_code == 409


def test_somebody_who_leaves_a_door_hands_their_rings_on(client, two):
    _, a, b = two; gid = begin(client, two, "secretDoor"); mv(client, b, gid, {"ring": 1, "at": 0}); client.post(f"/games/{gid}/leave", headers=b); g = client.get(f"/games/{gid}", headers=a).json(); assert g["status"] == "open" and g["players"] == ["usr_riya"]
    for i in range(4): r = mv(client, a, gid, {"ring": i, "at": 0})
    assert r.json()["status"] == "done"


def test_hockey_is_live_and_only_the_loser_ends_it(client, two):
    cid, a, b = two; gid = begin(client, two, "lightHockey", join=False); assert mv(client, a, gid, {"end": True}).status_code == 409
    tick = lambda h, m: client.post(f"/games/{gid}/tick", headers=h, json={"seq": 1, "m": m}).status_code      # noqa: E731
    assert tick(a, {"p": [1, 2]}) == 409; client.post(f"/games/{gid}/join", headers=b); assert tick(a, {"p": [1, 2]}) == 200 and tick(b, {"n": 1, "v": [1, 180, 20, -300, 0, 0]}) == 200 and tick(b, {"p": "words"}) == 400 and tick(login(client, "u5@demo.vibeloop.app"), {"p": [1]}) == 404
    assert client.put(f"/games/{gid}/snapshot", headers=a, json={"version": 1, "state": {"winner": 1}}).status_code == 400 and mv(client, a, gid, {"winner": "usr_riya"}).status_code == 400
    r = mv(client, a, gid, {"end": True, "winner": "usr_riya"}).json(); assert r["status"] == "done" and r["state"]["winner"] == "u2" and tick(a, {"p": [1, 2]}) == 409


def test_the_laser_puzzle_is_the_day_s_and_is_solved_once(client, two):
    _, a, b = two; gid = begin(client, two, "laserLine"); s = client.get(f"/games/{gid}", headers=b).json()["state"]; assert s["day"] == L.puzzle(M.now_ms()) and s["done"] == []
    assert mv(client, b, gid, {"turns": 0}).status_code == 400 and mv(client, b, gid, {"turns": 6}).json()["state"]["done"] == [{"by": "u2", "turns": 6}] and mv(client, b, gid, {"turns": 3}).status_code == 409
    assert L.puzzle(1_798_223_400_000) == 1 and L.puzzle(1_798_223_399_999) == 0      # midnight in India, 26 Dec 2026


def test_erasing_a_person_takes_their_run(client, two):
    from app.erase_extra import _games
    _, a, b = two; gid = begin(client, two, "ghostRun"); mv(client, b, gid, RUN)
    with SessionLocal() as db: _games(db, "u2"); db.commit(); g = db.get(M.GameSession, gid); assert g.players == ["usr_riya"] and g.state["runs"] == []
