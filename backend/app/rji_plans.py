"""RAJI plans: Free (₹0 and on by default; the admin may price it or switch it off, owner 13 Dec), Plus, Pro, Business (monthly or yearly) and Enterprise (custom), as a SEPARATE subscription from the
LoopVib plan, in its own table, so buying RAJI Plus never replaces a Backstage Pass or a business plan (routes_subs.current_sub keeps one row
per person). An admin may also BUNDLE a tier into any LoopVib plan: a key "rji:<tier>" among that plan's features (KV plan_features, the
existing admin page) gives the tier to everyone entitled to the plan. India pricing rules of the money engine apply: nothing renews by itself;
the person pays each period through a provider link (create_order, kind "rji"); the webhook's mark_paid calls on_paid here.
  tier_of(db, u)     admin override (with its end) > paid RAJI plan > bundled in the LoopVib plan > "free"
  GET  /rji/plans                     the tiers, prices (minor units INR), trial days, what each gives (for the Plans screen)
  POST /rji/subscribe {tier, period}  → a payment link (sandbox in dev); the plan starts when it is paid
  POST /rji/trial {tier}              once per person per tier, when the admin set trialDays > 0
  POST /rji/cancel                    nothing renews anyway: this ends the plan at its end date and says so
  GET/PUT /admin/rji/plans            prices, yearly, trialDays, on/off, name (finance perm, audited). Free is edited like the others; staff accounts are never asked to pay."""
import re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import BigInteger, String, select
from sqlalchemy.orm import Mapped, Session, mapped_column
from . import models as M
from .db import Base, get_db
from .kvutil import kv_lock
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["rji-ai"])
NS = "rji"
TIERS = ("free", "plus", "pro", "business", "enterprise")
RANK = {t: i for i, t in enumerate(TIERS)}
DAY = 86_400_000
PERIOD_MS = {"month": 30 * DAY, "quarter": 91 * DAY, "year": 365 * DAY}      # quarter: plan_terms planLengths (OFF)
DEFAULT_PLANS = {
    "free":       {"name": "Free",            "month": 0,     "quarter": 0, "year": 0,      "trialDays": 0,  "on": True,  "custom": False, "blurb": "Chat, voice, basic automation. No card needed."},
    "plus":       {"name": "RAJI Plus",     "month": 19900, "quarter": 0, "year": 199900, "trialDays": 7,  "on": True,  "custom": False, "blurb": "More usage and more automation rules."},
    "pro":        {"name": "RAJI Pro",      "month": 49900, "quarter": 0, "year": 499900, "trialDays": 7,  "on": True,  "custom": False, "blurb": "Workflows, business replies, advertising analysis."},
    "business":   {"name": "RAJI Business", "month": 99900, "quarter": 0, "year": 999900, "trialDays": 14, "on": True,  "custom": False, "blurb": "Team, business inbox, multiple accounts, knowledge base."},
    "enterprise": {"name": "RAJI Enterprise","month": 0,    "quarter": 0, "year": 0,      "trialDays": 0,  "on": False, "custom": True,  "blurb": "Custom deployment, policies and integrations."},
}


class RjiSub(Base):
    """One RAJI plan period of a person. source: paid | trial | admin. A new period after the old one ends is a new row (history stays)."""
    __tablename__ = "rji_subscriptions"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("rji"))
    user_id: Mapped[str] = mapped_column(String(40), index=True)
    tier: Mapped[str] = mapped_column(String(12)); period: Mapped[str] = mapped_column(String(8), default="month")
    status: Mapped[str] = mapped_column(String(12), default="active")          # active | ended | cancelled
    source: Mapped[str] = mapped_column(String(8), default="paid")
    starts_at: Mapped[int] = mapped_column(BigInteger); ends_at: Mapped[int] = mapped_column(BigInteger, index=True)
    order_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


NO_PROMISE = re.compile(r"life[ -]?time|life[ -]?long|for ?ever\b|for life\b", re.I)   # owner, 13 Dec: no lifetime promise anywhere a person can read

