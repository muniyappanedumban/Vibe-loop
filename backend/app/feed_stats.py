"""How the Glow feed does, as numbers for staff (R114 port of fsi_analytics.py, 7a0fdc288, on the tables there are): GET /admin/analytics/feed (features.feedStats, OFF: 404).
Views, time watched, how many were watched to the end, where views came from, and what people said they don't want to see. Never about one person: with fewer than PEOPLE viewers, or PEOPLE people for
a reason, there is no number. Left out: clicks per post shown (nothing counts what was shown), numbers per state. The answer is kept for ten minutes."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import Integer, cast, func, select
from sqlalchemy.orm import Session
import datetime as dt
from . import models as M
from .cache import cache
from .config_resolver import BASE, resolve
from .content_prefs import ContentPref as CP
from .db import get_db
from .feature_registry import META
from .models_signals import PostView as PV
from .perms import perm

router = APIRouter(tags=["analytics"])
BASE["features"].setdefault("feedStats", False); META["feedStats"] = ("social", "vibeloop2", "normal", [])
PEOPLE = 20

def _stats(db: Session, days: int) -> dict:
    since = M.now_ms() - days * 86_400_000; day = dt.datetime.fromtimestamp(since / 1000, dt.timezone.utc).strftime("%Y-%m-%d")
    who = func.count(func.distinct(PV.viewer_id)); views, people, ms, done = db.execute(select(func.count(), who, func.coalesce(func.sum(PV.watch_ms), 0), func.coalesce(func.sum(cast(PV.completed, Integer)), 0)).where(PV.day > day)).one()
    out = {"days": days, "atLeast": PEOPLE, "enough": people >= PEOPLE}
    if people >= PEOPLE: out |= {"views": views, "viewers": people, "avgWatchSec": round(int(ms) / views / 1000, 1), "completionRate": round(int(done) / views, 4),
                                 "bySource": {s or "other": n for s, n, p in db.execute(select(PV.source, func.count(), who).where(PV.day > day).group_by(PV.source)) if p >= PEOPLE}}
    ppl = func.count(func.distinct(CP.user_id)); reasons = db.execute(select(CP.reason, ppl).where(CP.module == "glow", CP.kind == "ni", CP.reason != "", CP.at >= since).group_by(CP.reason).having(ppl >= PEOPLE))
    return {**out, "notInterested": {r: n for r, n in reasons}}

@router.get("/admin/analytics/feed")
def feed(days: int = Query(7, ge=1, le=30), a: M.User = Depends(perm("analytics")), db: Session = Depends(get_db)):
    if resolve(db, None)["features"].get("feedStats") is not True: raise HTTPException(404, "Not found")
    return cache.get_or_set(f"feed_stats:{days}", 600, lambda: _stats(db, days))
