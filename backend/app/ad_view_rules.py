"""How often one person may see an ad, and what staff can see of it (owner 15 Dec, "OK all" on the ads-for-people preview).
features.adViewRules, OFF: nothing below changes delivery and the admin routes answer 404.

Rules, all admin settings (KV "ad_view_rules"), on top of the per-day cap the auction already keeps (AdBid.freq_cap_per_day):
  weekCap      most times one person sees one campaign in 7 India days (0 = no limit)
  lifetimeCap  most times ever (0 = no limit)
  closeCoolH   hours an ad stays away after the person closed it (event "close"; Hide stays for good, as before)
  formatDay    {format: most ads of that kind one person sees in an India day, over every campaign}; a format not in it has no limit
  campaigns    per campaign: {mode: "once" | "repeat", perDay, perWeek, lifetime}; "once" = one impression ever per person
Only staff set them; a person or an advertiser cannot. Counts come from real AdEvent rows only (never estimated).

Admin (perm "moderation", every read audited):
  GET/PUT /admin/ads/view-rules            the settings above
  PUT     /admin/ads/view-rules/{cid}      one campaign's rule (null fields = follow the settings)
  GET     /admin/ads/views/{cid}?days=14   per India day: shows, people, people who saw it more than once, clicks, closes,
                                           not interested (Hide), reports, installs (ad_outcomes)
  GET     /admin/ads/seen/{uid}            one person's last 200 ad events (support: "why do I keep seeing this?")"""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, models_ads as A
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .security import audit

NAME = "adViewRules"
BASE["features"].setdefault(NAME, False); META[NAME] = ("ads", "vibeloop4", "normal", [])
router = APIRouter(tags=["ads"])
STAFF = perm("moderation")
NS, NS_C = "ad_view_rules", "ad_view_rule"
DEFAULTS = {"weekCap": 0, "lifetimeCap": 0, "closeCoolH": 24, "formatDay": {}}
# The nine reasons a person can pick when reporting an ad (main.py /reports keeps one as reason_code; the words stay free text).
AD_REPORT_CODES = ("misleading", "scam", "unsuitable", "harmful", "impersonation", "fake_offer", "wrong_info", "privacy", "other")
DAY_MS = 86_400_000


def on(db: Session) -> bool:
    from .config_resolver import resolve
    from .turn_on import is_on
    return is_on(resolve(db, None), NAME)

def settings(db: Session) -> dict:
    r = db.get(M.KV, (NS, "all")); v = r.value if r and isinstance(r.value, dict) else {}
    return {k: v.get(k, d) for k, d in DEFAULTS.items()}

def rule(db: Session, cid: str) -> dict:
    r = db.get(M.KV, (NS_C, cid)); return dict(r.value or {}) if r else {}

def _days(now: int, n: int) -> list[str]:
    from .routes_advertisers import day
    return [day(now - i * DAY_MS) for i in range(n)]

def capped(db: Session, c, u: M.User, now: int) -> bool:
    """True when this person has seen this campaign enough under the rules above. Called by the auction (ads_auction.freq_capped)."""
    if not on(db): return False
    s, r = settings(db), rule(db, c.id)
    base = select(func.count()).select_from(A.AdEvent).where(A.AdEvent.campaign_id == c.id, A.AdEvent.user_id == u.id)
    imp = base.where(A.AdEvent.kind == "impression")
    life = (1 if r.get("mode") == "once" else r.get("lifetime") or s["lifetimeCap"])
    if life and (db.scalar(imp) or 0) >= life: return True
    if (pd := r.get("perDay")) and (db.scalar(imp.where(A.AdEvent.day == _days(now, 1)[0])) or 0) >= pd: return True
    if (wk := r.get("perWeek") or s["weekCap"]) and (db.scalar(imp.where(A.AdEvent.day.in_(_days(now, 7)))) or 0) >= wk: return True
    if s["closeCoolH"] and db.scalar(select(A.AdEvent.id).where(A.AdEvent.campaign_id == c.id, A.AdEvent.user_id == u.id, A.AdEvent.kind == "close",
                                                                A.AdEvent.at > now - s["closeCoolH"] * 3_600_000).limit(1)): return True
    return bool(s["formatDay"]) and format_full(db, c.id, u.id, s["formatDay"], _days(now, 1)[0])

def format_full(db: Session, cid: str, uid: str, limits: dict, today: str) -> bool:
    """Has this person seen as many ads of this ad's kind today as staff allow, counting every campaign of that kind?"""
    from .routes_ad_creatives import AdCreative as C
    for fmt in db.scalars(select(C.format).where(C.campaign_id == cid, C.status == "approved").distinct()):
        if (n := limits.get(fmt)) and (db.scalar(select(func.count()).select_from(A.AdEvent).where(A.AdEvent.user_id == uid, A.AdEvent.day == today, A.AdEvent.kind == "impression",
                A.AdEvent.campaign_id.in_(select(C.campaign_id).where(C.format == fmt, C.status == "approved")))) or 0) >= n: return True
    return False


def _need(db: Session):
    if not on(db): raise HTTPException(404, "Not available")

