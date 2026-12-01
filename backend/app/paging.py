"""R80 scale: keyset pages for owner lists that used to load whole. The JSON stays as it was (old apps keep working); the next
page's cursor rides in the X-Next-Cursor header ("<at>:<id>", absent on the last page). Newest first, ties broken by id."""
from fastapi import HTTPException, Response
from sqlalchemy import and_, or_


def page(db, q, at_col, id_col, limit: int, before: str | None, resp: Response) -> list:
    if before:
        a, _, i = before.partition(":")
        try: a = int(a)
        except ValueError: raise HTTPException(400, "Bad cursor")
        if not 0 <= a < 2**63: raise HTTPException(400, "Bad cursor")     # beyond BIGINT would reach the database as an error
        q = q.where(or_(at_col < a, and_(at_col == a, id_col < i[:60])))
    rows = list(db.scalars(q.order_by(None).order_by(at_col.desc(), id_col.desc()).limit(limit + 1)))
    if len(rows) > limit:
        rows = rows[:limit]; last = rows[-1]
        resp.headers["X-Next-Cursor"] = f"{getattr(last, at_col.key)}:{getattr(last, id_col.key)}"
    return rows
