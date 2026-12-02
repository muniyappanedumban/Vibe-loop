"""One answer to "may this person see this Blink", on every surface. CASES call the routes' own functions on any session factory."""
import pytest
from fastapi import HTTPException
from sqlalchemy import select
from app import main, models as M

A, STRANGER, FOLLOWER, FRIEND, CLOSE = "br_author", "br_stranger", "br_follower", "br_friend", "br_close"      # close is also a follower; friend isn't
PEOPLE = (A, STRANGER, FOLLOWER, FRIEND, CLOSE); ALL = set(PEOPLE); B, C = "br_blink", "br_circle"


def people(S):
    from app import seed
    from app.security import hash_password
    from app.routes_blink_stickers import BlinkSticker
    from app.routes_highlights import Highlight
    with S() as db:
        pw = hash_password(seed.DEMO_PASSWORD)
        for i in PEOPLE: db.add(M.User(id=i, email=f"{i}@example.com", handle=f"@{i}", name=i, role="creator", hue=1, password_hash=pw, verified=True))
        db.flush()
        for i in (FOLLOWER, CLOSE): db.add(M.Edge(user_id=i, kind="follow", target=A))
        for i, c in ((FRIEND, False), (CLOSE, True)): db.add(M.Friend(user_id=A, friend_id=i, close=c)); db.add(M.Friend(user_id=i, friend_id=A, close=False))
        for i, c in ((B, False), (C, True)): db.add(M.Spark(id=i, author_id=A, hue=1, text=i, close=c, chain_open=True, poll={"q": "q", "a": "a", "b": "b", "va": 0, "vb": 0}, expires_at=M.now_ms() + 3_600_000)); db.flush(); db.add(BlinkSticker(id="st_" + i, spark_id=i, kind="question", config={"prompt": "?"}))
        db.add(Highlight(id="br_hl", owner_id=A, title="t", spark_ids=[B, C])); db.commit()
def opened(f):
    """The routes' feature switches on; they aren't what is proved here."""
    from app import routes_v6, routes_signature
    keep = [(m, m.need) for m in (routes_v6, routes_signature)]
    for m, _ in keep: m.need = lambda *a: None
    try: return f()
    finally:
        for m, n in keep: m.need = n
def ok(f):
    try: opened(f); return True
    except HTTPException as e: assert e.status_code in (400, 403, 404), e.status_code; return False
def ask(S, how, sid, who):
    from app import routes_v6 as V, routes_signature as G, routes_blink_stickers as K, routes_highlights as H
    with S() as db:
        u = db.get(M.User, who)
        if how == "tray": return any(s["id"] == sid for s in main.bootstrap(u, db)["social"]["sparks"])
        if how == "view": return ok(lambda: V.view_spark(sid, u, db))
        if how == "stickers": return ok(lambda: K.list_stickers(sid, u, db))
        if how == "sticker": return ok(lambda: K._sticker(db, "st_" + sid, u))
        if how == "vote":
            yes = ok(lambda: main.vote(sid, {"v": "a"}, u, db))
            if yes: db.delete(db.get(M.Edge, (who, "vote", sid))); db.commit()
            return yes
        if how == "reply": return ok(lambda: V.live_spark(db, sid, u))      # what reply asks first
        if how == "chain": return ok(lambda: G.get_chain(sid, u, db))
        return any(x["id"] == sid for h in (H.user_highlights(A, u, db) if ok(lambda: H.user_highlights(A, u, db)) else []) for x in h["items"])
LIVE = ("tray", "view", "stickers", "sticker", "vote", "reply", "chain")
def seen(S, sid, how=LIVE):
    out = {h: frozenset(i for i in PEOPLE if ask(S, h, sid, i)) for h in how}
    assert len(set(out.values())) == 1, {k: sorted(v) for k, v in out.items()}
    return set(next(iter(out.values())))
def edit(S, uid=A, **kw):
    with S() as db:
        x = db.get(M.User, uid) or db.get(M.Spark, uid)
        for k, v in kw.items(): setattr(x, k, v)
        db.commit()
def block(S, a, b, on=True):
    with S() as db:
        if on: db.add(M.Edge(user_id=a, kind="block", target=b))
        else: db.delete(db.get(M.Edge, (a, "block", b)))
        db.commit()

