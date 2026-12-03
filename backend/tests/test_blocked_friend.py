"""Blocking leaves the friendship and the follows in place (owner's question 59), so whoever asks for them must ask for the block: nothing is shown and nothing
can be done between two people who blocked each other, in either direction. Every case first proves that it works for a friend and a follower."""
import pytest
from fastapi import HTTPException
from sqlalchemy import select
from app import main, models as M

A, B, X = "bf_a", "bf_b", "bf_x"      # A and B are close friends and follow each other; X is a friend of both, the control


def people(S):
    from app import seed
    from app.security import hash_password
    with S() as db:
        pw = hash_password(seed.DEMO_PASSWORD)
        for i in (A, B, X): db.add(M.User(id=i, email=f"{i}@example.com", handle=f"@{i}", name=i, role="creator", hue=1, password_hash=pw, verified=True, profile={"birthDate": "1990-01-01"}))
        db.flush()
        for i in (A, B, X):
            for j in (A, B, X):
                if i != j: db.add(M.Friend(user_id=i, friend_id=j, close=True, bestie=False)); db.add(M.Edge(user_id=i, kind="follow", target=j))
            db.add(M.PushToken(token="t_" + i, user_id=i, platform="android", provider="expo"))
        db.commit()
def opened(mod, f):
    keep = mod.need; mod.need = lambda *a, **k: None
    try: return f()
    finally: mod.need = keep
def run(S, who, f, mod=None):
    with S() as db:
        u = db.get(M.User, who)
        try: return opened(mod, lambda: f(u, db)) if mod else f(u, db)
        except HTTPException as e: assert e.status_code in (400, 403, 404), e.status_code; return None
def yes(S, who, f, mod=None): return bool(run(S, who, f, mod))
def fetch(S, m, k):
    with S() as db: return db.get(m, k)
def ask_db(S, f):
    with S() as db: return f(db)
def add(S, *rows):
    with S() as db:
        for r in rows: db.add(r)
        db.commit()
def both_ways(S, shows, control=None):
    """shows() is true for friends, false in both directions of a block, and true again after it; what a third person sees doesn't change."""
    assert shows(), "for a friend"
    for a, b in ((A, B), (B, A)):
        add(S, M.Edge(user_id=a, kind="block", target=b)); assert not shows(), (a, b)
        if control: assert control(), "the control"
        with S() as db: db.delete(db.get(M.Edge, (a, "block", b))); db.commit()
    assert shows(), "after it"
def mods():
    from app import routes_addons as R, routes_identity as I
    from app.addons import routes_addons_b3 as b3, routes_addons_b4 as b4, routes_addons_b5 as b5, routes_addons_b7 as b7, routes_addons_b8 as b8, routes_addons_b17 as b17
    return R, I, b3, b4, b5, b7, b8, b17

def capsules(S):
    R = mods()[0]; people(S); add(S, M.Capsule(id="cap", owner_id=A, title="t", text="x", audience="friends", unlock_at=1))
    for f in (lambda u, db: R.capsule_get("cap", u, db), lambda u, db: R.capsule_list(u, db)["opened"]): both_ways(S, lambda: yes(S, B, f, R), lambda: yes(S, X, f, R))
def wishes_and_goals(S):
    b3 = mods()[2]; people(S); add(S, b3.Wish(id="w1", owner_id=A, title="wish"), b3.Goal(id="g1", user_id=A, title="goal", steps=[], cheers=[]))
    mine = lambda l: any((x.get("user") or {}).get("id") == A for x in l)
    for f in (lambda u, db: b3.wish_friend(A, u, db), lambda u, db: mine(b3.wish_mine(u, db)["friends"]), lambda u, db: b3._friend_wish(db, "w1", u), lambda u, db: b3.goal_list(None, u, db)["friends"] if hasattr(b3, "goal_list") else b3.goals(None, u, db)["friends"]):
        both_ways(S, lambda: yes(S, B, f, b3), lambda: yes(S, X, f, b3))
def books(S):
    b4 = mods()[3]; people(S); add(S, b4.B4Book(id="bk", user_id=A, title="t", author="a", status="done", updated_at=M.now_ms()))
    f = lambda u, db: b4.book_feed(u, db); both_ways(S, lambda: yes(S, B, f, b4), lambda: yes(S, X, f, b4))
def what_followed_people_offer(S):
    b5 = mods()[4]; people(S); now = M.now_ms()
    add(S, b5.OfficeSlot(id="os", creator_id=A, starts_at=now + 3_600_000, minutes=15, topic="t"), b5.Mission(id="mi", creator_id=A, title="t", detail="", points=1, active=True) if hasattr(b5.Mission, "detail") else b5.Mission(id="mi", creator_id=A, title="t", points=1, active=True),
        b5.LockPoll(id="lp", creator_id=A, question="q", options=["a", "b"], reveal_at=now + 3_600_000))
    for f in (lambda u, db: b5.office_mine(u, db)["hosts"], lambda u, db: b5.mission_home(u, db)["feed"], lambda u, db: b5.poll_list(u, db)): both_ways(S, lambda: yes(S, B, f, b5), lambda: yes(S, X, f, b5))
def habits(S):
    b7 = mods()[5]; people(S); add(S, b7.B7Habit(id="h1", title="t", owner_id=A, buddy_id=B, status="active"), b7.B7Habit(id="h2", title="t", owner_id=A, buddy_id=B, status="pending"), b7.B7Habit(id="hx", title="t", owner_id=A, buddy_id=X, status="active"))
    keep, b7.push = b7.push, lambda *a, **k: None
    try:
        for who in (A, B): both_ways(S, lambda: any(h["id"] == "h1" for h in run(S, who, lambda u, db: b7.habit_list(u, db), b7)), lambda: any(h["id"] == "hx" for h in run(S, A, lambda u, db: b7.habit_list(u, db), b7)))
        both_ways(S, lambda: yes(S, B, lambda u, db: b7.habit_checkin("h1", u, db), b7), lambda: yes(S, X, lambda u, db: b7.habit_checkin("hx", u, db), b7))
        def accept():
            with S() as db: db.get(b7.B7Habit, "h2").status = "pending"; db.commit()
            return yes(S, B, lambda u, db: b7.habit_accept("h2", u, db), b7)
        both_ways(S, accept)
    finally: b7.push = keep
def the_medical_card(S):
    b8 = mods()[6]; people(S); add(S, b8.EmergencyCard(user_id=A, blood="A+", allergies="", meds="", notes="", contacts=[], shared_with=[B, X], updated_at=1))
    for f in (lambda u, db: b8.card_view(A, u, db), lambda u, db: b8.card_mine(u, db)["sharedWithMe"]): both_ways(S, lambda: yes(S, B, f, b8), lambda: yes(S, X, f, b8))
def a_reminder_written_before(S):
    b8 = mods()[6]; told = []; keep, b8.push = b8.push, lambda to, *a, **k: told.append(to)
    try:
        people(S); add(S, b8.Reminder(id="rx", from_id=A, to_id=X, note="n", due_at=M.now_ms() - 1), b8.Reminder(id="rb", from_id=A, to_id=B, note="n", due_at=M.now_ms() - 1))
        add(S, M.Edge(user_id=B, kind="block", target=A))
        with S() as db: assert b8.deliver_due(db) == 2
        assert told == [X]
        with S() as db: assert db.get(b8.Reminder, "rb").status == "cancelled" and db.get(b8.Reminder, "rx").status == "sent"
        with S() as db: db.delete(db.get(M.Edge, (B, "block", A))); db.get(b8.Reminder, "rb").status = "sent"; db.commit()
        f = lambda u, db: b8.rem_list(u, db)["inbox"]; both_ways(S, lambda: yes(S, B, f, b8), lambda: yes(S, X, f, b8))
    finally: b8.push = keep
