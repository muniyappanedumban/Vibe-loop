"""Per-request memo (reqcache): repeated reads of the caller's users row, session, config layer and follower count are served once per
request; any write in the request, ORM or bulk, is seen by the next read; nothing survives the request."""
import pytest
from sqlalchemy import delete, event, update
from app import models as M, reqcache as RC
from app.config_resolver import followers
from app.db import SessionLocal, engine


def _users_reads(client, h, path):
    for _ in range(2): assert client.get(path, headers=h).status_code == 200
    seen = []
    def cb(conn, cur, stmt, *a, **k): seen.append(stmt)
    event.listen(engine, "before_cursor_execute", cb)
    try: assert client.get(path, headers=h).status_code == 200
    finally: event.remove(engine, "before_cursor_execute", cb)
    return sum("FROM auth_sessions" in s for s in seen), len(seen)


def test_session_row_read_once_per_request(client, riya):
    ses, total = _users_reads(client, riya, "/feed"); assert ses <= 1, (ses, total)


def test_writes_are_seen_inside_the_request(client, riya):
    rid = client.get("/me", headers=riya).json()["id"]; t = RC.begin()
    try:
        with SessionLocal() as db: name = RC.get_user(db, rid).name; n = followers(db, rid)
        with SessionLocal() as db: assert RC.get_user(db, rid).name == name and followers(db, rid) == n
        with SessionLocal() as db: db.execute(update(M.User).where(M.User.id == rid).values(name="Bulk name")); db.commit()
        with SessionLocal() as db: assert RC.get_user(db, rid).name == "Bulk name"
        with SessionLocal() as db: db.get(M.User, rid).name = name; db.commit()
        with SessionLocal() as db: assert RC.get_user(db, rid).name == name
        with SessionLocal() as db:
            n = followers(db, rid); db.execute(delete(M.Edge).where(M.Edge.kind == "follow", M.Edge.target == rid)); assert followers(db, rid) == 0; db.rollback()
            assert followers(db, rid) == n
    finally: RC.end(t)
    assert RC.memo() is None


@pytest.mark.parametrize("what,code", [("signed out", 401), ("suspended", 403), ("token_version", 401)])
def test_refused_on_the_very_next_request(client, riya, what, code):
    """The memo lives for one request: signing out, a suspension and a token_version bump count from the next one."""
    rid = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as db:
        if what == "signed out": db.execute(update(M.AuthSession).where(M.AuthSession.user_id == rid).values(revoked_at=M.now_ms()))
        elif what == "suspended": db.execute(update(M.User).where(M.User.id == rid).values(suspended=True))
        else: db.execute(update(M.User).where(M.User.id == rid).values(token_version=M.User.token_version + 1))
        db.commit()
    try: assert client.get("/feed", headers=riya).status_code == code
    finally:
        with SessionLocal() as db: db.execute(update(M.User).where(M.User.id == rid).values(suspended=False)); db.commit()
