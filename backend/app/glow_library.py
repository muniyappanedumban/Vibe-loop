"""V2 F021 glow.library → features.library (OFF by default; vlq #371). The web app's / app's Library, built ONLY from
what already exists — no new tables:
  GET    /me/library/history?cursor=   Drops you watched (post_views, newest first, one row per Drop), visible ones only
  DELETE /me/library/history           clear your watch history (your rows only; other people's counts are untouched)
  GET    /me/library/saved             your saved Drops (save edges)
Watch later = a Save Stack collection named "Watch later" (existing /collections API, created by the app on first use).
Subscriptions = the existing following feed (/feed/v2?mode=circle). OFF → 403; history clearing always works (data right).
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, func, delete
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .models_signals import PostView
from .security import current_user

router = APIRouter(tags=["glow-library"])

def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "library"): raise HTTPException(403, "Not enabled")

@router.get("/me/library/history")
def history(cursor: int | None = Query(None, ge=0), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .serial import posts_json
    PAGE, got, cur, more = 40, [], cursor, True
    for _ in range(5):          # a page is filled from up to 5 batches, so hidden Drops don't make it short (a fixed number of queries each)
        q = select(PostView.post_id, func.max(PostView.last_at).label("t")).where(PostView.viewer_id == u.id).group_by(PostView.post_id)
        if cur: q = q.having(func.max(PostView.last_at) < cur)
        rows = db.execute(q.order_by(func.max(PostView.last_at).desc()).limit(PAGE)).all()
        more = len(rows) == PAGE
        if rows: cur = rows[-1][1]
        got += [(pid, t) for pid, t in rows if pid in _visible(db, u, [r[0] for r in rows])]
        if len(got) >= PAGE or not more: break
    got = got[:PAGE]; by = _posts(db, [pid for pid, _ in got])
    ps = [(by[pid], t) for pid, t in got if pid in by]
    items = posts_json(db, [p for p, _ in ps], u)
    for it, (_, t) in zip(items, ps): it["watchedAt"] = t
    return {"items": items, "next": (ps[-1][1] if len(got) == PAGE else cur) if more else None}


def _visible(db: Session, u: M.User, ids: list) -> set:
    """One batched answer (feed.viewable_posts: blocks both ways, suspended and leaving authors, audience): no query per Drop."""
    from .routes_feed import viewable_posts
    ok = viewable_posts(db, ids, u)
    if not ok: return ok
    authors = dict(db.execute(select(M.Post.id, M.Post.author_id).where(M.Post.id.in_(ok))).all())
    from .leaving import Leaving
    away = Leaving(db).load(authors.values())
    sus = set(db.scalars(select(M.User.id).where(M.User.id.in_(set(authors.values())), M.User.suspended == True)))  # noqa: E712
    return {i for i in ok if authors.get(i) not in sus and (authors.get(i) not in away or authors.get(i) == u.id)}


def _posts(db: Session, ids: list) -> dict: return {p.id: p for p in db.scalars(select(M.Post).where(M.Post.id.in_(ids or [""])))}

@router.delete("/me/library/history")
def clear_history(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    # no switch check here on purpose: clearing your own history is erasure and stays open to the person whose it is (bg vibeloop2)
    n = db.execute(delete(PostView).where(PostView.viewer_id == u.id)).rowcount or 0
    r = db.get(M.KV, (RESUME_NS, u.id))
    if r: db.delete(r)          # where I stopped in long videos goes with the history
    db.commit(); return {"ok": True, "removed": n}

@router.get("/me/library/saved")
def saved(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .serial import posts_json
    ids = [e.target for e in db.scalars(select(M.Edge).where(M.Edge.user_id == u.id, M.Edge.kind == "save").order_by(M.Edge.at.desc()).limit(200))]
    ok = _visible(db, u, ids); by = _posts(db, [i for i in ids if i in ok])
    ps = [by[i] for i in ids if i in by]
    return {"items": posts_json(db, ps, u)}


# ---- item 30: resume a long video where I stopped (features.library). kv "resume"/<my id> {pid: [at, at_ms]}, newest 100 kept ----
RESUME_NS, RESUME_KEEP, RESUME_MIN_DUR = "resume", 100, 60

class ResumeIn(BaseModel): at: float = Field(ge=0, le=36000); dur: float = Field(ge=0, le=36000)

@router.put("/me/library/resume/{pid}")
def put_resume(pid: str, b: ResumeIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); pid = pid[:40]
    if pid not in _visible(db, u, [pid]): raise HTTPException(404, "Not found")
    r = db.get(M.KV, (RESUME_NS, u.id)); d = dict((r.value if r else None) or {})
    d.pop(pid, None)
    if b.dur >= RESUME_MIN_DUR and 5 <= b.at < b.dur - 10: d[pid] = [round(b.at, 1), M.now_ms()]   # near the start or the end: nothing to carry on
    d = dict(sorted(d.items(), key=lambda x: x[1][1])[-RESUME_KEEP:])
    if r: r.value = d
    else: db.add(M.KV(ns=RESUME_NS, key=u.id, value=d))
    db.commit(); return {"at": d.get(pid, [None])[0]}

@router.get("/me/library/resume/{pid}")
def get_resume(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); r = db.get(M.KV, (RESUME_NS, u.id))
    return {"at": (((r.value if r else None) or {}).get(pid[:40]) or [None])[0]}
