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

def least(fn) -> int:
    """The least of three: a kept answer whose seconds end in the middle of one count is asked again once, that isn't the list's cost."""
    return min(count_queries(fn) for _ in range(3))

def test_batched_list_matches_per_conv_and_is_flat(client, riya):
    with SessionLocal() as db:
        me = db.get(M.User, "usr_riya"); convs = RC.my_convs(db, me)
        pre = RC.prefetch_convs(db, convs, me)
        assert [RC.conv_json(db, c, me, pre) for c in convs] == [RC.conv_json(db, c, me) for c in convs]
    h = person("usr_perfw"); cid = client.post("/conv", json={"members": ["usr_riya"], "group": False}, headers=h).json()["id"]   # something unread from the start: its "delivered" is looked up once for the whole list
    client.post(f"/conv/{cid}/messages", json={"text": "hello"}, headers=h)
    client.get("/conv", headers=riya)                      # warm caches (config, session)
    base = least(lambda: client.get("/conv", headers=riya))
    for i in range(12):                                   # 12 more chats, each with a message from the other person
        h = person(f"usr_perf{i}")
        cid = client.post("/conv", json={"members": ["usr_riya"], "group": False}, headers=h).json()["id"]
        client.post(f"/conv/{cid}/messages", json={"text": f"hi {i}"}, headers=h)
    client.get("/conv", headers=riya)
    more = least(lambda: client.get("/conv", headers=riya))
    assert more == base, (base, more)
    rows = client.get("/conv", headers=riya).json()
    assert sum(1 for r in rows if r["last"] and r["last"]["text"].startswith("hi ")) == 12


def test_bootstrap_query_count_flat(client, riya):
    """PERF-2: the app's startup call doesn't add queries per loop, per legacy chat or per edge kind."""
    client.get("/bootstrap", headers=riya)
    client.get("/bootstrap", headers=riya); client.get("/bootstrap", headers=riya)      # warm
    base = count_queries(lambda: client.get("/bootstrap", headers=riya))
    with SessionLocal() as db:
        for i in range(8):
            db.add(M.Loop(id=f"lp_perf{i}", owner_id="usr_riya", title=f"Perf loop {i}", template="t", opened_at=M.now_ms()))
            db.add(M.Edge(user_id="usr_riya", kind="save", target=f"post_perf{i}"))
        db.commit()
    client.get("/bootstrap", headers=riya)
    after = min(count_queries(lambda: client.get("/bootstrap", headers=riya)) for _ in range(3))
    assert after <= base, (base, after)      # the rule is "adds no queries"; a settings cache that runs out in between makes one count one higher, eight new loops would make all of them higher
    b = client.get("/bootstrap", headers=riya).json()
    assert sum(1 for l in b["loops"] if l["id"].startswith("lp_perf")) == 8 and sum(1 for t in b["social"]["saved"] if t.startswith("post_perf")) == 8
