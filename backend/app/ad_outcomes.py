"""R135 §8: pay per lead / install / download (features.adsOutcomeBilling, OFF; contract sent to vibeloop3; money reader vibeloop5).

A campaign's bid can be cpl / cpi / cpd (maxBid paise = the price per lead / install / download). Nothing is charged per
impression or click for these; a charge happens only when the outcome happens:
  lead      an instant-form lead (routes_ad_creatives.AdLead) for the campaign        dedupKey "lead:<AdLead.id>"
  install   an accepted app_install conversion attributed to it (fraud rejects never) dedupKey "install:<AdConversion.id>"
  download  an accepted "download" conversion attributed to it                         dedupKey "download:<AdConversion.id>"
Never twice: UNIQUE(advertiser_id, dedup_key) on the billing row AND the wallet debit is idempotent on the same key, in one
transaction (a replay, a second campaign or a race bills nothing). Disputes: one per row, within limits.outcomeDisputeDays,
or any time when another billed row shares the dedupKey (then refunded at once, the LATER row only, idem "refund:<event id>").
Routes:
  GET  /business/campaigns/{cid}/billing-events?after&limit   POST .../billing-events/{eid}/dispute {reason}
  GET  /admin/ads/billing-disputes                              POST /admin/ads/billing-events/{eid}/decide {action: refund|keep, reason}"""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, BigInteger, Index, UniqueConstraint, select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as M
from . import models_ads as A
from .security import current_user, audit
from .perms import perm

router = APIRouter()
DAY = 86_400_000
KIND_OF = {"cpl": "lead", "cpi": "install", "cpd": "download", "cpa": "action"}   # action: any accepted conversion (vl5 #44, adsMoreBids)
EVENT_KIND = {"app_install": "install", "download": "download"}


class AdBillingEvent(Base):
    __tablename__ = "ad_billing_events"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("abe"))
    advertiser_id: Mapped[str] = mapped_column(String(40))
    campaign_id: Mapped[str] = mapped_column(String(40), index=True)
    kind: Mapped[str] = mapped_column(String(10))
    ref: Mapped[str] = mapped_column(String(40))
    dedup_key: Mapped[str] = mapped_column(String(60))
    amount: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(10), default="billed")          # billed|disputed|refunded|kept
    reason: Mapped[str] = mapped_column(String(300), default="")
    decided_by: Mapped[str | None] = mapped_column(String(120), nullable=True)   # internal only
    decided_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)
    __table_args__ = (UniqueConstraint("advertiser_id", "dedup_key", name="uq_ad_billing_once"), Index("ix_ad_billing_status_at", "status", "at"))


def on(db: Session) -> bool:
    from .realtime import feature
    return bool(feature(db, None, "adsManager") and feature(db, None, "adsOutcomeBilling"))

def room(db: Session, c: A.Campaign, now: int) -> int:
    """What this campaign can still pay for an outcome now: its budget, its daily limit, the wallet. Nothing while outcome billing is off. The auction asks the same, so an ad that can't pay isn't shown."""
    if not on(db): return 0
    from . import routes_ad_billing as BILL
    from .routes_advertisers import day, spent_on
    left = c.budget - c.spent
    if c.daily_cap: left = min(left, c.daily_cap - spent_on(db, c.id, day(now)))
    return BILL.can_spend(db, c.advertiser_id, left, now, c.id) if left > 0 else 0

def room_any(db: Session, c: A.Campaign, now: int) -> int:
    """room() without the outcome-billing switch: what a flat-day bid (adsMoreBids) can still be charged."""
    from . import routes_ad_billing as BILL
    from .routes_advertisers import day, spent_on
    left = c.budget - c.spent
    if c.daily_cap: left = min(left, c.daily_cap - spent_on(db, c.id, day(now)))
    return BILL.can_spend(db, c.advertiser_id, left, now, c.id) if left > 0 else 0

def paid_today(db: Session, c: A.Campaign, now: int) -> bool:
    from .routes_advertisers import day
    return db.scalar(select(A.AdEvent.id).where(A.AdEvent.campaign_id == c.id, A.AdEvent.day == day(now), A.AdEvent.cost > 0).limit(1)) is not None

def more_on(db: Session) -> bool:
    from .realtime import feature
    return bool(feature(db, None, "adsManager") and feature(db, None, "adsMoreBids"))

