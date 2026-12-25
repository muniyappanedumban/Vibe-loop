"""How the Glow feed does, as numbers for staff (R114 port of fsi_analytics.py, 7a0fdc288, on the tables there are): GET /admin/analytics/feed?days=7|30 (features.feedStats, OFF: 404).
Views, time watched, how many were watched to the end, where views came from, and what people said they don't want to see. Whole India days that are over. Never about a few people: small_groups.py
decides which sources and reasons are shown, every number is of those rows only, and all are rounded. Left out: clicks per post shown (nothing counts what was shown), numbers per state.
The answer is kept for ten minutes."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import Integer, cast, func, select
from sqlalchemy.orm import Session
from . import models as M, small_groups as SG
from .activity import day_start_ms, today
from .cache import cache
from .config_resolver import BASE, resolve
from .content_prefs import ContentPref as CP
from .db import get_db
from .feature_registry import META
from .models_signals import PostView as PV
from .perms import perm

router = APIRouter(tags=["analytics"])
BASE["features"].setdefault("feedStats", False); META["feedStats"] = ("social", "vibeloop2", "normal", [])

def _stats(db: Session, days: int) -> dict:
    now = M.now_ms(); end = today(now); start = today(day_start_ms(end) - days * 86_400_000); when = (PV.day >= start, PV.day < end)
    who = func.count(func.distinct(PV.viewer_id)); rows = {s: (p, n, int(ms), int(d)) for s, p, n, ms, d in db.execute(
        select(PV.source, who, func.count(), func.coalesce(func.sum(PV.watch_ms), 0), func.coalesce(func.sum(cast(PV.completed, Integer)), 0)).where(*when).group_by(PV.source))}
    shown = {s: v["views"] for s, v in SG.hide({s: {"people": r[0], "views": r[1]} for s, r in rows.items()}).items() if v}
    out = {"days": days, "from": start, "before": end, "atLeast": SG.FLOOR, "enough": bool(shown)}
    if shown:
        n, ms, done = (sum(rows[s][i] for s in shown) for i in (1, 2, 3)); people = db.scalar(select(who).where(*when, PV.source.in_(list(shown))))
        out |= {"views": sum(shown.values()), "viewers": SG.rounded(people), "avgWatchSec": round(ms / n / 1000), "completionPercent": round(100 * done / n), "bySource": shown}
    ppl = func.count(func.distinct(CP.user_id)); reasons = db.execute(select(CP.reason, ppl).where(CP.module == "glow", CP.kind == "ni", CP.reason != "", CP.at >= day_start_ms(start), CP.at < day_start_ms(end)).group_by(CP.reason))
    return {**out, "notInterested": {r: v["people"] for r, v in SG.hide({r: {"people": n} for r, n in reasons}).items() if v}}

@router.get("/admin/analytics/feed")
def feed(days: Literal["7", "30"] = "7", a: M.User = Depends(perm("analytics")), db: Session = Depends(get_db)):
    from .turn_on import is_on
    if not is_on(resolve(db, None), "feedStats"): raise HTTPException(404, "Not found")
    return cache.get_or_set(f"feed_stats:{days}", 600, lambda: _stats(db, int(days)))
