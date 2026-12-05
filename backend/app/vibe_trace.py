"""R167-07 VibeTrace (tab vibeloop7): one private timeline of one's own moments, read from what is already kept: own Drops (also archived and
scheduled ones, routes_archive), own Echoes (routes_social2) and own Time Capsules (routes_addons; a sealed one shows only its title and date).
Own eyes only: there is no route to anybody else's trace. No new storage, so nothing new to erase or export (the sources are in both already).
features.vibeTrace (admin, strict OFF, targeting) and the person's own off (feature_center.may) on every call."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import current_user

router = APIRouter(tags=["vibeTrace"])
KEY = "vibeTrace"


@router.get("/me/vibe-trace")
def trace(before: int | None = Query(None, ge=0), limit: int = Query(30, ge=1, le=100), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .feature_center import may
    if not may(db, u, KEY): raise HTTPException(404, "Not available")
    from .routes_archive import ARCHIVED
    end = before if before is not None else M.now_ms() + 1; now = M.now_ms()
    posts = db.scalars(select(M.Post).where(M.Post.author_id == u.id, M.Post.hidden == False, M.Post.at < end).order_by(M.Post.at.desc()).limit(limit))  # noqa: E712
    echoes = db.scalars(select(M.Echo).where(M.Echo.by == u.id, M.Echo.at < end).order_by(M.Echo.at.desc()).limit(limit))
    caps = db.scalars(select(M.Capsule).where(M.Capsule.owner_id == u.id, M.Capsule.at < end).order_by(M.Capsule.at.desc()).limit(limit))
    items = [{"kind": "drop", "id": p.id, "at": p.at, "text": (p.text or "")[:140], "archived": p.publish_at == ARCHIVED} for p in posts]
    items += [{"kind": "echo", "id": e.id, "at": e.at, "postId": e.post_id, "durationSec": e.duration_sec} for e in echoes]
    items += [{"kind": "capsule", "id": c.id, "at": c.at, "text": c.title, "unlockAt": c.unlock_at, "sealed": c.unlock_at > now} for c in caps]
    items = sorted(items, key=lambda x: (-x["at"], x["id"]))[:limit]
    return {"items": items, "next": items[-1]["at"] if len(items) == limit else None}
