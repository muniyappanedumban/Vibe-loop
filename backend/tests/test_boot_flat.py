"""PERF-2: opening the app costs the same number of database questions whether somebody has one Loop or thirty, and a big account's followers
aren't counted again on every request."""
from sqlalchemy import event, insert
from app import follower_counts as FC, models as M
from app.db import SessionLocal, engine


def _asked(client, h, path="/bootstrap"):
    n = []
    def see(conn, cur, stmt, *a, **k): n.append(stmt)
    client.get(path, headers=h); event.listen(engine, "before_cursor_execute", see)
    try: r = client.get(path, headers=h); assert r.status_code == 200, r.text
    finally: event.remove(engine, "before_cursor_execute", see)
    return n, r.json()


def test_thirty_loops_cost_what_one_costs(client, riya):
    uid = client.get("/me", headers=riya).json()["id"]
    def loop(i): return M.Loop(id=f"bf{i}", owner_id=uid, title=f"Loop {i}", template="t", size_limit=10, min_score=50, drafts=[], members=[{"id": f"bfm{i}", "name": "A"}], dna={})
    with SessionLocal() as db: db.add(loop(0)); db.commit()
    one, _ = _asked(client, riya)
    with SessionLocal() as db: db.add_all([loop(i) for i in range(1, 30)]); db.commit()
    many, body = _asked(client, riya)
    again, _ = _asked(client, riya)      # a setting kept for a few seconds may run out during one of the two; a cost per loop is in both
    import re; from collections import Counter
    norm = lambda q: re.sub(r'(%\(\w+\)s::VARCHAR(, )?)+', '?', q)[:400]  # noqa: E731
    more = (Counter(map(norm, many)) & Counter(map(norm, again))) - Counter(map(norm, one))
    assert not more, list(more.items())
    assert len(one) <= 50 and sum(x["id"].startswith("bf") for x in body["loops"]) == 30
    assert next(x for x in body["loops"] if x["id"] == "bf7")["members"][0]["id"] == "bfm7"


def test_somebody_leaving_is_still_hidden_in_a_loop(client, riya):
    from app.leaving import LIST
    uid = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as db:
        db.add(M.Loop(id="bfz", owner_id=uid, title="Loop z", template="t", size_limit=10, min_score=50, drafts=[], members=[{"id": "bf_gone", "name": "G"}, {"id": "bf_here", "name": "H"}], dna={}))
        db.add(M.KV(ns=LIST, key="bf_gone", value={})); db.commit()
    l = next(x for x in client.get("/bootstrap", headers=riya).json()["loops"] if x["id"] == "bfz")
    assert [m["id"] for m in l["members"]] == ["bf_here"]


def test_a_big_number_is_kept_a_small_one_never(client, monkeypatch):
    FC._kept.clear(); monkeypatch.setattr(FC, "BIG", 3)
    def follow(db, a, b): db.execute(insert(M.Edge).values(user_id=a, target=b, kind="follow", at=1))
    with SessionLocal() as db:
        db.add_all([M.User(id=i, handle='@' + i, email=f'{i}@t.test', name=i, password_hash='x', role='creator', profile={}, settings={}) for i in ['bf_f0', 'bf_f1', 'bf_f2', 'bf_f9', 'bf_small', 'bf_big']]); db.flush()
        for i in range(2): follow(db, f"bf_f{i}", "bf_small")
        for i in range(3): follow(db, f"bf_f{i}", "bf_big")
        assert FC.counts(db, ["bf_small", "bf_big", "bf_none"]) == {"bf_small": 2, "bf_big": 3}
        follow(db, "bf_f9", "bf_small"); follow(db, "bf_f9", "bf_big")
        assert FC.count(db, "bf_small") == 3 and FC.count(db, "bf_big") == 3      # kept for a minute
        FC._kept["bf_big"] = (0.0, 3); assert FC.count(db, "bf_big") == 4      # over: counted again
        db.rollback()
    FC._kept.clear()
