"""A delivery person's own rules (newest package, page partner.tsx, tab "My rules"; owner 27 Dec): a rest line, quiet hours, the languages they speak.
features.driverRules under shopDrivers, OFF. No table: one KV row ("driverrules", user id) = {"rest": minutes | null, "quiet": ["HH:MM", "HH:MM"] | null, "speaks": [...]}.
In the quiet hours (IST, the window may cross midnight) no job is offered to the person (shop_drivers.jobs); the rest line is the app's reminder, nothing is forced;
the languages stand on the buyer's tracking page while the job moves.
"Only women may book me" (owner 28 Dec, relayed by vibeloop1; features.driverWomenOnly under driverRules, OFF): the person switches it on; then only orders of buyers who
said in their profile that they are a woman are offered to them. The saying is optional, never asked at sign-up, cleared at will, kept as profile["declared"]; nobody else sees it.
  GET  /me/driver/rules                 the rules and the language list
  PUT  /me/driver/rules {rest, quiet, speaks, womenOnly}
  GET  /me/declared                     PUT /me/declared {declared: woman | man | null}      the buyer's optional word
"""
from datetime import datetime
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M, shop_admin as SA, shop_drivers as S
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .home_services import LANGS
from .kvutil import kv_lock
from .models_shop_drivers import ShopDriver
from .ratelimit import write_limit
from .security import audit, current_user

PART, NS, WOMEN = "driverRules", "driverrules", "driverWomenOnly"
BASE["features"].setdefault(PART, False); META.setdefault(PART, ("glow", "vibeloop5", "normal", ["shopDrivers"]))
BASE["features"].setdefault(WOMEN, False); META.setdefault(WOMEN, ("glow", "vibeloop5", "normal", [PART]))
SAID = ("woman", "man")
SA.PARTS.setdefault(PART, ("A delivery person's own rules", "A rest line, quiet hours in which no job is offered, and the languages they speak, shown to the buyer while the order moves.", "Who sells"))
SA.PARTS.setdefault(WOMEN, ("Only women may book me", "A delivery person can take only the orders of buyers who said in their profile that they are a woman. Saying it is optional and never asked at sign-up.", "Who sells"))
router = APIRouter(tags=["shop-drivers"])

class RulesIn(BaseModel):
    rest: int | None = Field(None, ge=30, le=180)
    quiet: list[str] | None = Field(None, min_length=2, max_length=2)
    speaks: list[str] = Field(default_factory=list, max_length=5)
    womenOnly: bool = False

class DeclaredIn(BaseModel): declared: Literal["woman", "man"] | None = None

def on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return S.on(db, u) and feature(db, u, "driverRules") is True      # the literal: test_switches_closed reads it

def women_on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return on(db, u) and feature(db, u, "driverWomenOnly") is True

def rules(db: Session, uid: str) -> dict:
    r = db.get(M.KV, (NS, uid)); v = (r.value if r else None) or {}
    return {"rest": v.get("rest"), "quiet": v.get("quiet"), "speaks": v.get("speaks") or [], "womenOnly": v.get("womenOnly") is True}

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

def takes(db: Session, u: M.User, buyer_id: str | None) -> bool:
    """The person's own rule against one order: False when they take only women's orders and this buyer has not said they are a woman (or there is no buyer)."""
    if not women_on(db, u) or not rules(db, u.id)["womenOnly"]: return True
    b = db.get(M.User, buyer_id) if buyer_id else None
    return bool(b) and (b.profile or {}).get("declared") == "woman"

@router.get("/me/declared")
def declared(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not women_on(db, u): raise HTTPException(404, "Not found")
    return {"declared": (u.profile or {}).get("declared")}

@router.put("/me/declared")
def declare(b: DeclaredIn, u: M.User = Depends(write_limit("shop_place")), db: Session = Depends(get_db)):
    """Optional, the person's own word, cleared with null. Only the rule above reads it."""
    if not women_on(db, u): raise HTTPException(404, "Not found")
    from .private_account import fresh
    fresh(db, u)      # u.profile is one JSON written whole: the row is this transaction's and read anew first
    p = {k: v for k, v in (u.profile or {}).items() if k != "declared"}; u.profile = {**p, "declared": b.declared} if b.declared else p
    audit(db, u.handle, "me.declared", "set" if b.declared else "cleared"); db.commit(); return {"declared": b.declared}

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
    r = kv_lock(db, NS, u.id); r.value = {"rest": b.rest, "quiet": b.quiet, "speaks": list(dict.fromkeys(b.speaks)), "womenOnly": b.womenOnly and women_on(db, u)}; db.commit()
    return rules(db, u.id)
