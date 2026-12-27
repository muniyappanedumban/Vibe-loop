"""Hand a paid plan over to another person (booking27 A8, admin gap G4). features.planTransfer, OFF. Both say yes; nothing is charged, paid back or moved.
  GET    /me/subscription/give            {on, canGive, why, offered: {handle, until}, got: {id, from, planName, until, offerEnds}}
  POST   /me/subscription/give {userId}   the offer; it ends by itself after 7 days
  DELETE /me/subscription/give            taken back, also while the switch is off
  POST   /me/subscription/give/answer {id, yes}
The paid days go with the plan. Team seats, a chosen next plan and the automatic renewal of the person before end. The price that person had agreed to stays theirs: the next payment costs the plan's price.
Bills and orders stay with whoever paid; when that payment goes back in full, the plan ends (plan_now.money_back). KV plangive <subscription> {from, to, at, until}."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .leaving import gone_for
from .realtime import feature
from .routes_subs import SubEvent, current_sub, event, held, is_trial, life, life_read
from .security import audit, current_user

SWITCH, NS, DAY, DAYS = "planTransfer", "plangive", 86_400_000, 7; router = APIRouter(tags=["subscriptions"])
BASE["features"].setdefault(SWITCH, False); META.setdefault(SWITCH, ("money", "vibeloop5", "money", []))
NOT_THEM = "This person can't take over a plan"

def on(db: Session, u: M.User) -> bool: return feature(db, u, "planTransfer") is True

def _why_not(db: Session, s: M.Subscription) -> str | None:
    from .play_billing import row
    lc = life_read(db, s); p = db.get(M.Plan, s.plan_id); o = db.get(M.Order, s.order_id) if s.order_id else None
    if s.status != "active" or is_trial(s) or not o or o.status != "paid": return "Only a paid plan can be handed over"
    if row(db, s): return "This plan is paid through the app store, so it stays with that account"
    if p and p.period == "once": return "This plan belongs to one person"
    if lc.cancel_at_period_end: return "This plan is cancelled. Keep it first"
    if lc.renewal_order_id and (r := db.get(M.Order, lc.renewal_order_id)) and r.status in ("created", "creating", "unknown"): return "A payment for this plan is open. Finish it first"
    start = db.scalar(select(SubEvent.at).where(SubEvent.sub_id == s.id, SubEvent.kind == "renewed").order_by(SubEvent.at.desc()).limit(1)) or s.at
    return "This plan was handed over once in this paid time" if db.scalar(select(SubEvent.id).where(SubEvent.sub_id == s.id, SubEvent.kind == "given", SubEvent.at >= start).limit(1)) else None

def _live(r: M.KV | None) -> dict | None: return r.value if r and isinstance(r.value, dict) and r.value.get("until", 0) > M.now_ms() else None

def _to(db: Session, u: M.User, s: M.Subscription | None) -> tuple[dict, M.User] | None:
    """This person's own standing offer and who it is for. Somebody who left or was closed meanwhile: the offer counts no more, and nobody is named."""
    v = _live(db.get(M.KV, (NS, s.id))) if s else None; t = db.get(M.User, v["to"]) if v and v["from"] == u.id else None
    return (v, t) if t and not gone_for(u, t) else None

def _got(db: Session, u: M.User) -> tuple[M.Subscription, dict, M.User] | None:
    """The newest offer to this person that still stands."""
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["to"].as_string() == u.id).order_by(M.KV.key.desc()).limit(20)):
        v, s = _live(r), db.get(M.Subscription, r.key); f = db.get(M.User, v["from"]) if v else None
        if v and s and s.user_id == v["from"] and not gone_for(u, f): return s, v, f
    return None

def state(db: Session, u: M.User) -> dict:
    s = current_sub(db, u.id); why = _why_not(db, s) if s else "No plan"; m = _to(db, u, s)
    g = _got(db, u) if on(db, u) else None; p = db.get(M.Plan, g[0].plan_id) if g else None
    return {"on": on(db, u), "canGive": bool(s) and not why and not m, "why": why if s else None, "offered": {"handle": m[1].handle, "until": m[0]["until"]} if m else None,
            "got": {"id": g[0].id, "from": g[2].handle, "planName": p.name if p else "", "until": g[0].renews_at, "offerEnds": g[1]["until"]} if g else None}

def _notice(db: Session, uid: str, title: str, body: str) -> None: db.add(M.Notice(user_id=uid, kind="subscription", title=title, body=body, route="Subscription"))

@router.get("/me/subscription/give")
def look(u: M.User = Depends(current_user), db: Session = Depends(get_db)): return state(db, u)

class GiveIn(BaseModel): userId: str = Field(min_length=1, max_length=40)

