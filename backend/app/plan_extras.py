"""#175 part 2 · Plan module and type, team seats, and trials that run only when an admin turns them on.

Stored per plan in KV plans/meta:<planId> = {module: glow|hush|both, type, seats, trialDays}:
  type   individual | creator | business | vendor | recruiter | community | professional (spec §9)
  seats  how many other accounts the subscriber may add (team plans); 0 = just the subscriber
  trialDays  0 = no trial (default). A trial is free and needs no payment details; it ends like any period and then
         renews only if the person pays (no auto-renewal exists). One trial per person per plan, ever.
Seats: the subscriber adds/removes accounts; seat holders get the plan's entitlements while the subscription is
entitled (active or in grace). Seat lists live in KV plans/seats:<subId>.

  GET  /money/plans            (existing) now includes module, type, seats, trialDays; ?module=glow|hush filters
  POST /me/subscription/trial {planId}
  GET  /me/subscription/seats, POST {userId}, DELETE /me/subscription/seats/{userId}
  GET  /me/entitlements        (existing) also true for seat holders ("via": "seat")
  GET/PUT /admin/money/plans/{id}/meta     finance perm, audited"""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .leaving import gone_for
from .db import get_db
from . import models as M
from .security import audit, current_user
from .perms import perm

router = APIRouter()
TYPES = ("individual", "creator", "business", "vendor", "recruiter", "community", "professional")
DEFAULT = {"module": "both", "type": "individual", "seats": 0, "trialDays": 0, "tier": ""}
TIERS = ("starter", "growth", "pro", "enterprise", "advertiser")      # R169 §7 slots; which plan fills one, its price and features: staff
DAY = 86_400_000


def meta(db: Session, plan_id: str) -> dict:
    if "--" in plan_id: return {**meta(db, plan_id.split("--")[0]), "trialDays": 0}      # a length of a plan (plan_terms): everything is its plan's, the trial only there
    r = db.get(M.KV, ("plans", f"meta:{plan_id}")); return {**DEFAULT, **((r.value if r else None) or {})}

def seats_of(db: Session, sub_id: str) -> list[str]:
    r = db.get(M.KV, ("plans", f"seats:{sub_id}")); return list((r.value if r else None) or [])

def seat_rows(uid: str):
    """Asked on nearly every paid feature: the index ix_kv_plans_seats answers, never a read of all plans."""
    from sqlalchemy import bindparam, literal_column
    from sqlalchemy.dialects.postgresql import JSONB
    return select(M.KV.key).where(M.KV.ns == literal_column("'plans'"), literal_column(M.KV_SEATS, JSONB).contains(bindparam("seat", [uid], JSONB, unique=True)))

def seat_sub(db: Session, uid: str) -> M.Subscription | None:
    """A subscription this person holds a seat on, if it is entitled now."""
    from .routes_subs import entitled
    for k in db.scalars(seat_rows(uid)):
        s = db.get(M.Subscription, k.split(":", 1)[1])
        if s and entitled(s): return s
    return None


class OfferIn(BaseModel):
    percent: int = Field(ge=1, le=90); startAt: int = Field(ge=0); endAt: int = Field(ge=0)


class MetaIn(BaseModel):
    module: Literal["glow", "hush", "both"] = "both"; type: Literal[TYPES] = "individual"  # type: ignore[valid-type]
    seats: int = Field(default=0, ge=0, le=500); trialDays: int = Field(default=0, ge=0, le=30)
    tier: Literal["", "starter", "growth", "pro", "enterprise", "advertiser"] = ""      # R169 §7: a business plan's slot (Business Starter … Advertiser Plan)
    # R54 area plans (features.areaPlans OFF): where the plan is offered — "IN" (all India), a state code, or a zone key. Empty = not offered
    # while area plans are on. An offer is a time-boxed percentage off; codes are in coupons.py.
    areas: list[str] = Field(default_factory=list, max_length=60); offer: OfferIn | None = None
    graceDays: int | None = Field(default=None, ge=0, le=30)      # days to pay late for this plan (plan_terms planGrace, OFF); empty = the days for all plans


BASE_FEATURES_SET = False
def _register():
    global BASE_FEATURES_SET
    if not BASE_FEATURES_SET:
        from .config_resolver import BASE
        BASE["features"].setdefault("areaPlans", False); BASE_FEATURES_SET = True
_register()


