"""R72 slice 3 (vibeloop7): repost a Drop, ONLY WHEN ITS AUTHOR ALLOWS IT (owner decision via the coordinator). features.reposts, OFF.

  PUT  /posts/{pid}/reposts {allow}      the author allows or stops reposts of one Drop (canvas.allowReposts)
  GET/PUT /me/reposts-default {allow}    the author's default for Drops without their own choice (settings.repostsDefault); OFF by default
  POST /posts/{pid}/repost {text?}       a new Drop of the reposter's: canvas.repostOf = the original's id
  GET  /posts/{pid}/repost-of            the original Drop's card for a repost, credited to its author; 404 once it can't be shown
The original is checked every time it is shown, not copied: deleting it, hiding it, making it or the account private, the author
switching reposts off, or a block either way takes it out of every repost at once. A repost of a repost points at the original.
No new storage: the Drop's own canvas JSON and the author's settings (both go with their account already)."""
from fastapi import APIRouter, Depends, HTTPException, Body
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user
from .ratelimit import write_limit

router = APIRouter()


def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "reposts"): raise HTTPException(403, "Reposts are turned off")


def account_default(a: M.User | None) -> bool:
    return isinstance(a and a.settings, dict) and a.settings.get("repostsDefault") is True


def allowed(db: Session, p: M.Post) -> bool:
    c = p.canvas if isinstance(p.canvas, dict) else {}
    if "allowReposts" in c: return c["allowReposts"] is True
    return account_default(db.get(M.User, p.author_id))


def showable(db: Session, p: M.Post | None, viewer: M.User) -> bool:
    """The original may be shown inside a repost to this viewer right now."""
    from .private_account import is_private
    from .leaving import blocked_between, gone_for
    from .routes_feed import can_see
    if not p or p.hidden or p.publish_at or p.audience != "public" or not allowed(db, p): return False
    from .adult import is_minor
    a = db.get(M.User, p.author_id)
    if not a or gone_for(viewer, a) or is_private(a) or is_minor(a): return False      # never a minor's Drop
    if a.id != viewer.id and blocked_between(db, viewer.id, a.id): return False
    return can_see(db, p, viewer)


@router.put("/posts/{pid}/reposts")
def set_allow(pid: str, allow: bool = Body(..., embed=True), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    p = db.get(M.Post, pid[:40])
    if not p or p.hidden or p.author_id != u.id: raise HTTPException(404, "Post not found")
    p.canvas = {**(p.canvas or {}), "allowReposts": bool(allow)}; db.commit(); return {"allow": allow}


@router.get("/me/reposts-default")
def get_default(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); return {"allow": account_default(u)}


@router.put("/me/reposts-default")
def put_default(allow: bool = Body(..., embed=True), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .private_account import fresh_settings
    u = fresh_settings(db, u); u.settings = {**(u.settings or {}), "repostsDefault": bool(allow)}; db.commit(); return {"allow": bool(allow)}


class RepostIn(BaseModel): text: str = Field(default="", max_length=2200)


@router.post("/posts/{pid}/repost")
def repost(pid: str, b: RepostIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .v2common import publishing_open; publishing_open(db)
    _on(db, u)
    from .routes_feed import viewable_post
    o = viewable_post(db, pid[:40], u)
    root = (o.canvas or {}).get("repostOf") if isinstance(o.canvas, dict) else None
    if root: o = viewable_post(db, str(root), u)
    if o.author_id == u.id: raise HTTPException(400, "That's your own Drop")
    if not showable(db, o, u): raise HTTPException(403, "Its author doesn't allow reposts")
    from .main import PostIn, create_post
    from .serial import post_json
    pin = PostIn(kind="thought", text=b.text.strip(), interest=o.interest or "Life", audience="public"); pin._content = True
    out = create_post(pin, u, db)
    p = db.get(M.Post, out["id"]); p.canvas = {**(p.canvas or {}), "repostOf": o.id}
    db.commit(); return post_json(db, p, u)


@router.get("/posts/{pid}/repost-of")
def repost_of(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .routes_feed import viewable_post
    from .serial import post_json
    r = viewable_post(db, pid[:40], u); oid = (r.canvas or {}).get("repostOf") if isinstance(r.canvas, dict) else None
    o = db.get(M.Post, str(oid)) if oid else None
    if not showable(db, o, u): raise HTTPException(404, "The original Drop isn't available")
    a = db.get(M.User, o.author_id)
    return {"post": post_json(db, o, u), "author": {"id": a.id, "handle": a.handle, "name": a.name}}


@router.get("/posts/{pid}/repost-info")
def repost_info(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What the app may offer this viewer for a Drop: canRepost is false for their own Drop, reposts off, a minor author or a block."""
    _on(db, u)
    from .routes_feed import viewable_post
    p = viewable_post(db, pid[:40], u)
    root = (p.canvas or {}).get("repostOf") if isinstance(p.canvas, dict) else None
    o = db.get(M.Post, str(root)) if root else p
    return {"canRepost": bool(o) and o.author_id != u.id and showable(db, o, u), "allow": allowed(db, p) if p.author_id == u.id else None}
