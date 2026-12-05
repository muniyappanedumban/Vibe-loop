"""R171 (tab vibeloop7) Flicks "Use as template" (features.flicksTemplate, OFF).
  GET /posts/{pid}/template   the recipe of a video Drop someone may see: its sound (from the Sound Library), the author's
                              speed and lens. Nothing else of the video is handed over. Same rules as Pairclips (routes_duet):
                              the author must allow remixes of it, and nothing comes from an author under 18."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .security import current_user

BASE["features"].setdefault("flicksTemplate", False); META["flicksTemplate"] = ("glow", "vibeloop7", "normal", [])
BASE["features"].setdefault("flicksMoreSheet", False); META["flicksMoreSheet"] = ("glow", "vibeloop7", "normal", [])     # app only
BASE["features"].setdefault("glowProfileTabs", False); META["glowProfileTabs"] = ("glow", "vibeloop7", "normal", [])     # app only
router = APIRouter(tags=["flicks"])


@router.get("/posts/{pid}/template")
def template(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "flicksTemplate"): raise HTTPException(404, "Not available")
    from .routes_duet import _original, author_allows
    p, author = _original(db, pid[:40], u)
    if author.id != u.id and not author_allows(db, author, p): raise HTTPException(403, f"{author.name} doesn't allow remixes of this video")
    sound = None
    if p.sound:
        from .models_sounds import Sound
        s = db.get(Sound, p.sound)
        if s and s.status == "active":
            sound = {"id": s.id, "title": s.title, "artist": s.artist, "url": s.url, "durationSec": s.duration_sec}
    e = p.edit if isinstance(p.edit, dict) else {}
    sp = e.get("speed"); speed = sp if isinstance(sp, (int, float)) and 0.25 <= sp <= 4 else 1
    return {"of": p.id, "sound": sound, "speed": speed, "lens": p.lens or "none"}
