"""How many people follow somebody, without counting a million rows on every request. The config asks it for the person's own size (their slab) on
each request, and /bootstrap for a hundred creators. Up to BIG the database counts each time, so a new follower shows at once; a bigger number is kept
in this worker for a minute. Only a number is kept, never who follows."""
import time
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M

BIG, KEEP, MOST = 5_000, 60.0, 20_000
_kept: dict[str, tuple[float, int]] = {}


def counts(db: Session, ids) -> dict[str, int]:
    now = time.monotonic(); ids = set(ids); out = {i: k[1] for i in ids if (k := _kept.get(i)) and k[0] > now}
    if rest := ids - set(out):
        for i, n in db.execute(select(M.Edge.target, func.count()).where(M.Edge.kind == "follow", M.Edge.target.in_(rest)).group_by(M.Edge.target)):
            out[i] = n
            if n >= BIG:
                if len(_kept) >= MOST: _kept.clear()
                _kept[i] = (now + KEEP, n)
    return out

def count(db: Session, uid: str) -> int: return counts(db, [uid]).get(uid, 0)
