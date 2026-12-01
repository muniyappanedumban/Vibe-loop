"""EXPLAIN (ANALYZE, BUFFERS) for the blocked-comments filter on a large thread and a 50-post page, with and without the filter.
Throwaway database only (its name must contain "explain"); everything is rolled back.
  cd backend && DATABASE_URL=postgresql+psycopg://…/vl2_explain alembic upgrade head && python ../scripts/explain_blocked_comments.py"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))
if "explain" not in os.environ.get("DATABASE_URL", "").rsplit("/", 1)[-1]: sys.exit("Refusing: the database name must contain 'explain'")
from sqlalchemy import func, select, text, true
from sqlalchemy.dialects import postgresql
from app import models as M, serial
from app.db import SessionLocal
N_USERS, N_BLOCKS, BIG, PAGE, PER = 2000, 200, 10_000, 50, 40
db = SessionLocal()
try:
    u = lambda i: f"x{i}"
    db.execute(M.User.__table__.insert(), [{"id": u(i), "email": f"x{i}@t.test", "handle": f"@x{i}", "name": f"X{i}", "password_hash": "x"} for i in range(N_USERS)])
    ids = ["xp_big"] + [f"xp_{i}" for i in range(PAGE)]
    db.execute(M.Post.__table__.insert(), [{"id": i, "author_id": u(1), "kind": "thought", "text": "t"} for i in ids])
    db.execute(M.Edge.__table__.insert(), [{"user_id": u(0), "kind": "block", "target": u(10 + i)} for i in range(N_BLOCKS // 2)] + [{"user_id": u(300 + i), "kind": "block", "target": u(0)} for i in range(N_BLOCKS // 2)])
    rows = [{"id": f"xb{i}", "post_id": "xp_big", "by": u(i % N_USERS), "text": "c", "reply_to": f"xb{i // 3}" if i % 4 and i > 8 else None} for i in range(BIG)]
    rows += [{"id": f"xs{p}_{i}", "post_id": f"xp_{p}", "by": u((p * 7 + i) % N_USERS), "text": "c", "reply_to": f"xs{p}_{i // 2}" if i % 3 and i > 2 else None} for p in range(PAGE) for i in range(PER)]
    db.execute(M.Comment.__table__.insert(), rows); db.flush()
    for t in ("users", "posts", "edges", "comments"): db.execute(text(f"ANALYZE {t}"))
    me = db.get(M.User, u(0))
    def show(name, q):
        sql = str(q.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))
        out = [r[0] for r in db.execute(text("EXPLAIN (ANALYZE, BUFFERS) " + sql.replace(":", "\\:")))]
        print(f"\n=== {name}: {out[-1].strip()}"); print("\n".join(out) if "-v" in sys.argv else "\n".join(l for l in out if "Recursive" in l or "Seq Scan" in l or "Planning Time" in l))
    for label, pids in (("10k thread", ["xp_big"]), ("50-post page", ids[1:])):
        for on in (False, True):
            c = serial.comments_visible(pids, me) if on else true(); w = (M.Comment.post_id.in_(pids), M.Comment.held == False, c)  # noqa: E712
            show(f"{label} count filter={on}", select(M.Comment.post_id, func.count()).where(*w).group_by(M.Comment.post_id))
            show(f"{label} list filter={on}", select(M.Comment).where(*w).order_by(M.Comment.pinned.desc(), M.Comment.at, M.Comment.id).limit(31))
            rn = func.row_number().over(partition_by=M.Comment.post_id, order_by=(M.Comment.at, M.Comment.id)).label("rn"); sub = select(M.Comment.id, rn).where(*w).subquery()
            show(f"{label} inline filter={on}", select(M.Comment).join(sub, sub.c.id == M.Comment.id).where(sub.c.rn <= serial.POST_COMMENTS_INLINE))
finally: db.rollback(); db.close()
