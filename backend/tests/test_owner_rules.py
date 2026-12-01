"""The owner's decisions of 29 Nov: 59 a block ends the ties, 49 the stop for publishing stops all of it, 55/12 an under-18's protection stays on, whoever asks."""
import datetime as dt
import pytest
from fastapi import HTTPException
from sqlalchemy import select, or_, and_
from app import main, models as M, adult as AD, routes_identity as I

A, B, X = "or_a", "or_b", "or_x"
def people(S):
    with S() as db:
        for i in (A, B, X): db.add(M.User(id=i, email=f"{i}@example.com", handle=f"@{i}", name=i, role="creator", hue=1, password_hash="x", verified=True, profile={"birthDate": "1990-01-01"}))
        db.flush()
        for i in (A, B, X):
            for j in (A, B, X):
                if i != j: db.add(M.Friend(user_id=i, friend_id=j, close=True, bestie=False)); db.add(M.Edge(user_id=i, kind="follow", target=j)); db.add(M.Edge(user_id=i, kind="restrict", target=j)); db.add(M.FriendRequest(from_id=i, to_id=j)); db.add(M.FollowRequest(from_id=i, to_id=j))
        db.add(M.FriendRequest(id="done", from_id=A, to_id=B, status="declined")); db.commit()
def do(S, who, f):
    with S() as db:
        try: return f(db.get(M.User, who), db)
        except HTTPException as e: db.rollback(); return e.status_code
def edge(S, who, kind, to, on=True): return do(S, who, lambda u, db: main.toggle_edge(kind, to, u, db, {"on": on}))
def ties(S, a, b):
    with S() as db:
        p = lambda q: db.scalar(q) is not None
        return [p(select(M.Friend).where(M.Friend.user_id == a, M.Friend.friend_id == b)), db.get(M.Edge, (a, "follow", b)) is not None, p(select(M.FriendRequest).where(M.FriendRequest.from_id == a, M.FriendRequest.to_id == b, M.FriendRequest.status == "pending")), p(select(M.FollowRequest).where(M.FollowRequest.from_id == a, M.FollowRequest.to_id == b, M.FollowRequest.status == "pending"))]
def a_block_ends_everything_between_the_two(S):
    people(S); assert ties(S, A, B) == ties(S, B, A) == [True] * 4
    assert edge(S, A, "block", B) == {"on": True} and ties(S, A, B) == ties(S, B, A) == [False] * 4
    for o in ((A, X), (X, A), (B, X), (X, B)): assert ties(S, *o) == [True] * 4, o      # nobody else's
    with S() as db: assert db.get(M.Edge, (A, "restrict", B)) is not None and db.get(M.FriendRequest, "done") is not None      # other rows stay
def unblocking_brings_nothing_back(S): people(S); edge(S, A, "block", B); assert edge(S, A, "block", B, False) == {"on": False} and ties(S, A, B) == ties(S, B, A) == [False] * 4
def only_a_new_block_does_it(S):
    people(S)
    with S() as db: db.add(M.Edge(user_id=A, kind="block", target=B, at=1)); db.commit()
    edge(S, A, "block", B); assert ties(S, A, B) == [True] * 4      # a block from before: no data is touched
    for k in ("restrict", "save", "remind"): edge(S, A, k, X); assert ties(S, A, X) == [True] * 4, k
def kill(S, on):
    with S() as db: db.merge(M.KV(ns="kill", key="publishing", value={"on": on})); db.commit()
def the_stop_for_publishing(S):
    from app import routes_media as R, routes_schedule as SC
    people(S)
    ways = {"post": lambda u, db: main.create_post(main.PostIn(kind="thought", text="t"), u, db), "blink": lambda u, db: R.create_spark(R.SparkIn(text="t"), u, db), "comment": lambda u, db: main.comment("p1", {"text": "nice"}, u, db)}
    kill(S, True)
    with S() as db: n = (len(db.scalars(select(M.Post)).all()), len(db.scalars(select(M.Spark)).all()), len(db.scalars(select(M.Comment)).all()))
    for k, f in ways.items(): assert do(S, X, f) == 503, k
    assert do(S, "usr_riya", lambda u, db: main.publish("l1", main.PublishIn(visibility="public", approvalToken="x", rights={}), u, db)) == 503
    with S() as db: assert n == (len(db.scalars(select(M.Post)).all()), len(db.scalars(select(M.Spark)).all()), len(db.scalars(select(M.Comment)).all()))
    with S() as db: db.add(M.Post(id="or_due", author_id=X, kind="thought", text="t", hue=1, mood="Happy", interest="Food", publish_at=1)); db.commit()
    with S() as db: assert SC.publish_due(db) == 0 and db.get(M.Post, "or_due").publish_at == 1
    kill(S, False)
    for k, f in ways.items(): assert not isinstance(do(S, X, f), int), k
    with S() as db: assert SC.publish_due(db) >= 1
    with S() as db: assert db.get(M.Post, "or_due").publish_at is None
def every_way_to_publish_asks(S):
    import inspect
    from app import routes_media, routes_post_kinds as K, routes_duet, routes_live as L
    for f in (main.create_post, main.comment, main.publish, routes_media.create_spark, K.create_question, K.create_link, routes_duet.make_duet, L.start, L.comment): assert "publishing_open(db)" in inspect.getsource(f), f
def put(S, p):
    with S() as db: db.get(M.User, X).profile = p; db.commit()
