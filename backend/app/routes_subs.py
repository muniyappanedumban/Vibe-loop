"""Subscription lifecycle: cancel at period end, resume, renewal, grace period, failed renewals, expiry, plan change,
entitlements, and an event history per subscription.

Payments are one-off provider payment links (no card mandates), so a renewal is a new order the subscriber pays:
  active ──(renewal window opens)──> user pays POST /me/subscription/renew ──> renews_at extended by one period
  active ──(renews_at passes unpaid)──> past_due (keeps access until grace_until) ──> expired
  active + cancelAtPeriodEnd ──(renews_at passes)──> expired
State moves happen in `advance()` — called lazily whenever the subscriber or staff look at a subscription, and in bulk
by POST /admin/subscriptions/run (schedule it from cron/worker). Lifecycle settings live in KV money/subs."""
import datetime as dt, logging, threading
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, BigInteger, Boolean, ForeignKey, and_, func, or_, select, text
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db, SessionLocal
from . import models as M
from .security import current_user, audit
from .perms import perm

router = APIRouter()
from . import plan_extras as _PX  # noqa: E402  #175 plan module/type, team seats, admin-enabled trials
router.include_router(_PX.router)
from . import plan_now as _PN  # noqa: E402  part-month price, planChangeNow (OFF)
router.include_router(_PN.router)
from . import play_billing as play  # noqa: E402  plans paid through Google Play (playBilling, OFF)
log = logging.getLogger("vibeloop.subs")
FIN = perm("finance")
DAY = 86_400_000
PERIOD_MS = {"month": 30 * DAY, "year": 365 * DAY, "week": 7 * DAY, "quarter": 91 * DAY, "once": 36_500 * DAY}
# India pricing spec §3 (vlq #319): plans run 1/7/15/30/90/180/365 days or a custom number of days ("Nd", 1–1095), or
# "once" (a one-time purchase: no renewal, no expiry). Nothing ever renews by itself; the person pays each renewal.
import re as _re
PERIOD_RE = _re.compile(r"^(month|quarter|year|week|once|([1-9]\d{0,3})d)$")

def period_to_ms(period: str | None) -> int:
    p = period or "month"
    if p in PERIOD_MS: return PERIOD_MS[p]
    m = PERIOD_RE.match(p)
    if m and m.group(2) and 1 <= int(m.group(2)) <= 1095: return int(m.group(2)) * DAY
    return 30 * DAY
SUB_DEFAULTS = {"graceDays": 3, "renewalNoticeDays": 3, "allowPlanChange": True, "advanceEverySec": 300}
AT_ONCE = 50      # few rows held at a time: a payment waits for them
ADVANCE_LOCK = 0x5B5C0050  # pg advisory lock id: one worker advances subscriptions at a time


class SubLifecycle(Base):
    __tablename__ = "subscription_lifecycle"
    sub_id: Mapped[str] = mapped_column(ForeignKey("subscriptions.id", ondelete="CASCADE"), primary_key=True)
    cancel_at_period_end: Mapped[bool] = mapped_column(Boolean, default=False)
    cancelled_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    grace_until: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    pending_plan_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    renewal_order_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    notified_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    failed_renewals: Mapped[int] = mapped_column(Integer, default=0)

class SubEvent(Base):
    __tablename__ = "subscription_events"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("sev"))
    sub_id: Mapped[str] = mapped_column(String(40), index=True)
    kind: Mapped[str] = mapped_column(String(20))
    detail: Mapped[str] = mapped_column(String(300), default="")
    by: Mapped[str] = mapped_column(String(120), default="system")
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms, index=True)


def sub_settings(db: Session) -> dict:
    row = db.get(M.KV, ("money", "subs"))
    from .money_limits import own_times
    t = own_times(db, "subscription")      # the times of this kind of payment win (Z2)
    return {**SUB_DEFAULTS, **((row.value if row else None) or {}), **({"renewalNoticeDays": t["notice"]} if "notice" in t else {}), **({"graceDays": t["grace"]} if "grace" in t else {})}