def open_blink(S): people(S); assert seen(S, B) == ALL and seen(S, B, ("highlight",)) == ALL
def circle_blink(S): people(S); assert seen(S, C) == {A, CLOSE} and seen(S, C, ("highlight",)) == {A}
PRIVATE = ({"profile": {"social_private": True}}, {"social": {"privacy": {"privateAccount": True}}}, {"profile": {"social_private": True}, "social": {"privacy": {"privateAccount": True}}})
def private_author(S):
    people(S)
    for how in PRIVATE:
        edit(S, profile={}, social={}); edit(S, **how)
        assert seen(S, B) == {A, FOLLOWER, CLOSE} and seen(S, C) == {A, CLOSE} and seen(S, B, ("highlight",)) == {A, FOLLOWER, CLOSE}, how      # a friend who doesn't follow: no
    edit(S, profile={"social_private": False}, social={"privacy": {"privateAccount": False}}); assert seen(S, B) == ALL
def close_but_not_following_a_private_author(S):
    people(S); edit(S, profile={"social_private": True})
    with S() as db: db.delete(db.get(M.Edge, (CLOSE, "follow", A))); db.commit()
    assert seen(S, B) == {A, FOLLOWER} and seen(S, C) == {A}
def blocked(S):
    people(S)
    for x in (STRANGER, FOLLOWER, CLOSE):
        for a, b in ((A, x), (x, A)):
            block(S, a, b); assert seen(S, B) == ALL - {x} and seen(S, C) == {A, CLOSE} - {x} and seen(S, B, ("highlight",)) == ALL - {x}; block(S, a, b, False)
    block(S, STRANGER, FRIEND); assert seen(S, B) == ALL      # a block between two others changes nothing
def removed_author(S):
    people(S)
    for kw in ({"suspended": True}, {"settings": {"deletedAt": 1}}, {"settings": {"deletedAt": "x"}}):
        edit(S, **kw); assert seen(S, B) <= {A} and seen(S, C) <= {A} and seen(S, B, ("highlight",)) <= {A}, kw
        edit(S, suspended=False, settings={}); assert seen(S, B) == ALL
    edit(S, settings={"suspendedAt": None, "lang": "en"}); assert seen(S, B) == ALL
def ended(S):
    people(S)
    for kw in ({"expires_at": M.now_ms() - 1}, {"expires_at": None, "at": M.now_ms() - 86_400_001}):
        edit(S, B, **kw); assert seen(S, B) == set() and seen(S, B, ("highlight",)) == ALL, kw      # a highlight is kept past its time
    edit(S, B, expires_at=None, at=M.now_ms() - 86_300_000); assert seen(S, B) == ALL
def muted_and_hidden_are_only_kept_out_of_the_tray(S):
    from app.content_prefs import ContentPref
    people(S)
    for i, (kind, tt, t, scope, hit) in enumerate((("mute", "author", A, "stories", True), ("mute", "author", A, "all", True), ("mute", "author", A, "posts", False), ("hide", "story", B, "all", True), ("ni", "story", B, "all", True), ("hide", "story", "other", "all", False))):
        with S() as db: db.add(ContentPref(id=90 + i, user_id=FRIEND, module="glow", kind=kind, target_type=tt, target=t, scope=scope)); db.commit()
        assert seen(S, B, ("tray",)) == (ALL - {FRIEND} if hit else ALL), (kind, tt, scope)
        assert seen(S, B, LIVE[1:]) == ALL
        with S() as db: db.delete(db.get(ContentPref, 90 + i)); db.commit()
def the_author_sees_the_own_one_muted_or_not(S):
    from app.content_prefs import ContentPref
    people(S)
    with S() as db: db.add(ContentPref(id=90, user_id=A, module="glow", kind="hide", target_type="story", target=B, scope="all")); db.commit()
    assert seen(S, B, ("tray",)) == ALL
def frames(S, root, who):
    from app.routes_signature import get_chain
    with S() as db:
        try: return {f["id"] for f in opened(lambda: get_chain(root, db.get(M.User, who), db))["frames"]}
        except HTTPException as e: assert e.status_code == 404; return None
