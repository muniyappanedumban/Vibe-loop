"""V2 F021 glow.library → features.library (OFF by default; vlq #371). The web app's / app's Library, built ONLY from
what already exists — no new tables:
  GET    /me/library/history?cursor=   Drops you watched (post_views, newest first, one row per Drop), visible ones only
  DELETE /me/library/history           clear your watch history (your rows only; other people's counts are untouched)
  GET    /me/library/saved             your saved Drops (save edges)
Watch later = a Save Stack collection named "Watch later" (existing /collections API, created by the app on first use).
Subscriptions = the existing following feed (/feed/v2?mode=circle). OFF → 403; history clearing always works (data right).
"""
from fastapi import APIRouter, Depends, HTTPException, Query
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
    from .glow_visible import Viewer
    V = Viewer(db, u)   # blocks both ways and suspended accounts, as everywhere else
    from .serial import posts_json
    q = select(PostView.post_id, func.max(PostView.last_at).label("t")).where(PostView.viewer_id == u.id).group_by(PostView.post_id)
    if cursor: q = q.having(func.max(PostView.last_at) < cursor)
    rows = db.execute(q.order_by(func.max(PostView.last_at).desc()).limit(40)).all()
    ps = [(p, t) for p, t in ((db.get(M.Post, pid), t) for pid, t in rows) if V.post(p)]
    items = posts_json(db, [p for p, _ in ps], u)
    for it, (_, t) in zip(items, ps): it["watchedAt"] = t
    return {"items": items, "next": rows[-1][1] if len(rows) == 40 else None}

@router.delete("/me/library/history")
def clear_history(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    n = db.execute(delete(PostView).where(PostView.viewer_id == u.id)).rowcount or 0
    db.commit(); return {"ok": True, "removed": n}

@router.get("/me/library/saved")
def saved(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .glow_visible import Viewer
    V = Viewer(db, u)   # blocks both ways and suspended accounts, as everywhere else
    from .serial import posts_json
    ids = [e.target for e in db.scalars(select(M.Edge).where(M.Edge.user_id == u.id, M.Edge.kind == "save").order_by(M.Edge.at.desc()).limit(200))]
    ps = [p for p in (db.get(M.Post, i) for i in ids) if V.post(p)]
    return {"items": posts_json(db, ps, u)}
