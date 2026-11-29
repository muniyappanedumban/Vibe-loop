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
        for i in (A, B, X): db.add(M.User(id=i, email=f"{i}@example.com", handle=f"@{i}", name=i, role="creator", hue=1, password_hash=pw, verified=True))
        db.flush()
        for i in (A, B, X):
            for j in (A, B, X):
                if i != j: db.add(M.Friend(user_id=i, friend_id=j, close=True, bestie=False)); db.add(M.Edge(user_id=i, kind="follow", target=j))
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
        people(S); add(S, b8.Reminder(id="rx", from_id=A, to_id=X, note="n", due_at=1), b8.Reminder(id="rb", from_id=A, to_id=B, note="n", due_at=1))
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
    told = []; keep, R.push = R.push, lambda to, *a, **k: told.append(to)
    try:
        for act in ("overdue", "cancel", "arrived"):
            for blocked in (False, True):
                told.clear()
                with S() as db:
                    s = db.get(M.SafeArrival, "sa"); s.status = "alerted" if act == "cancel" else "active"; s.due_at = 1 if act == "overdue" else M.now_ms() + 9_000_000
                    if blocked: db.add(M.Edge(user_id=A, kind="block", target=B))
                    db.commit()
                    if act == "overdue": R.check_overdue(db)
                    else: R.safe_act("sa", R.SafeAct(action=act), db.get(M.User, A), db)
                    if blocked: db.delete(db.get(M.Edge, (A, "block", B))); db.commit()
                assert told == ([X] if blocked else [B, X]), (act, blocked, told)
    finally: R.push = keep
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

CASES = [capsules, wishes_and_goals, books, what_followed_people_offer, habits, the_medical_card, a_reminder_written_before, safe_arrival, silent_check, lists_of_friends, requests_between,
         a_request_can_be_declined_across_a_block, the_face_for_close_friends, a_mood_for_chosen_people]

@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)