def _where(db: Session, u: M.User) -> tuple[set, str] | None:
    """Once per request: (the person's state codes, their zone), or None when area plans are off."""
    k = ("area_where", u.id); w = db.info.get(k, False)
    if w is False:
        from .realtime import feature
        if not feature(db, u, "areaPlans"): w = None
        else:
            from .india_states import codes
            from . import config_resolver as R
            st = (u.state or "").upper(); p = u.profile or {}
            w = (codes(st), R.zone_for("IN", R.zones(db), st, str(p.get("district") or ""), str(p.get("pin") or "")).upper())
        db.info[k] = w
    return w


def offered(db: Session, u: M.User, pid: str, m: dict | None = None) -> bool:
    """R54: with area plans on, a plan is offered only where the admin activated it (all India, the person's state, or their zone)."""
    w = _where(db, u)
    if w is None: return True
    areas = {a.upper() for a in ((m or meta(db, pid)).get("areas") or [])}
    return bool(areas) and ("IN" in areas or bool(w[0] & areas) or w[1] in areas)


def area_price(db: Session, u: M.User, pid: str, pr: dict | None, m: dict | None = None, renewal: bool = False) -> dict | None:
    """The price this person pays: refused where not offered; a live offer applied (the same number on the list and at checkout).
    A renewal of a plan someone already has is never refused for its area: they keep it at the base price (no offer) until it lapses."""
    if not pr: return pr
    m = m or meta(db, pid)
    if not offered(db, u, pid, m):
        if renewal: return pr
        raise HTTPException(409, "This plan isn't offered in your area — pick another plan")
    from .place_prices import price_at
    if (n := price_at(db, u, f"plan:{pid}", pr["amount"])) != pr["amount"]:
        from .routes_money import inr
        pr = {**pr, "amount": n, "display": inr(n)["display"]}
    o = m.get("offer"); now = M.now_ms()
    if o and o["startAt"] <= now < o["endAt"]:
        return {**pr, "amount": max(100, pr["amount"] * (100 - int(o["percent"])) // 100), "was": pr["amount"], "offerEndsAt": o["endAt"]}
    return pr

@router.get("/admin/money/plans/{pid}/meta")
def get_meta(pid: str, a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    if not db.get(M.Plan, pid): raise HTTPException(404, "Plan not found")
    return meta(db, pid)

@router.put("/admin/money/plans/{pid}/meta")
def put_meta(pid: str, b: MetaIn, a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    if "--" in pid: raise HTTPException(409, "Set this on the plan itself: its lengths follow it")
    if not db.get(M.Plan, pid): raise HTTPException(404, "Plan not found")
    from . import makerchecker as MC
    from .routes_money import lock_plans
    lock_plans(db); now = meta(db, pid)
    if b.areas:
        from .india_types import _codes
        zs = {k.upper() for k in __import__("app.config_resolver", fromlist=["zones"]).zones(db)}
        bad = [x for x in b.areas if x.upper() not in _codes() | zs | {"IN"}]
        if bad: raise HTTPException(422, f"Unknown area: {', '.join(bad[:5])} (IN, an Indian state, or a zone)")
    if b.offer and b.offer.endAt <= b.offer.startAt: raise HTTPException(422, "The offer must end after it starts")
    if b.tier and b.type != "business": raise HTTPException(422, "Only a business plan has a tier")
    if b.trialDays != now["trialDays"] or (b.offer or None) != (now.get("offer") and OfferIn(**now["offer"])) or sorted(b.areas) != sorted(now.get("areas") or []):   # money changes (who may pay, at what price): a second person   # a free trial changes what people pay: a second person, always
        if (g := MC.gate(db, a, "policy", "plans.meta", {"pid": pid, "meta": b.model_dump(), "seen": now}, 0, f"{pid} trial {now['trialDays']} -> {b.trialDays} days, offer {b.offer.percent if b.offer else 0}%", always=a.role != "owner")): return g
    db.merge(M.KV(ns="plans", key=f"meta:{pid}", value={k: v for k, v in b.model_dump().items() if k != "graceDays" or v is not None}))
    audit(db, a.handle, "plan.meta", f"{pid} {b.model_dump()}"); db.commit(); return meta(db, pid)


class TrialIn(BaseModel): planId: str = Field(max_length=40)

@router.post("/me/subscription/trial")
def start_trial(b: TrialIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_money import gate
    from .routes_subs import current_sub, event, sub_json, fmt
    gate(db, u, "subscriptions")
    p = db.get(M.Plan, b.planId)
    if not p or not p.active: raise HTTPException(404, "Plan not found")
    m = meta(db, p.id)
    if not m["trialDays"]: raise HTTPException(409, "This plan has no trial")
    if not offered(db, u, p.id, m): raise HTTPException(409, "This plan isn't offered to you")   # as in the list of plans
    from .adult import need_adult; need_adult(u, "Trials aren't available on teen accounts")
    if current_sub(db, u.id): raise HTTPException(409, "You already have a subscription")
    key = ("plans", f"trialUsed:{u.id}:{p.id}")
    if db.get(M.KV, key): raise HTTPException(409, "You've already had a trial of this plan")
    from .money_settled import may_begin; may_begin(db, u.id)
    now = M.now_ms()
    s = M.Subscription(user_id=u.id, plan_id=p.id, status="active", renews_at=now + m["trialDays"] * DAY, order_id=f"trial:{p.id}")
    db.add(s); db.flush(); db.merge(M.KV(ns=key[0], key=key[1], value={"at": now, "subId": s.id}))
    event(db, s, "trial", f"{m['trialDays']} days free, ends {fmt(s.renews_at)}; renews only if you pay", u.handle)
    audit(db, u.handle, "subscription.trial", f"{s.id} {p.id}"); db.commit()
    return {**sub_json(db, s), "trial": True, "note": "Free trial. Nothing is charged automatically — renew by paying before it ends."}


class SeatIn(BaseModel): userId: str = Field(max_length=40)

def _owner_sub(db: Session, u: M.User) -> tuple[M.Subscription, dict]:
    from .routes_subs import current_sub, entitled
    s = current_sub(db, u.id)
    if not s or not entitled(s): raise HTTPException(404, "No active subscription")
    m = meta(db, s.plan_id)
    from .plan_seats import room, view
    m = {**m, "seats": room(db, s, m), "more": view(db, u, s, m)}      # with what was bought (planSeatSteps)
    if not m["seats"] and not m["more"]: raise HTTPException(409, "This plan has no team seats")
    return s, m

@router.get("/me/subscription/seats")
def list_seats(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s, m = _owner_sub(db, u); ids = seats_of(db, s.id)
    users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_(ids or [""])))}
    return {"seats": m["seats"], "used": len(ids), **({"more": m["more"]} if m["more"] else {}), "members": [{"id": i, "handle": users[i].handle if i in users else None} for i in ids]}

@router.post("/me/subscription/seats")
def add_seat(b: SeatIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s, m = _owner_sub(db, u); ids = seats_of(db, s.id)
    t = db.get(M.User, b.userId)
    if gone_for(u, t): raise HTTPException(404, "User not found")
    if t.id == u.id: raise HTTPException(400, "You already have the plan")
    if t.id in ids: return list_seats(u, db)
    if len(ids) >= m["seats"]: raise HTTPException(409, f"All {m['seats']} seats are in use")
    if seat_sub(db, t.id): raise HTTPException(409, "That account already has a seat on another plan")
    db.merge(M.KV(ns="plans", key=f"seats:{s.id}", value=[*ids, t.id]))
    db.add(M.Notice(user_id=t.id, kind="system", title="You were added to a plan", body=f"@{u.handle.lstrip('@')} gave you a seat on their plan.", route="Payments"))
    audit(db, u.handle, "subscription.seat_add", f"{s.id} {t.id}"); db.commit(); return list_seats(u, db)

@router.delete("/me/subscription/seats/{uid}")
def remove_seat(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s, _ = _owner_sub(db, u); ids = seats_of(db, s.id)
    if uid not in ids: raise HTTPException(404, "Not on your plan")
    db.merge(M.KV(ns="plans", key=f"seats:{s.id}", value=[i for i in ids if i != uid]))
    audit(db, u.handle, "subscription.seat_remove", f"{s.id} {uid}"); db.commit(); return list_seats(u, db)


def _register():
    from . import makerchecker as MC
    def do_meta(db, p, ap):
        from .price_book import may_approve_prices
        from .routes_money import lock_plans
        may_approve_prices(db, ap); lock_plans(db)
        r = db.get(M.KV, ("plans", f"meta:{p['pid']}"), populate_existing=True)
        if {**DEFAULT, **((r.value if r else None) or {})} != p["seen"]: raise HTTPException(409, "The plan changed since the request. Ask again.")
        return put_meta(p["pid"], MetaIn(**p["meta"]), ap, db)
    MC.register("plans.meta")(do_meta)
_register()
