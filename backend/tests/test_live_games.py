"""The light games of 26 Dec (live_games.py) in a chat: OFF until their own switch is on, members only, never across a block, only what the server can check, and nothing left of somebody who leaves."""
import pytest
from app import config, live_games as L, models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_addons_b7 import group_conv, hdr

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
    for bad in ({**RUN, "s": 900}, {**RUN, "x": [0] * 5}, {**RUN, "x": [99] * L.GATES}, {**RUN, "t": [100 + i for i in range(L.GATES)]}, {"s": 100}, {"s": True, "x": RUN["x"], "t": RUN["t"]}): assert mv(client, a, gid, bad).status_code == 400, bad
    client.post(f"/games/{gid}/join", headers=b); assert mv(client, b, gid, {**RUN, "s": 120}).status_code == 200                                      # no turns, no version to be late for
    assert mv(client, a, gid, {"drop": True}).status_code == 200; assert [x["by"] for x in client.get(f"/games/{gid}", headers=b).json()["state"]["runs"]] == ["u2"]
    client.post(f"/games/{gid}/leave", headers=b); assert client.get(f"/games/{gid}", headers=a).json()["state"]["runs"] == []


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


# ---- the review of 26 Dec: out of the chat is out of its games; the door's maker; an end for everything; places ----
@pytest.fixture()
def three(client, riya):
    cid, (a, b) = group_conv(client, riya); return cid, riya, a, hdr(client, a), b, hdr(client, b)

@pytest.fixture()
def sent(monkeypatch):
    out = []; from app import realtime
    monkeypatch.setattr(realtime, "publish", lambda to, ev, *a, **k: out.append((list(to), ev))); return out


@pytest.mark.parametrize("how", ["removed", "left", "banned"])
def test_out_of_the_group_is_out_of_its_games(client, three, sent, how):
    cid, r, a, ha, b, hb = three; ids = {}
    for k in L.KINDS:
        if k == "lightHockey": continue
        ids[k] = client.post(f"/conv/{cid}/games", headers=ha, json={"game": k}).json()["id"]
        for h in (r, hb): assert client.post(f"/games/{ids[k]}/join", headers=h).status_code == 200
    assert mv(client, ha, ids["ghostRun"], RUN).status_code == 200 and mv(client, ha, ids["laserLine"], {"turns": 5}).status_code == 200 and mv(client, ha, ids["secretDoor"], {"say": "Lake house"}).status_code == 200
    chain = client.post(f"/conv/{cid}/games", headers=ha, json={"game": "chain"}).json()["id"]; client.post(f"/games/{chain}/join", headers=r); assert mv(client, ha, chain, "mango", 1).status_code == 200
    three3 = client.post(f"/conv/{cid}/games", headers=ha, json={"game": "line3"}).json()["id"]; client.post(f"/games/{three3}/join", headers=r); sent.clear()
    x = client.post(f"/conv/{cid}/leave", headers=ha) if how == "left" else client.delete(f"/conv/{cid}/members/{a}", headers=r) if how == "removed" else client.put(f"/conv/{cid}/bans/{a}", headers=r, json={"reason": ""}); assert x.status_code == 200, x.text
    assert {e["gameId"] for to, e in sent if e["type"] == "game.updated" and a not in to} == {*ids.values(), chain, three3}      # the others see it at once, the person hears nothing
    with SessionLocal() as db:
        for gid in (*ids.values(), chain, three3): g = db.get(M.GameSession, gid); assert a not in g.players and a not in str(g.state) and "Lake" not in str(g.state), g.game
        assert db.get(M.GameSession, three3).status == "done" and db.get(M.GameSession, chain).status == "open" and db.get(M.GameSession, chain).turn == "usr_riya"
    door = client.get(f"/games/{ids['secretDoor']}", headers=r).json(); assert door["state"]["maker"] == "usr_riya" and door["state"]["said"] is False and client.get(f"/games/{ids['ghostRun']}", headers=r).json()["state"]["runs"] == []
    for i, h in enumerate((r, hb, r, hb)): x = mv(client, h, ids["secretDoor"], {"ring": i, "at": 0}); assert x.status_code == 200      # their rings do not block the door
    assert x.json()["status"] == "done" and x.json()["state"]["found"] == ""; sent.clear()
    assert client.post(f"/games/{ids['ghostRun']}/tick", headers=r, json={"seq": 1, "m": {"p": [1, 2]}}).status_code == 200 and [to for to, e in sent if e["type"] == "game.tick"] == [[b]]
    assert client.post(f"/games/{ids['ghostRun']}/tick", headers=ha, json={"seq": 1, "m": {"p": [1]}}).status_code == 404 and client.get(f"/games/{ids['ghostRun']}", headers=ha).status_code == 404