def safe_arrival(S):
    R = mods()[0]; people(S); add(S, M.SafeArrival(id="sa", user_id=A, note="n", watchers=[B, X], due_at=M.now_ms() + 9_000_000, status="active"))
    f = lambda u, db: R.safe_get(u, db)["watching"]; both_ways(S, lambda: yes(S, B, f, R), lambda: yes(S, X, f, R))
    for act in ("overdue", "cancel", "arrived"):
        for blocked in (False, True):
            with S() as db:
                s = db.get(M.SafeArrival, "sa"); s.status = "alerted" if act == "cancel" else "active"; s.due_at = 1 if act == "overdue" else M.now_ms() + 9_000_000
                for k in db.scalars(select(M.KV).where(M.KV.ns.in_(("sa_raise", "sa_told")))): db.delete(k)
                if blocked: db.add(M.Edge(user_id=A, kind="block", target=B))
                db.commit()
            with told(S) as out:
                with S() as db:
                    if act == "overdue": CLOCK(db)
                    else: R.safe_act("sa", R.SafeAct(action=act), db.get(M.User, A), db)
                assert sorted(u for u, _, _ in out) == ([X] if blocked else [B, X]), (act, blocked, out)
            if blocked:
                with S() as db: db.delete(db.get(M.Edge, (A, "block", B))); db.commit()
def silent_check(S):
    b17 = mods()[7]; people(S); now = M.now_ms()
    add(S, b17.B17SilentCheck(id="sc", asker_id=A, target_id=B, alerted=[]), b17.B17SilentCheck(id="sd", asker_id=X, target_id=A, alerted=[B, X], answer="need_help", answered_at=now))
    for who, key in ((B, "incoming"), (A, "sent"), (B, "alerts")): both_ways(S, lambda: yes(S, who, lambda u, db: [c for c in b17.silent_home(u, db)[key] if c["id"] == ("sd" if key == "alerts" else "sc")], b17))
def lists_of_friends(S):
    from app import realtime, routes_identity as I, routes_feed as F, routes_chat as C, v2common as V
    people(S); has = lambda l, i: any((x.get("id") or (x.get("from") or x.get("to") or {}).get("id")) == i for x in l)
    both_ways(S, lambda: has(run(S, A, lambda u, db: I.friends(u, db)["friends"]), B), lambda: has(run(S, A, lambda u, db: I.friends(u, db)["friends"]), X))
    both_ways(S, lambda: yes(S, A, lambda u, db: I.patch_friend(B, I.FriendPatch(close=True), u, db)), lambda: yes(S, A, lambda u, db: I.patch_friend(X, I.FriendPatch(close=True), u, db)))
    from app import db as DB
    keep, realtime.SessionLocal = realtime.SessionLocal, S
    try: both_ways(S, lambda: B in realtime.presence_targets(A), lambda: X in realtime.presence_targets(A))
    finally: realtime.SessionLocal = keep
    both_ways(S, lambda: yes(S, A, lambda u, db: V.are_friends(db, A, B)), lambda: yes(S, A, lambda u, db: V.are_friends(db, A, X)))
    for f in (V.friends_of, V.followed_by): both_ways(S, lambda: yes(S, A, lambda u, db: B in f(db, A)), lambda: yes(S, A, lambda u, db: X in f(db, A)))
    both_ways(S, lambda: yes(S, B, lambda u, db: A in F.my_circles(db, u)), lambda: yes(S, B, lambda u, db: X in F.my_circles(db, u)))
    add(S, M.Post(id="bf_post", author_id=A, kind="thought", text="t", hue=1, mood="Happy", interest="Food", audience="circle"))
    both_ways(S, lambda: yes(S, B, lambda u, db: F.can_see(db, db.get(M.Post, "bf_post"), u)), lambda: yes(S, X, lambda u, db: F.can_see(db, db.get(M.Post, "bf_post"), u)))
    rel = lambda: run(S, A, lambda u, db: F._relation(db, u, db.get(M.User, X)))
    for f in (lambda r: r["mutuals"]["count"] == 1 and has(r["mutuals"]["sample"], B), lambda r: r["mutualFriends"] == 1): both_ways(S, lambda: f(rel()))
def requests_between(S):
    from app import routes_identity as I, routes_v6 as V
    people(S)
    with S() as db: db.add(M.FriendRequest(id="fr1", from_id=A, to_id=B)); db.add(M.FollowRequest(id="fo1", from_id=A, to_id=B)); db.add(M.FriendRequest(id="fr2", from_id=X, to_id=B)); db.commit()
    ids = lambda who, k: {r["id"] for r in run(S, who, lambda u, db: I.friends(u, db)[k])}
    both_ways(S, lambda: "fr1" in ids(B, "incoming"), lambda: "fr2" in ids(B, "incoming")); both_ways(S, lambda: "fr1" in ids(A, "outgoing"), lambda: "fr2" in ids(X, "outgoing"))
    for a, b in ((A, B), (B, A)):
        with S() as db: db.delete(db.get(M.Edge, (A, "follow", B))) if db.get(M.Edge, (A, "follow", B)) else None; db.commit()
        add(S, M.Edge(user_id=a, kind="block", target=b))
        assert not yes(S, B, lambda u, db: V.follow_decide("fo1", "accept", u, db), V)
        with S() as db: assert db.get(M.FollowRequest, "fo1").status == "pending" and db.get(M.Edge, (A, "follow", B)) is None; db.delete(db.get(M.Edge, (a, "block", b))); db.commit()
    assert yes(S, B, lambda u, db: V.follow_decide("fo1", "accept", u, db), V)
    with S() as db: assert db.get(M.Edge, (A, "follow", B)) is not None
def a_request_can_be_declined_across_a_block(S):
    from app import routes_v6 as V
    people(S); add(S, M.FollowRequest(id="fo1", from_id=A, to_id=B), M.Edge(user_id=B, kind="block", target=A)); assert yes(S, B, lambda u, db: V.follow_decide("fo1", "decline", u, db), V)
def the_face_for_close_friends(S):
    from app.routes_signature import face_for
    people(S)
    with S() as db: db.get(M.User, A).profile = {"personas": {"close": {"name": "c"}, "work": {"name": "w"}, "workIds": [B]}}; db.commit()
    both_ways(S, lambda: run(S, B, lambda u, db: face_for(db, u, db.get(M.User, A))) == "close", lambda: run(S, X, lambda u, db: face_for(db, u, db.get(M.User, A))) == "close")
def a_mood_for_chosen_people(S):
    from app import routes_chat as C, realtime
    people(S); keep, realtime.feature = realtime.feature, lambda *a: True
    try: both_ways(S, lambda: yes(S, A, lambda u, db: C.post_status(C.StatusIn(kind="text", text="t", audience="selected", audienceIds=[B]), u, db)), lambda: yes(S, A, lambda u, db: C.post_status(C.StatusIn(kind="text", text="t", audience="selected", audienceIds=[X]), u, db)))
    finally: realtime.feature = keep

def CLOCK(db):
    from app import safe_arrival as SA
    n = SA.raise_due(db); SA.tell(db); return n
class told:
    """What is queued for whom, past the add-ons' own helpers: (uid, title, force)."""
    def __init__(self, S): self.S = S
    def __enter__(self):
        from app import push
        self.keep = (push._submit, push._send, push.SessionLocal); out = []
        push._submit = lambda fn, *a: fn(*a); push.SessionLocal = self.S
        push._send = lambda uid, kind, title, body, data, force=False, *a, **k: (out.append((uid, title, force)), self.said(uid))[1]
        return out
    def said(self, uid):
        with self.S() as db: return "sent" if db.scalar(select(M.PushToken).where(M.PushToken.user_id == uid, M.PushToken.provider == "expo")) is not None else "none"
    def __exit__(self, *a):
        from app import push
        push._submit, push._send, push.SessionLocal = self.keep