YOUNG = f"{dt.date.today().year - 15}-01-01"
def an_under_18s_protection_stays(S):
    from app import routes_onboarding as N, routes_trust as T, safe_search as SS
    people(S); keep = N._need; N._need = lambda *a: None
    save = lambda **kw: do(S, X, lambda u, db: I.patch_profile(I.ProfilePatch(**kw), u, db)); preset = lambda n: do(S, X, lambda u, db: N.privacy_preset(N.PresetIn(preset=n), u, db))
    try:
        for p in ({"teen": True}, {"birthDate": YOUNG}, {"birthDate": YOUNG, "teen": False}, {"birthDate": "1990-01-01", "teen": True}):
            base = {**p, "social_private": True, "hidden": True, "who_can_message": "friends"}; put(S, base)
            for kw in ({"social_private": False}, {"hidden": False}, {"who_can_message": "everyone"}, {"chat_bio": "x", "social_private": False}): assert save(**kw) == 403, (p, kw)
            for n in ("open", "balanced"): assert preset(n) == 403, (p, n)
            with S() as db: u = db.get(M.User, X); assert u.profile == base and T.is_teen(u) and SS.is_teen(u)      # nothing of a refused save is kept
            for kw in ({"chat_bio": "hello"}, {"who_can_message": "nobody"}, {"social_private": True}, {"social_private": None}): assert isinstance(save(**kw), dict), (p, kw)
            assert isinstance(preset("ghost"), dict)
        for p in ({}, {"birthDate": "1990-01-01"}, {"teen": False}):
            put(S, p)
            for kw in ({"social_private": False}, {"hidden": False}, {"who_can_message": "everyone"}): assert isinstance(save(**kw), dict), (p, kw)
            assert isinstance(preset("open"), dict)
            with S() as db: assert not T.is_teen(db.get(M.User, X))
    finally: N._need = keep
def the_admin_can_still_choose_not_to(S):
    from app import user_app
    people(S); put(S, {"teen": True, "social_private": True}); keep, user_app.setting = user_app.setting, lambda db, k, *a: False if k == "safety.teenDefaults" else keep(db, k, *a)
    try: assert isinstance(do(S, X, lambda u, db: I.patch_profile(I.ProfilePatch(social_private=False), u, db)), dict)
    finally: user_app.setting = keep
def an_anonymous_reaction_has_no_name(S):
    from app.serial import loop_json
    with S() as db:
        l = db.get(M.Loop, "l1"); l.members = [{"id": "m1", "name": "n", "hue": 1, "joinedAt": 1}, {"id": "m2", "name": "n", "hue": 1, "joinedAt": 1}]; db.query(M.Reaction).filter(M.Reaction.loop_id == "l1").delete()
        for m, v, anon in (("m1", "A", True), ("m1", "B", True), ("m2", "A", False)): db.add(M.Reaction(loop_id="l1", member_id=m, version=v, kind="share", text="t", anonymous=anon))
        db.add(M.Reaction(loop_id="l2", member_id="m1", version="A", kind="share", text="t", anonymous=True)); db.commit()
        rs = {(r["version"], r["anonymous"]): r["memberId"] for r in loop_json(db, l)["reactions"]}; other = [r["memberId"] for r in loop_json(db, db.get(M.Loop, "l2"))["reactions"] if r["anonymous"]]
        assert rs[("A", False)] == "m2" and rs[("A", True)] == rs[("B", True)] and "m1" not in rs[("A", True)] and rs[("A", True)] not in other      # one person counts once; nobody can follow them from Loop to Loop
def nothing_else_names_the_anonymous_one(S):
    from app import routes_loop_extras as X
    keep = X._gate; X._gate = lambda *a: None
    with S() as db:
        l = db.get(M.Loop, "l1"); l.members = [{"id": "m1", "name": "Aan", "hue": 1, "joinedAt": 1}, {"id": "m2", "name": "Bee", "hue": 1, "joinedAt": 1}]; db.query(M.Reaction).filter(M.Reaction.loop_id == "l1").delete()
        db.add(M.Reaction(id="ra", loop_id="l1", member_id="m1", version="A", kind="share", text="t", anonymous=True)); db.add(M.Reaction(id="rb", loop_id="l1", member_id="m2", version="A", kind="share", text="t", anonymous=False)); db.commit()
    try:
        p = {i["memberId"]: i["reactions"] for i in do(S, "usr_riya", lambda u, db: X.personas("l1", u, db))["items"]}; assert p == {"m1": 0, "m2": 1}
        assert do(S, "usr_riya", lambda u, db: X.kudos("l1", {"reactionId": "ra"}, u, db)) == {"ok": True} and do(S, "usr_riya", lambda u, db: X.kudos("l1", {"reactionId": "rb"}, u, db)) == {"points": 1}
        do(S, "usr_riya", lambda u, db: X.resend("l1", {"version": "A", "draft": {"title": "n"}}, u, db))
        with S() as db: h = db.get(M.KV, ("loopx", "resends:l1")).value["items"][-1]["reactions"]; ids = sorted(x["memberId"] for x in h); assert ids[1] == "m2" and ids[0].startswith("anon_")
    finally: X._gate = keep
CASES = [a_block_ends_everything_between_the_two, unblocking_brings_nothing_back, only_a_new_block_does_it, the_stop_for_publishing, every_way_to_publish_asks, an_under_18s_protection_stays, the_admin_can_still_choose_not_to, an_anonymous_reaction_has_no_name, nothing_else_names_the_anonymous_one]
@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)
