"""Pause a paid plan and start it again (PAYMENTS_GAPS §11). features.planPause, OFF. Nothing is charged or paid back.
  POST /me/subscription/pause      the days left are kept; the plan's extras stop at once. Once in a paid period, not for a free trial
  POST /me/subscription/unpause    the plan goes on with the days that were left
  GET  /me/subscription/pause      {on, canPause, paused: {planName, daysLeft, until}}
  GET/PUT /admin/subscriptions/pause-days {days}    how long a pause may last (1 to 90, 30 until staff change it); then the plan starts by itself
A paused plan has status "paused": every check that asks for an active plan says no. What was paid for it was refunded meanwhile: it ends instead."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .perms import perm
from .routes_subs import SubEvent, _mine, current_sub, event, is_trial, life, sub_json
from .security import audit, current_user

router = APIRouter(tags=["subscriptions"]); NS = "planpause"; DAY = 86_400_000

def on(db: Session, u: M.User | None = None) -> bool:
    from .realtime import feature
    return feature(db, u, "planPause") is True

def days(db: Session) -> int:
    r = db.get(M.KV, ("money", "pauseDays")); return int((r.value if r else {}).get("days", 30))

def paused(db: Session, uid: str, hold: bool = False) -> M.Subscription | None:
    q = select(M.Subscription).where(M.Subscription.user_id == uid, M.Subscription.status == "paused").order_by(M.Subscription.at.desc()).limit(1)
    return db.scalar(q.with_for_update().execution_options(populate_existing=True) if hold else q)

def _why_not(db: Session, s: M.Subscription) -> str | None:
    if s.status != "active" or is_trial(s): return "Only a paid plan can be paused"
    p = db.get(M.Plan, s.plan_id); lc = life(db, s)
    if p and p.period == "once": return "This plan has no end, so there is nothing to pause"
    if lc.cancel_at_period_end: return "This plan is cancelled. Keep it first, then pause it"
    if lc.renewal_order_id and (o := db.get(M.Order, lc.renewal_order_id)) and o.status in ("created", "creating", "unknown"): return "A payment for this plan is open. Finish it first"
    start = db.scalar(select(SubEvent.at).where(SubEvent.sub_id == s.id, SubEvent.kind == "renewed").order_by(SubEvent.at.desc()).limit(1)) or s.at
    return "You have paused this plan once in this paid time" if db.scalar(select(SubEvent.id).where(SubEvent.sub_id == s.id, SubEvent.kind == "paused", SubEvent.at >= start).limit(1)) else None

def start(db: Session, s: M.Subscription, by: str) -> M.Subscription:
    """The row is held by the caller."""
    k = db.get(M.KV, (NS, s.id)); left = int((k.value if k else {}).get("left", 0)); o = db.get(M.Order, s.order_id) if s.order_id else None
    if k: db.delete(k)
    if o and o.status in ("refunded", "chargeback"): s.status = "cancelled"; event(db, s, "cancelled", "the payment went back while it was paused", by)
    else: s.status = "active"; s.renews_at = M.now_ms() + left; life(db, s).notified_at = None; event(db, s, "unpaused", f"{left // DAY} days left", by)
    db.flush(); return s

def end_due(db: Session) -> int:
    """From the plans job: pauses that have lasted as long as they may. A switched-off feature keeps nobody's days back either."""
    now, n, off = M.now_ms(), 0, not on(db)
    for key, v in db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == NS)).all():
        if not off and now < v["until"]: continue
        s = db.scalar(select(M.Subscription).where(M.Subscription.id == key, M.Subscription.status == "paused").with_for_update(skip_locked=True).execution_options(populate_existing=True))
        if s:
            start(db, s, "system"); n += 1
            if s.status == "active": db.add(M.Notice(user_id=s.user_id, kind="subscription", title="Your plan has started again", body="The pause is over. Your plan goes on with the days that were left.", route="Subscription"))
        elif db.scalar(select(M.Subscription.status).where(M.Subscription.id == key)) != "paused" and (r := db.get(M.KV, (NS, key))): db.delete(r)      # ended or renewed another way
        db.commit()
    return n

def state(db: Session, u: M.User) -> dict:
    s = paused(db, u.id); k = db.get(M.KV, (NS, s.id)) if s else None; p = db.get(M.Plan, s.plan_id) if s else None; c = None if s else current_sub(db, u.id); why = _why_not(db, c) if c else "No plan"
    return {"on": on(db, u), "maxDays": days(db), "canPause": not s and not why, "why": None if s else why, "paused": {"planName": p.name if p else s.plan_id, "daysLeft": k.value["left"] // DAY if k else 0, "until": k.value["until"] if k else None} if s else None}

@router.get("/me/subscription/pause")
def look(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    out = state(db, u); db.rollback(); return out

@router.post("/me/subscription/pause")
def pause(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not on(db, u): raise HTTPException(404, "Not available")
    s = _mine(db, u)
    if why := _why_not(db, s): raise HTTPException(409, why)
    now = M.now_ms(); db.merge(M.KV(ns=NS, key=s.id, value={"left": max(0, s.renews_at - now), "at": now, "until": now + days(db) * DAY}))
    s.status = "paused"; event(db, s, "paused", f"{(s.renews_at - now) // DAY} days kept", u.handle); audit(db, u.handle, "subscription.pause", s.id); db.commit(); return state(db, u)

@router.post("/me/subscription/unpause")
def unpause(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = paused(db, u.id, hold=True)      # also while the switch is off: nobody's paid days stay shut away
    if not s: raise HTTPException(404, "No paused plan")
    if current_sub(db, u.id): raise HTTPException(409, "You have another plan running. This one can go on when that has ended")
    start(db, s, u.handle); audit(db, u.handle, "subscription.unpause", s.id); db.commit(); return {**state(db, u), "subscription": sub_json(db, s if s.status == "active" else None)}

class DaysIn(BaseModel): days: int = Field(ge=1, le=90)

@router.get("/admin/subscriptions/pause-days")
def get_days(a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)): return {"days": days(db), "on": on(db), "pausedNow": len(db.scalars(select(M.KV.key).where(M.KV.ns == NS)).all())}

@router.put("/admin/subscriptions/pause-days")
def put_days(b: DaysIn, a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    db.merge(M.KV(ns="money", key="pauseDays", value={"days": b.days})); audit(db, a.handle, "subscriptions.pause_days", str(b.days)); db.commit(); return get_days(a, db)
