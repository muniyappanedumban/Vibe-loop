"""Pulse Signals: real post views + watch time (feeds Trending/For You ranking, creator insights, admin analytics).

Client contract (mobile PostCard / Flicks player):
  POST /me/views {items: [{postId, watchMs, completed, source}]}   batch, ≤ 50 items, send on scroll-away / every ~10 s
  POST /posts/{pid}/view {watchMs, completed, source}               single
→ {recorded, ignored}. A view counts once per viewer per post per UTC day (Post.views += 1 on the first ping);
  later pings that day only add watch time (capped) and can flip completed → true. Own posts, hidden posts and
  posts the viewer may not see are ignored. Admin switch: features.watchEvents (off → 403 / nothing recorded).
Admin: GET /admin/signals/summary?days=7 (analytics.read): totals, avg watch, completion rate, top posts.
"""
import datetime as dt
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, func, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .models_signals import PostView
from .security import current_user
from .perms import perm

router = APIRouter()
MAX_WATCH_MS = 60 * 60 * 1000  # one hour per post per day is plenty; caps abuse
SOURCES = {"feed", "flicks", "profile", "search", "share", "other"}


class ViewIn(BaseModel):
    watchMs: int = Field(default=0, ge=0, le=MAX_WATCH_MS)
    completed: bool = False
    source: str = Field(default="feed", max_length=16)


class ViewItem(ViewIn):
    postId: str = Field(min_length=1, max_length=40)


class ViewBatch(BaseModel):
    items: list[ViewItem] = Field(min_length=1, max_length=50)


def _today() -> str: return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")


def _gate(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "watchEvents"): raise HTTPException(403, "This feature is switched off")


def record(db: Session, u: M.User, items: list[ViewItem]) -> dict:
    from .routes_feed import can_see
    day, now, rec, ign = _today(), M.now_ms(), 0, 0
    posts = {p.id: p for p in db.scalars(select(M.Post).where(M.Post.id.in_({i.postId for i in items}))).all()}
    for i in items:
        p = posts.get(i.postId)
        if not p or p.hidden or p.author_id == u.id or not can_see(db, p, u): ign += 1; continue
        src = i.source if i.source in SOURCES else "other"
        ins = pg_insert(PostView).values(post_id=p.id, viewer_id=u.id, day=day, watch_ms=i.watchMs, completed=i.completed,
                                         pings=1, source=src, first_at=now, last_at=now)
        res = db.execute(ins.on_conflict_do_update(
            constraint="uq_post_views_post_viewer_day",
            set_={"watch_ms": func.least(PostView.watch_ms + ins.excluded.watch_ms, MAX_WATCH_MS),
                  "completed": PostView.completed | ins.excluded.completed,
                  "pings": PostView.pings + 1, "last_at": now})
            .returning(PostView.pings))
        if res.scalar_one() == 1:  # first ping today → one unique daily view
            db.execute(update(M.Post).where(M.Post.id == p.id).values(views=M.Post.views + 1))
        rec += 1
    db.commit()
    return {"recorded": rec, "ignored": ign}


@router.post("/posts/{pid}/view")
def view_one(pid: str, b: ViewIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    return record(db, u, [ViewItem(postId=pid, **b.model_dump())])


@router.post("/me/views")
def view_batch(b: ViewBatch, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    return record(db, u, b.items)


@router.get("/admin/signals/summary")
def summary(days: int = Query(7, ge=1, le=90), _: M.User = Depends(perm("analytics.read")), db: Session = Depends(get_db)):
    since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days - 1)).strftime("%Y-%m-%d")
    w = PostView.day >= since
    views, viewers, watch, done = db.execute(select(func.count(), func.count(func.distinct(PostView.viewer_id)),
                                                    func.coalesce(func.sum(PostView.watch_ms), 0),
                                                    func.count().filter(PostView.completed)).where(w)).one()
    by_day = [{"day": d, "views": n, "watchMs": int(ms)} for d, n, ms in
              db.execute(select(PostView.day, func.count(), func.coalesce(func.sum(PostView.watch_ms), 0)).where(w)
                         .group_by(PostView.day).order_by(PostView.day)).all()]
    top = db.execute(select(PostView.post_id, func.count().label("n"), func.avg(PostView.watch_ms), func.count().filter(PostView.completed))
                     .where(w).group_by(PostView.post_id).order_by(func.count().desc()).limit(20)).all()
    meta = {p.id: p for p in db.scalars(select(M.Post).where(M.Post.id.in_([t[0] for t in top]))).all()} if top else {}
    return {"days": days, "views": views, "viewers": viewers, "watchMs": int(watch),
            "avgWatchMs": int(watch / views) if views else None, "completionRate": round(done / views, 4) if views else None,
            "byDay": by_day,
            "top": [{"postId": pid, "views": n, "avgWatchMs": int(avg or 0), "completionRate": round(c / n, 4) if n else None,
                     "authorId": meta[pid].author_id if pid in meta else None,
                     "text": ((meta[pid].text or "")[:80] if pid in meta else "")} for pid, n, avg, c in top]}
