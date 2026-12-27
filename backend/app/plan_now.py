"""Part-month price: change to a dearer plan today and pay only the difference for the days left (owner "OK all", 15 Dec 2026). Switch planChangeNow (OFF).
  GET  /me/subscription/change-now            the plans that can start today, each with the exact amount and the days it covers
  POST /me/subscription/change-now {planId, amount}   makes that one payment; the plan changes only when the payment is confirmed
The renewal date stays. A cheaper plan still starts at the next renewal (POST /me/subscription/change): nothing is paid back here.
The order's note is "change:<subscription>:<plan before>:<order before>:<full price of the new plan>", so a full refund puts the earlier plan back."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .realtime import feature
from .security import current_user

SWITCH, LEAST = "planChangeNow", 100      # a payment under ₹1 can't be made
router = APIRouter()
BASE["features"].setdefault(SWITCH, False); META[SWITCH] = ("both", "vibeloop5", "normal", ["money"])

def parts(note: str | None) -> tuple[str, str, str, int] | None:
    x = (note or "").split(":")
    return (x[1], x[2], x[3], int(x[4])) if len(x) == 5 and x[0] == "change" and x[4].isdigit() else None

def _days(s: M.Subscription, now: int) -> int:
    from .routes_subs import DAY
    return max(0, -((now - s.renews_at) // DAY))      # a started day counts, so the amount stays the same for a day

def quote(db: Session, u: M.User, s: M.Subscription | None, p: M.Plan | None, now: int | None = None) -> dict | None:
    """None: this plan can't start today (then it can start at the next renewal)."""
    from .plan_extras import area_price, offered
    from .routes_money import country_of, inr, price_for
    from .routes_subs import DAY, is_trial, life_read, period_ms, sub_settings
    now = now or M.now_ms()
    if not s or s.status != "active" or is_trial(s) or not p or not p.active or p.id == s.plan_id or not sub_settings(db)["allowPlanChange"]: return None
    cur, o = db.get(M.Plan, s.plan_id), db.get(M.Order, s.order_id) if s.order_id else None
    from .plan_seats import of_sub
    if of_sub(db, s.id): return None      # with extra places: at the next renewal, when their price is counted new
    if not cur or "once" in (cur.period, p.period) or not o or o.status != "paid" or life_read(db, s).cancel_at_period_end or not offered(db, u, p.id): return None
    pr = price_for(db, p.prices or {}, country_of(u))
    if not pr or pr["currency"] != o.currency: return None
    pr = area_price(db, u, p.id, pr); had = parts(o.note); paid = had[3] if had else o.amount; days = _days(s, now)
    amount = pr["amount"] * days * DAY // period_ms(db, p.id) - -(-paid * days * DAY // period_ms(db, cur.id))      # both halves rounded in the person's favour
    if days < 1 or amount < LEAST: return None
    return {"planId": p.id, "planName": p.name, "amount": amount, "currency": pr["currency"], "display": inr(amount, pr["currency"])["display"], "days": days, "until": s.renews_at, "full": pr["amount"]}

def _on(db: Session, u: M.User):
    if not feature(db, u, SWITCH): raise HTTPException(404, "Not found")

