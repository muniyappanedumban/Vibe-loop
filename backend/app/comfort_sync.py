"""Curated P19: a person's accessibility choices can follow them to a new phone. Opt-in, and OFF until the admin turns features.comfortSync on.

Kept in User.settings["_comfort"]: "_" names are server-only, so an old app's echo can't bring back a copy that was deleted, and no other route returns it
(the person's own data export does). It can say something about a person's health: never read it for ads, ranking or analytics, and never log it.
GET /me/comfort → {saved}; PUT keeps a copy; DELETE removes it. GET and DELETE answer while the switch is off too: a copy can always be seen and removed."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from . import models as M
from .security import current_user

router = APIRouter()
BASE["features"].setdefault("comfortSync", False)
Move = Literal["on", "reduced", "off"]


class Motion(BaseModel): social: Move = "on"; chat: Move = "on"
class Choices(BaseModel): text: Literal["s", "m", "l", "xl"] = "m"; contrast: bool = False; plain: bool = False; buzz: Literal["off", "light", "strong"] = "off"; motion: Motion = Motion(); still: bool | None = None      # still: pictures that move wait for a tap
class SaveIn(BaseModel): choices: Choices; turnOn: bool = False


def need(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "comfortSync"): raise HTTPException(403, "Not enabled")


def saved(u: M.User) -> dict | None:
    try: return Choices.model_validate((u.settings or {}).get("_comfort")).model_dump(exclude_none=True)
    except ValueError: return None      # nothing kept, or not readable


@router.get("/me/comfort")
def get_mine(u: M.User = Depends(current_user)): return {"saved": saved(u)}


@router.put("/me/comfort")
def put_mine(b: SaveIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """turnOn: the person switched it on. Without it only an existing copy changes: another phone must not bring back one they removed."""
    need(db, u)
    from .private_account import fresh_settings; fresh_settings(db, u)
    if not b.turnOn and "_comfort" not in (u.settings or {}): db.rollback(); return {"saved": None}
    u.settings = {**(u.settings or {}), "_comfort": b.choices.model_dump(exclude_none=True)}; db.commit(); return {"saved": saved(u)}


@router.delete("/me/comfort")
def delete_mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .private_account import fresh_settings; fresh_settings(db, u)
    u.settings = {k: v for k, v in (u.settings or {}).items() if k != "_comfort"}; db.commit(); return {"saved": None}
