"""HGV2-26 (vlq #177) · ZoneLock for paid campaigns — the Promotion Centre location rule (promotions._zone_ok), reused.

targeting.zone = {states: [TN, …], pins: [600001, …], excludeStates, excludePins, strict}
Hierarchy: country (targeting.countries) → state → PIN; exclusions always win. Paid campaigns FAIL CLOSED by default
(strict = true): a viewer whose location we don't know never sees a zone-locked ad. An advertiser may turn strict off
explicitly, and the campaign then says so.
Evidence: the location used is the viewer's account state (and PIN when the account has one) — self-declared, not GPS.
Every zone-locked campaign carries that label so advertisers aren't told more than we know.
Recheck: the zone is checked when the slot is filled; the sealed delivery token that an event needs is short-lived, so
a charge can't come from a viewer who was outside the zone.
  POST /business/campaigns/estimate {targeting}   rough reach (adults, not teens unless allowed), rounded; small counts hidden"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user

router = APIRouter()
EVIDENCE = "Location = the viewer's account state / PIN (self-declared), not GPS"
MIN_SHOWN = 100


def clean(t: dict) -> dict:
    """Validate targeting.zone with the same model as promotions; paid campaigns default to strict (fail closed)."""
    z = t.get("zone")
    if z is None: return t
    from .promotions import Zone
    if not isinstance(z, dict): raise HTTPException(400, "zone must be an object")
    try: m = Zone(**{"strict": True, **z})
    except ValidationError as e: raise HTTPException(400, f"zone: {e.errors()[0]['msg']}")
    zd = {k: (sorted({s.upper() for s in v}) if k in ("states", "excludeStates") else sorted(set(v))) if isinstance(v, list) else v for k, v in m.model_dump().items()}
    if not (zd["states"] or zd["pins"] or zd["excludeStates"] or zd["excludePins"] or zd.get("districts") or zd.get("excludeDistricts")): return {k: v for k, v in t.items() if k != "zone"}
    return {**t, "zone": zd}

def where(u: M.User) -> tuple[str, str, str]:
    p = u.profile or {}
    return (p.get("country") or "").upper(), (u.state or "").upper(), str(p.get("pin") or "")

def allowed(u: M.User, t: dict) -> bool:
    z = t.get("zone")
    if not z: return True
    from .promotions import _zone_ok
    country, state, pin = where(u)
    from .promotions import district_of
    return _zone_ok(z, {c.upper() for c in t.get("countries") or []}, country, state, pin, district_of(u))

def label(t: dict) -> dict | None:
    z = t.get("zone")
    if not z: return None
    return {"strict": z.get("strict", True), "evidence": EVIDENCE,
            "note": None if z.get("strict", True) else "Not strict: people whose location we don't know can also see it"}

class EstimateIn(BaseModel): targeting: dict = {}

@router.post("/business/campaigns/estimate")
def estimate(b: EstimateIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .ads_auction import known_adult
    from .perms import STAFF_ROLES
    t = clean(dict(b.targeting or {}))
    if not isinstance(t.get("countries", []), list) or any(str(c).upper() != "IN" for c in t.get("countries") or []): raise HTTPException(400, "Ads can target India only")   # R44 item 11, as validate_campaign
    n = 0
    for x in db.scalars(select(M.User).where(M.User.suspended.is_(False), M.User.role.not_in(STAFF_ROLES))):
        prof = x.profile or {}
        if not known_adult(x): continue  # estimates count known adults only
        if t.get("countries") and (prof.get("country") or "").upper() not in {c.upper() for c in t["countries"]}: continue
        if allowed(x, t): n += 1
    shown = None if n < MIN_SHOWN else int(round(n, -2))
    return {"estimate": shown, "atLeast": None if shown else f"fewer than {MIN_SHOWN}", "zone": label(t),
            "note": "A rough count of accounts that match today; not a promise of reach."}