def frame(S, fid, who, close=False, root=B, **kw):
    with S() as db: db.add(M.Spark(id=fid, author_id=who, hue=1, text=fid, close=close, chain_id=root, expires_at=kw.get("expires_at", M.now_ms() + 3_600_000))); db.commit()
def every_frame_is_asked_for(S):
    people(S); frame(S, "f_open", FOLLOWER); frame(S, "f_close", FRIEND, close=True); frame(S, "f_ended", FRIEND, expires_at=M.now_ms() - 1)
    # A (who started it) sees all that live; the author of a frame the own one; FRIEND calls nobody close
    assert {i: frames(S, B, i) for i in PEOPLE} == {A: {B, "f_open", "f_close"}, STRANGER: {B, "f_open"}, FOLLOWER: {B, "f_open"}, FRIEND: {B, "f_open", "f_close"}, CLOSE: {B, "f_open"}}
    with S() as db: db.add(M.Friend(user_id=FRIEND, friend_id=STRANGER, close=True)); db.commit()
    assert "f_close" in frames(S, B, STRANGER) and "f_close" not in frames(S, B, CLOSE)
    edit(S, FOLLOWER, profile={"social_private": True}); assert frames(S, B, STRANGER) == {B, "f_close"} and frames(S, B, A) == {B, "f_close"} and "f_open" in frames(S, B, FOLLOWER)
    edit(S, FOLLOWER, profile={}, suspended=True); assert frames(S, B, STRANGER) == {B, "f_close"} and frames(S, B, A) == {B, "f_close"}
    edit(S, FOLLOWER, suspended=False); block(S, STRANGER, FOLLOWER); assert frames(S, B, STRANGER) == {B, "f_close"} and "f_open" in frames(S, B, CLOSE)
    edit(S, profile={"social_private": True}); assert frames(S, B, STRANGER) is None and frames(S, "f_open", STRANGER) is None and frames(S, B, CLOSE) == {B, "f_open"}
def a_chain_of_the_circle(S):
    people(S); frame(S, "f_c", CLOSE, close=True, root=C)
    assert {i: frames(S, C, i) for i in PEOPLE} == {A: {C, "f_c"}, CLOSE: {C, "f_c"}, STRANGER: None, FOLLOWER: None, FRIEND: None}
    edit(S, CLOSE, suspended=True); assert frames(S, C, A) == {C}
def who_may_join(S):
    from app.routes_signature import check_chain_join
    def join(sid, i):
        with S() as db:
            try: opened(lambda: check_chain_join(db, db.get(M.User, i), sid)); return 200
            except HTTPException as e: return e.status_code
    people(S); assert {i: join(B, i) for i in PEOPLE} == {A: 200, FOLLOWER: 200, FRIEND: 200, CLOSE: 200, STRANGER: 403}
    assert {i: join(C, i) for i in PEOPLE} == {A: 200, FOLLOWER: 403, FRIEND: 403, CLOSE: 200, STRANGER: 403}
    # private author: anyone who doesn't follow gets the answer of a Blink that doesn't exist (404), stranger and friend alike (af8e63b6 gate)
    edit(S, profile={"social_private": True}); assert {i: join(B, i) for i in PEOPLE} == {A: 200, FOLLOWER: 200, FRIEND: 404, CLOSE: 200, STRANGER: 404}
    edit(S, profile={}, suspended=True); assert join(B, FRIEND) == 404 and join(B, FOLLOWER) == 404
def a_view_or_a_vote_that_is_refused_leaves_nothing(S):
    from app.routes_v6 import view_spark
    people(S); edit(S, profile={"social_private": True})
    with S() as db:
        assert not ok(lambda: view_spark(B, db.get(M.User, STRANGER), db)) and not ok(lambda: main.vote(B, {"v": "a"}, db.get(M.User, STRANGER), db))
        assert db.get(M.SparkView, (B, STRANGER)) is None and db.get(M.Edge, (STRANGER, "vote", B)) is None and db.get(M.Spark, B).poll["va"] == 0
        assert ok(lambda: view_spark(B, db.get(M.User, FOLLOWER), db)) and db.get(M.SparkView, (B, FOLLOWER)) is not None
