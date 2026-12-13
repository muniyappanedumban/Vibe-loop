"""R167-10 VibeArchive (tab vibeloop7): one place for what a person keeps, read from what exists: Save Stack collections (routes_micro.col_json,
own and shared with them, members see only Drops they may see), saved Drops (Edge "save", as glow_library: feed.viewable_posts) and own
archived Drops (routes_archive). No new storage and no second list: adding, removing and sharing stay in those modules.
Starred Hush messages are NOT gathered here (Glow and Hush stay apart; Saved's features.savedHub already shows them in the app): owner decision.
features.vibeArchive (admin, strict OFF, targeting) and the person's own off (feature_center.may) on every call."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import current_user

router = APIRouter(tags=["vibeArchive"])
KEY = "vibeArchive"


@router.get("/me/vibe-archive")
def archive(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .feature_center import may
    if not may(db, u, KEY): raise HTTPException(404, "Not available")
    from .glow_library import _visible
    from .routes_archive import ARCHIVED
    from .routes_micro import collections
    from .serial import post_label
    saved = [e.target for e in db.scalars(select(M.Edge).where(M.Edge.user_id == u.id, M.Edge.kind == "save").order_by(M.Edge.at.desc()).limit(200))]
    ok = _visible(db, u, saved)
    arch = list(db.scalars(select(M.Post).where(M.Post.author_id == u.id, M.Post.publish_at == ARCHIVED, M.Post.hidden == False).order_by(M.Post.at.desc()).limit(200)))  # noqa: E712
    return {"collections": collections(u, db), "saved": [i for i in saved if i in ok], "archived": [p.id for p in arch],
            "archivedItems": [{"id": p.id, "text": post_label(p, 80), "kind": p.kind, "at": p.at} for p in arch]}