@router.post("/me/subscription/give")
def give(b: GiveIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .adult import is_known_adult
    from .ratelimit import enforce_write
    from .v2common import blocked_between
    if not on(db, u): raise HTTPException(404, "Not available")
    enforce_write("plan_give", u.id, ""); s = held(db, u.id, wait=True); t = db.get(M.User, b.userId)
    if not s: raise HTTPException(404, "No plan")
    if why := _why_not(db, s): raise HTTPException(409, why)
    if gone_for(u, t): raise HTTPException(404, "No one with that @ID")
    if t.id == u.id: raise HTTPException(400, "You already have the plan")
    if _to(db, u, s): raise HTTPException(409, "You have offered this plan to somebody. Take that back first")
    if blocked_between(db, u.id, t.id) or not is_known_adult(t) or not on(db, t): raise HTTPException(409, NOT_THEM)      # which of these it is stays theirs
    p = db.get(M.Plan, s.plan_id); db.merge(M.KV(ns=NS, key=s.id, value={"from": u.id, "to": t.id, "at": M.now_ms(), "until": M.now_ms() + DAYS * DAY}))
    _notice(db, t.id, "You are offered a plan", f"@{u.handle.lstrip('@')} wants to hand over {p.name if p else 'a plan'} to you. Say yes or no in My plan."); audit(db, u.handle, "subscription.give_offer", f"{s.id} {t.id}"); db.commit(); return state(db, u)

@router.delete("/me/subscription/give")
def take_back(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = held(db, u.id, wait=True); r = db.get(M.KV, (NS, s.id)) if s else None
    if r and r.value.get("from") == u.id: db.delete(r); audit(db, u.handle, "subscription.give_back", s.id)
    db.commit(); return state(db, u)

class AnswerIn(BaseModel): id: str = Field(min_length=3, max_length=40); yes: bool

@router.post("/me/subscription/give/answer")
def answer(b: AnswerIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .adult import is_known_adult
    from .ads_plan import covered
    from .plan_extras import offered, seats_of
    from .plan_pause import paused
    if not on(db, u): raise HTTPException(404, "Not available")
    s = db.scalar(select(M.Subscription).where(M.Subscription.id == b.id).with_for_update().execution_options(populate_existing=True)); r = db.get(M.KV, (NS, b.id), populate_existing=True); v = _live(r); f = db.get(M.User, v["from"]) if v else None
    if not s or not v or v["to"] != u.id or s.user_id != v["from"] or gone_for(u, f): raise HTTPException(404, "This offer has ended")
    if not b.yes:
        db.delete(r); _notice(db, f.id, "Your plan stays with you", f"@{u.handle.lstrip('@')} didn't take it over."); audit(db, u.handle, "subscription.give_no", s.id); db.commit(); return state(db, u)
    if why := _why_not(db, s): raise HTTPException(409, "This plan can't be handed over now")
    if not is_known_adult(u): raise HTTPException(403, "Plans are for adults (18+). Add your date of birth first (Edit profile)")
    if current_sub(db, u.id) or paused(db, u.id): raise HTTPException(409, "You have a plan already. You can take this one when yours has ended")
    if db.scalar(select(M.Order.id).where(M.Order.user_id == u.id, M.Order.kind == "subscription", M.Order.status.in_(("created", "creating", "unknown"))).limit(1)): raise HTTPException(409, "You have begun to pay for a plan. Finish or cancel that first")
    if not offered(db, u, s.plan_id): raise HTTPException(409, "This plan isn't offered where you live")
    if why := covered(db, u, s.plan_id): raise HTTPException(409, why)
    team = seats_of(db, s.id); lc = life(db, s); s.user_id = u.id; s.price = None; lc.pending_plan_id = lc.renewal_order_id = lc.notified_at = None
    for ns, k in ((NS, s.id), ("plans", f"seats:{s.id}"), ("plans", f"agreed:{s.id}"), ("plans", f"movetold:{s.id}"), ("autorenew", s.id)):
        if x := db.get(M.KV, (ns, k)): db.delete(x)
    from .plan_seats import handed_over; handed_over(db, s.id)
    p = db.get(M.Plan, s.plan_id); name = p.name if p else "Your plan"; event(db, s, "given", "handed over; no money moved", u.handle)
    for x in team:
        if x != u.id: _notice(db, x, "Your place in a plan has ended", "The plan belongs to somebody else now.")
    _notice(db, f.id, "Your plan was handed over", f"{name} belongs to @{u.handle.lstrip('@')} now. No money was moved."); audit(db, u.handle, "subscription.give_yes", f"{s.id} from {f.id}"); db.commit(); return state(db, u)

def since(db: Session, sid: str) -> int:
    """What happened before the plan was handed over is the other person's."""
    return db.scalar(select(SubEvent.at).where(SubEvent.sub_id == sid, SubEvent.kind == "given").order_by(SubEvent.at.desc()).limit(1)) or 0

def erase(db: Session, uid: str) -> None:
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, or_(M.KV.value["from"].as_string() == uid, M.KV.value["to"].as_string() == uid))): db.delete(r)
