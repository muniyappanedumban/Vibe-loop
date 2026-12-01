"""Read only, for the owner before release: every stored /media/ address in every table, counted per table.column, and how many of them point at a file that isn't public
(so a stricter /media closes it for everybody but its owner). Run on staging and production. Counts only: no ids, no addresses.
It reads every column that isn't a number, a flag or a time with LIKE: a full scan of each table, and one lookup per address. On production run it on a replica or in a
quiet hour; each column has a statement_timeout (TIMEOUT_MS), and a column that couldn't be read is printed with the reason, so the count never looks complete when it isn't.
  python -m app.media_closing"""
import re, sys
from sqlalchemy import BigInteger, Boolean, Float, Integer, Numeric, SmallInteger, Text, cast, select, text
from . import models as M

TIMEOUT_MS = 60_000
SKIP = (Integer, BigInteger, SmallInteger, Boolean, Float, Numeric)
RX = re.compile(r"/media/([A-Za-z0-9]{1,40})\.[a-z0-9]{1,5}")


def counts(db) -> dict:
    from .db import Base
    import app.main  # noqa: F401  every model is registered
    out, closed, skipped = {}, {}, {}
    pg = db.get_bind().dialect.name == "postgresql"
    for t in Base.metadata.sorted_tables:
        for c in t.columns:
            if isinstance(c.type, SKIP): continue
            try:
                if pg: db.execute(text(f"SET LOCAL statement_timeout = {TIMEOUT_MS}"))
                for (v,) in db.execute(select(cast(c, Text)).where(cast(c, Text).like("%/media/%"))):
                    for mid in RX.findall(v or ""):
                        k = f"{t.name}.{c.name}"; out[k] = out.get(k, 0) + 1
                        f = db.get(M.MediaFile, mid)
                        if f is not None and not f.public: closed[k] = closed.get(k, 0) + 1
            except Exception as e: db.rollback(); skipped[f"{t.name}.{c.name}"] = type(e).__name__
    return {"counts": {k: (n, closed.get(k, 0)) for k, n in out.items()}, "not read": skipped}


def main() -> int:
    from .db import SessionLocal
    with SessionLocal() as db:
        r = counts(db); db.rollback()
    print("   all  closed  place (closed: not public, so only its owner, its chats or its case open it)")
    for k, (n, x) in sorted(r["counts"].items(), key=lambda kv: -kv[1][1]): print(f"{n:6d}  {x:6d}  {k}")
    for k, why in sorted(r["not read"].items()): print(f"NOT READ  {k}  ({why})")
    return 1 if r["not read"] else 0

if __name__ == "__main__": sys.exit(main())