def bill(db: Session, c: A.Campaign | None, kind: str, ref: str) -> AdBillingEvent | None:
    """Called inside the caller's transaction right after the lead / conversion row is written. Never raises on a duplicate."""
    if c is not None:
        from .ad_pools import is_house
        if is_house(db, c) or c.pricing == "free": return None      # R170 (vibeloop4 MED): a house campaign is never charged per outcome either, nor a free ad
    if c is None: return None
    from . import ads_auction as AU
    b = AU.bid_of(db, c)
    if not (more_on(db) if b.bid_type == "cpa" else on(db)): return None
    if KIND_OF.get(b.bid_type) != kind or c.status not in ("active", "approved", "completed"): return None
    from .routes_advertisers import wallet_add, book_revenue
    from . import routes_ad_billing as BILL
    key = f"{kind}:{ref}"
    c = db.get(A.Campaign, c.id, with_for_update=True, populate_existing=True)   # the campaign first, then its advertiser: the order ad_event and _start_fixed take them in
    db.get(A.Advertiser, c.advertiser_id, with_for_update=True)
    if db.scalar(select(AdBillingEvent.id).where(AdBillingEvent.advertiser_id == c.advertiser_id, AdBillingEvent.dedup_key == key)): return None
    amount = b.max_bid
    if (room_any if b.bid_type == "cpa" else room)(db, c, M.now_ms()) < amount: return None                           # not enough money: the outcome is free, never part-billed
    e = AdBillingEvent(advertiser_id=c.advertiser_id, campaign_id=c.id, kind=kind, ref=ref, dedup_key=key, amount=amount)
    try:
        with db.begin_nested(): db.add(e); db.flush()
    except IntegrityError:
        return None
    if wallet_add(db, c.advertiser_id, "spend", -amount, idem=f"outcome:{key}", campaign_id=c.id, note=f"{kind} {ref}"):
        c.spent += amount; book_revenue(db, c, amount, f"outcome:{key}"); BILL.after_spend(db, c.advertiser_id)
        if c.spent >= c.budget: c.status = "completed"
    return e

def ev_json(e: AdBillingEvent) -> dict:
    return {"id": e.id, "kind": e.kind, "ref": e.ref, "amount": e.amount, "status": e.status, "reason": e.reason or None, "at": e.at, "dedupKey": e.dedup_key}

def _gate(db: Session) -> None:
    if not on(db): raise HTTPException(404, "Not available")

@router.get("/business/campaigns/{cid}/billing-events")
def list_events(cid: str, after: str | None = Query(None, max_length=80), limit: int = Query(50, ge=1, le=200), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db)
    from .routes_advertisers import owned_campaign
    _, c = owned_campaign(db, u, cid)
    q = select(AdBillingEvent).where(AdBillingEvent.campaign_id == c.id)
    from .paging import oldest
    rows, nxt = oldest(db, q, AdBillingEvent.at, AdBillingEvent.id, limit, after)
    return {"items": [ev_json(e) for e in rows], "next": nxt}

class DisputeIn(BaseModel): reason: str = Field(min_length=10, max_length=300)

def _refund(db: Session, e: AdBillingEvent, why: str, by: str) -> None:
    from .routes_advertisers import refunded_of, wallet_add
    if e.status == "refunded": return
    c = db.get(A.Campaign, e.campaign_id, with_for_update=True, populate_existing=True)   # staff may have refunded the campaign: together never more than it spent
    n = min(e.amount, max(0, c.spent - refunded_of(db, c.id))) if c else e.amount
    if n and wallet_add(db, e.advertiser_id, "refund", n, idem=f"refund:{e.id}", of=f"outcome:{e.dedup_key}", campaign_id=e.campaign_id, note=f"{e.kind} {e.ref}: {why[:80]}"):   # once, whatever the row says
        # vibeloop5 MED-1: the books follow the money, as the admin campaign refund does; c.spent is left alone (refunds count via wallet entries)
        from . import ledger as L, journal
        L._add(db, account="platform", creator_id=None, kind="refund", gross=-n, commission=-n, net=-n, status="booked", idem=f"refund:{e.id}", note=f"campaign {e.campaign_id}: {e.kind} {e.ref}")
        journal.on_ad_refund(db, e.advertiser_id, n, f"refund:{e.id}", e.campaign_id, why[:120])
    e.status, e.reason, e.decided_by, e.decided_at = "refunded", why[:300], by, M.now_ms()

