"""Dates of one version of an ad (owner 26 Dec, ads text §22: a planned change of the picture). adsVersionDates, OFF.
  PUT /business/creatives/{crid}/dates {from, until}      ms or null; both null takes the dates away
The festival picture from Friday to Sunday, the usual one before and after: the ad goes on and its versions change by themselves. Only WHEN changes, never what is in it, so an approved version stays approved.
Dates only narrow. They are kept in the version's own row (lead_form.dates) and hold also while the switch is off: an old festival picture never comes back because staff closed the feature.
gap(): the first time in the campaign when no version could be shown. It is said at once; the ad simply rests then."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .security import audit, current_user

KEY = "adsVersionDates"
BASE["features"].setdefault(KEY, False); META[KEY] = ("glow", "vibeloop4", "normal", ["adsManager"])
router = APIRouter(tags=["ads-dates"])


def on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return feature(db, u, KEY) is True

def of(cr) -> dict: return (cr.lead_form or {}).get("dates") or {}
def now_ok(cr, now: int) -> bool: d = of(cr); return (d.get("from") or 0) <= now < (d.get("until") or 1 << 62)
def told(cr) -> dict: return {"showFrom": d.get("from"), "showUntil": d.get("until")} if (d := of(cr)) else {}

def gap(db: Session, c) -> dict | None:
    from .routes_ad_creatives import AdCreative
    rows = [(d.get("from") or 0, d.get("until") or 1 << 62) for d in map(of, db.scalars(select(AdCreative).where(AdCreative.campaign_id == c.id, AdCreative.status.in_(("approved", "pending")))))]
    if not rows: return None      # nothing sent yet, or the post itself is shown
    t = max(M.now_ms(), c.start_at)
    while t < c.end_at:
        if not (cover := [z for a, z in rows if a <= t < z]): return {"from": t, "until": min([a for a, _ in rows if a > t] + [c.end_at])}
        t = max(cover)
    return None


class DatesIn(BaseModel):
    from_: int | None = Field(None, alias="from", ge=1, le=1 << 52); until: int | None = Field(None, ge=1, le=1 << 52)

@router.put("/business/creatives/{crid}/dates")
def set_dates(crid: str, b: DatesIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_ad_creatives import AdCreative, _own_creative, cr_json
    _, c, _cr = _own_creative(db, u, crid); cr = db.get(AdCreative, crid, with_for_update=True, populate_existing=True)
    if b.from_ or b.until:
        if not on(db, u): raise HTTPException(404, "Not found")      # taking dates away is always open
        if b.until and b.until <= max(M.now_ms(), b.from_ or 0): raise HTTPException(400, "The last day must be after the first one, and not in the past")
        if (b.from_ or 0) >= c.end_at or (b.until or 1 << 62) <= c.start_at: raise HTTPException(400, "These dates are outside the dates of the ad")
    d = {k: v for k, v in (("from", b.from_), ("until", b.until)) if v}
    cr.lead_form = {**{k: v for k, v in (cr.lead_form or {}).items() if k != "dates"}, **({"dates": d} if d else {})}
    audit(db, u.handle, "creative.dates", f"{crid} {d.get('from', '')}-{d.get('until', '')}"); db.commit(); return {**cr_json(db, cr), "gap": gap(db, c)}
