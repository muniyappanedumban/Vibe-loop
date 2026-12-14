"""R94 AD3 (vibeloop5 bg): one admin desk to browse any Glow post and take it down. features.adminPostDesk, OFF.

  GET  /admin/posts/browse?q=&limit=   (perm "moderation.read")  the newest public posts that are not down: id, author, words, when
  POST /admin/posts/{pid}/take-down {reason}   (perm "moderation")  takes a post down the same way a report does:
        report_desk.take_post (the one takedown), the author is told (report_desk.taken_down), and the audit line is the
        same speakup.update action a report's "remove content" writes. No second takedown path.
The post's author counts as the person it is about: people_named (RECORDS /admin/posts/) keeps staff limited to a zone or
state from taking down a post of someone outside it, and nobody decides about their own post."""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .security import audit

BASE["features"].setdefault("adminPostDesk", False); META["adminPostDesk"] = ("core", "vibeloop5", "normal", [])
router = APIRouter(tags=["moderation"])
READ = perm("moderation.read")      # browse: read-only
WRITE = perm("moderation.write")    # take-down: changes a post, audited


def _on(db: Session, a: M.User) -> None:
    from .realtime import feature
    if not feature(db, a, "adminPostDesk"): raise HTTPException(404, "Not available")


class TakeIn(BaseModel):
    reason: str = Field(min_length=5, max_length=300)


@router.get("/admin/posts/browse")
def browse(q: str = Query("", max_length=60), limit: int = Query(50, ge=1, le=100), a: M.User = Depends(READ), db: Session = Depends(get_db)):
    _on(db, a)
    s = select(M.Post).where(M.Post.hidden == False, M.Post.publish_at.is_(None))      # noqa: E712
    if q.strip(): s = s.where(M.Post.text.ilike(f"%{q.strip().replace('%', '').replace('_', '')}%"))
    rows = db.scalars(s.order_by(M.Post.at.desc()).limit(limit)).all()
    authors = {u.id: u for u in db.scalars(select(M.User).where(M.User.id.in_({p.author_id for p in rows} or {""})))}
    return {"items": [{"id": p.id, "text": (p.text or "")[:140], "at": p.at, "author": {"id": p.author_id, "handle": (authors.get(p.author_id).handle if authors.get(p.author_id) else None)}} for p in rows]}


@router.post("/admin/posts/{pid}/take-down")
def take_down(pid: str, b: TakeIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    from . import report_desk as RD
    _on(db, a)
    p = db.get(M.Post, pid)
    if not p: raise HTTPException(404, "Post not found")
    if p.hidden: raise HTTPException(409, "That post is already down")
    RD.take_post(db, p)
    RD.taken_down(db, p.author_id, True)      # the author is told, as for a report
    audit(db, a.handle, "speakup.update", f"post {pid} action=remove_content (post desk: {b.reason.strip()[:200]})")
    db.commit()
    return {"ok": True, "id": pid, "hidden": True}
