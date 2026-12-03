"""O3: find people you know by their phone number. features.contactMatch, OFF.

  GET/PUT /me/contacts/findable {on}      off until the person turns it on; it can always be turned off
  POST /me/contacts/match {phones: [...]} → {items: [person]}

Both sides have to want it: only people who turned it on are found, and only they can look. Both are known adults with a confirmed Indian number.
The numbers are looked up and forgotten: never stored, logged or put in an audit row, so nobody outside VibeLoop gets a record here. The answer
doesn't say which number is whose. What it can't hide: somebody who looks up one number alone learns whose it is, so the count per day is small.
(Hashing the numbers on the phone would not protect them: there are few enough Indian numbers to try them all.)"""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .adult import is_known_adult, need_adult
from .db import get_db
from .ratelimit import client_ip, enforce_daily
from .security import current_user

router = APIRouter(tags=["people"])
NS, MOST = "contact_find", 500

def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "contactMatch"): raise HTTPException(503, "Finding people by phone number isn't available right now")

def findable(db: Session, uid: str) -> bool:
    r = db.get(M.KV, (NS, uid)); return bool(r) and r.value is True

class OnIn(BaseModel): on: bool
class MatchIn(BaseModel): phones: list[str] = Field(min_length=1, max_length=MOST)

@router.get("/me/contacts/findable")
def get_findable(u: M.User = Depends(current_user), db: Session = Depends(get_db)): return {"on": findable(db, u.id)}

@router.put("/me/contacts/findable")
def put_findable(b: OnIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if b.on:
        _on(db, u); need_adult(u, "Finding people by phone number is for people aged 18 or more")
        if not u.phone or not u.phone_verified: raise HTTPException(409, "Confirm your phone number first")
        db.merge(M.KV(ns=NS, key=u.id, value=True))
    elif r := db.get(M.KV, (NS, u.id)): db.delete(r)
    db.commit(); return {"on": b.on}

@router.post("/me/contacts/match")
def match(b: MatchIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import pii
    from .auth_otp import normalize_phone
    from .leaving import away_sql, leaving
    from .routes_search2 import here, person_json
    _on(db, u)
    if not findable(db, u.id) or not u.phone_verified or not is_known_adult(u): raise HTTPException(403, "Let people find you by your number first. It works both ways")
    enforce_daily("contact_match", u.id); enforce_daily("contact_match_ip", client_ip(req))
    nums = {n for p in b.phones if len(p) <= 30 and (n := normalize_phone(p))} - {u.phone}
    if not nums: return {"items": []}
    cond = M.User.phone_bidx.in_([pii.bidx("phone", n) for n in nums]) if pii.on(db) else M.User.phone.in_(nums)
    rows = db.scalars(select(M.User).where(cond, M.User.phone_verified == True, M.User.id != u.id, M.User.id.in_(here(u)), away_sql(M.User.id, u.id),  # noqa: E712
                                           M.User.id.in_(select(M.KV.key).where(M.KV.ns == NS))).order_by(M.User.handle))
    return {"items": [person_json(x) for x in rows if is_known_adult(x) and not leaving(x) and findable(db, x.id)]}
