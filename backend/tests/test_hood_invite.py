"""Who may invite me to a Hood: whoever may message me."""
import pytest
from fastapi import HTTPException
from app import models as M, routes_chat as C

O, T = "hi_owner", "hi_target"
def world(S, who="everyone", friends=False, block=None, settings=None, suspended=False):
    with S() as db:
        for i in (O, T):
            if not db.get(M.User, i): db.add(M.User(id=i, handle="@" + i, name=i, email=i + "@t.test", password_hash="x"))
        db.flush()
        if not db.get(M.Town, "hi_town"): db.add(M.Town(id="hi_town", name="Hood", owner_id=O, open=False, invite_code="OLD")); db.flush(); db.add(M.TownMember(town_id="hi_town", user_id=O, role="owner"))
        t = db.get(M.User, T); t.profile, t.settings, t.suspended = {"who_can_message": who}, settings or {}, suspended
        for m, k in ((M.Friend, (O, T)), (M.Friend, (T, O)), (M.Edge, (O, "block", T)), (M.Edge, (T, "block", O))):
            if x := db.get(m, k): db.delete(x)
        db.flush()
        if friends: db.add_all([M.Friend(user_id=O, friend_id=T), M.Friend(user_id=T, friend_id=O)])
        if block: db.add(M.Edge(user_id=block[0], kind="block", target=block[1]))
        for n in db.query(M.Notice).filter(M.Notice.user_id == T): db.delete(n)
        db.get(M.Town, "hi_town").invite_code = "OLD"; db.commit()
def invite(S):
    with S() as db:
        try: C.invite("hi_town", C.InviteIn(to=T), db.get(M.User, O), db); r = 200
        except HTTPException as e: db.rollback(); r = e.status_code
    with S() as db: return r, db.query(M.Notice).filter(M.Notice.user_id == T).count()
def who_may_invite(S):
    for who, friends, want in (("everyone", False, 200), ("everyone", True, 200), ("friends", False, 403), ("friends", True, 200), ("nobody", False, 403), ("nobody", True, 403)):
        world(S, who, friends); assert invite(S) == (want, 1 if want == 200 else 0), (who, friends)
def gone_blocked_or_suspended(S):
    for kw in ({"block": (O, T)}, {"block": (T, O)}, {"settings": {"deletedAt": 1}}, {"suspended": True}):
        world(S, "everyone", True, **kw); assert invite(S) == (404, 0), kw
def a_refused_invitation_changes_no_code(S):
    world(S, "friends")
    with S() as db: db.get(M.Town, "hi_town").invite_code = None; db.commit()
    assert invite(S)[0] == 403
    with S() as db: assert db.get(M.Town, "hi_town").invite_code is None
CASES = [who_may_invite, gone_blocked_or_suspended, a_refused_invitation_changes_no_code]
@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)