def as_viewer(uid, f, method="POST"):
    from app.v2common import METHOD, VIEWER
    v, m = VIEWER.set({"id": uid, "lsv": True}), METHOD.set(method)
    try: return f()
    finally: VIEWER.reset(v); METHOD.reset(m)
def the_owner_of_a_safe_arrival_knows_that_nobody_will_be_alerted(S):
    from app.routes_addons import NOBODY
    R = mods()[0]; people(S)
    add(S, M.SafeArrival(id="sa", user_id=A, note="n", watchers=[B, X], due_at=M.now_ms() + 9_000_000, status="active"), M.SafeArrival(id="sx", user_id=X, note="n", watchers=[A], due_at=M.now_ms() + 9_000_000, status="active"))
    mine = lambda: (lambda r: (r["alerts"], r["warning"]))(run(S, A, lambda u, db: R.safe_get(u, db), R)["mine"])
    def block(a, b, on=True): return as_viewer(a, lambda: run(S, a, lambda u, db: main.toggle_edge("block", b, u, db, {"on": on})))
    for by in (lambda on: block(A, B, on), lambda on: block(B, A, on)):      # the owner blocks, or is blocked
        with told(S) as out:
            assert mine() == (2, None); by(True); assert out == [] and mine() == (1, None)      # one of two is left: nothing to say
            block(X, A); assert out == [(A, NOBODY, True), (X, NOBODY, True)] or out == [(X, NOBODY, True), (A, NOBODY, True)], out      # the last one; and A was X's only watcher
            assert mine() == (0, NOBODY)
            out.clear(); block(X, A); assert out == []      # said once
            block(X, A, False); by(False); assert mine() == (2, None) and out == []
    with S() as db: n = [x for x in db.scalars(select(M.Notice).where(M.Notice.kind == "safety"))]; assert len(n) == 4 and {x.user_id for x in n} == {A, X} and all(x.title == NOBODY and x.route == "SafeArrival" and not any(w in x.body for w in (A, B, X, "block")) for x in n)
    with told(S) as out:      # someone who isn't a watcher: not again
        with S() as db: db.get(M.SafeArrival, "sa").watchers = [B]; db.get(M.SafeArrival, "sx").watchers = [B]; db.commit()
        block(A, B); assert out == [(A, NOBODY, True)]; out.clear(); block(A, X); assert out == []
        block(A, X, False); block(A, B, False)
        with S() as db: db.get(M.SafeArrival, "sa").watchers = [B, X]; db.get(M.SafeArrival, "sx").watchers = [A]; db.commit()
    with told(S) as out:      # what isn't running says nothing
        for st in ("arrived", "cancelled"):
            with S() as db:
                for i in ("sa", "sx"): db.get(M.SafeArrival, i).status = st
                db.commit()
            block(A, X); block(A, B); block(A, X, False); block(A, B, False)
        assert out == []
    with S() as db: s = db.get(M.SafeArrival, "sa"); s.status = "active"; s.watchers = [B]; s.due_at = 1; db.commit()
    add(S, M.Edge(user_id=B, kind="block", target=A))
    with told(S) as out:
        with S() as db: as_viewer(X, lambda: CLOCK(db), "GET")      # X's request happens to run the clock
        assert out == [(A, NOBODY, True)]
def alerts_counts_who_can_be_told(S):
    from app.routes_addons import NOBODY
    R = mods()[0]; people(S); add(S, M.SafeArrival(id="sa", user_id=A, note="n", watchers=[B, X, "gone"], due_at=M.now_ms() + 9_000_000, status="active"))
    mine = lambda: (lambda r: (r["alerts"], r["warning"]))(run(S, A, lambda u, db: R.safe_get(u, db), R)["mine"])
    assert mine() == (2, None)
    def set_(**kw):
        with S() as db:
            for k, v in kw.items(): setattr(db.get(M.User, B), k, v)
            db.commit()
    for off, on in (({"suspended": True}, {"suspended": False}), ({"settings": {"deletedAt": 1}}, {"settings": {}})): set_(**off); assert mine() == (1, None); set_(**on); assert mine() == (2, None)
    for how in ("no phone", "not expo"):
        with S() as db:
            t = db.get(M.PushToken, "t_" + B)
            if how == "no phone": db.delete(t)
            else: t.provider = "fcm"
            db.commit()
        assert mine() == (1, None), how
        with S() as db:
            if how == "no phone": db.add(M.PushToken(token="t_" + B, user_id=B, platform="android", provider="expo"))
            else: db.get(M.PushToken, "t_" + B).provider = "expo"
            db.commit()
    with S() as db: db.delete(db.get(M.PushToken, "t_" + B)); db.delete(db.get(M.PushToken, "t_" + X)); db.commit()
    assert mine() == (0, NOBODY)
    with S() as db: db.get(M.SafeArrival, "sa").due_at = 1; db.commit()
    with told(S) as out:
        with S() as db: CLOCK(db)
        assert (A, NOBODY, True) in out and all(f for _, _, f in out) and {u for u, _, _ in out} == {A, B, X, "gone"}      # forced past quiet hours; asked of all, whoever can take it
    with S() as db: assert [x.user_id for x in db.scalars(select(M.Notice).where(M.Notice.kind == "safety"))] == [A]
def the_one_left_has_no_phone(S):
    from app.routes_addons import NOBODY
    people(S); add(S, M.SafeArrival(id="sa", user_id=A, note="n", watchers=[B, X], due_at=M.now_ms() + 9_000_000, status="active"))
    with S() as db: db.delete(db.get(M.PushToken, "t_" + X)); db.commit()
    with told(S) as out: run(S, B, lambda u, db: main.toggle_edge("block", A, u, db, {"on": True})); assert out == [(A, NOBODY, True)]
def a_block_stands_when_the_look_at_safe_arrival_fails(S):
    R = mods()[0]; people(S); keep, R.watchers_blocked = R.watchers_blocked, lambda *a: 1 / 0
    try: assert run(S, A, lambda u, db: main.toggle_edge("block", B, u, db, {"on": True})) == {"on": True}
    finally: R.watchers_blocked = keep
    with S() as db: assert db.get(M.Edge, (A, "block", B)) is not None
def what_costs_safety_time_or_money_is_told_across_a_block(S):
    from app.addons import routes_addons_b4 as b4, routes_addons_b5 as b5, routes_addons_b13 as b13, routes_addons_b2 as b2
    from app import routes_addons as R
    people(S); now = M.now_ms()
    add(S, M.Edge(user_id=B, kind="block", target=A))
    def cols(m, **kw): return m(**{k: v for k, v in kw.items() if hasattr(m, k)})
    def meet(i, host): add(S, cols(b4.B4Meetup, id=i, host_id=host, title="Walk", place="p", city="c", note="", about="", topic="t", category="walk", starts_at=now + 9_000_000, at=now, capacity=1, max_people=1, spots=1, status="open"))
    with told(S) as out:
        meet("m1", A); add(S, cols(b4.B4Rsvp, meetup_id="m1", user_id=B, status="going", at=1)); assert as_viewer(A, lambda: run(S, A, lambda u, db: b4.meetup_cancel("m1", u, db), b4)) and [u for u, _, _ in out] == [B]; out.clear()
        meet("m2", X); add(S, cols(b4.B4Rsvp, meetup_id="m2", user_id=B, status="going", at=1)); as_viewer(A, lambda: run(S, A, lambda u, db: b4.admin_meetup_cancel("m2", u, db))); assert [u for u, _, _ in out] == [B]; out.clear()      # A is staff here
        add(S, b5.OfficeSlot(id="os", creator_id=A, starts_at=now + 3_600_000, minutes=15, topic="t", booked_by=B, status="booked")); as_viewer(A, lambda: run(S, A, lambda u, db: b5.office_cancel("os", u, db), b5)); assert [u for u, _, _ in out] == [B]; out.clear()
        add(S, b5.OfficeSlot(id="or", creator_id=A, starts_at=now + 3_600_000, minutes=15, topic="t", booked_by=B, status="booked")); as_viewer(B, lambda: run(S, B, lambda u, db: b5.office_release("or", u, db), b5)); assert [u for u, _, _ in out] == [A]; out.clear()
        as_viewer(A, lambda: run(S, A, lambda u, db: b2.admin_spot_add(b2.SpotIn(**{k: v for k, v in (("userId", B), ("user", "@" + B), ("ref", "@" + B), ("handle", "@" + B), ("reason", "great work")) if k in b2.SpotIn.model_fields}), u, db))); assert [u for u, _, _ in out] == [B]; out.clear()
        for to in (B, X): as_viewer(A, lambda: R.push_always(to, "t", "b", "r"))
        assert [u for u, _, _ in out] == [B, X]; out.clear()
        as_viewer(A, lambda: R.push(B, "t", "b", "r")); assert out == []      # the others not
