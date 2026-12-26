"""Audit A/P2: the look a person gives their own Glow profile: colours, name font, and how the Drops are laid out. Visitors see it too.
  GET/PUT /me/profile-theme      features.profileThemes is OFF: nothing is shown or changed. Kept in User.profile["theme"]; GET /users/{id}/posts carries it.
Fixed choices only, so no profile can be made unreadable."""
from typing import Annotated, Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .photo_colours import FORM, may, pair_ok
from .security import current_user

BASE["features"].setdefault("profileThemes", False)
router = APIRouter(tags=["profile"])


class Theme(BaseModel):
    colour: Literal["", "sunset", "ocean", "forest", "berry", "night", "gold"] | Annotated[str, Field(pattern=rf"^{FORM}$")] = ""      # or two colours of the person's own photo (photoColours, OFF)
    font: Literal["", "serif", "mono"] = ""
    layout: Literal["", "grid", "list", "mosaic"] = ""
    frame: Literal["", "circle", "soft", "square"] = ""   # M14 the shape of the profile photo's frame


def on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return feature(db, u, "profileThemes") is True


def shown(db: Session, viewer: M.User, of: M.User) -> dict | None:
    t = (of.profile or {}).get("theme")
    if t and str(t.get("colour") or "").startswith("photo:") and not may(db, viewer, "profile"): t = {**t, "colour": ""}
    return t if t and on(db, viewer) else None


@router.get("/me/profile-theme")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not on(db, u): raise HTTPException(404, "Not available")
    return (u.profile or {}).get("theme") or Theme().model_dump()


@router.put("/me/profile-theme")
def save(b: Theme, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not on(db, u): raise HTTPException(404, "Not available")
    from .private_account import fresh; fresh(db, u)
    if b.colour.startswith("photo:") and b.colour != ((u.profile or {}).get("theme") or {}).get("colour") and not pair_ok(db, u, b.colour, "profile"): raise HTTPException(403, "Not available")
    u.profile = {**(u.profile or {}), "theme": b.model_dump()}; db.commit()
    return b.model_dump()