def test_a_game_of_another_chat_is_not_touched(client, three, two):
    cid, r, a, ha, b, hb = three; _, h, _ = two; gid = begin(client, two, "ghostRun"); mv(client, h, gid, RUN)
    assert client.delete(f"/conv/{cid}/members/{a}", headers=r).status_code == 200; assert client.get(f"/games/{gid}", headers=h).json()["players"] == ["usr_riya", "u2"]


def test_the_words_behind_a_door_go_with_their_maker_and_one_rule_says_who_writes(client, two):
    _, a, b = two; gid = begin(client, two, "secretDoor"); s = mv(client, a, gid, {"say": "Lake house"}).json()["state"]; assert s["maker"] == "usr_riya" and s["said"] and "saidBy" not in s
    client.post(f"/games/{gid}/leave", headers=a); s = client.get(f"/games/{gid}", headers=b).json()["state"]; assert s["maker"] == "u2" and s["said"] is False
    assert client.post(f"/games/{gid}/join", headers=a).status_code == 200 and mv(client, a, gid, {"say": "Mine again"}).status_code == 403 and mv(client, b, gid, {"say": "The beach"}).status_code == 200      # whoever the app shows the field to may write
    for i in range(4): r = mv(client, (b, a)[i % 2], gid, {"ring": i, "at": 0})
    assert r.json()["state"]["found"] == "The beach"; client.post(f"/games/{gid}/leave", headers=b); assert client.get(f"/games/{gid}", headers=a).json()["state"]["found"] == ""      # also when it is open already


def test_a_run_and_a_puzzle_end_when_all_had_their_go_and_a_run_can_still_be_taken_back(client, two, three):
    _, a, b = two; gid = begin(client, two, "ghostRun"); assert mv(client, a, gid, RUN).json()["status"] == "open" and mv(client, b, gid, RUN).json()["status"] == "done"
    assert mv(client, a, gid, RUN).status_code == 409; r = mv(client, a, gid, {"drop": True}).json(); assert r["status"] == "done" and [x["by"] for x in r["state"]["runs"]] == ["u2"]
    gid = begin(client, two, "laserLine"); mv(client, a, gid, {"turns": 4}); assert mv(client, b, gid, {"turns": 6}).json()["status"] == "done"
    cid, r, u, hu, v, hv = three; gid = client.post(f"/conv/{cid}/games", headers=r, json={"game": "laserLine"}).json()["id"]; client.post(f"/games/{gid}/join", headers=hu)
    mv(client, r, gid, {"turns": 4}); assert mv(client, hu, gid, {"turns": 4}).json()["status"] == "open"      # the third one has not had a go
    assert client.delete(f"/conv/{cid}/members/{v}", headers=r).status_code == 200


def test_they_are_over_after_their_day_whatever_is_played(client, two, monkeypatch):
    cid, a, b = two; day = 86_400_000; assert L.until("laserLine", 1_798_223_400_000) == 1_798_223_400_000 + day and L.until("laserLine", 1_798_223_400_000 + day - 1) == 1_798_223_400_000 + day
    now = 1_798_223_400_000 + day - 600_000; monkeypatch.setattr(M, "now_ms", lambda: now); laser, ghost = begin(client, two, "laserLine", join=False), begin(client, two, "ghostRun", join=False)
    assert mv(client, a, laser, {"turns": 3}).json()["expiresAt"] == 1_798_223_400_000 + day and mv(client, a, ghost, RUN).json()["expiresAt"] == now + day      # a move used to add an hour each time
    now += 600_001; assert {g["id"]: g["status"] for g in client.get(f"/conv/{cid}/games", headers=a).json()} == {laser: "expired", ghost: "open"} and mv(client, b, laser, {"turns": 3}).status_code == 409
    assert client.post(f"/conv/{cid}/games", headers=a, json={"game": "laserLine"}).json()["state"]["day"] == 2


def test_they_take_no_place_from_other_games(client, two):
    cid, a, b = two; go = lambda h, k: client.post(f"/conv/{cid}/games", headers=h, json={"game": k}).status_code      # noqa: E731
    assert go(a, "ghostRun") == 200 and go(a, "laserLine") == 200 and go(a, "ghostRun") == 409 and go(b, "ghostRun") == 200
    assert [go(a, "chain") for _ in range(4)] == [200, 200, 200, 409] and go(b, "laserLine") == 200 and go(a, "secretDoor") == 409