def no_text_told_across_a_block_names_the_one_who_acts(S):
    import pathlib, re
    root = pathlib.Path(main.__file__).parent
    said = [l.strip() for p in [root / "routes_addons.py", *sorted((root / "addons").glob("*.py"))] for l in p.read_text().split("\n") if "push_always(" in l]
    named = [l for l in said if re.search(r"\{(u|a)\.(name|handle)", l)]
    assert len(said) == 18 and named == [], (len(said), named)      # "needs help" is a letter now (test_alarm_gates), only to those who aren't blocked
def settling_across_a_block(S):
    from app import routes_addons as R
    people(S); add(S, M.Conv(id="two", title="", group=False, members=[A, B], created_by=A, state={}), M.Edge(user_id=B, kind="block", target=A))
    for away in (True, False): assert yes(S, A, lambda u, db: as_viewer(A, lambda: R.conv_for(db, "two", u, takes_away=away), "POST")) is away
    add(S, M.Tab(id="tb", conv_id="two", paid_by=A, title="t", amount=100, currency="INR", split={A: 50, B: 50}, settled=[]), M.Pact(id="pc", conv_id="two", created_by=A, title="t", items=[{"id": "i1", "text": "x", "done": False, "by": None, "at": None}]))
    with told(S) as out:
        assert yes(S, B, lambda u, db: as_viewer(B, lambda: R.tab_settle("tb", None, u, db)), R) and [u for u, _, _ in out] == [A]
    for kw, ok_ in (({"remove": "i1"}, True), ({"add": "y"}, False), ({"toggle": "i1"}, False), ({"title": "z"}, False), ({"remove": "i1", "add": "y"}, False)): assert yes(S, A, lambda u, db: as_viewer(A, lambda: R.pact_update("pc", R.PactPatch(**kw), u, db), "PATCH"), R) is ok_, kw
def it_is_not_set_up_with_blocked_watchers(S):
    R = mods()[0]; people(S); keep, R.on = R.on, lambda *a: 24
    go = lambda w: (lambda r: r and (r["alerts"], r["warning"]))(run(S, A, lambda u, db: R.safe_start(R.SafeIn(minutes=30, watchers=w), u, db), R))
    try:
        with told(S):
            both_ways(S, lambda: go([B]) == (1, None), lambda: go([X]) == (1, None))
            both_ways(S, lambda: go([B, X]) == (2, None), lambda: go([X]) == (1, None))
    finally: R.on = keep
def the_clock_tells_whoever_it_concerns(S):
    """check_overdue runs in anybody's request: that person's blocks have nothing to do with it."""
    R = mods()[0]; people(S); add(S, M.SafeArrival(id="sa", user_id=A, note="n", watchers=[B], due_at=1, status="active"), M.Edge(user_id=X, kind="block", target=B))
    with told(S) as out:
        with S() as db: as_viewer(X, lambda: CLOCK(db), "GET")
        assert [u for u, _, _ in out] == [B]
def an_add_on_push_of_the_one_who_acts(S):
    from app import push
    people(S)
    def go(viewer, to):
        with told(S) as out: as_viewer(viewer, lambda: push.queue(to, "addon", "t", "b")) if viewer else push.queue(to, "addon", "t", "b"); return bool(out)
    both_ways(S, lambda: go(A, B), lambda: go(A, X)); both_ways(S, lambda: go(B, A), lambda: go(X, A))
    add(S, M.Edge(user_id=A, kind="block", target=B)); assert go(None, B) and go(B, B)      # nobody's request; to oneself
    with told(S) as out: as_viewer(A, lambda: push.queue(B, "security", "t", "b")); as_viewer(A, lambda: push.queue(B, "test", "t", "b")); assert (B, "t", False) in out
def wake_ups(S):
    from app.addons import routes_addons_b15 as W
    people(S); now = M.now_ms(); add(S, W.B15WakeCall(id="wb", from_id=A, to_id=B, due_at=now + 9_000_000, note="n"), W.B15WakeCall(id="wx", from_id=A, to_id=X, due_at=now + 9_000_000, note="n"))
    keep, W.on = W.on, lambda *a: 10
    try:
        ids = lambda who, k: {w["id"] for w in run(S, who, lambda u, db: W.wake_list(u, db), W)[k]}
        both_ways(S, lambda: "wb" in ids(B, "received"), lambda: "wx" in ids(X, "received")); both_ways(S, lambda: "wb" in ids(A, "sent"), lambda: "wx" in ids(A, "sent"))
        with S() as db:
            for i in ("wb", "wx"): db.get(W.B15WakeCall, i).due_at = 1 + now - 1000
            db.add(M.Edge(user_id=B, kind="block", target=A)); db.commit()
        with told(S) as out:
            with S() as db: W.ring_due(db); assert db.get(W.B15WakeCall, "wb").status == "cancelled" and db.get(W.B15WakeCall, "wx").status == "rung"
            assert [u for u, _, _ in out] == [X]
    finally: W.on = keep
def kudos(S):
    R = mods()[0]; people(S); add(S, M.Kudos(from_id=A, to_id=B, kind="kind", note="n"), M.Kudos(from_id=X, to_id=B, kind="kind", note="n")); keep, R.on = R.on, lambda *a: 10
    k = lambda who: run(S, who, lambda u, db: R.kudos_board(u, db), R)
    try: both_ways(S, lambda: A in {x["from"]["id"] for x in k(B)["received"]}, lambda: X in {x["from"]["id"] for x in k(B)["received"]}); both_ways(S, lambda: B in {x["user"]["id"] for x in k(A)["board"]})
    finally: R.on = keep
def nothing_new_in_a_chat_of_two(S):
    from app import routes_addons as R
    from app.addons import routes_addons_b8 as b8
    people(S); add(S, M.Conv(id="two", title="", group=False, members=[A, B], created_by=A, state={}), M.Conv(id="ax", title="", group=False, members=[A, X], created_by=A, state={}), M.Conv(id="three", title="t", group=True, members=[A, B, X], created_by=A, state={}))
    CONV = {R: R.conv_for, b8: b8.conv_of}
    for mod in (R, b8):
        for who in (A, B):
            for m in ("POST", "PUT", "PATCH"): both_ways(S, lambda: yes(S, who, lambda u, db: as_viewer(who, lambda: CONV[mod](db, "two", u), m)), lambda: yes(S, who, lambda u, db: as_viewer(who, lambda: CONV[mod](db, "three", u), m)) and yes(S, A, lambda u, db: as_viewer(A, lambda: CONV[mod](db, "ax", u), m)))
            for a, b in ((A, B), (B, A)):
                add(S, M.Edge(user_id=a, kind="block", target=b))
                for m in ("GET", "HEAD", "DELETE"): assert yes(S, who, lambda u, db: as_viewer(who, lambda: CONV[mod](db, "two", u), m)), m
                with S() as db: db.delete(db.get(M.Edge, (a, "block", b))); db.commit()
