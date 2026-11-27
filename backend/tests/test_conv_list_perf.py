"""PERF-2: the chat list uses a fixed number of queries however many chats someone has, and returns exactly what the
per-conversation path returns (members, last message, unread counts, encryption flag)."""
from sqlalchemy import event
from app import models as M, routes_chat as RC
from app.db import SessionLocal, engine
from app.security import make_access

def person(uid):
    with SessionLocal() as db:
        db.merge(M.User(id=uid, email=f"{uid}@t.example", handle=f"@{uid}", name=uid, role="user", password_hash="!x")); db.commit()
        return {"Authorization": f"Bearer {make_access(db.get(M.User, uid))}"}

def count_queries(fn):
    n = [0]
    def hook(*a): n[0] += 1
    event.listen(engine, "before_cursor_execute", hook)
    try: fn()
    finally: event.remove(engine, "before_cursor_execute", hook)
    return n[0]

def test_batched_list_matches_per_conv_and_is_flat(client, riya):
    with SessionLocal() as db:
        me = db.get(M.User, "usr_riya"); convs = RC.my_convs(db, me)
        pre = RC.prefetch_convs(db, convs, me)
        assert [RC.conv_json(db, c, me, pre) for c in convs] == [RC.conv_json(db, c, me) for c in convs]
    client.get("/conv", headers=riya)                      # warm caches (config, session)
    base = count_queries(lambda: client.get("/conv", headers=riya))
    for i in range(12):                                   # 12 more chats, each with a message from the other person
        h = person(f"usr_perf{i}")
        cid = client.post("/conv", json={"members": ["usr_riya"], "group": False}, headers=h).json()["id"]
        client.post(f"/conv/{cid}/messages", json={"text": f"hi {i}"}, headers=h)
    client.get("/conv", headers=riya)
    more = count_queries(lambda: client.get("/conv", headers=riya))
    assert more == base, (base, more)
    rows = client.get("/conv", headers=riya).json()
    assert sum(1 for r in rows if r["last"] and r["last"]["text"].startswith("hi ")) == 12
