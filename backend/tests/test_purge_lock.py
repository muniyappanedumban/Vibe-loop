"""An erasure takes the person's row before it deletes anything else, and loses nothing its caller had set."""
import pytest
from sqlalchemy import select
from app import models as M, routes_trust as T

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
CASES = [what_the_caller_set_is_written_first, the_row_is_read_again]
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
        assert not done.wait(0.7)
        db.add(M.Edge(user_id=U, kind="block", target="u1")); db.commit()
    t.join(30); assert done.is_set() and not err, err
    with S() as db: assert db.get(M.User, U).settings["deletedAt"] and db.scalar(select(M.Edge).where(M.Edge.user_id == U)) is None
