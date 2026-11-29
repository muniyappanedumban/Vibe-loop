"""Nobody is a member of a Loop without having joined it, and everybody reacts only for themselves: the score of those reactions opens the public release."""
import pytest
from fastapi import HTTPException
from sqlalchemy import select
from app import main, models as M, routes_loop_extras as X

OWNER, FAN = "usr_riya", "m1"
def do(S, who, f):
    with S() as db:
        try: return f(db.get(M.User, who), db)
        except HTTPException as e: db.rollback(); return e.status_code
def new(S, lid="lc1"): return do(S, OWNER, lambda u, db: main.create_loop(main.LoopIn(id=lid, title="A loop", template="t", draft={}), u, db))
def members(S, lid="lc1"):
    with S() as db: return [m["id"] for m in db.get(M.Loop, lid).members]
def join(S, *ids, lid="lc1"):
    with S() as db: db.get(M.Loop, lid).members = [{"id": i, "name": i, "hue": 1, "joinedAt": 1} for i in ids]; db.commit()
def react(S, who, lid="lc1", **kw): return do(S, who, lambda u, db: main.react(lid, main.ReactIn(**{"version": "A", "kind": "share", "text": "good one", **kw}), u, db))
def rows(S, lid="lc1"):
    with S() as db: return sorted(r.member_id for r in db.scalars(select(M.Reaction).where(M.Reaction.loop_id == lid)))
def a_new_one_has_nobody(S): assert new(S)["members"] == [] and members(S) == []
def a_copy_has_nobody(S): new(S); join(S, "m1", "m2"); c = do(S, OWNER, lambda u, db: main.clone("lc1", {"id": "lc2"}, u, db)); assert c["members"] == [] and members(S, "lc2") == [] and members(S) == ["m1", "m2"]
def a_member_reacts_for_oneself(S): new(S); join(S, "m1", "m2"); assert isinstance(react(S, "m1"), dict) and isinstance(react(S, "m2", memberId="m2"), dict) and rows(S) == ["m1", "m2"] and react(S, "m1") == 409
def nobody_reacts_for_another(S):
    new(S); join(S, "m1", "m2")
    for who in (OWNER, "m1", "m3", "usr_admin" if False else "u4"):
        for t in ("m1", "m2", "stranger", OWNER, ""):
            if who != t: assert react(S, who, memberId=t) == 403, (who, t)
    assert react(S, OWNER) == 403 and react(S, "m3") == 403 and rows(S) == []
def the_owner_doesnt_count_even_as_a_member(S): new(S); join(S, OWNER, "m1"); assert react(S, OWNER) == 403 and react(S, OWNER, memberId=OWNER) == 403 and rows(S) == []
def an_old_loop_takes_nothing_more_for_its_members(S):
    n = rows(S, "l1"); assert "m9" in members(S, "l1") and react(S, OWNER, "l1", memberId="m9", version="B") == 403 and rows(S, "l1") == n and isinstance(react(S, "m9", "l1", version="B"), dict)
def the_release_needs_real_reactions(S):
    new(S); join(S, "m1", "m2", "m3")
    for m in ("m1", "m2", "m3"): react(S, OWNER, memberId=m)
    pub = lambda: do(S, OWNER, lambda u, db: main.publish("lc1", main.PublishIn(visibility="public", approvalToken="x", rights={}), u, db))
    assert pub() == 409
    for m in ("m1", "m2", "m3"): assert isinstance(react(S, m, text="really good, I would share it with my friends"), dict)
    with S() as db: assert main.loop_score(db.get(M.Loop, "lc1"), list(db.scalars(select(M.Reaction).where(M.Reaction.loop_id == "lc1")))) == 100
    assert pub() == 400      # the score is there now: the checklist is what's missing
def one_who_was_blocked_since_isnt_let_in(S):
    keep = X._gate; X._gate = lambda *a: None; new(S)
    ask = lambda: do(S, "m1", lambda u, db: X.request_join("lc1", {}, u, db)); decide = lambda ok=True: do(S, OWNER, lambda u, db: X.decide("lc1", "m1", {"approve": ok}, u, db))
    try:
        do(S, OWNER, lambda u, db: X.set_join("lc1", {"open": True}, u, db)); assert ask() == {"status": "pending"}
        for a, b in ((OWNER, "m1"), ("m1", OWNER)):
            with S() as db: db.add(M.Edge(user_id=a, kind="block", target=b)); db.commit()
            assert decide() == 404 and members(S) == []
            with S() as db: db.delete(db.get(M.Edge, (a, "block", b))); db.commit()
        assert decide() == {"status": "approved"} and members(S) == ["m1"]
    finally: X._gate = keep
CASES = [a_new_one_has_nobody, a_copy_has_nobody, a_member_reacts_for_oneself, nobody_reacts_for_another, the_owner_doesnt_count_even_as_a_member, an_old_loop_takes_nothing_more_for_its_members, the_release_needs_real_reactions, one_who_was_blocked_since_isnt_let_in]
@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)
