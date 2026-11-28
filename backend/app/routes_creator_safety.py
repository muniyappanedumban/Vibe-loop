"""CAT10K M099 Creator safety (vibeloop4): settings a creator controls for their own Glow audience, each behind its catalogue
switch (catalog10k.require_on), so staff can turn any of them off per app without a second flag system.

  GET/PUT /me/creator-safety   {mentionsFrom: everyone|followers|nobody, slowModeSec: 0–3600, commentGuard, guardWords[]}
    · mentionsFrom (M099.A02)  — who can @mention you; enforced in social_notify.mentions
    · slowModeSec (M099.A08)   — minimum gap between one person's comments on your Drops; enforced in POST /posts/{pid}/comments
    · commentGuard/guardWords (M099.A01) — the existing hold-for-review word filter, now editable here too
  GET /me/safety-digest        (M099.A10) last 7 days: comments held for review, accounts you blocked / restricted, reports you filed
  GET /safety/tips             (M099.A09) in-app safety tips (admin-editable via the user-app setting safety.tips)
Stored in User.social.privacy (same place the comment guard already lives) — no new table.
"""
import time
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user
from . import catalog10k as K

router = APIRouter()
ITEM = {"mentions": K.item_id(99, 2, 2), "slow": K.item_id(99, 8, 2), "filter": K.item_id(99, 1, 2), "tips": K.item_id(99, 9, 1), "digest": K.item_id(99, 10, 2)}
DEFAULT_TIPS = [
    {"title": "Keep your comments calm", "body": "Turn on the word filter so comments with words you choose wait for your review."},
    {"title": "Slow down a pile-on", "body": "Slow mode limits how often one person can comment on your Drops."},
    {"title": "Choose who can mention you", "body": "Limit @mentions to people you follow, or turn them off."},
    {"title": "Block or restrict quietly", "body": "Restrict hides someone's activity from you without telling them; block stops all contact."},
    {"title": "Report, don't reply", "body": "Report harassment from the post menu — our team reviews it, and the reporter stays private."},
]


def prefs(u: M.User) -> dict:
    p = ((u.social or {}).get("privacy") or {})
    return {"mentionsFrom": p.get("mentionsFrom", "everyone"), "slowModeSec": int(p.get("slowModeSec", 0) or 0),
            "commentGuard": bool(p.get("commentGuard", True)), "guardWords": list(p.get("guardWords", ["spam"]))}

def _on(db: Session, key: str) -> bool:
    return K.enabled(K.state(db), ITEM[key], "glow")


# ---------- hooks used by existing code ----------
def mention_allowed(db: Session, target: M.User, actor: M.User) -> bool:
    if not _on(db, "mentions"): return True
    mode = prefs(target)["mentionsFrom"]
    if mode == "nobody": return False
    if mode == "followers": return db.get(M.Edge, (target.id, "follow", actor.id)) is not None   # people the creator follows
    return True

def check_slow_mode(db: Session, post: M.Post, u: M.User):
    if post.author_id == u.id or not _on(db, "slow"): return
    author = db.get(M.User, post.author_id); gap = prefs(author)["slowModeSec"] if author else 0
    if not gap: return
    last = db.scalar(select(func.max(M.Comment.at)).where(M.Comment.post_id == post.id, M.Comment.by == u.id))
    if last and M.now_ms() - last < gap * 1000:
        wait = int((gap * 1000 - (M.now_ms() - last)) / 1000) + 1
        raise HTTPException(429, f"Slow mode is on — you can comment again in {wait}s", headers={"Retry-After": str(wait)})


# ---------- API ----------
class SafetyIn(BaseModel):
    mentionsFrom: Literal["everyone", "followers", "nobody"] | None = None
    slowModeSec: int | None = Field(default=None, ge=0, le=3600)
    commentGuard: bool | None = None
    guardWords: list[str] | None = Field(default=None, max_length=100)

@router.get("/me/creator-safety")
def get_safety(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return {**prefs(u), "available": {k: _on(db, k) for k in ITEM}}

@router.put("/me/creator-safety")
def put_safety(b: SafetyIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if b.mentionsFrom is not None: K.require_on(db, ITEM["mentions"], "glow")
    if b.slowModeSec is not None: K.require_on(db, ITEM["slow"], "glow")
    if b.commentGuard is not None or b.guardWords is not None: K.require_on(db, ITEM["filter"], "glow")
    priv = dict(((u.social or {}).get("privacy") or {}))
    for k, v in b.model_dump(exclude_none=True).items():
        if k == "guardWords": v = sorted({w.strip().lower()[:40] for w in v if w.strip()})
        priv[k] = v
    u.social = {**(u.social or {}), "privacy": priv}
    from .security import audit
    audit(db, u.handle, "creator_safety.save", ",".join(b.model_dump(exclude_none=True))); db.commit()
    return get_safety(u, db)

@router.get("/me/safety-digest")
def digest(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    K.require_on(db, ITEM["digest"], "glow")
    since = M.now_ms() - 7 * 86_400_000
    held = db.scalar(select(func.count()).select_from(M.Comment).join(M.Post, M.Post.id == M.Comment.post_id)
                     .where(M.Post.author_id == u.id, M.Comment.held == True, M.Comment.at > since)) or 0  # noqa: E712
    edges = dict(db.execute(select(M.Edge.kind, func.count()).where(M.Edge.user_id == u.id, M.Edge.kind.in_(("block", "restrict"))).group_by(M.Edge.kind)).all())
    reports = 0
    if hasattr(M, "Report"):
        cols = M.Report.__table__.c
        if "reporter_id" in cols and "at" in cols:
            reports = db.scalar(select(func.count()).select_from(M.Report).where(cols.reporter_id == u.id, cols.at > since)) or 0
    return {"days": 7, "commentsHeldForReview": held, "blocked": edges.get("block", 0), "restricted": edges.get("restrict", 0), "reportsFiled": reports,
            "settings": prefs(u)}

@router.get("/safety/tips")
def tips(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    K.require_on(db, ITEM["tips"], "glow")
    from .user_app import setting
    try: custom = setting(db, "safety.tips")
    except Exception: custom = None
    return {"items": custom if isinstance(custom, list) and custom else DEFAULT_TIPS}
