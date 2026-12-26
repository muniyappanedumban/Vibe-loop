"""R171 (tab vibeloop7) Flicks "Use as template" (features.flicksTemplate, OFF).
  GET /posts/{pid}/template   a Studio preset {sound?: {id}, speed?, look?: {lensId?}} of a video Drop someone may see; fields
                              that are unknown or empty are left out. Nothing else of the video is handed over. Same rules as Pairclips (routes_duet):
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
SPEEDS = (0.5, 0.75, 1, 1.25, 1.5, 2)   # preset shape agreed with bg vibeloop7: {sound?: {id}, speed?, look?: {lensId?, filterId?, params?}}, never null


@router.get("/posts/{pid}/template")
def template(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "flicksTemplate"): raise HTTPException(404, "Not available")
    from .routes_duet import _original, author_allows
    p, author = _original(db, pid[:40], u)
    if author.id != u.id and not author_allows(db, author, p): raise HTTPException(403, f"{author.name} doesn't allow remixes of this video")
    out: dict = {}
    if p.sound:
        from .models_sounds import Sound
        s = db.get(Sound, p.sound)
        if s and s.status == "active": out["sound"] = {"id": s.id}
    e = p.edit if isinstance(p.edit, dict) else {}
    if (sp := e.get("speed")) in SPEEDS and not isinstance(sp, bool): out["speed"] = sp
    from .v2common import LENS_KEYS
    from .filter_catalog import is_look
    if p.lens and (p.lens in LENS_KEYS or is_look(p.lens)): out["look"] = {"lensId": p.lens}   # no GET /filters on this base: filterId is left out; no numeric params are kept
    if feature(db, u, "flicksCuts") is True and (cuts := __import__("app.social_more", fromlist=["x"]).cuts_of(db, p)): out["cuts"] = cuts      # how long each shot is (social_more)
    return out
