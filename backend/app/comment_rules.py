"""R114 port of the creator safety settings (20dd2c577): who can mention me, and slow mode on my Drops. features.commentRules, OFF.

  GET/PUT /me/comment-rules {mentionsFrom: everyone|following|nobody, slowSec: 0|10|30|60|300|900, tagsFrom: everyone|following|nobody}

mentionsFrom: an @mention from anybody else stays as text, without a notice. `following` = people I follow.
tagsFrom: who may ask to tag me on their photo (photo_tags.py); I still approve each tag. Tags already there stay. Left out of a PUT: kept.
slowSec: the least time between two comments of one person on my Drops (my own aren't limited). Two sent in the same instant can both pass.
While the switch is OFF neither applies, and a person can still go back to the defaults."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import current_user

router = APIRouter(tags=["people"])
NS, DEFAULT = "comment_rules", {"mentionsFrom": "everyone", "slowSec": 0, "tagsFrom": "everyone"}

def _on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return feature(db, u, "commentRules")

def rules(db: Session, uid: str) -> dict:
    r = db.get(M.KV, (NS, uid)); return {**DEFAULT, **(r.value if r else {})}

def may_mention(db: Session, target: M.User, actor: M.User) -> bool: return _lets(db, target, actor, "mentionsFrom")
def may_tag(db: Session, target: M.User, actor: M.User) -> bool: return _lets(db, target, actor, "tagsFrom")

def _lets(db: Session, target: M.User, actor: M.User, key: str) -> bool:
    if not _on(db, target): return True
    who = rules(db, target.id)[key]
    return who == "everyone" or who == "following" and db.get(M.Edge, (target.id, "follow", actor.id)) is not None

def slow(db: Session, p: M.Post, u: M.User) -> None:
    if p.author_id == u.id or not (gap := rules(db, p.author_id)["slowSec"]) or not _on(db, db.get(M.User, p.author_id)): return
    last = db.scalar(select(func.max(M.Comment.at)).join(M.Post, M.Post.id == M.Comment.post_id).where(M.Post.author_id == p.author_id, M.Comment.by == u.id))
    if last and (left := last + gap * 1000 - M.now_ms()) > 0:
        s = left // 1000 + 1; raise HTTPException(429, f"Slow mode is on. You can comment again in {s} s", headers={"Retry-After": str(s)})

class RulesIn(BaseModel):
    mentionsFrom: Literal["everyone", "following", "nobody"] = "everyone"
    slowSec: Literal[0, 10, 30, 60, 300, 900] = 0
    tagsFrom: Literal["everyone", "following", "nobody"] | None = None      # None (an app from before it): what I chose stays

@router.get("/me/comment-rules")
def get_rules(u: M.User = Depends(current_user), db: Session = Depends(get_db)): return {**rules(db, u.id), "on": _on(db, u)}

@router.put("/me/comment-rules")
def put_rules(b: RulesIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    v = b.model_dump(); v["tagsFrom"] = b.tagsFrom or rules(db, u.id)["tagsFrom"]
    if v != DEFAULT:
        if not _on(db, u): raise HTTPException(503, "Comment rules aren't available right now")
        db.merge(M.KV(ns=NS, key=u.id, value=v))
    elif r := db.get(M.KV, (NS, u.id)): db.delete(r)
    db.commit(); return {**v, "on": _on(db, u)}
