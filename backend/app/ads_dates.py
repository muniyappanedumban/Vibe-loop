"""Dates of ads (owner 26 Dec, ads text §22), each behind its own switch, OFF.
  adsVersionDates   PUT  /business/creatives/{crid}/dates {from, until}      one version: a planned change of the picture; ms or null, both null takes the dates away
  adsMoreDays       POST /admin/campaigns/{cid}/more-days {days, reason}      staff give an ad more days. No money moves: a budget stays the budget, a price for the whole run was paid once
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
from .kvutil import kv_lock
from .perms import perm
from .security import audit, current_user

KEY, MORE = "adsVersionDates", "adsMoreDays"
for _k in (KEY, MORE): BASE["features"].setdefault(_k, False); META[_k] = ("glow", "vibeloop4", "normal", ["adsManager"])
router = APIRouter(tags=["ads-dates"]); REVIEW = perm("adreview"); DAY, MOST = 86_400_000, 90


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


class MoreDaysIn(BaseModel):
    days: int = Field(ge=1, le=MOST); reason: str = Field(min_length=5, max_length=280)

def more_on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, MORE) is True

@router.post("/admin/campaigns/{cid}/more-days")
def more_days(cid: str, b: MoreDaysIn, a: M.User = Depends(REVIEW), db: Session = Depends(get_db)):
    """An ad that waits, runs or is paused ends later. Staff add at most 90 days to one ad, and never to their own. After its end the business runs it again itself."""
    from . import ad_review as RV, campaign_wizard as WZ
    if not more_on(db): raise HTTPException(404, "Not found")
    c = RV._camp(db, cid, a); now = M.now_ms()
    if c.status not in ("approved", "active", "paused") or c.end_at <= now: raise HTTPException(409, "Only an ad that waits, runs or is paused gets more days. After its end the business runs it again")
    r = kv_lock(db, "admoredays", c.id, {"added": 0}); added = r.value["added"] + b.days
    if added > MOST: raise HTTPException(400, f"Staff add at most {MOST} days to one ad. {MOST - r.value['added']} are left")
    r.value = {"added": added}; c.end_at += b.days * DAY; n = f"{b.days} day{'s' if b.days > 1 else ''}"
    RV._tell(db, c, f"Your ad runs {n} longer", f"{b.reason.strip()} The price stays the same."); WZ.record(db, c, "more_days", a.handle, f"{n}: {b.reason.strip()}", staff=True)
    return {**RV._done(db, c, a, "more_days", f"{n} {b.reason.strip()}"), "gap": gap(db, c), "left": MOST - added}
