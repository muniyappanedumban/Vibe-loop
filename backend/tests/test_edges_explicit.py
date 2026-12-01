"""POST /edges/{kind}/{target}: {"on": true|false} is what is wanted. Said twice it changes nothing; a block is never taken off by a repeated "block".
CASES call the route's own function on any session factory. The two-connection tests at the end need Postgres."""
import pytest
from fastapi import HTTPException
from sqlalchemy import select, func
from app import main, models as M

ME, YOU = "eg_me", "eg_you"; KINDS = ("follow", "save", "block", "restrict", "join", "remind"); SAFE = ("block", "restrict"); MIN2 = 120_000


def people(S):
    from app import seed
    from app.security import hash_password
    with S() as db:
        pw = hash_password(seed.DEMO_PASSWORD)
        for i in (ME, YOU): db.add(M.User(id=i, email=f"{i}@example.com", handle=f"@{i}", name=i, role="creator", hue=1, password_hash=pw, verified=True))
        db.add(M.Tribe(id="eg_tribe", name="t", kind="k", members=10, hue=1, desc="")); db.commit()
def goal(kind): return {"join": "eg_tribe", "save": "p1", "remind": "v1"}.get(kind, YOU)
def ask(S, kind, *body, who=ME, to=None):
    with S() as db:
        try: return main.toggle_edge(kind, to or goal(kind), db.get(M.User, who), db, *body)
        except HTTPException as e: return e.status_code
def on(S, kind, who=ME, to=None):
    with S() as db: return db.get(M.Edge, (who, kind, to or goal(kind))) is not None
def age(S, kind, ms):
    with S() as db: e = db.get(M.Edge, (ME, kind, goal(kind))); e.at = M.now_ms() - ms; db.commit()
def members(S):
    with S() as db: return db.get(M.Tribe, "eg_tribe").members
def audits(S, what):
    with S() as db: return db.scalar(select(func.count()).select_from(M.Audit).where(M.Audit.action == what, M.Audit.detail == YOU))
def waiting(S):
    with S() as db: return db.scalar(select(func.count()).select_from(M.FollowRequest).where(M.FollowRequest.from_id == ME, M.FollowRequest.to_id == YOU, M.FollowRequest.status == "pending"))
def edit(S, **kw):
    with S() as db:
        for k, v in kw.items(): setattr(db.get(M.User, YOU), k, v)
        db.commit()

def said_twice_changes_nothing(S):
    people(S)
    for k in KINDS:
        for _ in range(3): assert ask(S, k, {"on": True})["on"] is True and on(S, k), k
        for _ in range(3): assert ask(S, k, {"on": False})["on"] is False and not on(S, k), k
        if k in SAFE: ask(S, k, {"on": True}); assert ask(S, k, {"on": False})["on"] is False and not on(S, k)      # in words, at once
def a_repeated_block_stays(S):
    people(S)
    for k in SAFE:
        assert ask(S, k)["on"] is True and ask(S, k)["on"] is True and ask(S, k)["on"] is True and on(S, k), k
        age(S, k, MIN2 - 2000); assert ask(S, k)["on"] is True and on(S, k), k
def an_old_app_can_still_unblock_later(S):
    people(S)
    for k in SAFE: ask(S, k); age(S, k, MIN2 + 1000); assert ask(S, k)["on"] is False and not on(S, k) and ask(S, k)["on"] is True, k
def the_others_toggle_as_before(S):
    people(S)
    for k in ("follow", "save", "join", "remind"): assert [ask(S, k)["on"] for _ in range(3)] == [True, False, True], k
def a_clock_that_was_ahead(S):
    people(S); ask(S, "block"); age(S, "block", -60_000); assert ask(S, "block")["on"] is True and on(S, "block")
def other_bodies(S):
    people(S)
    for b in (None, {}, {"x": 1}): assert ask(S, "save", b)["on"] is True and ask(S, "save", b)["on"] is False, b
    for b in ("true", "false", 1, 0, [], {}, "", None): assert ask(S, "block", {"on": b}) == 422 and not on(S, "block"), b
    ask(S, "block", {"on": True})
    for b in ("false", 0, [], None): assert ask(S, "block", {"on": b}) == 422 and on(S, "block"), b
def bad_names(S):
    people(S)
    for k, t in (("like", YOU), ("block", ME), ("block", "x" * 41)): assert ask(S, k, {"on": True}, to=t) == 400
def the_number_and_the_log_move_once(S):
    people(S)
    for _ in range(3): ask(S, "join", {"on": True})
    assert members(S) == 11
    for _ in range(3): ask(S, "join", {"on": False})
    assert members(S) == 10
    for _ in range(3): ask(S, "block", {"on": True})
    assert audits(S, "block.on") == 1 and audits(S, "block.off") == 0
    ask(S, "block"); assert audits(S, "block.on") == 1
    for _ in range(2): ask(S, "block", {"on": False})
    assert audits(S, "block.off") == 1