@router.get("/me/subscription/change-now")
def choices(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .routes_subs import current_sub
    s = current_sub(db, u.id)
    from .plan_terms import may_buy
    return {"items": [q for p in db.scalars(select(M.Plan).where(M.Plan.active.is_(True))) if may_buy(db, p.id) and (q := quote(db, u, s, p))] if s else []}

# ---------------------------------------------------------------- the plan page: this month's use, and what a smaller plan takes away (vibeloop8 UX, planUsage OFF)
BASE["features"].setdefault("planUsage", False); META["planUsage"] = ("both", "vibeloop8", "normal", [])

def lose(db: Session, cur: M.Plan | None, to: M.Plan) -> list[str]:
    """What the person has now and the other plan doesn't: its features by name, its perks as written, fewer team seats. Nothing else is guessed."""
    from .plan_extras import meta
    from .plan_slots import names
    from .routes_subs import plan_features
    if not cur or cur.id == to.id: return []
    a, b = plan_features(db, cur.id), set(plan_features(db, to.id)); out = names([k for k in a if k not in b]); have = set(out)
    out += [x for x in cur.perks or [] if x not in set(to.perks or []) and x not in have]
    s1, s2 = int(meta(db, cur.id).get("seats") or 0), int(meta(db, to.id).get("seats") or 0)
    if s1 > s2: out.append(f"Team seats: {s1} to {s2}")
    return out

@router.get("/me/plan-usage")
def usage(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Only counters that have a limit: automatic video edits this month, and storage (all of it, not only this month). lose: per plan the person could move to."""
    if not feature(db, u, "planUsage"): raise HTTPException(404, "Not available")
    from . import transfer_limits as TL, video_ops as V
    from .routes_subs import current_sub
    items = []
    if feature(db, u, "videoTimeline") and feature(db, u, "autoEdits") and (lim := V.limit_sec(db, u)): items.append({"key": "autoEdits", "used": V.used_sec(db, u.id) // 60, "limit": lim // 60, "unit": "minutes", "month": True})
    c = TL.caps(db, u)
    if c["quota"]: items.append({"key": "storage", "used": c["used"] + c["reserved"], "limit": c["quota"], "unit": "bytes", "month": False})
    s = current_sub(db, u.id); cur = db.get(M.Plan, s.plan_id) if s else None
    return {"month": V._month(), "items": items, "lose": {p.id: x for p in db.scalars(select(M.Plan).where(M.Plan.active.is_(True), M.Plan.id != (cur.id if cur else ""))) if (x := lose(db, cur, p))} if cur else {}}

class NowIn(BaseModel):
    planId: str = Field(max_length=40); amount: int = Field(ge=0)      # what the person was shown and said yes to

@router.post("/me/subscription/change-now")
def change_now(b: NowIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .first_release import payments_closed
    from .routes_money import create_order, gate
    from .routes_subs import _mine, event
    gate(db, u, "subscriptions"); payments_closed()
    s = _mine(db, u); p = db.get(M.Plan, b.planId)
    if not p or not p.active: raise HTTPException(404, "Plan not found")
    q = quote(db, u, s, p)
    if not q: raise HTTPException(409, "This plan can't start today. You can choose it for your next renewal")
    if q["amount"] != b.amount: raise HTTPException(409, "The price has changed since you saw it. Nothing was ordered. Look at the new price and confirm it")
    note = f"change:{s.id}:{s.plan_id}:{s.order_id}:{q['full']}"
    from . import money_pauses; money_pauses.check_order(db, "subscription", note)
    from . import connect
    if connect.global_state(db).get("emergencyOff"): raise HTTPException(503, "Payments are paused right now. Nothing was charged. Please try again later.")
    o = db.scalar(select(M.Order).where(M.Order.user_id == u.id, M.Order.note == note, M.Order.ref_id == p.id, M.Order.amount == q["amount"], M.Order.status == "created", M.Order.pay_url.is_not(None)).limit(1))
    if o: return {"orderId": o.id, "payUrl": o.pay_url, "status": o.status, "reused": True}
    return create_order(db, u, kind="subscription", ref_id=p.id, creator_id=None, amount=q["amount"], currency=q["currency"], provider=None, description=f"{p.name}: {q['days']} days", note=note,
                        on_created=lambda o: event(db, s, "change_link", o.id, u.handle))

def on_paid(db: Session, o: M.Order) -> bool:
    """From mark_paid. True when the order was a change: the plan changes, the renewal date stays."""
    x = parts(o.note)
    if o.kind != "subscription" or not x: return False
    from .routes_subs import event, fmt, life
    db.flush(); s = db.get(M.Subscription, x[0], with_for_update=True, populate_existing=True)
    if not s or s.status != "active" or s.order_id != x[2] or s.renews_at <= M.now_ms():      # renewed, changed or ended since: the money bought nothing
        from .pay_orders import alert
        alert(db, o, "paid for a plan change, but the plan had been renewed, changed or ended by then: refund it"); return True
    s.plan_id, s.order_id = o.ref_id, o.id; lc = life(db, s); lc.pending_plan_id = None; lc.renewal_order_id = None
    from .plan_terms import keep; keep(db, s)
    event(db, s, "plan_changed", f"{x[1]} -> {o.ref_id}, order {o.id}, renews {fmt(s.renews_at)}"); return True

def money_back(db: Session, o: M.Order, by: str) -> None:
    """A subscription order went back in full. A change: the plan from before it is back. The order under a change: the plan ends, as it stood on that payment."""
    from .routes_subs import event
    if (x := parts(o.note)):
        for s in db.scalars(select(M.Subscription).where(M.Subscription.order_id == o.id, M.Subscription.status == "active")):
            s.plan_id, s.order_id = x[1], x[2]; event(db, s, "plan_changed", f"change refunded, back to {x[1]}", by)
        db.flush(); return
    for s in db.scalars(select(M.Subscription).where(or_(M.Subscription.user_id == o.user_id, M.Subscription.order_id.in_(select(M.Order.id).where(M.Order.user_id == o.user_id, M.Order.kind == "subscription"))), M.Subscription.status == "active")):      # also one they handed over (plan_give)
        top, seen = db.get(M.Order, s.order_id) if s.order_id else None, 0
        while top and (y := parts(top.note)) and seen < 20:
            if y[2] == o.id: s.status = "cancelled"; event(db, s, "cancelled", "payment refunded", by); break
            top, seen = db.get(M.Order, y[2]), seen + 1
