"""A delivery person's own rules (newest package, page partner.tsx, tab "My rules"; owner 27 Dec): a rest line, quiet hours, the languages they speak.
features.driverRules under shopDrivers, OFF. No table: one KV row ("driverrules", user id) = {"rest": minutes | null, "quiet": ["HH:MM", "HH:MM"] | null, "speaks": [...]}.
In the quiet hours (IST, the window may cross midnight) no job is offered to the person (shop_drivers.jobs); the rest line is the app's reminder, nothing is forced;
the languages stand on the buyer's tracking page while the job moves. "Only women may book me" is NOT built: nobody is asked their sex, and that needs the owner's word.
  GET  /me/driver/rules                 the rules and the language list
  PUT  /me/driver/rules {rest, quiet, speaks}
"""
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M, shop_drivers as S
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .home_services import LANGS
from .kvutil import kv_lock
from .models_shop_drivers import ShopDriver
from .ratelimit import write_limit
from .security import current_user

PART, NS = "driverRules", "driverrules"
BASE["features"].setdefault(PART, False); META.setdefault(PART, ("glow", "vibeloop5", "normal", ["shopDrivers"]))
router = APIRouter(tags=["shop-drivers"])

class RulesIn(BaseModel):
    rest: int | None = Field(None, ge=30, le=180)
    quiet: list[str] | None = Field(None, min_length=2, max_length=2)
    speaks: list[str] = Field(default_factory=list, max_length=5)

def on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return S.on(db, u) and feature(db, u, "driverRules") is True      # the literal: test_switches_closed reads it

def rules(db: Session, uid: str) -> dict:
    r = db.get(M.KV, (NS, uid)); v = (r.value if r else None) or {}
    return {"rest": v.get("rest"), "quiet": v.get("quiet"), "speaks": v.get("speaks") or []}

def quiet_now(db: Session, u: M.User) -> bool:
    """Inside the person's quiet hours while the switch is on: nothing is offered. A running job goes on."""
    if not on(db, u): return False
    q = rules(db, u.id)["quiet"]
    if not q: return False
    now = datetime.now(S.IST).strftime("%H:%M"); a, z = q
    return (a <= now < z) if a < z else (now >= a or now < z)

def spoken(db: Session, u: M.User, uid: str) -> list[str] | None:
    """The buyer's page: the languages of the person who carries the order, while the switch is on for the buyer too; None when off."""
    return rules(db, uid)["speaks"] if on(db, u) else None

def _me(db: Session, u: M.User) -> ShopDriver:
    d = db.get(ShopDriver, u.id)
    if not on(db, u) or not d: raise HTTPException(404, "Not found")
    return d

@router.get("/me/driver/rules")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _me(db, u); return {**rules(db, u.id), "languages": list(LANGS)}

@router.put("/me/driver/rules")
def put(b: RulesIn, u: M.User = Depends(write_limit("shop_place")), db: Session = Depends(get_db)):
    _me(db, u)
    if b.quiet is not None:
        for x in b.quiet:
            try: datetime.strptime(x, "%H:%M")
            except ValueError: raise HTTPException(422, "Quiet hours are two times like 22:00 and 06:00")
        if b.quiet[0] == b.quiet[1]: raise HTTPException(422, "Quiet hours need a start and an end")
    if any(s not in LANGS for s in b.speaks): raise HTTPException(422, "Pick the languages from the list")
    r = kv_lock(db, NS, u.id); r.value = {"rest": b.rest, "quiet": b.quiet, "speaks": list(dict.fromkeys(b.speaks))}; db.commit()
    return rules(db, u.id)
