"""Audit A/L2: at the end of a video Drop the viewer picks what happens next: up to 3 choices, each opening another video Drop of the same author.
  GET/PUT /posts/{pid}/next      features.whatNext is OFF. Kept in Post.edit["next"], so it goes with the Drop; apps get only "there is one" in a feed.
Who may see a choice is asked again for every viewer: a Drop that was removed or made private is left out."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .security import audit, current_user

BASE["features"].setdefault("whatNext", False)
router = APIRouter(tags=["glow"])


class Choice(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    label: str = Field(min_length=1, max_length=40)
    post: str = Field(min_length=1, max_length=40)


class Choices(BaseModel):
    items: list[Choice] = Field(max_length=3)


def _on(db: Session, u: M.User):
    from .realtime import feature
    if feature(db, u, "whatNext") is not True: raise HTTPException(404, "Not available")


def _out(db: Session, p: M.Post, u: M.User) -> dict:
    from .routes_feed import viewable_posts
    items = (p.edit or {}).get("next") or []; ok = viewable_posts(db, [c["post"] for c in items], u)
    return {"mine": p.author_id == u.id, "video": p.media_kind == "video", "items": [c for c in items if c["post"] in ok]}


@router.get("/posts/{pid}/next")
def get_next(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_feed import viewable_post
    _on(db, u); return _out(db, viewable_post(db, pid[:40], u), u)


@router.put("/posts/{pid}/next")
def set_next(pid: str, b: Choices, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    p = db.scalar(select(M.Post).where(M.Post.id == pid[:40]).with_for_update().execution_options(populate_existing=True))   # a render may be writing the same column
    if not p or p.author_id != u.id or p.hidden: raise HTTPException(404, "Post not found")
    if p.media_kind != "video": raise HTTPException(400, "Only a video can have choices")
    ids = {c.post for c in b.items}
    if len(ids) != len(b.items) or p.id in ids: raise HTTPException(400, "Pick a different video for each choice")
    if ids:
        ok = set(db.scalars(select(M.Post.id).where(M.Post.id.in_(ids), M.Post.author_id == u.id, M.Post.hidden.is_(False), M.Post.publish_at.is_(None), M.Post.media_kind == "video")))
        if ok != ids: raise HTTPException(400, "Choices must be your own published videos")
        from .routes_trust import assert_not_restricted; assert_not_restricted(u)
        from .safety_rules import check; check(db, u, "flicks", " ".join(c.label for c in b.items), [], "post")
    e = {k: v for k, v in (p.edit or {}).items() if k != "next"}
    p.edit = {**e, "next": [c.model_dump() for c in b.items]} if b.items else (e or None)
    audit(db, u.handle, "post.next", f"{p.id} {len(b.items)}"); db.commit()
    return _out(db, p, u)