def plans(db: Session) -> dict:
    r = db.get(M.KV, (NS, "plans")); over = (r.value if r else None) or {}
    out = {t: {**DEFAULT_PLANS[t], **{k: v for k, v in (over.get(t) or {}).items() if k in DEFAULT_PLANS[t]}} for t in TIERS}
    for t in TIERS:                                          # a name or line saved before the rule (staging still had the old Free name) is shown as today's default
        for k in ("name", "blurb"):
            if NO_PROMISE.search(str(out[t][k])): out[t][k] = DEFAULT_PLANS[t][k]
    return out

def current(db: Session, uid: str) -> RjiSub | None:
    from .kv_once import once
    return once(db, ("rjisub", uid), lambda: _current(db, [uid]).get(uid))

def _current(db: Session, ids: list[str]) -> dict[str, RjiSub]:
    from .db import among
    now = M.now_ms(); out: dict[str, RjiSub] = {}
    # "cancelled" still counts until its end date: the person paid for the period and was told they keep it (audit 12 Dec). "ended" (money went back, staff) does not.
    for s in db.scalars(select(RjiSub).where(among(RjiSub.user_id, ids), RjiSub.status.in_(("active", "cancelled")), RjiSub.ends_at > now).order_by(RjiSub.ends_at.desc())):
        if s.user_id not in out or RANK[s.tier] > RANK[out[s.user_id].tier]: out[s.user_id] = s      # the highest, and of two the same the one that ends last
    return out

def bundled(db: Session, u: M.User) -> str | None:
    """A tier the person's LoopVib plan carries ("rji:plus" in its features), while that plan is entitled."""
    from .routes_subs import current_sub, entitled, plan_features
    s = current_sub(db, u.id)
    if not (s and entitled(s)): return None
    ts = [k[4:] for k in plan_features(db, s.plan_id) if k.startswith("rji:") and k[4:] in TIERS]
    return max(ts, key=RANK.get) if ts else None

def own_tier(db: Session, u: M.User) -> tuple[str, bool]:
    """(tier, set by the admin): the person's own tier, without any team seat they hold."""
    from .rji_ai import user_admin
    a = user_admin(db, u.id)
    if a.get("tier") in TIERS and (not a.get("until") or int(a["until"]) > M.now_ms()): return a["tier"], True
    best = "free"
    if (s := current(db, u.id)): best = s.tier
    if (b := bundled(db, u)) and RANK[b] > RANK[best]: best = b
    return best, False

def tier_of(db: Session, u: M.User) -> str:
    best, forced = own_tier(db, u)
    if forced: return best                                   # the admin's own choice for this person stands
    from .rji_team import seat_tier                          # R192 row 11: a seat in a Business team, while that plan carries it
    if (t := seat_tier(db, u)) and RANK[t] > RANK[best]: best = t
    return best

def tiers_of(db: Session, ids) -> dict[str, str]:
    """tier_of() for many people, 400 at a time: what each of them needs is asked for together first (one by one, 1,200 people asked 6,000 questions: vibeloop2, 26 Dec)."""
    from .db import among
    from .kv_once import ahead, tell
    out, ids = {}, list(ids)
    for i in range(0, len(ids), 400):
        part = ids[i:i + 400]; people = list(db.scalars(select(M.User).where(among(M.User.id, part))))
        ahead(db, NS, [k + p for k in ("admin:", "seat:") for p in part]); tell(db, "rjisub", part, _current(db, part))
        S = M.Subscription; plans_ = {}
        for s in db.scalars(select(S).where(among(S.user_id, part), S.status.in_(("active", "past_due"))).order_by(S.at.desc())): plans_.setdefault(s.user_id, s)
        tell(db, "sub", part, plans_)
        out |= {u.id: tier_of(db, u) for u in people}
    return out

def sub_json(db: Session, u: M.User) -> dict:
    s = current(db, u.id); b = bundled(db, u)
    from .rji_ai import user_admin
    a = user_admin(db, u.id); p = plans(db)
    return {"tier": tier_of(db, u), "name": p[tier_of(db, u)]["name"], "paid": ({"id": s.id, "tier": s.tier, "period": s.period, "source": s.source, "endsAt": s.ends_at, "status": s.status} if s else None),
            "bundled": b, "adminGrant": ({"tier": a["tier"], "until": a.get("until")} if a.get("tier") else None), "renewsItself": False, **__import__("app.play_billing", fromlist=["x"]).rji_view(db, u.id, s)}

