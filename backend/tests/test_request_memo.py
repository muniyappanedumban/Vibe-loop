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


def test_config_is_read_from_redis_once_per_request():
    """16 Dec load check: the same config keys went to Redis up to 19 times in one request. One read each now; a write, a raised counter or a delete is seen at once, a miss is never kept."""
    from app.cache import Cache
    class R:
        def __init__(s): s.d, s.n = {}, 0
        def get(s, k): s.n += 1; return s.d.get(k)
        def set(s, k, v, px=None): s.d[k] = v.encode()
        def incr(s, k): s.d[k] = str(int(s.d.get(k, b"0")) + 1).encode(); return int(s.d[k])
        def delete(s, *ks): [s.d.pop(k, None) for k in ks]
    c = Cache("redis://x"); c.r = r = R(); t = RC.begin()
    try:
        assert c.peek("cfg:a") is None and c.peek("cfg:a") is None and r.n == 2
        c.put("cfg:a", {"v": 1}, 5); x = c.peek("cfg:a"); x["v"] = 9; assert c.peek("cfg:a") == {"v": 1} and r.n == 3
        c.put("cfg:a", {"v": 2}, 5); assert c.peek("cfg:a") == {"v": 2}
        c.incr("cfg:gen"); assert c.peek("cfg:gen") == 1; c.incr("cfg:gen"); assert c.peek("cfg:gen") == 2
        c.delete("cfg:a"); assert c.peek("cfg:a") is None
        c.put("other", 1, 5); n = r.n; c.peek("other"); c.peek("other"); assert r.n == n + 2      # only config keys are kept
    finally: RC.end(t)
    c.put("cfg:b", 1, 5); n = r.n; c.peek("cfg:b"); c.peek("cfg:b"); assert r.n == n + 2             # outside a request nothing is kept