def a_birthday(S):
    from app.addons import routes_addons_b6 as D
    from datetime import datetime, timezone, timedelta
    people(S); t = D._today_date() + timedelta(days=1); keep, D.on = D.on, lambda *a: True   # the app's India day, not UTC (failed 18:30–24:00 UTC)
    add(S, M.Conv(id="three", title="t", group=True, members=[A, B, X], created_by=A, state={}), D.B6Birthday(id="bd", conv_id="three", user_id=A, month=t.month, day=t.day, reminded=""))
    def go():
        with S() as db: db.get(D.B6Birthday, "bd").reminded = ""; db.commit()
        with told(S) as out:
            with S() as db: D.remind_due(db)
        return {u for u, _, _ in out}
    try: both_ways(S, lambda: B in go(), lambda: X in go())
    finally: D.on = keep

def a_poll_and_a_countdown_of_two(S):
    from app.addons import routes_addons_b14 as P, routes_addons_b15 as W
    from app import routes_chat as C
    people(S); keep, W.on = W.on, lambda *a: True; keep2, C.publish_msg = C.publish_msg, lambda *a, **k: None
    for i, (cid, group, who) in enumerate((("two", False, [A, B]), ("three", True, [A, B, X]))):
        add(S, M.Conv(id=cid, title="t", group=group, members=who, created_by=A, state={}))
    n = [0]
    def poll(cid):
        n[0] += 1; i = f"po{n[0]}"; add(S, P.B14Poll(id=i, conv_id=cid, created_by=A, question="q", options=["a", "b"], votes={A: 0}, closes_at=1))
        with S() as db:
            with told(S): P.close_poll(db, db.get(P.B14Poll, i))
        with S() as db: p = db.get(P.B14Poll, i); assert p.closed and p.result; return p.summary_msg_id is not None      # it closes either way
    def ring(cid):
        n[0] += 1; i = f"cd{n[0]}"; add(S, W.B15Countdown(id=i, conv_id=cid, created_by=A, title="t", target_at=1, fired=False))
        with told(S) as out:
            with S() as db: W.fire_due(db, [cid])
        with S() as db: assert db.get(W.B15Countdown, i).fired
        return {u for u, _, _ in out} >= {A, B}
    try:
        for f in (poll, ring): both_ways(S, lambda: f("two"), lambda: f("three"))
    finally: W.on, C.publish_msg = keep, keep2
def ending_a_poll_by_hand_across_a_block(S):
    from app.addons import routes_addons_b14 as P
    from app import routes_chat as C
    people(S); keep, C.publish_msg = C.publish_msg, lambda *a, **k: None
    for cid, group, who in (("two", False, [A, B]), ("three", True, [A, B, X])): add(S, M.Conv(id=cid, title="t", group=group, members=who, created_by=A, state={}))
    n = [0]
    def close(cid):
        n[0] += 1; i = f"ph{n[0]}"; add(S, P.B14Poll(id=i, conv_id=cid, created_by=A, question="q", options=["a", "b"], votes={A: 0}, closes_at=M.now_ms() + 9_000_000))
        with told(S) as out: assert yes(S, A, lambda u, db: as_viewer(A, lambda: P.dpoll_close(i, u, db)), P)
        with S() as db: p = db.get(P.B14Poll, i); assert p.closed and p.result["total"] == 1; m = p.summary_msg_id is not None
        return m, {u for u, _, _ in out}
    try: both_ways(S, lambda: close("two") == (True, {B})); both_ways(S, lambda: close("three") == (True, {B, X}), lambda: close("three") == (True, {X}))
    finally: C.publish_msg = keep
def told_once_however_often_it_is_turned_over(S):
    from app import routes_addons as R
    from app.addons import routes_addons_b6 as b6, routes_addons_b7 as b7, routes_addons_b13 as b13
    people(S); now = M.now_ms(); add(S, M.Conv(id="two", title="", group=False, members=[A, B], created_by=A, state={}), M.Conv(id="three", title="t", group=True, members=[A, B, X], created_by=A, state={}), M.Edge(user_id=A, kind="block", target=B))
    add(S, M.Tab(id="tb", conv_id="two", paid_by=A, title="t", amount=100, currency="INR", split={A: 50, B: 50}, settled=[]), b7.B7Lend(id="ln", conv_id="two", lender_id=B, borrower_id=A, item="book"),
        b6.B6Gift(id="gf", conv_id="three", organiser_id=B, for_name="n", target=10, pledges={A: 5, B: 5}), b6.B6Ride(id="rd", conv_id="three", driver_id=B, dest="d", leaves_at=now + 9_000_000, seats=3, riders=[A]),
        b13.B13Need(id="nd", user_id=B, cause="c", title="t", place="p", starts_at=now + 9_000_000, slots=3), b13.B13Signup(id="su", need_id="nd", user_id=A))
    with told(S) as out:
        def times(who, f, mod, n=4):
            out.clear(); seen = []
            for _ in range(n): assert yes(S, who, lambda u, db: as_viewer(who, lambda: f(u, db)), mod); seen.append(len(out))
            return seen
        assert times(B, lambda u, db: R.tab_settle("tb", None, u, db), R) == [1, 1, 1, 1]
        assert times(B, lambda u, db: b7.lend_returned("ln", u, db), b7) == [1, 1, 1, 1]
        with S() as db: x = db.get(b7.B7Lend, "ln"); assert x.returned is False and b7.lend_json(db, x, B)["returnedAt"] is None
        assert times(B, lambda u, db: b6.gift_purchased("gf", u, db), b6) == [1, 1, 1, 1]
        assert times(B, lambda u, db: b6.ride_act("rd", b6.RideAct(action="close"), u, db), b6) == [1, 1, 1, 1]
        flip = [False]
        def decide(u, db): flip[0] = not flip[0]; return b13.signup_decide("su", b13.DecideIn(confirm=flip[0]), u, db)
        assert times(B, decide, b13, 6) == [1, 2, 2, 2, 2, 2]      # confirmed once, declined once
        with S() as db: assert db.get(b13.B13Signup, "su").status == "declined"
def a_forced_push_stays_forced_when_it_is_tried_again(S):
    from app import deadletter as D, push
    import httpx
    people(S); keep = (push.SessionLocal, push.httpx, push.in_quiet_hours, push.SYNC if hasattr(push, "SYNC") else None); asked = []; up = [False]
    class Net:
        HTTPError = httpx.HTTPError
        @staticmethod
        def post(url, json=None, **k):
            if not up[0]: raise httpx.ConnectError("down")
            asked.append([m["title"] for m in json])
            class R: status_code = 200; json = staticmethod(lambda: {"data": [{"status": "ok"} for _ in range(len(asked[-1]))]})
            return R
    from app import db as DB
    push.SessionLocal = S; push.httpx = Net; push.in_quiet_hours = lambda st: True; keep_db, DB.SessionLocal = DB.SessionLocal, S
    keep_feature = None
    try:
        push._send(B, "addon", "Alert", "b", {}, True); push._send(B, "addon", "Later", "b", {}, False)      # quiet hours: the second isn't even tried
        with S() as db:
            rows = list(db.scalars(select(D.DeadLetter))); assert [(d.payload["title"], d.payload["force"]) for d in rows] == [("Alert", True)]
            db.add(D.DeadLetter(source="push", ref="r", payload={"uid": B, "kind": "addon", "title": "Waits", "body": "b", "data": {}, "module": None, "force": False}, next_at=0)); db.add(D.DeadLetter(source="push", ref="r", payload={"uid": B, "kind": "addon", "title": "Old row", "body": "b", "data": {}, "module": None}, next_at=0))
            for odd in ("yes", 1, None): db.add(D.DeadLetter(source="push", ref="r", payload={"uid": B, "kind": "addon", "title": "Odd", "body": "b", "data": {}, "module": None, "force": odd}, next_at=0))
            for d in rows: d.next_at = 0
            db.commit()
        up[0] = True
        with S() as db: D.run_once(db)
        assert asked == [["Alert"]], asked
    finally: push.SessionLocal, push.httpx, push.in_quiet_hours = keep[:3]; DB.SessionLocal = keep_db