def a_follow_is_told_once(S):
    from app import social_notify
    people(S); told = []; keep, social_notify.follow = social_notify.follow, lambda *a: told.append(a[2])
    try: [ask(S, "follow", {"on": True}) for _ in range(3)]
    finally: social_notify.follow = keep
    assert told == [YOU]
def nobody_follows_across_a_block(S):
    people(S)
    for who, to in ((ME, YOU), (YOU, ME)):
        ask(S, "block", {"on": True}, who=who, to=to)
        for b in ((), ({"on": True},)): assert ask(S, "follow", *b) == 403 and not on(S, "follow")
        ask(S, "block", {"on": False}, who=who, to=to)
    ask(S, "follow", {"on": True}); ask(S, "block", {"on": True})
    assert not on(S, "follow") and ask(S, "follow", {"on": True}) == 403      # a block ends the follow (owner's decision 59)
    assert ask(S, "follow", {"on": False})["on"] is False
def a_private_one_is_asked_once(S):
    from app import routes_v6
    people(S); edit(S, profile={"social_private": True}); keep, routes_v6.feature = routes_v6.feature, lambda *a: True
    try:
        for _ in range(3): assert ask(S, "follow", {"on": True}) == {"on": False, "state": "requested"} and waiting(S) == 1
        for _ in range(2): assert ask(S, "follow", {"on": False}) == {"on": False, "state": "none"} and waiting(S) == 0
        assert ask(S, "follow")["state"] == "requested" and ask(S, "follow")["state"] == "none" and waiting(S) == 0      # an old app
        ask(S, "follow", {"on": True}); edit(S, profile={})      # not private any more
        assert ask(S, "follow", {"on": True}) == {"on": True, "state": "following"} and waiting(S) == 0 and on(S, "follow")
        ask(S, "follow", {"on": False}); edit(S, profile={"social_private": True}); ask(S, "follow", {"on": True})
        ask(S, "block", {"on": True}, who=YOU, to=ME); edit(S, profile={}); assert ask(S, "follow", {"on": True}) == 403 and not on(S, "follow")
        edit(S, profile={"social_private": True}); assert ask(S, "follow", {"on": False})["state"] == "none" and waiting(S) == 0
        assert ask(S, "follow", {"on": True}) == 403
        ask(S, "block", {"on": False}, who=YOU, to=ME); ask(S, "follow", {"on": True}); ask(S, "block", {"on": True}, who=YOU, to=ME)
        assert waiting(S) == 0 and ask(S, "follow", {"on": False})["state"] == "none"      # a block takes the request back too
        with S() as db: db.add(M.FollowRequest(from_id=ME, to_id=YOU)); db.commit()      # one from before this rule
        assert waiting(S) == 1 and ask(S, "follow")["state"] == "none" and waiting(S) == 0      # an old app takes it back, blocked or not
    finally: routes_v6.feature = keep

CASES = [said_twice_changes_nothing, a_repeated_block_stays, an_old_app_can_still_unblock_later, the_others_toggle_as_before, a_clock_that_was_ahead, other_bodies, bad_names, the_number_and_the_log_move_once,
         a_follow_is_told_once, nobody_follows_across_a_block, a_private_one_is_asked_once]

@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)

@pytest.mark.parametrize("body,kind,want", [({"on": True}, "block", True), (None, "block", True), (None, "restrict", True), ({"on": True}, "join", True), ({"on": True}, "follow", True), ({"on": False}, "block", False)])
def test_two_connections_at_once(client, body, kind, want):
    """Four phones of one person say the same at the same moment."""
    import threading
    from app.db import SessionLocal as S
    people(S)
    if not want: ask(S, kind, {"on": True})
    gate, out = threading.Barrier(4), []
    def go(): gate.wait(); out.append(ask(S, kind, body))
    ts = [threading.Thread(target=go) for _ in range(4)]; [t.start() for t in ts]; [t.join(30) for t in ts]
    assert len(out) == 4 and all(isinstance(r, dict) and r["on"] is want for r in out), out
    assert on(S, kind) is want and (kind != "join" or members(S) == 11) and (kind != "block" or audits(S, f"block.{'on' if want else 'off'}") == 1)

def test_through_the_app(client):
    from app.db import SessionLocal as S
    from tests.conftest import login
    people(S); h = login(client, "eg_me@example.com")
    for b in ({"json": {"on": True}}, {"json": {"on": True}}, {}): assert client.post(f"/edges/block/{YOU}", headers=h, **b).json() == {"on": True} and on(S, "block")
    assert client.post(f"/edges/block/{YOU}", headers=h, json={"on": False}).json() == {"on": False} and not on(S, "block")
    assert client.post(f"/edges/block/{YOU}", headers=h, json={"on": "no"}).status_code == 422 and client.post(f"/edges/block/{YOU}", headers=h, json=[1]).status_code == 422