def life(db: Session, s: M.Subscription) -> SubLifecycle:
    lc = db.get(SubLifecycle, s.id)
    if not lc: lc = SubLifecycle(sub_id=s.id); db.add(lc); db.flush()
    return lc

def life_read(db: Session, s: M.Subscription) -> SubLifecycle:
    """life() for a read: a missing row isn't written. Writing it takes a lock on the subscription, so the read would wait for a payment that holds it."""
    return db.get(SubLifecycle, s.id) or SubLifecycle(sub_id=s.id, cancel_at_period_end=False, failed_renewals=0)

def event(db: Session, s: M.Subscription, kind: str, detail: str = "", by: str = "system"):
    db.add(SubEvent(sub_id=s.id, kind=kind, detail=detail[:300], by=by))

def notify(db: Session, s: M.Subscription, key: str, **v):
    from .notice_words import lang_of, say
    title, body = say(db, key, lang_of(db, s.user_id), **v)
    db.add(M.Notice(user_id=s.user_id, kind="subscription", title=title, body=body[:500], route="Subscription"))

def period_ms(db: Session, plan_id: str) -> int:
    p = db.get(M.Plan, plan_id)
    return period_to_ms(p.period if p else "month")

is_trial = lambda s: str(s.order_id or "").startswith("trial")   # plan_extras trials: order_id "trial:<plan>" (never charged)

def fmt(ms: int) -> str: return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).strftime("%d %b %Y")


def plan_grace(db: Session, s: M.Subscription, usual: int) -> int:
    from .plan_terms import grace
    return grace(db, s, usual)

def advance(db: Session, s: M.Subscription, now: int | None = None) -> M.Subscription:
    """Apply time-based transitions. Idempotent; safe to call on every read."""
    now = now or M.now_ms(); cfg = sub_settings(db); lc = life(db, s)
    if s.status in ("active", "past_due") and now >= s.renews_at - cfg["renewalNoticeDays"] * DAY and (v := play.row(db, s)): return play.tick(db, s, v, now)      # Google renews it: nobody is asked to pay
    if s.status == "active" and is_trial(s) and now >= s.renews_at:
        # a free trial simply ends: no charge, no grace, no automatic paid plan
        s.status = "expired"; event(db, s, "trial_ended", "free trial ended — nothing was charged")
        notify(db, s, "plan.trial"); db.flush(); return s
    if s.status == "active":
        if now >= s.renews_at:
            if lc.cancel_at_period_end:
                s.status = "expired"; event(db, s, "expired", "cancelled at period end"); notify(db, s, "plan.closed")
            else:
                s.status = "past_due"; lc.grace_until = s.renews_at + plan_grace(db, s, cfg["graceDays"]) * DAY; lc.failed_renewals += 1
                event(db, s, "past_due", f"renewal not paid; grace until {fmt(lc.grace_until)}")
                notify(db, s, "plan.unpaid", date=fmt(lc.grace_until))
        elif not lc.cancel_at_period_end and now >= s.renews_at - cfg["renewalNoticeDays"] * DAY and not lc.notified_at:
            lc.notified_at = now; event(db, s, "renewal_due", f"renews {fmt(s.renews_at)}")
            notify(db, s, "plan.soon", date=fmt(s.renews_at))
    if s.status == "past_due" and lc.grace_until and now >= lc.grace_until:      # not elif: long over at the first look = ended at the first look
        s.status = "expired"; event(db, s, "expired", "grace period ended without payment"); notify(db, s, "plan.ended")
    db.flush()
    return s

