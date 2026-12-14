"""R144 (owner, 29 Nov): the place at sign-in and at an account switch, for ads targeting only. features.location_consent is OFF.

Rules (vibeloop5's DPDP read, row #32; vibeloop1):
- A separate opt-in, never bundled with sign-in: PUT /me/location-consent {choice: none|approx|precise, noticeVersion}. The notice names
  "ads targeting"; the version and time are kept. null = never asked.
- Coarse only (2 decimals, about 1 km), rounded before anything is written, whatever was chosen (vibeloop5 MED: purpose limitation; "precise"
  is recorded as the person's choice and features.location_precise stays a future switch that does nothing). One row, overwritten.
- Advertisers never see it; ads use for_ads() (coarse only, and only with personalised-ads consent, R32a), and reach stays in buckets.
- Under-18 / not a known adult: refused, nothing stored (personalised ads are always off for them).
- Withdraw ("none") or account erasure: the point is deleted at once. It also ends by itself after limits.adLocationDays (default 30)."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .kvutil import kv_ms
from .db import get_db
from .security import current_user

router = APIRouter(tags=["location"])
NS_CONSENT, NS_POINT = "loc_consent", "ad_loc"
NOTICE_VERSION = "2026-12-03"
KEEP_DAYS = 30


def _on(db: Session, u: M.User | None):
    from .realtime import feature
    if not feature(db, u, "location_consent"): raise HTTPException(404, "Not found")


def _precise_allowed(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return feature(db, u, "location_precise") is True


def consent(db: Session, uid: str) -> dict:
    r = db.get(M.KV, (NS_CONSENT, uid)); return dict(r.value) if r and isinstance(r.value, dict) else {"choice": None, "noticeVersion": None, "decidedAt": None}


class ConsentIn(BaseModel): choice: Literal["none", "approx", "precise"]; noticeVersion: str = Field(max_length=20)


@router.get("/me/location-consent")
def get_consent(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not db.get(M.KV, (NS_CONSENT, u.id)): _on(db, u)      # a saved choice can be seen and taken back also while the feature is OFF
    return consent(db, u.id)


@router.put("/me/location-consent")
def put_consent(b: ConsentIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if b.choice != "none" or not db.get(M.KV, (NS_CONSENT, u.id)): _on(db, u)
    from .adult import is_known_adult
    if b.choice != "none" and not is_known_adult(u): raise HTTPException(403, "Location for ads is only for adults")
    if b.choice != "none" and b.noticeVersion != NOTICE_VERSION: raise HTTPException(400, "Read the notice about ads targeting first")
    v = {"choice": b.choice, "noticeVersion": b.noticeVersion, "decidedAt": M.now_ms()}
    db.merge(M.KV(ns=NS_CONSENT, key=u.id, value=v))
    if b.choice == "none" and (p := db.get(M.KV, (NS_POINT, u.id))): db.delete(p)      # withdrawn: cleared at once
    db.commit(); return v


class PointIn(BaseModel):
    lat: float = Field(ge=-90, le=90, allow_inf_nan=False); lng: float = Field(ge=-180, le=180, allow_inf_nan=False)
    accuracyM: float | None = Field(default=None, ge=0, le=100_000, allow_inf_nan=False); trigger: Literal["login", "switch"]


@router.post("/me/location")
def post_point(b: PointIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .adult import is_known_adult
    c = consent(db, u.id)
    if c.get("choice") not in ("approx", "precise") or not is_known_adult(u): raise HTTPException(403, "Location for ads is off")
    from .location_gate import allowed
    if not allowed(db, u): raise HTTPException(403, "Location for ads is off")      # the one place gate (owner 30 Nov), asked each time: nothing stored
    precise = False      # vibeloop5 MED (DPDP s.6 minimisation): nothing uses a precise point today, so none is kept; location_precise does nothing until a precise purpose and the owner's sign-off exist
    lat, lng = round(b.lat, 2), round(b.lng, 2)      # rounded BEFORE anything is written
    db.merge(M.KV(ns=NS_POINT, key=u.id, value={"lat": lat, "lng": lng, "precise": precise, "trigger": b.trigger, "at": M.now_ms()}))   # one row, overwritten
    db.commit(); return {"stored": "precise" if precise else "approx"}


def for_ads(db: Session, u: M.User) -> tuple[float, float] | None:
    """What ads targeting may use: the coarse point only, only with personalised-ads consent, only while fresh. Never shown to advertisers."""
    from .ads_auction import personalized
    from .realtime import feature
    from .location_gate import allowed
    from .adult import is_known_adult
    if not is_known_adult(u):      # no longer known to be an adult (marked a teen, date of birth changed): the kept point goes now (vibeloop4 point 3)
        if (r := db.get(M.KV, (NS_POINT, u.id))): db.delete(r); db.flush()
        return None
    if not feature(db, u, "location_consent") or not personalized(u, db) or not allowed(db, u): return None
    if consent(db, u.id).get("choice") not in ("approx", "precise"): return None
    r = db.get(M.KV, (NS_POINT, u.id)); v = r.value if r and isinstance(r.value, dict) else None
    if not v: return None
    from .user_app import setting
    days = int(setting(db, "limits.adLocationDays") or KEEP_DAYS)
    if v.get("at", 0) < M.now_ms() - days * 86_400_000: db.delete(r); db.flush(); return None      # too old: deleted with the caller's commit (the slot commits); the hourly sweep catches any that isn't
    return (round(v["lat"], 2), round(v["lng"], 2))


def erase(db: Session, uid: str):
    for ns in (NS_POINT, NS_CONSENT):
        if (r := db.get(M.KV, (ns, uid))): db.delete(r)


def sweep(db: Session, batch: int = 500) -> int:
    """Hourly: points older than limits.adLocationDays go, also for people who never come back (vibeloop5 LOW)."""
    from sqlalchemy import select
    from .user_app import setting
    cut = M.now_ms() - int(setting(db, "limits.adLocationDays") or KEEP_DAYS) * 86_400_000
    n = 0
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS_POINT, kv_ms("at") < cut).limit(batch)): db.delete(r); n += 1
    db.commit(); return n