class RulesIn(BaseModel):
    weekCap: int | None = Field(None, ge=0, le=1000); lifetimeCap: int | None = Field(None, ge=0, le=10_000); closeCoolH: int | None = Field(None, ge=0, le=24 * 90)
    formatDay: dict[str, int] | None = Field(None, max_length=40)      # the whole list each time; 0 = no limit

@router.get("/admin/ads/view-rules")
def get_rules(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    _need(db)
    rows = db.scalars(select(M.KV).where(M.KV.ns == NS_C).limit(500)).all()
    from .routes_ad_creatives import FORMATS
    return {"settings": settings(db), "formats": list(FORMATS), "campaigns": {r.key: r.value for r in rows}}

@router.put("/admin/ads/view-rules")
def put_rules(b: RulesIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    _need(db); d = b.model_dump(exclude_unset=True)
    if d.get("formatDay") is not None:
        from .routes_ad_creatives import FORMATS
        if any(k not in FORMATS or not 0 <= n <= 1000 for k, n in d["formatDay"].items()): raise HTTPException(400, "formatDay: a known ad format and a number from 0 to 1000")
        d["formatDay"] = {k: n for k, n in d["formatDay"].items() if n}
    v = {**settings(db), **{k: x for k, x in d.items() if x is not None}}
    db.merge(M.KV(ns=NS, key="all", value=v)); audit(db, a.handle, "ads.viewrules", ",".join(sorted(d))); db.commit(); return v

class OneIn(BaseModel):
    mode: Literal["once", "repeat"] = "repeat"
    perDay: int | None = Field(None, ge=1, le=100); perWeek: int | None = Field(None, ge=1, le=1000); lifetime: int | None = Field(None, ge=1, le=10_000)

@router.put("/admin/ads/view-rules/{cid}")
def put_one(cid: str, b: OneIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    _need(db)
    if not db.get(A.Campaign, cid): raise HTTPException(404, "Ad not found")
    v = {k: x for k, x in b.model_dump().items() if x is not None}
    db.merge(M.KV(ns=NS_C, key=cid, value=v)); audit(db, a.handle, "ads.viewrule", f"{cid} {v}"); db.commit(); return v

@router.get("/admin/ads/views/{cid}")
def views(cid: str, days: int = Query(14, ge=1, le=90), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    _need(db)
    c = db.get(A.Campaign, cid)
    if not c: raise HTTPException(404, "Ad not found")
    ds = _days(M.now_ms(), days)
    kinds = dict(((d, k), n) for d, k, n in db.execute(select(A.AdEvent.day, A.AdEvent.kind, func.count()).where(A.AdEvent.campaign_id == cid, A.AdEvent.day.in_(ds)).group_by(A.AdEvent.day, A.AdEvent.kind)))
    per = select(A.AdEvent.day, A.AdEvent.user_id, func.count().label("n")).where(A.AdEvent.campaign_id == cid, A.AdEvent.kind == "impression", A.AdEvent.day.in_(ds)).group_by(A.AdEvent.day, A.AdEvent.user_id).subquery()
    ppl = {d: (p, r) for d, p, r in db.execute(select(per.c.day, func.count(), func.count().filter(per.c.n > 1)).group_by(per.c.day))}
    from .ad_outcomes import outcomes
    audit(db, a.handle, "ads.views", cid); db.commit()
    total = select(func.count(func.distinct(A.AdEvent.user_id))).where(A.AdEvent.campaign_id == cid, A.AdEvent.kind == "impression")
    return {"campaign": cid, "name": c.name, "rule": rule(db, cid), "people": db.scalar(total) or 0, "outcomes": outcomes(db, cid), "reports": db.scalar(select(func.count()).select_from(M.Report).where(M.Report.target == f"ad:{cid}")) or 0,
            "reportReasons": dict(db.execute(select(M.Report.reason_code, func.count()).where(M.Report.target == f"ad:{cid}").group_by(M.Report.reason_code)).all()),
            "days": [{"day": d, "shows": kinds.get((d, "impression"), 0), "people": ppl.get(d, (0, 0))[0], "repeatPeople": ppl.get(d, (0, 0))[1],
                      "clicks": kinds.get((d, "click"), 0), "closes": kinds.get((d, "close"), 0), "notInterested": kinds.get((d, "dismiss"), 0)} for d in ds]}

@router.get("/admin/ads/seen/{uid}")
def seen(uid: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    _need(db)
    if not db.get(M.User, uid): raise HTTPException(404, "No such person")
    rows = db.execute(select(A.AdEvent.campaign_id, A.Campaign.name, A.AdEvent.kind, A.AdEvent.at).join(A.Campaign, A.Campaign.id == A.AdEvent.campaign_id, isouter=True)
                      .where(A.AdEvent.user_id == uid).order_by(A.AdEvent.at.desc()).limit(200)).all()
    audit(db, a.handle, "ads.seen", uid); db.commit()
    return {"user": uid, "events": [{"campaign": c, "name": n, "kind": k, "at": t} for c, n, k, t in rows]}
