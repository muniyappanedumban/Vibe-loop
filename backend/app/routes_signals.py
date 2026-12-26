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
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select, func, or_, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .models_signals import PostView
from .security import current_user
from .perms import perm
from .ranking import STAY_MS
from .ratelimit import client_ip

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


def _today() -> str: from .activity import today; return today()      # an India day (was UTC: F-DAY)


def _gate(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "watchEvents"): raise HTTPException(403, "This feature is switched off")


def record(db: Session, u: M.User, items: list[ViewItem], ip: str = "") -> dict:
    from .routes_feed import can_see
    from .adult import is_minor
    if is_minor(u): return {"recorded": 0, "ignored": len(items)}   # what an under-18 watches, and how long, is not kept
    from .view_quality import Watch
    w = Watch(db, u, ip); day, now, rec, ign = _today(), M.now_ms(), 0, 0      # qualifiedViews (OFF): which views count for income
    posts = {p.id: p for p in db.scalars(select(M.Post).where(M.Post.id.in_({i.postId for i in items}))).all()}
    for i in items:
        p = posts.get(i.postId)
        if not p or p.hidden or p.author_id == u.id or not can_see(db, p, u): ign += 1; continue
        src = i.source if i.source in SOURCES else "other"
        can = w.take(p, i.watchMs)
        ins = pg_insert(PostView).values(post_id=p.id, viewer_id=u.id, day=day, watch_ms=i.watchMs, ok_ms=can, completed=i.completed,
                                         pings=1, source=src, first_at=now, last_at=now)
        res = db.execute(ins.on_conflict_do_update(
            constraint="uq_post_views_post_viewer_day",
            set_={"watch_ms": func.least(PostView.watch_ms + ins.excluded.watch_ms, MAX_WATCH_MS),
                  "ok_ms": func.least(PostView.ok_ms + ins.excluded.ok_ms, MAX_WATCH_MS),
                  "completed": PostView.completed | ins.excluded.completed,
                  "pings": PostView.pings + 1, "last_at": now})
            .returning(PostView.pings))
        if res.scalar_one() == 1:  # first ping today → one unique daily view
            db.execute(update(M.Post).where(M.Post.id == p.id).values(views=M.Post.views + 1))
        w.after(p, day, src)
        rec += 1
    db.commit()
    return {"recorded": rec, "ignored": ign}


@router.post("/posts/{pid}/view")
def view_one(pid: str, b: ViewIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    if not 0 < len(pid) <= 40: raise HTTPException(404, "Post not found")  # ViewItem() here would be a 500
    return record(db, u, [ViewItem(postId=pid, **b.model_dump())], client_ip(req))


@router.post("/me/views")
def view_batch(b: ViewBatch, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    return record(db, u, b.items, client_ip(req))


@router.get("/admin/signals/summary")
def summary(days: int = Query(7, ge=1, le=90), _: M.User = Depends(perm("analytics.read")), db: Session = Depends(get_db)):
    from .activity import IST
    since = (dt.datetime.now(IST) - dt.timedelta(days=days - 1)).strftime("%Y-%m-%d")      # India days, as _today
    w = PostView.day >= since
    stay = func.count().filter(or_(PostView.watch_ms >= STAY_MS, PostView.completed))
    views, viewers, watch, done, stayed = db.execute(select(func.count(), func.count(func.distinct(PostView.viewer_id)),
                                                    func.coalesce(func.sum(PostView.watch_ms), 0),
                                                    func.count().filter(PostView.completed), stay).where(w)).one()
    before = (dt.datetime.now(IST) - dt.timedelta(days=2 * days - 1)).strftime("%Y-%m-%d")      # as many days before these, to see whether a change of the feed helped
    n0, s0 = db.execute(select(func.count(), stay).where(PostView.day >= before, PostView.day < since)).one()
    by_day = [{"day": d, "views": n, "watchMs": int(ms)} for d, n, ms in
              db.execute(select(PostView.day, func.count(), func.coalesce(func.sum(PostView.watch_ms), 0)).where(w)
                         .group_by(PostView.day).order_by(PostView.day)).all()]
    top = db.execute(select(PostView.post_id, func.count().label("n"), func.avg(PostView.watch_ms), func.count().filter(PostView.completed), stay)
                     .where(w).group_by(PostView.post_id).order_by(func.count().desc()).limit(20)).all()
    meta = {p.id: p for p in db.scalars(select(M.Post).where(M.Post.id.in_([t[0] for t in top]))).all()} if top else {}
    return {"days": days, "views": views, "viewers": viewers, "watchMs": int(watch),
            "avgWatchMs": int(watch / views) if views else None, "completionRate": round(done / views, 4) if views else None,
            "stayedRate": round(stayed / views, 4) if views else None, "stayedBefore": round(s0 / n0, 4) if n0 else None,      # stayed past the first 3 seconds, or to the end
            "byDay": by_day,
            "top": [{"postId": pid, "views": n, "avgWatchMs": int(avg or 0), "completionRate": round(c / n, 4) if n else None, "stayedRate": round(s / n, 4) if n else None,
                     "authorId": meta[pid].author_id if pid in meta else None,
                     "text": ((meta[pid].text or "")[:80] if pid in meta and meta[pid].audience == "public" else "")} for pid, n, avg, c, s in top]}


# EM-14-009 Recall: "recently viewed" — your own view history (post_views is already kept per viewer and day, and
# already erased with your data / exported in /me/export). Each post is re-checked for visibility now, so a post that
# was deleted, archived, made private or whose author blocked you disappears from the list. Clearing hides older entries.
@router.get("/me/recently-viewed")
def recently_viewed(limit: int = Query(40, ge=1, le=100), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from sqlalchemy import select, func
    # recall's switch hides the section in the app only: what is stored about a person stays readable to them, and clearing always works
    from .routes_feed import can_see, blocked_ids
    from .serial import posts_json
    rows = db.execute(select(PostView.post_id, func.max(PostView.last_at).label("t")).where(PostView.viewer_id == u.id, PostView.last_at > int((u.settings or {}).get("recallClearedAt") or 0))
                      .group_by(PostView.post_id).order_by(func.max(PostView.last_at).desc()).limit(limit * 2)).all()
    blocked = __import__("app.leaving", fromlist=["Away"]).Away(db, u); out = []
    _ps = {p.id: p for p in __import__("app.leaving", fromlist=["pre"]).pre(blocked, db.scalars(select(M.Post).where(M.Post.id.in_([pid for pid, _ in rows] or [""]))), "author_id")}
    _hid = __import__("app.routes_v6", fromlist=["hidden_private"]).hidden_private(db, u).load(p.author_id for p in _ps.values())   # scale: once per page
    for pid, t in rows:
        p = _ps.get(pid)
        if p and not p.hidden and p.author_id not in blocked and can_see(db, p, u, None, _hid): out.append((p, t))
        if len(out) >= limit: break
    items = posts_json(db, [p for p, _ in out], u)
    for it, (_, t) in zip(items, out): it["viewedAt"] = t
    return items


@router.delete("/me/recently-viewed")
def clear_recently_viewed(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Clears the list for you. The view rows themselves stay (creators' aggregate view counts depend on them); they're
    erased with your account like everything else."""
    from .private_account import fresh_settings; fresh_settings(db, u)
    st = dict(u.settings or {}); st["recallClearedAt"] = M.now_ms(); u.settings = st; db.commit()
    return {"cleared": True}