def advance_all(db: Session) -> dict | None:
    """Advance every subscription whose time has come, AT_ONCE per commit, so nobody's payment or sign-up waits long. Safe with several API workers: a
    transaction-scoped advisory lock lets one worker run at a time (others skip), and rows are taken FOR UPDATE SKIP LOCKED. Returns None when another worker runs."""
    mine = lambda: db.scalar(text("SELECT pg_try_advisory_xact_lock(:k)"), {"k": ADVANCE_LOCK})      # noqa: E731
    if not mine(): return None
    S, L, now = M.Subscription, SubLifecycle, M.now_ms(); changed: dict = {}; checked = 0
    soon = and_(L.notified_at.is_(None), func.coalesce(L.cancel_at_period_end, False).is_(False))      # the same as due(); no lifecycle row yet counts as not told
    ids = [*db.scalars(select(S.id).outerjoin(L, L.sub_id == S.id).where(S.status == "active", S.renews_at <= now + sub_settings(db)["renewalNoticeDays"] * DAY, or_(S.renews_at <= now, soon))),
           *db.scalars(select(S.id).join(L, L.sub_id == S.id).where(S.status == "past_due", L.grace_until <= now))]
    for i in range(0, len(ids), AT_ONCE):
        if i and not mine(): break      # the lock ends with each commit; whoever has it now goes on
        subs = db.scalars(select(S).where(S.id.in_(ids[i:i + AT_ONCE]), S.status.in_(("active", "past_due"))).with_for_update(skip_locked=True).execution_options(populate_existing=True)).all()
        keep = db.scalars(select(L).where(L.sub_id.in_([s.id for s in subs])).execution_options(populate_existing=True)).all()      # noqa: F841  held, so advance() finds them without asking
        before = {s.id: s.status for s in subs}
        for s in subs:
            sid = s.id
            try:      # each on its own: one that always fails never holds the others up
                with db.begin_nested(): advance(db, s)
                if s.status != before[sid]: changed[sid] = s.status
            except Exception: log.exception("subscription %s wasn't advanced", sid)
        checked += len(subs); db.commit()
    db.commit()
    return {"checked": checked, "changed": changed}

def subs_loop(stop: threading.Event, every_sec: int | None = None):
    """Background loop started from main.py lifespan. Interval: KV money/subs advanceEverySec (default 300 s)."""
    while True:
        wait = every_sec
        if wait is None:
            db = SessionLocal()
            try: wait = int(sub_settings(db).get("advanceEverySec", 300))
            except Exception: wait = 300  # noqa: BLE001
            finally: db.close()
        if stop.wait(max(30, wait)): return
        db = SessionLocal()
        try:
            from .pay_saved import run as _auto; _auto(db)      # autoRenew (OFF, test mode only): before advance(), so a plan paid in time never falls due
            advance_all(db)
            from .plan_pause import end_due; end_due(db)
            from .plan_terms import tell; tell(db)
            from .rule_changes import tick; tick(db)
            from .pay_parts import tick as _parts; _parts(db)
            from .notice_words import remind
            if remind(db): db.commit()
        except Exception: log.exception("subscription advance failed"); db.rollback()
        finally: db.close()

def on_renewal_paid(db: Session, o: M.Order) -> bool:
    """Called from mark_paid for subscription orders. True when the order renewed an existing subscription."""
    if not (o.note or "").startswith("renewal:"): return False
    db.flush(); s = db.get(M.Subscription, o.note.split(":", 1)[1], with_for_update=True, populate_existing=True)  # two renewal orders at once
    if not s: return False
    lc = life(db, s)
    paid = o.paid_at or M.now_ms()
    # expired: a fresh period from payment; otherwise the period continues from the old renewal date (no free days in grace)
    s.renews_at = (play.until(db, s) if o.provider == play.PROVIDER else None) or (paid if s.status in ("expired", "cancelled") else s.renews_at) + period_ms(db, o.ref_id)
    s.plan_id = o.ref_id; s.status = "active"; s.order_id = o.id
    lc.grace_until = None; lc.renewal_order_id = None; lc.notified_at = None; lc.pending_plan_id = None
    from .plan_terms import keep; keep(db, s)
    from .plan_seats import paid as _seats; _seats(db, s, o)
    event(db, s, "renewed", f"order {o.id}, next renewal {fmt(s.renews_at)}")
    notify(db, s, "plan.renewed", date=fmt(s.renews_at))
    return True

def current_sub(db: Session, uid: str) -> M.Subscription | None:
    from .kv_once import once
    now = lambda: db.scalar(select(M.Subscription).where(M.Subscription.user_id == uid, M.Subscription.status.in_(("active", "past_due"))).order_by(M.Subscription.at.desc()))
    s = once(db, ("sub", uid), now)      # a page asks this for each of its features
    return s if s is None or s.status in ("active", "past_due") else now()      # it ended while this page was made (settle_time): asked again