def on_paid(db: Session, o: M.Order) -> bool:
    """mark_paid: an order of kind "rji" (ref_id "<tier>:<period>") starts the tier, or extends the same tier from its current end."""
    if o.kind != "rji": return False
    tier, _, period = (o.ref_id or "").partition(":")
    if tier not in TIERS or period not in PERIOD_MS: return False
    if db.scalar(select(RjiSub.id).where(RjiSub.order_id == o.id).limit(1)): return True     # idempotent: a webhook may come twice
    now = M.now_ms(); cur = current(db, o.user_id)
    start = cur.ends_at if cur and cur.tier == tier else now
    db.add(RjiSub(user_id=o.user_id, tier=tier, period=period, source="paid", starts_at=start, ends_at=start + PERIOD_MS[period], order_id=o.id))
    audit(db, f"order:{o.id}", "rji.plan.paid", f"{o.user_id} {tier} {period}"); return True


def on_money_back(db: Session, o: M.Order) -> int:
    """All of an "rji" order went back (full refund, or a lost chargeback): its plan period ends now. Called by routes_recon and disputes."""
    if o.kind != "rji": return 0
    n = 0
    for s in db.scalars(select(RjiSub).where(RjiSub.order_id == o.id, RjiSub.status.in_(("active", "cancelled")))):
        s.status = "ended"; n += 1
    if n: audit(db, f"order:{o.id}", "rji.plan.ended", f"{o.user_id} money went back")
    return n


def free_open(db: Session, u: M.User) -> bool:
    """May this person use RAJI on the Free plan without paying? Yes while the admin keeps Free on at ₹0 (the default), always for staff,
    and for anyone inside a period of Free they paid for. Otherwise they need a plan (owner 13 Dec: free or priced is the admin's choice)."""
    from .perms import is_staff
    if is_staff(u): return True
    p = plans(db)["free"]
    if p["on"] and not p["month"] and not p["year"] and not p["quarter"]: return True
    c = current(db, u.id)
    return bool(c and c.tier == "free" and c.source in ("paid", "admin"))


# ---------------------------------------------------------------- the person
def _on(db: Session, u: M.User):
    from .rji_ai import on_for
    if not on_for(db, u): raise HTTPException(404, "Not available")

