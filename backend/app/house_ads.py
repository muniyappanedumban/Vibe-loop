"""Scale (vl9, 13 Dec): house-ad impressions (GET /ads/slot) are counted off the ads row. Each slot used to run
`ad.impressions += 1; commit` on one row for every request in the country: a hot row lock and lost counts.
* REDIS_URL set   → HINCRBY on one Redis hash, shared by every process; a flush renames the hash first, so a count is written once.
* REDIS_URL unset, or Redis failing → a counter in this process.
flush() adds the waiting counts to ads.impressions in one UPDATE per ad (sorted ids: two processes lock rows in the same order);
flush_loop runs it in every process (each one's memory counts) every FLUSH_EVERY seconds. pending() is what isn't written yet (admin view)."""
import logging, threading, uuid
from collections import Counter
from sqlalchemy import update
from sqlalchemy.orm import Session
from . import models as M

log = logging.getLogger("vibeloop")
KEY = "vl:houseads:imp"; FLUSH_EVERY = 30.0
_buf: Counter = Counter(); _lock = threading.Lock()


def _redis():
    from .observability import _redis as r
    return r()

def count(ad_id: str) -> None:
    if (r := _redis()) is not None:
        try: r.hincrby(KEY, ad_id, 1); return
        except Exception as e: log.warning("house ad count: redis failed (%s), counting in this process", type(e).__name__)
    with _lock: _buf[ad_id] += 1

def pending(ad_id: str) -> int:
    with _lock: n = _buf.get(ad_id, 0)
    if (r := _redis()) is not None:
        try: n += int(r.hget(KEY, ad_id) or 0)
        except Exception: pass
    return n

def flush(db: Session) -> int:
    with _lock: local = dict(_buf); _buf.clear()
    got: Counter = Counter(local); r = _redis(); taken = None
    if r is not None:
        try:
            taken = f"{KEY}:flush:{uuid.uuid4().hex[:12]}"
            if r.exists(KEY) and r.renamenx(KEY, taken):
                got.update({(k.decode() if isinstance(k, bytes) else k): int(v) for k, v in r.hgetall(taken).items()})
            else: taken = None
        except Exception as e: log.warning("house ad flush: redis failed (%s)", type(e).__name__); taken = None
    try:
        for aid in sorted(got):
            if got[aid] > 0: db.execute(update(M.Ad).where(M.Ad.id == aid).values(impressions=M.Ad.impressions + got[aid]).execution_options(synchronize_session=False))
        db.commit()
    except Exception:
        db.rollback()
        with _lock: _buf.update(got)          # not written: counted again next time (in this process)
        if taken and r is not None:
            try: r.delete(taken)
            except Exception: pass
        raise
    if taken and r is not None:
        try: r.delete(taken)
        except Exception: pass
    return sum(got.values())

def flush_loop(stop: threading.Event, every_sec: float = FLUSH_EVERY):
    from .db import SessionLocal
    while not stop.wait(every_sec):
        db = SessionLocal()
        try: flush(db)
        except Exception: log.exception("house ad impressions weren't saved")
        finally: db.close()
    db = SessionLocal()      # the last counts, when the server stops
    try: flush(db)
    except Exception: log.exception("house ad impressions weren't saved")
    finally: db.close()