def a_new_safe_arrival_closes_the_old_one(S):
    R = mods()[0]; people(S); keep, R.on = R.on, lambda *a: 24
    go = lambda w: run(S, A, lambda u, db: as_viewer(A, lambda: R.safe_start(R.SafeIn(minutes=30, watchers=w), u, db)), R)
    def rows():
        with S() as db: return sorted(s.status for s in db.scalars(select(M.SafeArrival).where(M.SafeArrival.user_id == A)))
    try:
        for st in ("active", "alerted"):
            with told(S) as out:
                with S() as db:
                    for s in db.scalars(select(M.SafeArrival)): db.delete(s)
                    db.commit()
                add(S, M.SafeArrival(id="old", user_id=A, note="n", watchers=[B, X], due_at=1 if st == "alerted" else M.now_ms() + 9_000_000, status=st)); assert go([X]); n = [(u, t.replace(A, "A")) for u, t, _ in out]
                assert sorted(n) == sorted([(X, "A started a new Safe Arrival"), (B, "A started a new Safe Arrival")]), n      # once each, also who watches both; nobody is told "safe"
                assert rows() == ["active", "cancelled"]
                with S() as db: o = db.get(M.SafeArrival, "old"); assert o.status == "cancelled" and o.closed_at
                out.clear(); add(S, M.Edge(user_id=B, kind="block", target=A)); assert go([X]) and [u for u, _, _ in out] == [X]
                with S() as db: db.get(M.SafeArrival, "old").status = st; db.commit()
                out.clear(); assert go([X]) and [u for u, _, _ in out] == [X]      # the one who blocked isn't told, though a watcher of the old one
                with S() as db: db.delete(db.get(M.Edge, (B, "block", A))); db.commit()
        with S() as db:
            for s in db.scalars(select(M.SafeArrival)): db.delete(s)
            db.commit()
        with told(S) as out: assert go([B]); assert [(u, t.replace(A, "A")) for u, t, _ in out] == [(B, "A started Safe Arrival")]
        add(S, M.SafeArrival(id="done", user_id=A, note="n", watchers=[X], due_at=1, status="arrived"), M.SafeArrival(id="other", user_id=X, note="n", watchers=[A], due_at=1, status="alerted"))
        with told(S) as out: assert go([B]); assert {u for u, _, _ in out} == {B}
        with S() as db: assert db.get(M.SafeArrival, "done").status == "arrived" and db.get(M.SafeArrival, "other").status == "alerted"
    finally: R.on = keep

def a_raised_alert_is_not_silenced_by_a_new_start(S):
    R = mods()[0]; people(S); keep, R.on = R.on, lambda *a: 24
    go = lambda w: run(S, A, lambda u, db: as_viewer(A, lambda: R.safe_start(R.SafeIn(minutes=30, watchers=w), u, db)), R)
    notices = lambda: ask_db(S, lambda db: sorted(n.user_id for n in db.scalars(select(M.Notice).where(M.Notice.kind == "safety"))))
    try:
        add(S, M.SafeArrival(id="old", user_id=A, note="n", watchers=[B, X], due_at=1, status="alerted"))
        with told(S) as out: go([X]); assert sorted((u, f) for u, _, f in out) == [(B, True), (X, True)]      # forced, once each
        assert notices() == sorted([B, X])
        with S() as db: n = db.scalars(select(M.Notice).where(M.Notice.kind == "safety")).all(); assert all("didn't say they arrived" in x.body and "block" not in x.body and "safe" not in x.body.replace("Safe Arrival", "") for x in n)
        with told(S) as out: go([X]); assert [(u, f) for u, _, f in out] == [(X, False)] and len(notices()) == 2      # an active one that is replaced: as ever
    finally: R.on = keep
def every_writer_looks_again(S):
    """What the request read is old by the time it writes: closed, replaced or extended by another one meanwhile."""
    R = mods()[0]; people(S); now = M.now_ms()
    def fresh_row(**kw):
        with S() as db:
            x = db.get(M.SafeArrival, "sa")
            if x: db.delete(x); db.commit()
            for k in db.scalars(select(M.KV).where(M.KV.ns == "sa_raise")): db.delete(k)
            db.commit()
        add(S, M.SafeArrival(**{"id": "sa", "user_id": A, "note": "n", "watchers": [B], "due_at": now + 9_000_000, "status": "active", **kw}))
    def meanwhile(f, **kw):
        """f runs on a session that has read the row; then the row changes; then f goes on."""
        with S() as db:
            u = db.get(M.User, A); x = db.get(M.SafeArrival, "sa"); _ = x.status; db.commit()
            with S() as other: y = other.get(M.SafeArrival, "sa"); [setattr(y, k, v) for k, v in kw.items()]; other.commit()
            try: return f(u, db)
            except HTTPException as e: db.rollback(); return e.status_code
    act = lambda a: (lambda u, db: as_viewer(A, lambda: R.safe_act("sa", R.SafeAct(action=a), u, db)))
    st = lambda: fetch(S, M.SafeArrival, "sa").status
    for a in ("extend", "arrived", "cancel"):
        for over in ("cancelled", "arrived"):
            fresh_row(status="alerted")
            with told(S) as out: assert meanwhile(act(a), status=over) == 409 and st() == over and out == [], (a, over)
    for over in ("cancelled", "arrived"):
        fresh_row(due_at=1)
        with told(S) as out: meanwhile(lambda u, db: CLOCK(db), status=over); assert st() == over and out == []
    fresh_row(due_at=1)
    with told(S) as out: meanwhile(lambda u, db: CLOCK(db), due_at=now + 9_000_000); assert st() == "active" and out == []
    fresh_row(due_at=1)      # beside them: nothing happened meanwhile
    with told(S) as out: meanwhile(lambda u, db: CLOCK(db)); assert st() == "alerted" and [u for u, _, _ in out] == [B]
    with told(S) as out: assert meanwhile(act("extend"))["status"] == "active" and st() == "active"
    with S() as db: assert db.get(M.KV, ("sa_raise", "sa")) is None
def between_the_look_and_the_lock(S):
    """The clock has found the row due; before it has the lock, somebody else writes. What is under the lock counts."""
    from app import safe_arrival as SA
    R = mods()[0]; people(S); now = M.now_ms(); real = SA.locked
    def clock(**kw):
        with S() as db:
            for x in [*db.scalars(select(M.SafeArrival)), *db.scalars(select(M.KV).where(M.KV.ns == "sa_raise"))]: db.delete(x)
            db.commit()
        add(S, M.SafeArrival(id="sa", user_id=A, note="n", watchers=[B], due_at=now - 1000, status="active")); done = []
        def late(db, uid, sid=None, wait=True):
            if not done:
                done.append(1)
                with S() as o: [setattr(o.get(M.SafeArrival, "sa"), k, v) for k, v in kw.items()]; o.commit()
            return real(db, uid, sid, wait)
        SA.locked = late
        try:
            with told(S) as out:
                with S() as db: x = db.get(M.SafeArrival, "sa"); _ = (x.status, x.due_at); CLOCK(db)
        finally: SA.locked = real
        with S() as db: return db.get(M.SafeArrival, "sa").status, [u for u, _, _ in out]
    assert clock() == ("alerted", [B]) and clock(status="cancelled") == ("cancelled", []) and clock(status="arrived") == ("arrived", []) and clock(due_at=now + 9_000_000) == ("active", []) and clock(status="alerted") == ("alerted", [])
