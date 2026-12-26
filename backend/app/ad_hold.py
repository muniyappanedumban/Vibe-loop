"""Who paused a campaign, and what it was before (R114 port of 8b3fc5305). Only who paused it, or staff, lets it run again, and one that was never reviewed is still never reviewed.
KV ad_hold/<campaign>: {by: business | money | suspension | plan (ads_plan) | staff | reach, from, at: when it was paused, until + endDate: the business's own timed hold (shop_ads)}."""
from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from . import models as M
from . import models_ads as A

NS, OFF = "ad_hold", ("suspended", "rejected")      # OFF: an advertiser who may not advertise
BUSINESS_MAY = ("business", "money", "suspension", "plan")     # a suspension that was lifted is over: the business starts its own campaigns again

def locked(db: Session, cid: str) -> A.Campaign | None:
    return db.scalar(select(A.Campaign).where(A.Campaign.id == cid).with_for_update().execution_options(populate_existing=True))

def off(db: Session, aid: str) -> bool: return db.scalar(select(A.Advertiser.status).where(A.Advertiser.id == aid)) in OFF

def kept(db: Session, cid: str) -> dict:
    r = db.get(M.KV, (NS, cid), populate_existing=True); return (r.value if isinstance(r.value, dict) else {"by": "staff"}) if r else {}

def by(db: Session, c: A.Campaign) -> str:
    """Paused before this was kept: its note says the money, the last pause in the audit says whose it was (the business's is the id alone). Nobody known: staff's."""
    if k := kept(db, c.id): return k.get("by") or "staff"
    if (c.review_note or "").startswith("Paused: not enough wallet"): return "money"
    last = db.scalar(select(M.Audit.detail).where(M.Audit.action == "campaign.pause", or_(M.Audit.detail == c.id, M.Audit.detail.startswith(c.id + " ", autoescape=True))).order_by(M.Audit.id.desc()).limit(1))
    return "business" if last == c.id else "staff"

def pause(db: Session, c: A.Campaign, side: str) -> None:
    """Paused already: whose it is changes, what it was before doesn't."""
    before = kept(db, c.id).get("from", "approved") if c.status == "paused" else "pending" if c.status == "pending" else "approved"
    r = db.get(M.KV, (NS, c.id)); v = {"by": side, "from": before, "at": (kept(db, c.id).get("at") if c.status == "paused" else None) or M.now_ms()}
    if r: r.value = v
    else: db.add(M.KV(ns=NS, key=c.id, value=v))
    c.status = "paused"; db.flush()

def forget(db: Session, c: A.Campaign) -> None:
    if r := db.get(M.KV, (NS, c.id)): db.delete(r); db.flush()

def resume(db: Session, c: A.Campaign, staff: bool) -> None:
    from .reach_stop import stopped
    if not staff and by(db, c) not in BUSINESS_MAY: raise HTTPException(403, "This campaign was paused by our team. Ask support to have it looked at")
    if off(db, c.advertiser_id): raise HTTPException(403, "This business account can't advertise at the moment")
    if stopped(db): raise HTTPException(409, "Advertising is stopped at the moment. Try again later")
    c.status = "pending" if kept(db, c.id).get("from") == "pending" else "approved"; forget(db, c)

from .config_resolver import BASE as _BASE  # noqa: E402
from .feature_registry import META as _META  # noqa: E402
_BASE["features"].setdefault("adProblemCards", False); _META["adProblemCards"] = ("ads", "vibeloop8", "normal", [])   # UX gap 27: budget used up, wallet hold, numbers held back, each with a next step (app only; read from the campaign answer), OFF
