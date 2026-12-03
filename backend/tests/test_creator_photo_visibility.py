"""creator_json must respect Hush photoVisibility: it fell back to the Hush photo for everyone. Every caller, every setting, every viewer."""
import pytest
from contextlib import contextmanager
from app.db import SessionLocal
from app import models as M
from tests.test_v6 import u

HUSH, GLOW = "/media/hushonly1.png", "/media/glowone1.png"
T, FRIEND, STRANGER = "u3", "usr_riya", "u5"

@contextmanager
def world(vis, social=None, chat=HUSH):
    """T follows-chain + exactly one friendship (T–FRIEND), restored afterwards."""
    db = SessionLocal(); x = db.get(M.User, T); old = (x.avatar_social, x.avatar_chat, dict(x.settings or {}), x.role)
    x.avatar_social, x.avatar_chat, x.role = social, chat, "creator"
    x.settings = {**old[2], "hush": {**(old[2].get("hush") or {}), "photoVisibility": vis}}
    fr = [(f.user_id, f.friend_id, f.close, f.bestie, f.since) for f in db.query(M.Friend).filter((M.Friend.user_id == T) | (M.Friend.friend_id == T))]
    db.query(M.Friend).filter((M.Friend.user_id == T) | (M.Friend.friend_id == T)).delete()
    db.add_all([M.Friend(user_id=T, friend_id=FRIEND), M.Friend(user_id=FRIEND, friend_id=T)])
    new = [k for k in ((FRIEND, "u2"), (STRANGER, "u2"), (FRIEND, T), (STRANGER, T), (T, "u2")) if not db.get(M.Edge, (k[0], "follow", k[1]))]
    db.add_all([M.Edge(user_id=a, kind="follow", target=b) for a, b in new]); db.commit(); db.close()
    try: yield
    finally:
        db = SessionLocal(); x = db.get(M.User, T); x.avatar_social, x.avatar_chat, x.settings, x.role = old
        db.query(M.Friend).filter((M.Friend.user_id == T) | (M.Friend.friend_id == T)).delete()
        db.add_all([M.Friend(user_id=a, friend_id=b, close=c, bestie=d, since=e) for a, b, c, d, e in fr])
        for a, b in new: db.delete(db.get(M.Edge, (a, "follow", b)))
        db.commit(); db.close()

def _one(rows): r = [x for x in rows if x["id"] == T]; assert len(r) == 1, "T must be in the answer, or the check proves nothing"; return r[0]["avatar"]
def bootstrap(c, h): return _one(c.get("/bootstrap", headers=h).json()["social"]["creators"])
def profile(c, h): return c.get(f"/users/{T}/posts", headers=h).json()["user"]["avatar"]
def mutuals(c, h): return _one(c.get("/users/u2/posts", headers=h).json()["user"]["mutuals"]["sample"])
def search(c, h):
    db = SessionLocal(); q = db.get(M.User, T).handle.lstrip("@"); db.close()
    return _one(c.get("/search", headers=h, params={"q": q}).json()["people"])

@pytest.mark.parametrize("caller", [bootstrap, profile, mutuals, search])
@pytest.mark.parametrize("vis,friend,stranger", [("everyone", HUSH, HUSH), ("friends", HUSH, None), ("nobody", None, None)])
def test_hush_photo_follows_its_visibility(client, riya, caller, vis, friend, stranger):
    with world(vis):
        assert caller(client, riya) == friend
        assert caller(client, u(client, STRANGER)) == stranger

@pytest.mark.parametrize("vis", ["everyone", "friends", "nobody"])
def test_self_always_sees_their_own(client, vis):
    with world(vis): assert client.get("/users/me/posts", headers=u(client, T)).json()["user"]["avatar"] == HUSH

@pytest.mark.parametrize("caller", [bootstrap, profile, mutuals, search])
def test_glow_photo_is_always_shown_whatever_the_hush_setting(client, riya, caller):
    with world("nobody", social=GLOW): assert caller(client, riya) == GLOW and caller(client, u(client, STRANGER)) == GLOW

def test_no_photo_at_all(client, riya):
    with world("everyone", chat=None): assert profile(client, riya) is None

def test_friendship_is_checked_from_the_owners_side(client, riya):
    with world("friends"):
        db = SessionLocal(); db.add(M.Friend(user_id=STRANGER, friend_id=T)); db.commit(); db.close()   # one-sided row must not be enough
        s = u(client, STRANGER); assert profile(client, s) is None and bootstrap(client, s) is None

def test_a_list_costs_at_most_one_extra_query(client, riya):
    from sqlalchemy import event
    from app import v2common as V, serial
    db = SessionLocal(); us = [M.User(id=f"cp_{i}", email=f"cp{i}@t.test", handle=f"@cp_{i}", name=f"CP {i}", password_hash="x", avatar_chat=HUSH, settings={"hush": {"photoVisibility": "friends"}}) for i in range(50)]
    db.add_all(us); db.flush(); db.add_all([M.Friend(user_id=x.id, friend_id=FRIEND) for x in us[:25]]); db.commit()
    ids = [x.id for x in us]
    try:
        for x in us: db.refresh(x)      # "blocks": the viewer's block list, read once per request for last seen; here only the photo rule is counted
        n = []; hook = lambda *a: n.append(a[2]); eng = db.get_bind(); tok = V.VIEWER.set({"id": FRIEND, "lsv": True, "blocks": set()}); event.listen(eng, "before_cursor_execute", hook)
        try:
            out = [serial.creator_json(x, 0, pf)["avatar"] for pf in [V.photo_friends(db, us)] for x in us]; q = len(n)
            n.clear(); V.photo_friends(db, [])
            none = len(n)
        finally: event.remove(eng, "before_cursor_execute", hook); V.VIEWER.reset(tok)
        assert out == [HUSH] * 25 + [None] * 25 and q == 1 and none == 0
    finally:
        db.query(M.Friend).filter(M.Friend.user_id.in_(ids)).delete(); db.query(M.User).filter(M.User.id.in_(ids)).delete(); db.commit(); db.close()

@pytest.mark.parametrize("odd", ["besties", "contacts", "FRIENDS"])
@pytest.mark.parametrize("caller", [bootstrap, profile, mutuals, search])
def test_an_unknown_stored_value_means_friends_in_lists_and_profile(client, riya, caller, odd):
    with world(odd): assert caller(client, riya) == HUSH and caller(client, u(client, STRANGER)) is None