def the_one_that_is_meant(S):
    R = mods()[0]; people(S); add(S, *(M.SafeArrival(id=i, user_id=A, note="n", watchers=[B], due_at=M.now_ms() + 9_000_000, status="active") for i in ("s1", "s2", "s3")))
    with told(S): run(S, A, lambda u, db: R.safe_act("s2", R.SafeAct(action="cancel"), u, db), R)
    with S() as db: assert [db.get(M.SafeArrival, i).status for i in ("s1", "s2", "s3")] == ["active", "cancelled", "active"]
def a_watcher_of_two_old_ones_keeps_the_alert(S):
    R = mods()[0]; people(S); keep, R.on = R.on, lambda *a: 24
    try:
        for x, y in (("alerted", "active"), ("active", "alerted")):
            with S() as db:
                for s in db.scalars(select(M.SafeArrival)): db.delete(s)
                db.commit()
            add(S, M.SafeArrival(id="s1", user_id=A, note="n", watchers=[B], due_at=1, status=x), M.SafeArrival(id="s2", user_id=A, note="n", watchers=[B], due_at=1, status=y))
            with told(S) as out: run(S, A, lambda u, db: as_viewer(A, lambda: R.safe_start(R.SafeIn(minutes=30, watchers=[X]), u, db)), R)
            assert [(f) for u, _, f in out if u == B] == [True], (x, y, out)
    finally: R.on = keep
def told_again_after_a_stop_and_after_an_extension_and_never_else(S):
    R = mods()[0]; people(S); add(S, M.SafeArrival(id="sa", user_id=A, note="n", watchers=[B], due_at=M.now_ms() - 1000, status="active"))
    def clock():
        with told(S) as out:
            with S() as db: CLOCK(db)
        return [u for u, _, _ in out]
    assert clock() == [B] and clock() == [] and clock() == []
    note = lambda: fetch(S, M.KV, ("sa_raise", "sa"))
    assert note() is None; add(S, M.KV(ns="sa_raise", key="sa", value={"user": A})); assert clock() == [B] and clock() == [] and note() is None      # the server stopped after "alerted", before telling: the next round does
    with S() as db: db.get(M.SafeArrival, "sa").due_at = 1; db.commit()
    assert clock() == []      # an old alert without the note was told: never again
    with told(S): run(S, A, lambda u, db: R.safe_act("sa", R.SafeAct(action="extend"), u, db), R)
    with S() as db: db.get(M.SafeArrival, "sa").due_at = M.now_ms() - 1000; db.commit()
    assert clock() == [B] and clock() == []      # missed again after an extension: told again, once
    for st in ("arrived", "cancelled", "active"):
        with S() as db: db.get(M.SafeArrival, "sa").status = st; db.get(M.SafeArrival, "sa").due_at = M.now_ms() + 9_000_000; db.merge(M.KV(ns="sa_raise", key="sa", value={"user": A})); db.commit()
        assert clock() == [] and note() is None, st      # answered meanwhile: nothing to say
    for v in ({}, {"user": "nobody"}, {"user": None}): add(S, M.KV(ns="sa_raise", key="sa", value=v)); assert clock() == [] and note() is None
    with S() as db: db.get(M.SafeArrival, "sa").status = "active"; db.get(M.SafeArrival, "sa").due_at = 1; db.commit()
    assert clock() == [B]      # however late the clock is
def a_later_try_asks_whether_it_is_still_true(S):
    from app import deadletter as D, push, db as DB
    R = mods()[0]; people(S); add(S, M.SafeArrival(id="sa", user_id=A, note="n", watchers=[B], due_at=1, status="alerted")); sent = []
    keep = (push.send_now, DB.SessionLocal); push.send_now = lambda uid, *a, **k: sent.append((uid, k.get("force"))) or True; DB.SessionLocal = S
    data = lambda role, sid="sa": {"route": "SafeArrival", "params": {"arrivalId": sid, "as": role}}
    def retry(uid, d): sent.clear(); r = D._retry_push({"uid": uid, "kind": "addon", "title": "t", "body": "b", "data": d, "module": None, "force": True}); assert r is True; return bool(sent) and sent[0][1] is True
    def set_(**kw):
        with S() as db: [setattr(db.get(M.SafeArrival, "sa"), k, v) for k, v in kw.items()]; db.commit()
    try:
        assert retry(B, data("watcher")) and retry(B, {"route": "x"}) and retry(B, {"route": "x", "params": {"id": 1}}) and not retry(X, data("watcher")) and not retry(B, data("watcher", "gone"))
        for st in ("arrived", "cancelled", "active"): set_(status=st); assert not retry(B, data("watcher")), st
        set_(status="alerted")
        for a, b in ((A, B), (B, A)):
            add(S, M.Edge(user_id=a, kind="block", target=b)); assert not retry(B, data("watcher")) and not retry(B, data("replaced")) and retry(A, data("owner"))      # now nobody can be reached: what the owner is told is true
            with S() as db: db.delete(db.get(M.Edge, (a, "block", b))); db.commit()
        assert retry(B, data("watcher")) and retry(B, data("replaced")) and not retry(A, data("owner")) and not retry(X, data("owner"))
        with S() as db: db.delete(db.get(M.PushToken, "t_" + B)); db.commit()
        assert retry(A, data("owner")) and not retry(X, data("owner")); set_(status="active"); assert retry(A, data("owner")); set_(status="arrived"); assert not retry(A, data("owner"))
    finally: push.send_now, DB.SessionLocal = keep
def the_last_place_is_given_once(S):
    from app.addons import routes_addons_b13 as b13
    people(S); now = M.now_ms(); add(S, b13.B13Need(id="nd", user_id=A, cause="c", title="t", place="p", starts_at=now + 9_000_000, slots=1), b13.B13Signup(id="s1", need_id="nd", user_id=B), b13.B13Signup(id="s2", need_id="nd", user_id=X))
    ok = lambda i, yes_=True: run(S, A, lambda u, db: b13.signup_decide(i, b13.DecideIn(confirm=yes_), u, db), b13) if True else None
    with told(S): 
        assert ok("s1")
        with pytest.raises(AssertionError): ok("s2")      # 409
        assert ok("s1")      # the same one again
        assert ok("s1", False) and ok("s2")
def one_who_is_blocked_may_still_go(S):
    from app.addons import routes_addons_b4 as b4, routes_addons_b13 as b13
    people(S); now = M.now_ms()
    for a, b in ((A, B), (B, A)):
        for who, r in (("meet", lambda u, db: b4.meetup_leave("m1", u, db)), ("need", lambda u, db: b13.need_withdraw("nd", u, db))):
            with S() as db:
                for x in (db.get(b4.B4Meetup, "m1"), db.get(b13.B13Need, "nd")):
                    if x: db.delete(x)
                for m in (b4.B4Rsvp, b13.B13Signup):
                    for x in db.scalars(select(m)): db.delete(x)
                db.commit()
            add(S, b4.B4Meetup(id="m1", host_id=A, title="t", place="p", starts_at=now + 9_000_000, capacity=1, status="open")); add(S, b4.B4Rsvp(id="r1", meetup_id="m1", user_id=B, status="going")); add(S, b13.B13Need(id="nd", user_id=A, cause="c", title="t", place="p", starts_at=now + 9_000_000, slots=1)); add(S, b13.B13Signup(id="s1", need_id="nd", user_id=B, status="confirmed"), M.Edge(user_id=a, kind="block", target=b))
            with told(S) as out: got = as_viewer(B, lambda: run(S, B, r, b4 if who == "meet" else b13))
            assert got == ({"id": "m1", "left": True} if who == "meet" else {"id": "nd", "withdrawn": True}), got      # nothing of the other one is shown
            if who == "need": assert [u for u, _, _ in out] == [A]
            with S() as db: assert (db.get(b4.B4Rsvp, "r1") if who == "meet" else db.get(b13.B13Signup, "s1")) is None
            assert run(S, X, r, b4 if who == "meet" else b13) is None      # who isn't in it: 404
            with S() as db: db.delete(db.get(M.Edge, (a, "block", b))); db.commit()