def held(db: Session, uid: str, wait: bool = False) -> M.Subscription | None:
    """The person's subscription, its row held and read again under the lock: what is written to it must never come from an old read (a payment may renew it meanwhile).
    Order < subscription; nothing here waits for another lock while holding it. wait=False: somebody else has it, None."""
    s = current_sub(db, uid)
    if not s: return None
    s = db.scalar(select(M.Subscription).where(M.Subscription.id == s.id).with_for_update(skip_locked=not wait).execution_options(populate_existing=True))
    if s and (lc := db.get(SubLifecycle, s.id)): db.refresh(lc)
    return s if s and s.status in ("active", "past_due") else None

def due(db: Session, s: M.Subscription) -> bool:
    """Would advance() write something now? Asked first, so a plain read (has_feature inside other work) holds no row."""
    now = M.now_ms(); lc = life_read(db, s)
    if s.status == "past_due": return bool(lc.grace_until and now >= lc.grace_until)
    if not (now >= s.renews_at or (not lc.cancel_at_period_end and not lc.notified_at and now >= s.renews_at - sub_settings(db)["renewalNoticeDays"] * DAY)): return False
    return not play.row(db, s) or now >= s.renews_at + DAY

def settle_time(db: Session, uid: str) -> None:
    """Time-based transitions on a read; held by somebody else right now: their turn, the next read does it."""
    s = current_sub(db, uid)
    if s and due(db, s) and (s := held(db, uid)): advance(db, s)

def entitled(s: M.Subscription | None) -> bool:
    return bool(s) and s.status in ("active", "past_due")  # past_due keeps access during grace

def sub_json(db: Session, s: M.Subscription | None) -> dict | None:
    if not s: return None
    lc = life_read(db, s); p = db.get(M.Plan, s.plan_id); pend = db.get(M.Plan, lc.pending_plan_id) if lc.pending_plan_id else None
    return {"id": s.id, "planId": s.plan_id, "planName": p.name if p else s.plan_id, "period": p.period if p else "month", "status": s.status,
            "renewsAt": s.renews_at, "cancelAtPeriodEnd": lc.cancel_at_period_end, "graceUntil": lc.grace_until,
            "pendingPlan": {"id": pend.id, "name": pend.name} if pend else None, "failedRenewals": lc.failed_renewals,
            "renewalOrderId": lc.renewal_order_id, "entitlements": {"active": entitled(s), "perks": (p.perks if p else []) if entitled(s) else []}, **play.view(db, s)}


# ---------------- subscriber ----------------
def renewal(db: Session, s: M.Subscription, u: M.User) -> dict | None:
    """What the next period costs THIS person, and from when it can be paid: shown before anything is opened. A link that is open already keeps the price it was made with. None: can't be renewed."""
    from .routes_money import country_of, inr, price_for
    if play.row(db, s): return None      # Google takes the next payment
    lc = life_read(db, s); cur = db.get(M.Plan, s.plan_id); p = db.get(M.Plan, lc.pending_plan_id or s.plan_id)
    if lc.cancel_at_period_end or (cur and cur.period == "once" and not lc.pending_plan_id) or not p or not p.active: return None
    o = db.get(M.Order, lc.renewal_order_id) if lc.renewal_order_id else None; open_ = bool(o and o.status == "created" and o.pay_url)
    if open_: pr = {"amount": o.amount, "currency": o.currency}
    else:
        from .plan_extras import area_price   # the same price renew() charges (R54 area / offer)
        try: pr = area_price(db, u, p.id, price_for(db, p.prices or {}, country_of(u)), renewal=(p.id == s.plan_id))
        except HTTPException: return None
        from .plan_terms import renewal_price; pr = renewal_price(db, s, p, pr)
        from .plan_seats import again, plus; pr = plus(pr, again(db, s, p, u)) if pr else pr
    if not pr: return None
    opens = None if s.status == "past_due" else s.renews_at - sub_settings(db)["renewalNoticeDays"] * DAY
    return {"planName": p.name, "period": p.period, "amount": pr["amount"], "currency": pr["currency"], "display": inr(pr["amount"], pr["currency"])["display"], "opensAt": opens}

