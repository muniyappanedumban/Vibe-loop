"""An erasure takes the person's row before it deletes anything else, and loses nothing its caller had set."""
import pytest
from sqlalchemy import select
from app import models as M, routes_trust as T
from tests.turns import blocked

U = "pk_u"
def person(S):
    with S() as db: db.add(M.User(id=U, email="pk@example.com", handle="@pk_u", name="n", role="creator", hue=1, password_hash="x", verified=True, profile={}, settings={"lang": "en"})); db.commit()
def what_the_caller_set_is_written_first(S):
    person(S); seen = []; keep = T.erase_steps
    def steps(db, uid): seen.append(dict(db.get(M.User, uid).settings)); return []
    T.erase_steps = steps
    try:
        with S() as db: u = db.get(M.User, U); u.settings = {**u.settings, "deleteAt": 5}; T.purge_user(db, u, "self"); db.commit()
    finally: T.erase_steps = keep
    assert seen == [{"lang": "en", "deleteAt": 5}]
    with S() as db: assert db.get(M.User, U).settings.get("deletedAt")
def the_row_is_read_again(S):
    """What another one wrote after the caller read the person is there when the erasure decides."""
    person(S); seen = []; keep = T.erase_steps; T.erase_steps = lambda db, uid: seen.append(dict(db.get(M.User, uid).profile)) or []
    try:
        with S() as db:
            u = db.get(M.User, U); _ = u.profile; db.commit()
            with S() as other: other.get(M.User, U).profile = {"mood": 1}; other.commit()
            T.purge_user(db, u, "self"); db.commit()
    finally: T.erase_steps = keep
    assert seen == [{"mood": 1}]
def nothing_of_a_watcher_stays(S):
    from app import erase_extra as E
    from app.safe_arrival import forget
    person(S)
    with S() as db:
        db.add(M.SafeArrival(id="pk1", user_id="u1", note="", watchers=[U, "u2"], due_at=1, status="alerted")); db.add(M.SafeArrival(id="pk2", user_id="u1", note="", watchers=["u2"], due_at=1, status="alerted")); db.add(M.SafeArrival(id="pk3", user_id=U, note="", watchers=["u2"], due_at=1, status="alerted"))
        for i, o in (("pk1", "u1"), ("pk2", "u1"), ("pk3", U)): db.add(M.KV(ns="sa_told", key=i, value={"user": o, "gen": "g", "watchers": [U, "u2"] if i == "pk1" else ["u2"], "owner": False})); db.add(M.KV(ns="sa_raise", key=i, value={"user": o, "gen": "g", "done": {U: "sent", "u2": "none"} if i == "pk1" else {"u2": "none"}}))
        db.commit(); forget(db, U); [db.delete(r) for ns, f in E.BY_OWNER.items() if ns.startswith("sa_") for r in db.scalars(select(M.KV).where(M.KV.ns == ns)) if r.value[f] == U]; db.commit()
        assert db.get(M.SafeArrival, "pk1").watchers == ["u2"] and db.get(M.SafeArrival, "pk2").watchers == ["u2"] and db.get(M.KV, ("sa_told", "pk1")).value["watchers"] == ["u2"] and db.get(M.KV, ("sa_raise", "pk1")).value["done"] == {"u2": "none"}
        assert db.get(M.KV, ("sa_told", "pk3")) is None and db.get(M.KV, ("sa_raise", "pk3")) is None and db.get(M.KV, ("sa_told", "pk2")).value["watchers"] == ["u2"] and db.get(M.KV, ("sa_raise", "pk2")).value["done"] == {"u2": "none"}
def a_request_is_answered_by_staff(S):
    """With settings-lock the answer goes through privacy_act (tests/test_settings_lock.py has the whole rule): a form's request without a date erases nobody, and one person alone decides nothing."""
    from app import main
    from fastapi import HTTPException
    person(S)
    for act, want in (("reject", 202), ("fulfil", 409)):
        with S() as db: db.add(M.PrivacyRequest(id="pr_" + act, user_id=U, kind="deletion", status="pending")); db.commit()
        with S() as db:
            try: code = main.admin_privacy_act("pr_" + act, act, {"reason": "The documents are missing."}, db.get(M.User, "usr_admin"), db).status_code
            except HTTPException as e: code = e.status_code
        with S() as db: assert code == want and db.get(M.PrivacyRequest, "pr_" + act).status == "pending" and db.get(M.User, U).handle != "@deleted_" + U[-8:], (act, code)
def a_failed_first_step_is_tried_again(S):
    """It can't take the rest of the erasure with it, and it is on the list of what is left."""
    from app import safe_arrival as SA
    person(S); real = SA.forget
    def bad(db, uid): raise RuntimeError("planted")
    SA.forget = bad
    try:
        with S() as db: left = T.erase_steps(db, U); db.rollback(); assert left[0] == "safe arrival watchers"
        SA.forget = real
        with S() as db: assert "safe arrival watchers" not in T.erase_steps(db, U); db.rollback()
    finally: SA.forget = real
CASES = [a_failed_first_step_is_tried_again, nothing_of_a_watcher_stays, a_request_is_answered_by_staff, what_the_caller_set_is_written_first, the_row_is_read_again]
@pytest.mark.parametrize("case", CASES, ids=lambda f: f.__name__)
def test_rule(client, case):
    from app.db import SessionLocal
    case(SessionLocal)

def test_an_erasure_waits_for_whoever_holds_the_person(client):
    import threading
    from app.db import SessionLocal as S
    person(S); done = threading.Event(); err = []
    def purge():
        try:
            with S() as db: T.purge_user(db, db.get(M.User, U), "self"); db.commit()
        except Exception as e: err.append(repr(e))
        done.set()
    with S() as db:
        db.scalar(select(M.User.id).where(M.User.id == U).with_for_update(key_share=True)); t = threading.Thread(target=purge); t.start()
        assert blocked(t) and not done.is_set()
        db.add(M.Edge(user_id=U, kind="block", target="u1")); db.commit()
    t.join(30); assert done.is_set() and not err, err
    with S() as db: assert db.get(M.User, U).settings["deletedAt"] and db.scalar(select(M.Edge).where(M.Edge.user_id == U)) is None

def test_nobody_elses_arrival_is_held_while_files_are_deleted(client):
    from app import storage
    from app.db import SessionLocal as S
    person(S); seen = []; keep = storage.erase
    with S() as db: db.add(M.SafeArrival(id="pl1", user_id="u1", note="", watchers=[U, "u2"], due_at=1, status="alerted")); db.commit()
    def slow(names, db=None, *a, **k):
        with S() as o: seen.append(o.get(M.SafeArrival, "pl1", with_for_update={"nowait": True}).watchers); o.rollback()
    storage.erase = slow
    try:
        with S() as db: T.purge_user(db, db.get(M.User, U), "self"); db.commit()
    finally: storage.erase = keep
    assert seen and seen[0] == ["u2"]