@pytest.mark.parametrize("what", ["start", "settle", "returned", "gift"])
def test_two_connections_at_once(client, what):
    import threading
    from app.db import SessionLocal as S
    from app import routes_addons as R
    from app.addons import routes_addons_b6 as b6, routes_addons_b7 as b7
    people(S); add(S, M.Conv(id="two", title="", group=False, members=[A, B], created_by=A, state={}), M.Conv(id="three", title="t", group=True, members=[A, B, X], created_by=A, state={}))
    add(S, M.Tab(id="tb", conv_id="two", paid_by=A, title="t", amount=100, currency="INR", split={A: 50, B: 50}, settled=[]), b7.B7Lend(id="ln", conv_id="two", lender_id=B, borrower_id=A, item="book"), b6.B6Gift(id="gf", conv_id="three", organiser_id=B, for_name="n", target=10, pledges={A: 5, B: 5}))
    keep, R.on = R.on, lambda *a: 24
    f, mod, who = {"start": (lambda u, db: R.safe_start(R.SafeIn(minutes=30, watchers=[B]), u, db), R, A), "settle": (lambda u, db: R.tab_settle("tb", None, u, db), R, B), "returned": (lambda u, db: b7.lend_returned("ln", u, db), b7, B), "gift": (lambda u, db: b6.gift_purchased("gf", u, db), b6, B)}[what]
    need, mod.need = mod.need, lambda *a, **k: None; gate = threading.Barrier(2)
    def go():
        with S() as db: u = db.get(M.User, who); gate.wait(); f(u, db)
    try:
        with told(S) as out: ts = [threading.Thread(target=go) for _ in range(2)]; [t.start() for t in ts]; [t.join(30) for t in ts]; n = len(out)
    finally: R.on, mod.need = keep, need
    if what != "start": assert n == 1, n
    else:
        with S() as db: assert sorted(s.status for s in db.scalars(select(M.SafeArrival))) == ["active", "cancelled"]

@pytest.mark.parametrize("first,second", [(a, b) for a in ("start", "arrived", "cancel", "extend", "clock") for b in ("start", "arrived", "cancel", "extend", "clock") if a != b])
def test_safe_arrival_two_at_once(client, first, second):
    """The first is in the middle of its transaction when the second comes: the second waits, and then goes by what the first left."""
    import threading
    from app.db import SessionLocal as S
    from app import routes_addons as R
    people(S); add(S, M.SafeArrival(id="sa", user_id=A, note="n", watchers=[B], due_at=M.now_ms() - 1000, status="active")); keep, need, R.on, R.need = R.on, R.need, lambda *a: 24, lambda *a, **k: None
    ops = {"start": lambda db: R.safe_start(R.SafeIn(minutes=30, watchers=[B]), db.get(M.User, A), db), "clock": lambda db: CLOCK(db), **{a: (lambda db, a=a: R.safe_act("sa", R.SafeAct(action=a), db.get(M.User, A), db)) for a in ("arrived", "cancel", "extend")}}
    out, res, hold, inside = [], {}, threading.Event(), threading.Event(); real = R.locked; mine = threading.local()
    def slow(db, uid, sid=None, wait=True):
        r = real(db, uid, sid, wait)
        if getattr(mine, "first", False) and not inside.is_set(): inside.set(); hold.wait(0.6)
        return r
    def go(op, is_first):
        mine.first = is_first
        with S() as db:
            try: ops[op](db); res[op] = 200
            except HTTPException as e: res[op] = e.status_code
            except Exception as e: res[op] = repr(e)
    from app import safe_arrival as SA
    R.locked = SA.locked = slow
    try:
        with told(S) as out:
            t1 = threading.Thread(target=go, args=(first, True)); t1.start(); assert inside.wait(10)
            t2 = threading.Thread(target=go, args=(second, False)); t2.start(); t1.join(30); t2.join(30)
            with S() as db: rows = {s.id: s.status for s in db.scalars(select(M.SafeArrival).where(M.SafeArrival.user_id == A))}
            late = [t for _, t, _ in out if "hasn't checked in" in t]
    finally: R.locked = SA.locked = real; R.on, R.need = keep, need
    assert set(res) == {first, second} and all(v in (200, 409) for v in res.values()), res
    assert sum(1 for v in rows.values() if v in ("active", "alerted")) <= 1 and len(late) <= 1, (rows, late)
    if first in ("start", "arrived", "cancel"): assert rows["sa"] in ("cancelled", "arrived") and late == []      # closed first: no alarm, no second life
    if second in ("start", "arrived", "cancel"): assert rows["sa"] in ("cancelled", "arrived")
    if first == "extend" and second == "clock": assert rows["sa"] == "active" and late == []

def test_the_method_of_the_request_is_known(client):
    """The middleware says it: a pact in a chat of two who are blocked is refused, reading it isn't."""
    from app.db import SessionLocal as S
    from tests.conftest import login
    people(S); add(S, M.Conv(id="two", title="", group=False, members=[A, B], created_by=A, state={})); h = login(client, "bf_a@example.com")
    r = client.post("/addons/convs/two/pacts", headers=h, json={"title": "t", "items": []}); before = r.status_code
    add(S, M.Edge(user_id=B, kind="block", target=A)); r = client.post("/addons/convs/two/pacts", headers=h, json={"title": "t", "items": []})
    assert before == 200 and r.status_code == 403 and "blocked" in r.json()["detail"] and client.get("/addons/convs/two/pacts", headers=h).status_code == 200

CASES = [between_the_look_and_the_lock, the_one_that_is_meant, a_watcher_of_two_old_ones_keeps_the_alert, a_raised_alert_is_not_silenced_by_a_new_start, every_writer_looks_again, told_again_after_a_stop_and_after_an_extension_and_never_else, a_later_try_asks_whether_it_is_still_true, the_last_place_is_given_once, one_who_is_blocked_may_still_go, a_poll_and_a_countdown_of_two, ending_a_poll_by_hand_across_a_block, told_once_however_often_it_is_turned_over, a_forced_push_stays_forced_when_it_is_tried_again, a_new_safe_arrival_closes_the_old_one, the_one_left_has_no_phone, alerts_counts_who_can_be_told, a_block_stands_when_the_look_at_safe_arrival_fails, what_costs_safety_time_or_money_is_told_across_a_block, no_text_told_across_a_block_names_the_one_who_acts, settling_across_a_block, the_owner_of_a_safe_arrival_knows_that_nobody_will_be_alerted, it_is_not_set_up_with_blocked_watchers, the_clock_tells_whoever_it_concerns, an_add_on_push_of_the_one_who_acts, wake_ups, kudos,
         nothing_new_in_a_chat_of_two, a_birthday, capsules, wishes_and_goals, books, what_followed_people_offer, habits, the_medical_card, a_reminder_written_before, safe_arrival, silent_check, lists_of_friends, requests_between,
         a_request_can_be_declined_across_a_block, the_face_for_close_friends, a_mood_for_chosen_people]

@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)
