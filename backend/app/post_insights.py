"""R53 time-based reach (spec: VIBELOOP-DOCUMENTATION/22-ALGORITHM-AND-GROWTH-R53-R54/TIME_BASED_REACH_SPECIFICATION.md).
GET /posts/{pid}/insights — the author's own Drop, features.creatorAnalytics (OFF). Reporting windows after publish, never a promise:
15m 30m 1h 3h 6h 12h 24h 48h 7d 30d. Per window: organic (post views), paid (boost impressions + sponsored-post ad impressions),
total (distinct people across both: nobody counted twice), engagement in the window, follows within 24 h after a view
("attributed where measurable"), where views came from (the view's own source), and states of viewers.
Privacy: any number of people under 5 is "fewer than 5"; states with fewer than 5 viewers are grouped into "other"; no ages, no names.
No new table: post_views, boost_impressions, ad_events, reactions, comments, saves, follows."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .config_resolver import BASE
from .security import current_user

router = APIRouter()
BASE["features"].setdefault("creatorAnalytics", False)
WINDOWS = [("15m", 15), ("30m", 30), ("1h", 60), ("3h", 180), ("6h", 360), ("12h", 720), ("24h", 1440), ("48h", 2880), ("7d", 10080), ("30d", 43200)]
K = 5
FEW = "fewer than 5"


def k(n: int): return n if n >= K or n == 0 else FEW


def _events(db: Session, p: M.Post):
    """(viewer, at, source, watch_ms, completed) organic; (viewer, at) paid."""
    from .models_signals import PostView
    org = db.execute(select(PostView.viewer_id, PostView.first_at, PostView.source, PostView.watch_ms, PostView.completed).where(PostView.post_id == p.id)).all()
    paid = []
    try:
        from .spark_boost import SparkBoost, BoostImpression
        bids = list(db.scalars(select(SparkBoost.id).where(SparkBoost.target_kind == "post", SparkBoost.target_id == p.id)))
        if bids: paid += db.execute(select(BoostImpression.viewer_id, BoostImpression.at).where(BoostImpression.boost_id.in_(bids))).all()
    except ImportError: pass
    from . import models_ads as A
    cids = list(db.scalars(select(A.Campaign.id).where(A.Campaign.post_id == p.id)))
    if cids: paid += db.execute(select(A.AdEvent.user_id, A.AdEvent.at).where(A.AdEvent.campaign_id.in_(cids), A.AdEvent.kind == "impression")).all()
    return org, paid


@router.get("/posts/{pid}/insights")
def insights(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "creatorAnalytics"): raise HTTPException(403, "Insights aren't available right now")
    p = db.get(M.Post, pid[:40])
    if not p or p.author_id != u.id or p.hidden: raise HTTPException(404, "Post not found")
    t0 = p.publish_at or p.at; now = M.now_ms()
    org, paid = _events(db, p)
    reacts = [r.at or 0 for r in db.scalars(select(M.PostReaction).where(M.PostReaction.post_id == p.id))]
    comms = [c.at for c in db.scalars(select(M.Comment).where(M.Comment.post_id == p.id, M.Comment.held == False))]  # noqa: E712
    saves = [e.at or 0 for e in db.scalars(select(M.Edge).where(M.Edge.kind == "save", M.Edge.target == p.id))]
    follows = {e.user_id: e.at or 0 for e in db.scalars(select(M.Edge).where(M.Edge.kind == "follow", M.Edge.target == u.id))}
    viewers = {v for v, *_ in org} | {v for v, _ in paid}
    states = {x.id: (x.state or "") for x in db.scalars(select(M.User).where(M.User.id.in_(viewers or {""})))}
    out = []
    for label, mins in WINDOWS:
        end = t0 + mins * 60_000
        if now < end: out.append({"label": label, "reached": False}); continue
        o = [r for r in org if r[1] <= end]; pd = [r for r in paid if r[1] <= end]
        ov, pv = {r[0] for r in o}, {r[0] for r in pd}
        first: dict[str, int] = {}
        for v, at, *_ in o: first[v] = min(first.get(v, at), at)
        for v, at in pd: first[v] = min(first.get(v, at), at)
        fav = sum(1 for v, at in first.items() if v in follows and at <= follows[v] <= at + 86_400_000)
        vids = [r for r in o if r[3]]
        src: dict[str, int] = {}
        for r in o: src[r[2] or "other"] = src.get(r[2] or "other", 0) + 1
        st: dict[str, int] = {}
        for v in ov | pv: st[states.get(v) or "unknown"] = st.get(states.get(v) or "unknown", 0) + 1
        st_k = {s: n for s, n in st.items() if n >= K and s != "unknown"}; other = sum(n for s, n in st.items() if s not in st_k)
        out.append({"label": label, "reached": True,
                    "organic": {"reach": k(len(ov)), "views": k(len(o)), "avgWatchSec": round(sum(r[3] for r in vids) / len(vids) / 1000, 1) if len(vids) >= K else None,
                                "finishedPct": round(100 * sum(1 for r in vids if r[4]) / len(vids)) if len(vids) >= K else None},
                    "paid": {"reach": k(len(pv)), "impressions": k(len(pd))},
                    "total": {"reach": k(len(ov | pv)), "engagement": k(sum(1 for t in reacts + comms if t0 <= t <= end)), "saves": k(sum(1 for t in saves if t0 <= t <= end))},
                    "followsAfterView": k(fav), "sources": {s: k(n) for s, n in src.items()},
                    "states": {**{s: n for s, n in st_k.items()}, **({"other": k(other)} if other else {})}})
    return {"postId": p.id, "publishedAt": t0, "windows": out,
            "method": "Reporting windows after publish, not promised delivery. Reach counts each person once (organic and paid together in total). "
                      "Under 5 people shows as 'fewer than 5'. Follows are counted within 24 hours after a view, where measurable. IST clock."}