@router.post("/business/campaigns/{cid}/billing-events/{eid}/dispute")
def dispute(cid: str, eid: str, b: DisputeIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db)
    from .routes_advertisers import owned_campaign
    from .config_resolver import resolve
    _, c = owned_campaign(db, u, cid)
    db.get(A.Campaign, c.id, with_for_update=True)   # the campaign before its charge, as in bill()
    e = db.scalar(select(AdBillingEvent).where(AdBillingEvent.id == eid, AdBillingEvent.campaign_id == c.id).with_for_update())
    if not e: raise HTTPException(404, "Not found")
    if e.status != "billed": raise HTTPException(409, f"Already {e.status}")
    first = db.scalar(select(AdBillingEvent.id).where(AdBillingEvent.advertiser_id == e.advertiser_id, AdBillingEvent.dedup_key == e.dedup_key, AdBillingEvent.status != "refunded",
                                                     AdBillingEvent.id != e.id, AdBillingEvent.at <= e.at).limit(1))
    if first:   # a duplicate billed row (legacy / race): refund the later one now, any time (vibeloop5)
        _refund(db, e, "Duplicate charge", "system"); audit(db, u.handle, "ads.outcome.duplicate_refund", f"{e.id} {e.dedup_key}"); db.commit(); return ev_json(e)
    days = int(((resolve(db, u).get("limits") or {}).get("outcomeDisputeDays")) or 7)
    if M.now_ms() - e.at > days * DAY: raise HTTPException(409, f"Disputes are within {days} days of the charge")
    e.status, e.reason = "disputed", b.reason.strip()
    audit(db, u.handle, "ads.outcome.dispute", f"{e.id} {b.reason.strip()[:120]}"); db.commit(); return ev_json(e)

FIN = perm("finance")

@router.get("/admin/ads/billing-disputes")
def disputes(limit: int = Query(100, ge=1, le=500), a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    rows = db.scalars(select(AdBillingEvent).where(AdBillingEvent.status == "disputed").order_by(AdBillingEvent.at).limit(limit)).all()
    return [{**ev_json(e), "campaignId": e.campaign_id, "advertiserId": e.advertiser_id} for e in rows]

class DecideIn(BaseModel): action: Literal["refund", "keep"]; reason: str = Field(min_length=3, max_length=300)

@router.post("/admin/ads/billing-events/{eid}/decide")
def decide(eid: str, b: DecideIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    if cid := db.scalar(select(AdBillingEvent.campaign_id).where(AdBillingEvent.id == eid)): db.get(A.Campaign, cid, with_for_update=True)   # as in dispute()
    e = db.scalar(select(AdBillingEvent).where(AdBillingEvent.id == eid).with_for_update())
    if not e: raise HTTPException(404, "Not found")
    if e.status != "disputed": raise HTTPException(409, f"Only a disputed charge can be decided (this one is {e.status})")
    if b.action == "refund": _refund(db, e, b.reason.strip(), a.handle)
    else: e.status, e.reason, e.decided_by, e.decided_at = "kept", b.reason.strip(), a.handle, M.now_ms()
    adv = db.get(A.Advertiser, e.advertiser_id)
    if adv: db.add(M.Notice(user_id=adv.owner_id, kind="business", title="Charge refunded" if b.action == "refund" else "Charge kept", body=b.reason.strip(), route="Business"))
    audit(db, a.handle, f"ads.outcome.{b.action}", f"{e.id} {b.reason.strip()[:120]}"); db.commit(); return ev_json(e)

def outcomes(db: Session, cid: str) -> dict:
    rows = dict(db.execute(select(AdBillingEvent.kind, func.count()).where(AdBillingEvent.campaign_id == cid).group_by(AdBillingEvent.kind)).all())
    billed = db.scalar(select(func.coalesce(func.sum(AdBillingEvent.amount), 0)).where(AdBillingEvent.campaign_id == cid, AdBillingEvent.status != "refunded")) or 0
    refunded = db.scalar(select(func.coalesce(func.sum(AdBillingEvent.amount), 0)).where(AdBillingEvent.campaign_id == cid, AdBillingEvent.status == "refunded")) or 0
    return {"leads": rows.get("lead", 0), "installs": rows.get("install", 0), "downloads": rows.get("download", 0), "billed": int(billed), "refunded": int(refunded)}
