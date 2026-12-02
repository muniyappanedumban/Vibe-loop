"""R114 port (722cb000d, vibeloop4; fixes hand-ported by vibeloop2). Presence, last seen and typing across a block (either way) and hideLastSeenFrom. The blocked side learns nothing."""
import pytest
from app import models as M, realtime as R
from app.db import SessionLocal
from tests.conftest import login

ME, HER = "usr_riya", "u1"
BOTH = pytest.mark.parametrize("a,b", [(ME, HER), (HER, ME)])


@pytest.fixture
def events(client, monkeypatch):
    out = []
    monkeypatch.setattr(R.hub, "publish", lambda uids, evt: out.append((set(uids), evt)))
    with SessionLocal() as db:
        for x, y in ((ME, HER), (HER, ME), (ME, "u4"), ("u4", ME)):
            if not db.get(M.Friend, (x, y)): db.add(M.Friend(user_id=x, friend_id=y))
        for i in (ME, HER): u = db.get(M.User, i); u.last_seen_at = M.now_ms() - 5000; u.last_seen_visible = True
        db.commit()
    return out


def block(a, b):
    with SessionLocal() as db: db.add(M.Edge(user_id=a, kind="block", target=b)); db.commit()


def setting(uid, **kv):
    with SessionLocal() as db: u = db.get(M.User, uid); u.settings = {**(u.settings or {}), **kv}; db.commit()


def told(out, typ="presence"): return {u for uids, e in out if e["type"] == typ for u in uids}


def test_control_friends_are_told(events):
    R._presence(ME, True); assert {HER, "u4"} <= told(events)


@BOTH
@pytest.mark.parametrize("online", [True, False])
def test_presence_stops_for_that_person_only(events, a, b, online):
    block(a, b); R._presence(ME, online); assert HER not in told(events) and "u4" in told(events)


def seen(client, viewer, whose):
    h = login(client, "riya@vibeloop.app" if viewer == ME else "u1@demo.vibeloop.app")
    r = client.get("/friends", headers=h); assert r.status_code == 200, r.text
    return next((f for f in r.json()["friends"] if f["id"] == whose), {"lastSeen": None})["lastSeen"]   # R114 port: on the tip a blocked person is not in the list at all (stricter)


def test_control_last_seen_is_in_the_list(client, events): assert seen(client, HER, ME)


@BOTH
def test_last_seen_hidden_in_lists_both_ways(client, events, a, b):
    block(a, b); assert seen(client, HER, ME) is None and seen(client, ME, HER) is None
    for viewer, whose in ((HER, ME), (ME, HER)):   # exactly: on the tip the block ended the friendship, so they are not listed at all (vibeloop8)
        h = login(client, "riya@vibeloop.app" if viewer == ME else "u1@demo.vibeloop.app")
        assert whose not in {f["id"] for f in client.get("/friends", headers=h).json()["friends"]}


def test_someone_elses_block_changes_nothing(client, events):
    block("u4", HER); assert seen(client, HER, ME)


def test_hide_last_seen_from_applies_in_lists(client, events):
    setting(ME, privacyRules={"hideLastSeenFrom": [HER]})
    assert seen(client, HER, ME) is None and seen(client, ME, HER)
    setting(ME, privacyRules={"hideLastSeenFrom": ["u4"]}); assert seen(client, HER, ME)


def test_one_query_for_a_whole_list(client, events, monkeypatch):
    from app import v2common as V
    n = []; real = V.blocked_ids
    monkeypatch.setattr(V, "blocked_ids", lambda db, uid: n.append(uid) or real(db, uid))
    client.get("/friends", headers=login(client, "riya@vibeloop.app")); assert n.count(ME) <= 1


def test_block_sends_the_other_side_an_ordinary_offline(client, riya, events, monkeypatch):
    monkeypatch.setattr(R.hub, "online", lambda uid: uid == ME)
    assert client.post(f"/edges/block/{HER}", headers=riya).json()["on"]
    assert [(u, e) for u, e in events if e["type"] == "presence"] == [({HER}, {"type": "presence", "userId": ME, "online": False, "lastSeen": None})]
    events.clear(); client.post(f"/edges/block/{HER}", headers=riya); assert not told(events)      # unblocking sends nothing


@pytest.mark.parametrize("why", ["offline", "ghost", "already hidden", "not friends"])
def test_block_says_nothing_when_presence_was_not_shown(client, riya, events, monkeypatch, why):
    monkeypatch.setattr(R.hub, "online", lambda uid: why != "offline" and uid == ME)
    if why == "ghost":
        with SessionLocal() as db: u = db.get(M.User, ME); u.profile = {**(u.profile or {}), "ghost_hours": True}; db.commit()
    if why == "already hidden": setting(ME, privacyRules={"hideOnlineFrom": [HER]})
    if why == "not friends":
        with SessionLocal() as db: db.query(M.Friend).filter_by(user_id=ME, friend_id=HER).delete(); db.commit()
    client.post(f"/edges/block/{HER}", headers=riya); assert not told(events)


def test_failure_to_announce_never_undoes_the_block(client, riya, events, monkeypatch):
    def boom(*a): raise RuntimeError("redis down")
    monkeypatch.setattr(R, "hide_presence_from", boom)
    assert client.post(f"/edges/block/{HER}", headers=riya).json()["on"]
    with SessionLocal() as db: assert db.get(M.Edge, (ME, "block", HER))


def test_control_typing_reaches_the_group(events):
    R.handle(ME, {"type": "typing", "convId": "cv_weekend", "on": True}); assert told(events, "typing") == {"u1", "u4", "u6"}


@BOTH
def test_typing_skips_blocked_people_only(events, a, b):
    block(a, b); R.handle(ME, {"type": "typing", "convId": "cv_weekend", "on": True}); assert told(events, "typing") == {"u4", "u6"}
