"""How many releases carry which visibility word. Reads only (the transaction is READ ONLY), prints counts, no titles or people.

    DATABASE_URL=… python scripts/count_release_visibility.py

"live" = the Loop is released now. Words other than public kept nobody out: a live one is found by its title in search.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sqlalchemy import case, func, select, text


def counts(db) -> list[dict]:
    from app import models as M
    shown = case((M.Publish.visibility.in_(("public", "unlisted", "supporters")), M.Publish.visibility), else_="other")
    # The words are worked out once in a subquery and grouped by its columns: Postgres doesn't match two copies of an expression with bound values
    q = select(shown.label("v"), (M.Loop.status == "released").label("live"), M.Publish.loop_id.label("loop")).join(M.Loop, M.Loop.id == M.Publish.loop_id).subquery()
    rows = db.execute(select(q.c.v, q.c.live, func.count(), func.count(func.distinct(q.c.loop))).group_by(q.c.v, q.c.live)).all()
    return sorted(({"visibility": v, "live": bool(live), "releases": n, "loops": k} for v, live, n, k in rows), key=lambda r: (r["visibility"], r["live"]))


if __name__ == "__main__":
    if not os.environ.get("DATABASE_URL"): sys.exit("DATABASE_URL isn't set: say which database")
    from app.db import SessionLocal
    with SessionLocal() as s:
        s.execute(text("SET TRANSACTION READ ONLY"))
        for r in counts(s): print(r)
