"""R80 scale: keyset pages for owner lists that used to load whole. The JSON stays as it was (old apps keep working); the next
page's cursor rides in the X-Next-Cursor header ("<at>:<id>", absent on the last page). Newest first, ties broken by id."""
from fastapi import HTTPException, Response
from sqlalchemy import and_, or_


def _cursor(c: str) -> tuple[int, str]:
    a, _, i = c.partition(":")
    try: a = int(a)
    except ValueError: raise HTTPException(400, "Bad cursor")
    if not 0 <= a < 2**63: raise HTTPException(400, "Bad cursor")     # beyond BIGINT would reach the database as an error
    return a, i[:60]

def oldest(db, q, at_col, id_col, limit: int, after: str | None) -> tuple[list, str | None]:
    """A queue, oldest first: (rows, next). `next` goes back as `after`. By time AND id, so rows of the same millisecond are never skipped."""
    if after:
        a, i = _cursor(after); q = q.where(or_(at_col > a, and_(at_col == a, id_col > i)))
    rows = list(db.scalars(q.order_by(None).order_by(at_col, id_col).limit(limit + 1)))
    if len(rows) <= limit: return rows, None
    rows = rows[:limit]; return rows, f"{getattr(rows[-1], at_col.key)}:{getattr(rows[-1], id_col.key)}"

def page(db, q, at_col, id_col, limit: int, before: str | None, resp: Response) -> list:
    if before:
        a, i = _cursor(before)
        q = q.where(or_(at_col < a, and_(at_col == a, id_col < i)))
    rows = list(db.scalars(q.order_by(None).order_by(at_col.desc(), id_col.desc()).limit(limit + 1)))
    if len(rows) > limit:
        rows = rows[:limit]; last = rows[-1]
        resp.headers["X-Next-Cursor"] = f"{getattr(last, at_col.key)}:{getattr(last, id_col.key)}"
    return rows