@router.get("/rji/plans")
def list_plans(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .rji_ai import CATALOGUE, entitlements
    from .rji_limits import left, priced
    from .plan_terms import periods
    ent = entitlements(db); p = priced(db, u, plans(db)); long = periods(db)
    return {"mine": sub_json(db, u), "left": left(db, u, tier_of(db, u)), "renewsItself": False, "note": "Nothing renews by itself: you pay each period when you choose to. No card details are stored by LoopVib.",
            "periods": list(long), "tiers": [{"tier": t, **{k: v for k, v in p[t].items() if k != "quarter" or k in long}, "features": {fid: ent[fid][t] for fid in CATALOGUE}} for t in TIERS if p[t]["on"] or (t != "free" and t == tier_of(db, u))], "needsPlan": not free_open(db, u)}

class SubscribeIn(BaseModel):
    tier: Literal["free", "plus", "pro", "business"]; period: Literal["month", "quarter", "year"] = "month"      # "free" can be bought only while the admin has put a price on it
    provider: Literal["razorpay", "cashfree"] | None = None; coupon: str | None = Field(default=None, max_length=40)

@router.post("/rji/subscribe")
def subscribe(b: SubscribeIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .rji_limits import priced
    p = priced(db, u, plans(db))[b.tier]
    from .plan_terms import periods
    if not p["on"] or p["custom"] or b.period not in periods(db): raise HTTPException(404, "This plan is not offered right now")
    amount = int(p[b.period] or 0)
    if amount <= 0: raise HTTPException(409, "This plan has no price yet")
    from .routes_money import create_order, gate
    gate(db, u, "subscriptions")
    from .play_billing import stop_double; stop_double(db, u.id, "rji")
    note = ""; used = None
    if b.coupon:
        from . import coupons as CP
        CP.on(db, u); amount, row = CP.price(db, u, b.coupon, f"rji:{b.tier}", amount, hold=True); note = CP.note(row.key)
        def used(o): row.value = {**row.value, "open": [*row.value["open"], o.id]}      # the code's use is counted, as for a LoopVib plan (audit 12 Dec)
    return create_order(db, u, kind="rji", ref_id=f"{b.tier}:{b.period}", creator_id=None, amount=amount, currency="INR", provider=b.provider,
                        description=f"{p['name']} ({b.period})", note=note, **({"on_created": used} if used else {}))

class TrialIn(BaseModel): tier: Literal["plus", "pro", "business"]

@router.post("/rji/trial")
def trial(b: TrialIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    p = plans(db)[b.tier]
    if not p["on"] or not p["trialDays"]: raise HTTPException(404, "No trial for this plan right now")
    db.get(M.User, u.id, with_for_update=True)      # two taps at once: one trial (audit 12 Dec)
    if db.scalar(select(RjiSub.id).where(RjiSub.user_id == u.id, RjiSub.tier == b.tier, RjiSub.source == "trial").limit(1)): raise HTTPException(409, "You have already had this trial")
    if (c := current(db, u.id)) and RANK[c.tier] >= RANK[b.tier]: raise HTTPException(409, "You already have this plan or a higher one")
    now = M.now_ms(); s = RjiSub(user_id=u.id, tier=b.tier, period="trial", source="trial", starts_at=now, ends_at=now + p["trialDays"] * DAY)
    db.add(s); audit(db, u.handle, "rji.plan.trial", f"{b.tier} {p['trialDays']}d"); db.commit()
    return sub_json(db, u)

@router.post("/rji/cancel")
def cancel(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    s = current(db, u.id)
    if not s or s.source == "admin": raise HTTPException(404, "No RAJI plan to cancel")
    from .play_billing import rji_view
    if rji_view(db, u.id, s): raise HTTPException(409, "This plan is paid through the app store. Stop it in the app store, under Payments and subscriptions.")
    for later in db.scalars(select(RjiSub).where(RjiSub.user_id == u.id, RjiSub.status == "active", RjiSub.source == "paid", RjiSub.ends_at > M.now_ms())): later.status = "cancelled"
    s.status = "cancelled"; audit(db, u.handle, "rji.plan.cancel", s.id); db.commit()
    return {"cancelled": True, "keepsUntil": s.ends_at, "message": "Your plan is not charged again. It ends on the end date shown."}


# ---------------------------------------------------------------- the Super Admin
FIN = perm("finance")

class PlanIn(BaseModel):
    name: str | None = Field(default=None, max_length=40); month: int | None = Field(default=None, ge=0, le=100_000_000); quarter: int | None = Field(default=None, ge=0, le=300_000_000); year: int | None = Field(default=None, ge=0, le=1_000_000_000)
    trialDays: int | None = Field(default=None, ge=0, le=90); on: bool | None = None; blurb: str | None = Field(default=None, max_length=200)

def _desk(db: Session) -> dict:
    """saved: somebody saved a price of this tier. Until then its numbers are the samples above, and the Payments page says "Price missing" (pay_open.priced)."""
    r = db.get(M.KV, (NS, "plans")); own = (r.value if r else None) or {}
    return {t: {**p, "saved": any((own.get(t) or {}).get(k) for k in PERIOD_MS)} for t, p in plans(db).items()}

@router.get("/admin/rji/plans")
def admin_plans(a: M.User = Depends(FIN), db: Session = Depends(get_db)): return _desk(db)

@router.put("/admin/rji/plans")
def put_plans(b: dict[str, PlanIn], a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    for t, x in b.items():
        if t not in TIERS: raise HTTPException(422, f"unknown tier {t}")
        if NO_PROMISE.search(f"{x.name or ''} {x.blurb or ''}"): raise HTTPException(400, "A plan name or line can't promise lifetime or forever. Say what the plan gives today.")
    row = kv_lock(db, NS, "plans", {}); cur = dict(row.value or {})
    for t, x in b.items(): cur[t] = {**(cur.get(t) or {}), **x.model_dump(exclude_none=True)}
    row.value = cur; audit(db, a.handle, "rji.plans", ",".join(sorted(b))); db.commit()
    return _desk(db)