def odd_ids(S):
    people(S)
    for x in ("", "nope", "x" * 400): assert not any(ask(S, h, x, FOLLOWER) for h in ("view", "stickers", "vote", "reply", "chain"))

def the_rule_asked_by_itself(S):
    from app.blink_rule import Viewer
    people(S); frame(S, "f_open", FOLLOWER); edit(S, profile={"social_private": True})
    with S() as db:
        root, f = db.get(M.Spark, B), db.get(M.Spark, "f_open")
        assert not Viewer(db, db.get(M.User, STRANGER)).sees(f) and Viewer(db, db.get(M.User, CLOSE)).sees(f) and root
        assert Viewer(db, db.get(M.User, A)).person(A) and not Viewer(db, db.get(M.User, STRANGER)).person(A) and not Viewer(db, db.get(M.User, A)).person("nobody")

def a_frame_is_never_reached_without_its_chain(S):
    people(S); frame(S, "f_open", FOLLOWER); frame(S, "f_c", CLOSE, close=True, root=C); frame(S, "f_lost", FOLLOWER, root="gone")
    by_id = ("tray", "view", "reply", "chain")
    assert seen(S, "f_open", by_id) == ALL and seen(S, "f_c", by_id) == {A, CLOSE}
    assert seen(S, "f_lost", ("tray", "view", "reply")) == {FOLLOWER}
    with S() as db: db.add(M.Friend(user_id=CLOSE, friend_id=STRANGER, close=True)); db.commit()
    assert seen(S, "f_c", by_id) == {A, CLOSE}      # in the circle of the frame's author, not of the chain
    for how in PRIVATE:
        edit(S, profile={}, social={}); edit(S, **how); assert seen(S, "f_open", by_id) == {A, FOLLOWER, CLOSE}, how
    edit(S, profile={}, social={}); block(S, A, STRANGER); assert seen(S, "f_open", by_id) == ALL - {STRANGER}; block(S, A, STRANGER, False)
    edit(S, suspended=True); assert seen(S, "f_open", ("view", "reply")) == {A, FOLLOWER}; edit(S, suspended=False)
    edit(S, B, close=True); assert seen(S, "f_open", ("tray", "view", "reply")) == {A, FOLLOWER, CLOSE}; edit(S, B, close=False)
    edit(S, B, expires_at=M.now_ms() - 1); assert seen(S, "f_open", ("tray", "view", "reply")) == ALL      # the first has ended, the frame hasn't
    edit(S, profile={"social_private": True}); assert seen(S, "f_open", ("tray", "view", "reply")) == {A, FOLLOWER, CLOSE}      # ended or not, it is still its chain
def the_starter_and_a_frame(S):
    people(S); frame(S, "f_close", FRIEND, close=True); by_id = ("tray", "view", "reply")
    assert seen(S, "f_close", by_id) == {A, FRIEND}
    edit(S, FRIEND, profile={"social_private": True}); assert seen(S, "f_close", by_id) == {FRIEND}
    edit(S, FRIEND, profile={}); block(S, FRIEND, A); assert seen(S, "f_close", by_id) == {FRIEND}
def a_frame_kept_in_a_highlight(S):
    from app.routes_highlights import Highlight, user_highlights
    people(S); frame(S, "f_open", FOLLOWER)
    with S() as db: db.add(Highlight(id="hl2", owner_id=FOLLOWER, title="t", spark_ids=["f_open"])); db.commit()
    def got(i):
        with S() as db: return bool(user_highlights(FOLLOWER, db.get(M.User, i), db))
    assert got(STRANGER); edit(S, profile={"social_private": True}); assert not got(STRANGER) and got(CLOSE) and got(FOLLOWER)

CASES = [a_frame_is_never_reached_without_its_chain, the_starter_and_a_frame, a_frame_kept_in_a_highlight, the_rule_asked_by_itself, open_blink, circle_blink, private_author, close_but_not_following_a_private_author, blocked, removed_author, ended, muted_and_hidden_are_only_kept_out_of_the_tray, the_author_sees_the_own_one_muted_or_not,
         every_frame_is_asked_for, a_chain_of_the_circle, who_may_join, a_view_or_a_vote_that_is_refused_leaves_nothing, odd_ids]

@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)
