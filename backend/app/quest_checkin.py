"""R167.11 VibeQuest, places side (bg vibeloop8): "I'm at this place now", for missions (tab vibeloop4's app/vibequest.py reads checked_in()).
features.vibeQuest (registered in vibequest.py, OFF) AND the person's own choice (feature_center.may) AND the place gate (location_gate.allowed: staging
test accounts only until the owner opens places). Under-18s never check in (location_gate already asks is_known_adult; asked here again).
A place is a NAME the person picks (serial.safe_place refuses coordinates); nothing about where the phone is, is read or kept.
  POST   /quest/checkin {place}          one per person, place and IST day; at most 30 a day
  GET    /quest/checkins                 the person's own, newest first (at most 100)
  DELETE /quest/checkins/{key}           takes one back (the key the list gives)
Stored in kv ns "questci", key "{uid}:{hash of the place}:{day}" (at most ~60 characters, whatever the name), value {owner, place, name, at}: given in the data download, erased with the account.
Checking in at a place on one's own travel list marks it visited (that person's own row only)."""
import hashlib
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user

router = APIRouter(tags=["quest"])
NS, PER_DAY = "questci", 30
IST = timezone(timedelta(hours=5, minutes=30))


def _day(ms: int) -> str: return datetime.fromtimestamp(ms / 1000, IST).strftime("%Y-%m-%d")


def place_key(name: str) -> str: return " ".join(name.split()).lower()


def _h(name: str) -> str: return hashlib.sha256(place_key(name).encode()).hexdigest()[:16]      # the key never gets cut: KV.key is 80 characters


def _open(db: Session, u: M.User) -> None:
    """Every door asks all of it, each time."""
    from .realtime import feature
    from .feature_center import may
    from .location_gate import allowed
    from .adult import is_known_adult
    if feature(db, u, "vibeQuest") is not True or not may(db, u, "vibeQuest"): raise HTTPException(404, "Not found")
    if not is_known_adult(u) or not allowed(db, u): raise HTTPException(403, "Check-ins aren't open for this account")


def checked_in(db: Session, uid: str, key: str, since: int) -> bool:
    """For missions: did this person check in at this place (place_key) at or after `since` (ms)? Their own rows only."""
    pre = f"{uid}:{_h(key)}:"
    return any((r.value or {}).get("at", 0) >= since for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(pre, autoescape=True))))


class CheckIn(BaseModel): place: str = Field(min_length=2, max_length=120)


@router.post("/quest/checkin")
def check_in(b: CheckIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _open(db, u)
    from .serial import safe_place
    from .travel import TravelSave
    name = safe_place(" ".join(b.place.split()))
    if not name: raise HTTPException(400, "Pick a place by its name")
    db.get(M.User, u.id, with_for_update=True)      # two taps at once count once
    now = M.now_ms(); day = _day(now); k = f"{u.id}:{_h(name)}:{day}"
    if db.get(M.KV, (NS, k)): return {"key": k, "place": name, "at": db.get(M.KV, (NS, k)).value.get("at"), "new": False}
    today = db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(f"{u.id}:", autoescape=True), M.KV.key.endswith(f":{day}", autoescape=True)))
    if today >= PER_DAY: raise HTTPException(429, "That's enough check-ins for today")
    db.add(M.KV(ns=NS, key=k, value={"owner": u.id, "place": place_key(name), "name": name, "at": now}))
    for t in db.scalars(select(TravelSave).where(TravelSave.user_id == u.id, TravelSave.visited == False)):  # noqa: E712
        if place_key(t.place) == place_key(name): t.visited = True
    db.commit()
    return {"key": k, "place": name, "at": now, "new": True}


@router.get("/quest/checkins")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _open(db, u)
    rows = sorted(db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(f"{u.id}:", autoescape=True))), key=lambda r: -(r.value or {}).get("at", 0))[:100]
    return {"items": [{"key": r.key, "place": (r.value or {}).get("name"), "at": (r.value or {}).get("at")} for r in rows]}


@router.delete("/quest/checkins/{key}")
def take_back(key: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always allowed for one's own row, even with the switch off: taking something back never waits for a switch."""
    r = db.get(M.KV, (NS, key))
    if not r or not key.startswith(f"{u.id}:") or (r.value or {}).get("owner") != u.id: raise HTTPException(404, "Not found")
    db.delete(r); db.commit()
    return {"removed": key}
