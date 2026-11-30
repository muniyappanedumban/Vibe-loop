"""Read only, for the owner before release: every stored /media/ address in every table, counted per table.column, and how many of them point at a file that isn't public
(so a stricter /media closes it for everybody but its owner). Run on staging and production. Counts only: no ids, no addresses.
  python -m app.media_closing"""
import re, sys
from sqlalchemy import String, Text, JSON, cast, select
from . import models as M

RX = re.compile(r"/media/([A-Za-z0-9]{1,40})\.[a-z0-9]{1,5}")


def counts(db) -> dict:
    from .db import Base
    import app.main  # noqa: F401  every model is registered
    out, closed = {}, {}
    for t in Base.metadata.sorted_tables:
        for c in t.columns:
            if not isinstance(c.type, (String, Text, JSON)) and type(c.type).__name__ not in ("Clean",): continue
            try:
                for (v,) in db.execute(select(cast(c, Text)).where(cast(c, Text).like("%/media/%"))):
                    for mid in RX.findall(v or ""):
                        k = f"{t.name}.{c.name}"; out[k] = out.get(k, 0) + 1
                        f = db.get(M.MediaFile, mid)
                        if f is not None and not f.public: closed[k] = closed.get(k, 0) + 1
            except Exception: db.rollback()
    return {k: (n, closed.get(k, 0)) for k, n in out.items()}


def main() -> int:
    from .db import SessionLocal
    with SessionLocal() as db:
        c = counts(db); db.rollback()
    print("   all  closed  place (closed: not public, so only its owner, its chats or its case open it)")
    for k, (n, x) in sorted(c.items(), key=lambda kv: -kv[1][1]): print(f"{n:6d}  {x:6d}  {k}")
    return 0

if __name__ == "__main__": sys.exit(main())
