"""EM-13-022 Post archiving: hide one of your own Drops from everyone else without deleting it; bring it back any time.

How (no migration, no new visibility path to audit): an archived post gets publish_at = ARCHIVED, a date that never
comes. Every read path already treats a post with publish_at set as "scheduled — author only" (feed, profile, search,
public site, comments, reactions), and the scheduler only publishes posts whose time has come, so archived posts can't
leak anywhere a scheduled post couldn't. Scheduled-post screens leave ARCHIVED out.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit

router = APIRouter()
ARCHIVED = 253_402_300_799_000  # 9999-12-31T23:59:59Z — never reached


def taken_away(db: Session, p: M.Post) -> None:
    """The author deleted it. It is hidden like a post staff removed, so this is remembered: an appeal or a copyright answer must not bring it back."""
    from .kvutil import kv_put
    from .more_chat import on
    a = db.get(M.User, p.author_id)      # told: the author had Recently deleted, which says "gone after 30 days": that is kept, also when the switch goes OFF later (more_glow.run_empty)
    kv_put(db, "post_deleted", p.id, {"at": M.now_ms(), "was": bool(p.hidden), **({"told": True} if a and on(db, a, "deletedPosts") else {})}); p.hidden = True      # was: staff had hidden it already, so it can't be put back (more_glow.py)

def bring_back(db: Session, p: M.Post) -> None:
    if db.get(M.KV, ("post_deleted", p.id)) is None: p.hidden = False


def _mine(db: Session, pid: str, u: M.User) -> M.Post:
    p = db.get(M.Post, pid)
    if not p or p.author_id != u.id or p.hidden: raise HTTPException(404, "Post not found")
    return p


@router.post("/posts/{pid}/archive")
def archive(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import section_on; section_on(db, u, "postArchive")      # only new archiving: the list and unarchive stay, nothing is trapped
    p = _mine(db, pid, u)
    if p.publish_at == ARCHIVED: return {"ok": True, "archived": True}
    if p.publish_at is not None: raise HTTPException(409, "This post is scheduled — cancel or publish it first")
    p.publish_at = ARCHIVED; audit(db, u.handle, "post.archive", p.id); db.commit()
    return {"ok": True, "archived": True}


@router.post("/posts/{pid}/unarchive")
def unarchive(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = _mine(db, pid, u)
    if p.publish_at != ARCHIVED: raise HTTPException(409, "This post isn't archived")
    from . import safety_words
    p.publish_at = None; safety_words.post(db, u, p); audit(db, u.handle, "post.unarchive", p.id); db.commit()  # keeps its original date
    return {"ok": True, "archived": False}


@router.get("/me/archive")
def my_archive(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .serial import posts_json
    rows = db.scalars(select(M.Post).where(M.Post.author_id == u.id, M.Post.hidden == False, M.Post.publish_at == ARCHIVED)  # noqa: E712
                      .order_by(M.Post.at.desc()).limit(200)).all()
    return posts_json(db, rows, u)
