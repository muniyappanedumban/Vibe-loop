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
from .ratelimit import write_limit
from . import models as M

router = APIRouter()
EVIDENCE = "Location = the viewer's account state / PIN (self-declared), not GPS"
MIN_SHOWN = 1000   # vibeloop1/R113: below this no count at all, and above it only a bucket (no narrowing an audience to single people)
BUCKETS = (1_000, 5_000, 10_000, 50_000, 100_000, 500_000, 1_000_000, 5_000_000)


def clean(t: dict) -> dict:
    """Validate targeting.zone with the same model as promotions; paid campaigns default to strict (fail closed)."""
    z = t.get("zone")
    if z is None: return t
    from .promotions import Zone
    if not isinstance(z, dict): raise HTTPException(400, "zone must be an object")
    z = {k: v for k, v in z.items() if k != "shapes"}      # drawn areas on a zone are for admin promotions; paid campaigns use targeting.radius / polygon
    try: m = Zone(**{"strict": True, **z})
    except ValidationError as e: raise HTTPException(400, f"zone: {e.errors()[0]['msg']}")
    zd = {k: (sorted({s.upper() for s in v}) if k in ("states", "excludeStates") else sorted(set(v))) if isinstance(v, list) else v for k, v in m.model_dump().items() if k != "shapes"}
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

import threading as _th
_LOCKS = [_th.Lock() for _ in range(64)]   # striped: memory stays bounded however many targetings are asked (vibeloop2 LOW)


def _flight(key: str):
    return _LOCKS[int(key[-4:], 16) % len(_LOCKS)]


def audience(n: int) -> dict:
    """Never an exact number (vibeloop1): under MIN_SHOWN nothing but "fewer than 1,000"; above it the bucket the count falls in."""
    if n < MIN_SHOWN: return {"bucket": f"fewer than {MIN_SHOWN:,}", "low": None, "high": MIN_SHOWN}
    lows = [b for b in BUCKETS if b <= n]; lo = lows[-1]; hi = next((b for b in BUCKETS if b > n), None)
    return {"bucket": f"{lo:,}–{hi:,}" if hi else f"over {lo:,}", "low": lo, "high": hi}


@router.post("/business/campaigns/estimate")
def estimate(b: EstimateIn, u: M.User = Depends(write_limit("ad_estimate")), db: Session = Depends(get_db)):
    from .ads_auction import known_adult
    from .perms import STAFF_ROLES
    t = clean(dict(b.targeting or {}))
    from .ad_targeting import clean as more
    from .interests import for_ads
    t = {**t, **{k: v for k, v in more(dict(b.targeting or {})).items() if k in ("cities", "langs")}}
    ints = {str(x).lower() for x in (b.targeting or {}).get("interests") or [] if isinstance(x, str)}
    if ints: t["interests"] = sorted(ints)      # part of the cache key
    if not isinstance(t.get("countries", []), list) or any(str(c).upper() != "IN" for c in t.get("countries") or []): raise HTTPException(400, "Ads can target India only")   # R44 item 11, as validate_campaign
    from .cache import cache
    import json as _json, hashlib as _h
    ck = "adest:" + _h.sha256(_json.dumps(t, sort_keys=True, default=str).encode()).hexdigest()[:24]
    def count() -> dict:
        n = 0
        for x in db.scalars(select(M.User).where(M.User.suspended.is_(False), M.User.role.not_in(STAFF_ROLES)).execution_options(yield_per=2000)):
            prof = x.profile or {}
            if not known_adult(x): continue  # estimates count known adults only
            if t.get("countries") and (prof.get("country") or "").upper() not in {c.upper() for c in t["countries"]}: continue
            if not allowed(x, t): continue
            if t.get("cities") and (x.city or "").strip().title() not in t["cities"]: continue          # R169 §2.17: the campaign form's own choices too
            if t.get("langs") and str(prof.get("lang") or "").lower() not in t["langs"]: continue
            if ints and not (for_ads(x) & ints): continue
            n += 1
        return {"n": n}
    with _flight(ck):                               # single-flight: the same targeting asked at once is counted once per server process
        n = cache.get_or_set(ck, 600, count)["n"]       # the same targeting is counted at most once in 10 minutes, whoever asks
    a = audience(n)
    return {"estimate": a["low"], "atLeast": None if a["low"] else f"fewer than {MIN_SHOWN:,}", "audience": a, "zone": label(t),
            "note": "A rough count of accounts that match today; not a promise of reach.", "kind": "estimated"}
