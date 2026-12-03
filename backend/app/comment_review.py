"""Comments that wait for the author of a Drop (features.commentFilters, OFF): held for a guard word, a restriction, spam, or somebody who doesn't follow them.
  GET  /me/comments/held?before=   the waiting comments under my own Drops, newest first
  POST /comments/{cid}/allow       let one through: everybody sees it, and whoever it answers or mentions is told now
Taking one away is DELETE /comments/{cid}, as for every comment. Whoever is blocked or leaving isn't listed."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import current_user

router = APIRouter()
PAGE = 30

def _waiting(u: M.User):
    from .leaving import away_sql
    return (M.Comment.post_id.in_(select(M.Post.id).where(M.Post.author_id == u.id)), M.Comment.held.is_(True), M.Comment.by != u.id, away_sql(M.Comment.by, u.id))

def _on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return feature(db, u, "commentFilters")

def waiting(db: Session, u: M.User, pid: str) -> int:
    """How many wait under this Drop; 0 for everybody but its author."""
    return (db.scalar(select(func.count()).select_from(M.Comment).where(M.Comment.post_id == pid, *_waiting(u))) or 0) if _on(db, u) else 0

@router.get("/me/comments/held")
def held(before: str | None = Query(None, pattern=r"^\d{1,15}_.{1,40}$"), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_feed import comment_json
    if not _on(db, u): raise HTTPException(403, "This feature is switched off")
    q = select(M.Comment).where(*_waiting(u))
    if before:      # time and id of the last one shown: comments of the same moment aren't skipped
        at, cid = before.split("_", 1); q = q.where(or_(M.Comment.at < int(at), and_(M.Comment.at == int(at), M.Comment.id > cid)))
    rows = db.scalars(q.order_by(M.Comment.at.desc(), M.Comment.id).limit(PAGE)).all()
    posts = dict(db.execute(select(M.Post.id, M.Post.text).where(M.Post.id.in_({c.post_id for c in rows}))).all()) if rows else {}
    return {"items": [{**comment_json(db, c, u), "postText": (posts.get(c.post_id) or "")[:80]} for c in rows], "next": f"{rows[-1].at}_{rows[-1].id}" if len(rows) == PAGE else None}

@router.post("/comments/{cid}/allow")
def allow(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .social_notify import comment
    if not _on(db, u): raise HTTPException(403, "This feature is switched off")
    c = db.scalar(select(M.Comment).where(M.Comment.id == cid[:40], *_waiting(u)).with_for_update())
    if not c: raise HTTPException(404, "Comment not found")
    c.held = False; comment(db, db.get(M.User, c.by), db.get(M.Post, c.post_id), c, allowed=True)
    db.commit(); return {"ok": True}
