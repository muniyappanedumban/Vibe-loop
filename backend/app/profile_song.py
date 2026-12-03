"""Audit A/P4: a song on a person's Glow profile, from the sound library or their own recording. Visitors press play; it never starts by itself.
  GET/PUT /me/profile-song {sound}      features.profileSong is OFF. Kept in User.profile["song"] (a sound id); GET /users/{id}/posts carries the sound.
Asked again at every visit: a sound that staff hid, or whose rights ended, is no longer played."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .security import current_user

BASE["features"].setdefault("profileSong", False)
router = APIRouter(tags=["profile"])


class SongIn(BaseModel):
    sound: str | None = Field(default=None, max_length=40)


def _on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return feature(db, u, "profileSong") is True and bool(feature(db, u, "sounds"))


def _sound(db: Session, of: M.User, sid: str | None) -> dict | None:
    if not sid: return None
    from .models_sounds import Sound
    from .routes_sounds import rights_ok
    s = db.scalar(select(Sound).where(Sound.id == sid, Sound.status == "active", rights_ok(db), or_(Sound.source == "library", Sound.created_by == of.id)))
    return s and {"id": s.id, "title": s.title, "artist": s.artist, "url": s.url, "durationSec": s.duration_sec}


def shown(db: Session, viewer: M.User, of: M.User) -> dict | None:
    sid = (of.profile or {}).get("song")
    return _sound(db, of, sid) if sid and _on(db, viewer) else None


@router.get("/me/profile-song")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u): raise HTTPException(404, "Not available")
    return {"song": shown(db, u, u)}


@router.put("/me/profile-song")
def save(b: SongIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u): raise HTTPException(404, "Not available")
    if b.sound and not _sound(db, u, b.sound): raise HTTPException(400, "That sound isn't available")
    from .private_account import fresh; fresh(db, u)
    p = {k: v for k, v in (u.profile or {}).items() if k != "song"}
    u.profile = {**p, "song": b.sound} if b.sound else p; db.commit()
    return {"song": shown(db, u, u)}