@router.get("/me/subscription")
def my_subscription(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    settle_time(db, u.id)
    s = current_sub(db, u.id); out = sub_json(db, s)
    if out: out["renewal"] = renewal(db, s, u)
    from .plan_give import since
    db.commit()
    return {"subscription": out, "history": [{"kind": e.kind, "detail": e.detail, "at": e.at} for e in db.scalars(
        select(SubEvent).where(SubEvent.sub_id == s.id, SubEvent.at >= since(db, s.id)).order_by(SubEvent.at.desc()).limit(30))] if s else []}

@router.get("/me/subscriptions/history")
def my_history(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """R44 item 1: every subscription this person has had (newest first), each with its own events. Staff names stay staff-side ("by" is
    left out); amounts are in the orders, not repeated here. Read-only: nothing is advanced or charged by looking."""
    subs = db.scalars(select(M.Subscription).where(M.Subscription.user_id == u.id).order_by(M.Subscription.at.desc()).limit(50)).all()
    ev: dict[str, list] = {}; shut: set[str] = set()
    if subs:
        for e in db.scalars(select(SubEvent).where(SubEvent.sub_id.in_([x.id for x in subs])).order_by(SubEvent.at.desc())):
            if e.sub_id in shut: continue      # before it was handed over (plan_give): the other person's
            if e.kind == "given": shut.add(e.sub_id)
            if len(ev.setdefault(e.sub_id, [])) < 100: ev[e.sub_id].append({"kind": e.kind, "detail": e.detail, "at": e.at})
    plans = {p.id: p for p in db.scalars(select(M.Plan).where(M.Plan.id.in_({x.plan_id for x in subs} or {""})))}
    return [{"id": x.id, "planId": x.plan_id, "planName": plans[x.plan_id].name if x.plan_id in plans else x.plan_id, "status": x.status,
             "startedAt": x.at, "renewsAt": x.renews_at, "events": ev.get(x.id, [])} for x in subs]

@router.get("/me/entitlements")
def my_entitlements(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    settle_time(db, u.id); db.commit()
    s = current_sub(db, u.id)
    if not s:  # #175 team seats: someone else's plan may cover this account
        from .plan_extras import seat_sub
        if (ss := seat_sub(db, u.id)):
            p = db.get(M.Plan, ss.plan_id)
            return {"plan": p.id if p else None, "perks": p.perks if p else [], "status": ss.status, "via": "seat"}
    p = db.get(M.Plan, s.plan_id) if s else None
    return {"plan": p.id if p and entitled(s) else None, "perks": (p.perks if p else []) if entitled(s) else [], "status": s.status if s else "none",
            "features": plan_features(db, p.id) if p and entitled(s) else []}

def _mine(db: Session, u: M.User) -> M.Subscription:
    s = held(db, u.id, wait=True)
    if not s: raise HTTPException(404, "No active subscription")
    play.guard(db, s)
    return advance(db, s)

@router.post("/me/subscription/cancel")
def cancel(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Cancel at the end of the paid period — access continues until renewsAt. No partial refunds here (see refunds policy)."""
    s = _mine(db, u); lc = life(db, s)
    if s.status == "past_due": s.status = "expired"; event(db, s, "cancelled", "cancelled while past due", u.handle)
    else: lc.cancel_at_period_end = True; lc.cancelled_at = M.now_ms(); event(db, s, "cancel_scheduled", f"ends {fmt(s.renews_at)}", u.handle)
    audit(db, u.handle, "subscription.cancel", s.id); db.commit(); return sub_json(db, s)

@router.post("/me/subscription/resume")
def resume(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = _mine(db, u); lc = life(db, s)
    if not lc.cancel_at_period_end: raise HTTPException(409, "Subscription isn't scheduled to cancel")
    lc.cancel_at_period_end = False; lc.cancelled_at = None; event(db, s, "resumed", "", u.handle); db.commit()
    return sub_json(db, s)

class ChangeIn(BaseModel): planId: str = Field(max_length=40)

@router.post("/me/subscription/change")
def change_plan(b: ChangeIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Switch plans from the next renewal (upgrade or downgrade); the current period keeps its plan."""
    if not sub_settings(db)["allowPlanChange"]: raise HTTPException(403, "Plan changes are turned off")
    s = _mine(db, u); p = db.get(M.Plan, b.planId)
    from .plan_terms import may_buy
    if not p or not p.active or not may_buy(db, p.id): raise HTTPException(404, "Plan not found")
    if p.id == s.plan_id: raise HTTPException(409, "That's already your plan")
    from .plan_extras import offered
    if not offered(db, u, p.id): raise HTTPException(409, "This plan isn't offered in your area")   # R54: only the plan you have is grandfathered
    life(db, s).pending_plan_id = p.id; event(db, s, "plan_change", f"{s.plan_id} -> {p.id} at renewal", u.handle); db.commit()
    return sub_json(db, s)

class RenewIn(BaseModel):
    provider: Literal["razorpay", "cashfree"] | None = None
    amount: int | None = Field(default=None, ge=0)   # what the person was shown and said yes to (older apps send none)

@router.post("/me/subscription/renew")
def renew(b: RenewIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Create the renewal payment link (next period, or the pending plan). Allowed inside the renewal window or while past due."""
    from .routes_money import gate, price_for, country_of, create_order
    gate(db, u, "subscriptions")
    s = _mine(db, u); lc = life(db, s); cfg = sub_settings(db)
    cur = db.get(M.Plan, s.plan_id)
    if cur and cur.period == "once" and not lc.pending_plan_id: raise HTTPException(409, "One-time plans don't renew")
    if s.status == "active" and M.now_ms() < s.renews_at - cfg["renewalNoticeDays"] * DAY: raise HTTPException(409, f"Renewal opens {fmt(s.renews_at - cfg['renewalNoticeDays'] * DAY)}")
    if lc.cancel_at_period_end: raise HTTPException(409, "Resume the subscription first")
    from .first_release import payments_closed; payments_closed()   # also before the page of an earlier renewal is given out again
    from . import money_pauses; money_pauses.check(db, "renewals")
    def agreed(amount: int):
        if b.amount is not None and b.amount != amount: raise HTTPException(409, "The price has changed since you saw it. Nothing was ordered. Look at the new price and confirm it")
    if lc.renewal_order_id and (o := db.get(M.Order, lc.renewal_order_id)) and o.status == "created" and o.pay_url:
        agreed(o.amount)
        return {"orderId": o.id, "payUrl": o.pay_url, "status": o.status, "reused": True}
    if lc.renewal_order_id and o and o.status in ("creating", "unknown"):
        from .routes_money import UNSURE
        from .pay_orders import PayError; raise PayError(409, UNSURE, "order_unresolved", o.id)
    p = db.get(M.Plan, lc.pending_plan_id or s.plan_id)
    if not p or not p.active: raise HTTPException(409, "This plan is no longer available — pick another plan")
    pr = price_for(db, p.prices or {}, country_of(u))
    if not pr: raise HTTPException(400, "This plan has no price for your country")
    from .plan_extras import area_price; pr = area_price(db, u, p.id, pr, renewal=(p.id == s.plan_id))   # R54: someone who has THIS plan keeps it (base price) even if their area isn't offered now
    from .plan_terms import renewal_price; pr = renewal_price(db, s, p, pr)      # planAgreed (OFF): never more than was agreed
    from .plan_seats import again, note_order, plus; more = again(db, s, p, u); pr = plus(pr, more)
    agreed(pr["amount"])
    def link(o):  # same transaction as the order, so a lost gateway answer can't detach the renewal
        life(db, s).renewal_order_id = o.id; event(db, s, "renewal_link", o.id, u.handle); note_order(db, o, more)
    out = create_order(db, u, kind="subscription", ref_id=p.id, creator_id=None, amount=pr["amount"], currency=pr["currency"], provider=b.provider,
                       description=f"{p.name} renewal", note=f"renewal:{s.id}", on_created=link)
    return out


# ---------------- staff ----------------
@router.get("/admin/subscriptions/settings")
def get_sub_settings(a: M.User = Depends(FIN), db: Session = Depends(get_db)): return sub_settings(db)

@router.put("/admin/subscriptions/settings")
def put_sub_settings(b: dict, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    s = sub_settings(db)
    for k, v in b.items():
        if k in ("graceDays", "renewalNoticeDays"):
            if not isinstance(v, int) or not 0 <= v <= 30: raise HTTPException(400, f"{k} must be 0–30")
        elif k == "advanceEverySec":
            if not isinstance(v, int) or not 30 <= v <= 3600: raise HTTPException(400, "advanceEverySec must be 30–3600")
        elif k == "allowPlanChange":
            if not isinstance(v, bool): raise HTTPException(400, "allowPlanChange must be true/false")
        else: raise HTTPException(400, f"Unknown setting: {k}")
        s[k] = v
    db.merge(M.KV(ns="money", key="subs", value=s)); audit(db, a.handle, "subscriptions.settings", str(s)); db.commit(); return s

@router.post("/admin/subscriptions/run")
def run_all(a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """Manual run of the same advance the background loop does every advanceEverySec."""
    r = advance_all(db)
    if r is None: raise HTTPException(409, "Another worker is advancing subscriptions right now — try again in a moment")
    audit(db, a.handle, "subscriptions.run", f"{r['checked']} checked, {len(r['changed'])} changed"); db.commit()
    return r

@router.get("/admin/subscriptions")
def admin_list(status: Literal["active", "past_due", "paused", "expired", "cancelled"] | None = None, planId: str | None = None,
               limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0), a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    q = select(M.Subscription).order_by(M.Subscription.at.desc()).offset(offset).limit(limit)
    if status: q = q.where(M.Subscription.status == status)
    if planId: q = q.where(M.Subscription.plan_id == planId)
    rows = db.scalars(q).all(); users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_([s.user_id for s in rows] or [""])))}
    out = [{**sub_json(db, s), "userId": s.user_id, "handle": users[s.user_id].handle if s.user_id in users else ""} for s in rows]
    db.commit(); return out

@router.get("/admin/subscriptions/summary")
def admin_totals(a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """R132 screen 40: totals only. One read of the table each; a page that refreshes doesn't ask again within the minute."""
    from .cache import cache
    def count():
        S, now = M.Subscription, M.now_ms(); n = lambda *w: func.count().filter(*w)  # noqa: E731
        active, renewing, late = db.execute(select(n(S.status == "active"), n(S.status == "active", S.renews_at >= now, S.renews_at < now + 7 * DAY), n(S.status == "past_due")).select_from(S)).one()
        gone = db.scalar(select(func.count()).select_from(SubLifecycle).where(SubLifecycle.cancel_at_period_end == True, SubLifecycle.cancelled_at >= now - 30 * DAY)) or 0  # noqa: E712
        return {"active": active, "renewing7d": renewing, "late": late, "cancelled30d": gone}
    return cache.get_or_set("subs:totals", 60, count)

@router.get("/admin/subscriptions/{sid}/events")
def admin_events(sid: str, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    return [{"kind": e.kind, "detail": e.detail, "by": e.by, "at": e.at} for e in db.scalars(select(SubEvent).where(SubEvent.sub_id == sid).order_by(SubEvent.at.desc()).limit(200))]

class AdminActIn(BaseModel):
    action: Literal["cancel_now", "extend", "reactivate"]
    days: int = Field(default=0, ge=0, le=365)
    reason: str = Field(min_length=3, max_length=200)

@router.post("/admin/subscriptions/{sid}/action")
def admin_action(sid: str, b: AdminActIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    s = db.get(M.Subscription, sid, with_for_update=True, populate_existing=True)      # a renewal paid at this moment comes first and stays
    if not s: raise HTTPException(404, "Subscription not found")
    play.guard(db, s)
    if b.action == "extend" and b.days:
        from . import makerchecker as MC      # free time on a paid plan is money given away
        if (g := MC.gate(db, a, "policy", "subs.extend", {"sid": sid, **b.model_dump()}, 0, f"extend plan {s.plan_id} of {s.user_id} by {b.days} days for free: {b.reason}")): return g
    lc = life(db, s)
    if b.action == "cancel_now":
        if s.status in ("expired", "cancelled"): raise HTTPException(409, f"Already {s.status}")
        s.status = "cancelled"; notify(db, s, "plan.cancelled", reason=b.reason)
    elif b.action == "extend":
        if b.days < 1: raise HTTPException(400, "days must be at least 1")
        base = max(s.renews_at, M.now_ms()) if s.status in ("expired", "past_due") else s.renews_at
        s.renews_at = base + b.days * DAY; s.status = "active"; lc.grace_until = None
        notify(db, s, "plan.extended", days=b.days, reason=b.reason)
    else:
        if s.status not in ("expired", "cancelled"): raise HTTPException(409, "Only ended subscriptions can be reactivated")
        if s.renews_at <= M.now_ms(): raise HTTPException(409, "Period already over — extend instead")
        s.status = "active"
    event(db, s, f"admin_{b.action}", f"{b.days}d {b.reason}" if b.action == "extend" else b.reason, a.handle)
    audit(db, a.handle, f"subscription.{b.action}", f"{sid} {b.reason}"); db.commit()
    return sub_json(db, s)


from . import makerchecker as _MC  # noqa: E402
_MC.register("subs.extend")(lambda db, p, ap: admin_action(p["sid"], AdminActIn(**{k: v for k, v in p.items() if k != "sid"}), ap, db))


# ---------------- per-feature entitlements (social spec §19, vlq #336) ----------------
# A plan unlocks only the features listed for it (kv plan_features[plan_id] = [keys]); an empty list unlocks nothing.
# Server code asks has_feature(db, user, key) — never "has any subscription".
FEATURE_KEYS = ("auto_edits", "hd_download", "watermark_free", "uhd_download", "extra_storage", "advanced_filters", "magic_filters",
                "story_analytics", "longer_moments", "custom_moment_labels", "priority_support", "creator_tools_pro", "ad_free_glow", "business_team", "business_updates",
                "ads_manager",      # Ads Manager in the app and on the website (ads_plan), needed only while features.adsManagerPlan is ON
                "watch_party")      # Party: needed only while features.partyPlan is ON (admin chooses free or by plan)

# What a plan may give beside these: a RAJI plan (rji_plans.bundled) and the My Day plan (my_day.bundled). Ticked on a plan, so a new plan with RAJI in it is made in admin like any other.
GIVES = (*FEATURE_KEYS, "rji:plus", "rji:pro", "rji:business", "myday")

def plan_features(db: Session, plan_id: str) -> list[str]:
    plan_id = (plan_id or "").split("--")[0]      # a length of a plan (plan_terms) gives what its plan gives
    if plan_id == "std_all": return list(FEATURE_KEYS)      # Complete plan (plan_slots): everything, also keys added later
    r = db.get(M.KV, ("plan_features", plan_id)); return list((r.value or {}).get("keys", [])) if r else []

def has_feature(db: Session, u: M.User | None, key: str) -> bool:
    if not u or key not in FEATURE_KEYS: return False
    settle_time(db, u.id); s = current_sub(db, u.id)
    if bool(s) and entitled(s) and key in plan_features(db, s.plan_id): return True
    from .special_accounts import gives; return gives(db, u, key)      # a special account (specialAccounts, OFF)

@router.get("/me/features")
def my_features(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    settle_time(db, u.id); db.commit(); s = current_sub(db, u.id)
    keys = plan_features(db, s.plan_id) if s and entitled(s) else []
    from .realtime import feature
    if feature(db, u, "access_v2"):      # the admin's access rules count too
        from .entitlements import has
        from .access import touched
        ruled = touched(db, u); return {"features": {k: has(db, u, k) if k in ruled else k in keys for k in FEATURE_KEYS}}
    from .special_accounts import running; keys = {*keys, *(t for _, l in running(db, u) for t in l["tools"])}
    return {"features": {k: k in keys for k in FEATURE_KEYS}}
