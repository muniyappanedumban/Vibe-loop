"""Scale (vl9, 13 Dec): the hot parts of GET /feed moved off the per-request path.

* Trending: the top TRENDING_CAP ids of the 7-day window are kept 60 s in the shared cache (Redis; per process without REDIS_URL).
  The page is then read from those ids with the same filters and order; past the end of a full list the old query takes over.
* Scheduled posts: publish_due() runs in the worker's schedule loop (every 30 s). A request runs it at most once every
  PUBLISH_EVERY seconds per process, so dev, tests and a deployment without a worker still publish.
* For You (features.feedPrecompute, OFF): a pool of candidates (best of the 30-day window at both ends of the Feed Dial's hype, kept
  in the cache by the worker and computed at most once per POOL_TTL if missing) plus the newest posts of the people the caller knows,
  scored in Python with the same formula as the SQL path and paged by keyset (score, at, id), never OFFSET. OFF: the SQL path as before."""
import logging, math, threading, time
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .cache import cache

log = logging.getLogger("vibeloop")
TRENDING_CAP, TRENDING_TTL = 1000, 60
POOL_SIZE, POOL_TTL, POOL_EVERY, FOLLOW_MAX = 1500, 180, 60, 300
PUBLISH_EVERY = 30
DAY = 86_400_000
_eng = M.Post.shares * 20 + M.Post.views
_live = (M.Post.hidden == False, M.Post.publish_at.is_(None))  # noqa: E712


# ---- scheduled posts --------------------------------------------------------------------------------------------------------------
_last_publish = 0.0; _publish_lock = threading.Lock()

def publish_due_now_and_then(db: Session) -> None:
    """The request-side fallback of the worker's schedule loop: at most once every PUBLISH_EVERY seconds in this process."""
    global _last_publish
    with _publish_lock:
        if time.monotonic() - _last_publish < PUBLISH_EVERY: return
        _last_publish = time.monotonic()
    from .routes_schedule import publish_due
    publish_due(db)

def reset_publish_throttle() -> None: global _last_publish; _last_publish = 0.0   # tests


# ---- trending ---------------------------------------------------------------------------------------------------------------------
def trending_ids(db: Session) -> list[str]:
    """The newest trending order (same ORDER BY as /feed?mode=trending), at most TRENDING_CAP ids, cached TRENDING_TTL seconds."""
    def compute():
        return list(db.scalars(select(M.Post.id).where(*_live, M.Post.at > M.now_ms() - 7 * DAY)
                               .order_by(_eng.desc(), M.Post.at.desc(), M.Post.id).limit(TRENDING_CAP)))
    return cache.get_or_set("feed:trending", TRENDING_TTL, compute)


# ---- For You pool -----------------------------------------------------------------------------------------------------------------
def on(db: Session, u: M.User | None = None) -> bool:
    from .realtime import feature
    return feature(db, u, "feedPrecompute")

def build_pool(db: Session) -> list[list]:
    """[id, author_id, at, engagement] of the best POOL_SIZE posts of the 30-day window at hype 0 and at hype 1 (the dial's two ends)."""
    from sqlalchemy import func
    now = M.now_ms(); age = (now - M.Post.at) / 3_600_000.0; out: dict[str, list] = {}
    for hype in (0.0, 1.0):
        score = func.power(_eng + 1, 0.5 + hype) / func.power(age + 2, 1.5)
        for pid, a, at, e in db.execute(select(M.Post.id, M.Post.author_id, M.Post.at, _eng).where(*_live, M.Post.at > now - 30 * DAY)
                                        .order_by(score.desc(), M.Post.at.desc(), M.Post.id).limit(POOL_SIZE)):
            out[pid] = [pid, a, int(at), int(e)]
    return list(out.values())

def pool(db: Session) -> list[list]:
    return cache.get_or_set("feed:fypool", POOL_TTL, lambda: build_pool(db))

def refresh_pool(db: Session) -> int:
    if not on(db): return 0
    p = build_pool(db); cache.put("feed:fypool", p, POOL_TTL); return len(p)

def pool_loop(stop: threading.Event, every_sec: int = POOL_EVERY):
    from .db import SessionLocal
    while not stop.wait(every_sec):
        db = SessionLocal()
        try: refresh_pool(db)
        except Exception: log.exception("feed pool refresh failed"); db.rollback()
        finally: db.close()


def _score(e: int, at: int, t0: int, hype: float, boost: float) -> float:
    return math.pow(e + 1, 0.5 + hype) / math.pow((t0 - at) / 3_600_000.0 + 2, 1.5) + boost

def foryou_page(db: Session, u: M.User, q, cursor: str, follows: set, fr: float, hype: float, see, page: int, prep=None, tune=None):
    """One For You page from the pool. q: the route's base query (hidden, scheduled, blocks); see(p): the route's can_see; prep(rows) runs on each batch first; tune(ids): my_algorithm.of_posts.
    cursor: "0" (first page) or the keyset of the last item shown. Returns (posts, next cursor or None)."""
    from .routes_ranking import enc, dec
    c = dec(cursor) if cursor not in ("", "0") else {}
    t0 = int(c.get("t0") or M.now_ms()); after = (-float(c["s"]), -int(c["at"]), str(c["id"])) if c else None
    cands = {r[0]: r for r in pool(db) if r[2] > t0 - 30 * DAY and r[2] <= t0}
    if follows:     # the newest posts of people the caller knows (their boost may lift them above the shared pool)
        for pid, a, at, e in db.execute(select(M.Post.id, M.Post.author_id, M.Post.at, _eng).where(*_live, M.Post.author_id.in_(follows),
                                        M.Post.at > t0 - 30 * DAY, M.Post.at <= t0).order_by(M.Post.at.desc()).limit(FOLLOW_MAX)):
            cands[pid] = [pid, a, int(at), int(e)]
    by = tune(list(cands)) if tune else {}
    ranked = sorted(((-_score(e, at, t0, hype, 6.0 * fr if a in follows else 0.0) * by.get(pid, 1.0), -at, pid) for pid, a, at, e in cands.values()))
    if after is not None: ranked = [k for k in ranked if k > after]
    out, last, i = [], None, 0
    while i < len(ranked) and len(out) < page:
        batch = ranked[i:i + page * 2]; i += len(batch)
        rows = {p.id: p for p in db.scalars(q.where(M.Post.id.in_([k[2] for k in batch])))}
        if prep: prep(list(rows.values()))
        for k in batch:
            p = rows.get(k[2])
            if p is None or not see(p): continue
            out.append(p); last = k
            if len(out) == page: i = ranked.index(k) + 1; break
    more = last is not None and i < len(ranked)
    return out, (enc({"t0": t0, "s": -last[0], "at": -last[1], "id": last[2]}) if more else None)
