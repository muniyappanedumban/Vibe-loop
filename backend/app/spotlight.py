"""R164 Spotlight (tab vibeloop6): the most-watched short videos of the last days, for everyone, never paid for (no boosts, no ads).
features.spotlight (strict OFF; per user/place/account/plan through the usual layers). Same visibility as the feed: _base + _visible (blocks,
audiences, age rules, held and hidden posts), and a video with open reports over the safety threshold never shows.
Admin: limits.spotlightDays (1-30, default 7) and limits.spotlightSize (5-50, default 20)."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session
from . import models as M
from . import ranking as RK
from .db import get_db
from .security import current_user
from .serial import posts_json

router = APIRouter(tags=["spotlight"])


def score(views: int, eng: dict) -> float:
    """Watching counts, and what people did after watching counts more. Pure, tested."""
    return views + 15 * eng.get("reactions", 0) + 25 * eng.get("comments", 0) + 30 * eng.get("saves", 0)


def clamp(v, lo: int, hi: int, dflt: int) -> int:
    try: v = int(v)
    except (TypeError, ValueError): return dflt
    return max(lo, min(hi, v))


@router.get("/spotlight")
def spotlight(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "spotlight"): raise HTTPException(404, "Not available")
    from .user_app import setting
    days, size = clamp(setting(db, "limits.spotlightDays", u), 1, 30, 7), clamp(setting(db, "limits.spotlightSize", u), 5, 50, 20)
    from .routes_ranking import _base, _visible
    cfg = RK.get_config(db); ctx = RK.for_surface(RK.user_context(db, u, cfg), "flicks"); now = M.now_ms()
    q = _base(db, u).where(or_(M.Post.kind == "motion", M.Post.media_kind == "video"), M.Post.at > now - days * 86_400_000)
    cands = _visible(db, u, db.scalars(q.order_by(M.Post.views.desc(), M.Post.id).limit(int(cfg["candidateLimit"]))).all(), ctx)
    eng = RK.engagement_counts(db, [p.id for p in cands])
    cands = [p for p in cands if eng[p.id]["reports"] < cfg["safetyReportThreshold"]]
    top = sorted(cands, key=lambda p: (-score(p.views or 0, eng[p.id]), -p.at, p.id))[:size]
    return {"items": posts_json(db, top, u), "days": days}
