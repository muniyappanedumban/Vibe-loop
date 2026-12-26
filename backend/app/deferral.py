"""LS-5 deferred revenue for subscriptions.

A subscription payment buys a service period, so it is not revenue on the day it is paid. When deferral is on
(KV money/deferral, default ON), the subscription's revenue (net of GST) is credited to `deferred_revenue`, a
liability, and a schedule releases it straight-line over the paid period into `revenue_subscription`:
  day 0   Dr gateway_clearing 11800 | Cr deferred_revenue 10000 | Cr tax_payable 1800
  daily   Dr deferred_revenue  x    | Cr revenue_subscription x       (x = unreleased × elapsed / remaining)
  end     whatever is left is released, so the schedule always lands exactly on the amount
Releases run at most once per schedule per UTC day (recon loop, or POST /admin/finance/deferred/release), are
idempotent, and are reported by month. A refund takes back the unreleased part from deferred_revenue first, then
any already-earned part from revenue_subscription, and shrinks the schedule. Turning deferral off affects only new
payments; existing schedules keep releasing."""
import datetime as dt
from fastapi import APIRouter, Depends, Query
from sqlalchemy import Index, String, Integer, BigInteger, Boolean, select, func, text
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as M
from .security import audit
from .perms import perm

router = APIRouter()
FIN = perm("finance")
DAY = 86_400_000
LOCK = 7_310_115


class DeferralSchedule(Base):
    __tablename__ = "deferral_schedules"
    __table_args__ = (Index("ix_deferral_schedules_left", "last_at", postgresql_where=text("unreleased > 0")),)
    order_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    amount: Mapped[int] = mapped_column(Integer)               # deferred at sale (paise, net of GST)
    unreleased: Mapped[int] = mapped_column(Integer)
    start_at: Mapped[int] = mapped_column(BigInteger); end_at: Mapped[int] = mapped_column(BigInteger)
    last_at: Mapped[int] = mapped_column(BigInteger)           # released up to this instant
    test_mode: Mapped[bool] = mapped_column(Boolean, default=False)
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


def on(db: Session) -> bool:
    r = db.get(M.KV, ("money", "deferral")); v = r.value if r else {}; return not (isinstance(v, dict) and v.get("enabled") is False)

def period_for(db: Session, o: M.Order) -> tuple[int, int]:
    from .routes_subs import period_ms
    start = o.paid_at or M.now_ms()
    sub = db.scalar(select(M.Subscription).where(M.Subscription.order_id == o.id))
    end = sub.renews_at if sub and sub.renews_at > start else start + period_ms(db, o.ref_id)
    return start, end

def schedule(db: Session, o: M.Order, amount: int) -> bool:
    """Called by the journal when a subscription is paid. True = book `amount` to deferred_revenue."""
    if amount <= 0 or not on(db): return False
    if db.get(DeferralSchedule, o.id): return True
    start, end = period_for(db, o)
    db.add(DeferralSchedule(order_id=o.id, amount=amount, unreleased=amount, start_at=start, end_at=end, last_at=start, test_mode=o.test_mode))
    db.flush(); return True

def _day(ms: int) -> str: from .activity import today; return today(ms)      # an India day (was UTC: F-DAY)

def release_one(db: Session, s: DeferralSchedule, now: int) -> int:
    if s.unreleased <= 0 or now <= s.last_at: return 0
    if now < s.end_at and _day(now) == _day(s.last_at) and s.last_at != s.start_at: return 0  # at most once a day
    delta = s.unreleased if now >= s.end_at else s.unreleased * (now - s.last_at) // (s.end_at - s.last_at)
    if delta <= 0: return 0
    from . import journal
    e = journal.post(db, "deferral_release", [("deferred_revenue", None, delta), ("revenue_subscription", None, -delta)],
                     idem=f"defrel:{s.order_id}:{_day(now)}" if now < s.end_at else f"defrel:{s.order_id}:final", ref=s.order_id,
                     memo="subscription revenue earned", test_mode=s.test_mode)
    if not e: return 0
    s.unreleased -= delta; s.last_at = min(now, s.end_at)
    return delta

def release_due(db: Session, now: int | None = None) -> dict:
    now = now or M.now_ms()
    if not db.scalar(text("SELECT pg_try_advisory_xact_lock(:k)"), {"k": LOCK}): return {"skipped": True}
    n = total = 0
    for s in db.scalars(select(DeferralSchedule).where(DeferralSchedule.unreleased > 0, DeferralSchedule.last_at < now)).all():
        d = release_one(db, s, now)
        if d: n += 1; total += d
    db.flush()
    return {"schedules": n, "released": total}

def on_refund(db: Session, o: M.Order, revenue_back: int) -> tuple[int, int]:
    """Split a refunded (net-of-tax) revenue amount into (from deferred_revenue, from revenue_subscription)."""
    s = db.get(DeferralSchedule, o.id)
    if not s: return 0, revenue_back
    from_def = min(revenue_back, s.unreleased)
    s.unreleased -= from_def; s.amount -= from_def
    return from_def, revenue_back - from_def


@router.post("/admin/finance/deferred/release")
def release_now(a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    r = release_due(db); audit(db, a.handle, "finance.deferral.release", str(r)); db.commit(); return r

@router.get("/admin/finance/deferred")
def report(includeTest: bool = False, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """Open balance, schedules, and releases by month."""
    from . import journal as J
    q = select(DeferralSchedule)
    if not includeTest: q = q.where(DeferralSchedule.test_mode == False)  # noqa: E712
    rows = db.scalars(q.order_by(DeferralSchedule.start_at.desc()).limit(500)).all()
    rel = select(J.JournalEntry.at, J.JournalLine.amount).join(J.JournalLine, J.JournalLine.entry_id == J.JournalEntry.id).where(
        J.JournalEntry.kind == "deferral_release", J.JournalLine.account == "revenue_subscription")
    if not includeTest: rel = rel.where(J.JournalEntry.test_mode == False)  # noqa: E712
    by_month: dict[str, int] = {}
    for at, amt in db.execute(rel).all(): k = _day(at)[:7]; by_month[k] = by_month.get(k, 0) - amt
    bal = -J.balances(db, include_test=includeTest).get("deferred_revenue", 0)
    return {"balance": bal, "enabled": on(db), "releasedByMonth": [{"month": k, "released": v} for k, v in sorted(by_month.items())],
            "schedules": [{"orderId": s.order_id, "amount": s.amount, "unreleased": s.unreleased, "startAt": s.start_at, "endAt": s.end_at, "releasedTo": s.last_at} for s in rows]}

@router.put("/admin/finance/deferred/settings")
def put_settings(b: dict, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    from fastapi import HTTPException
    if set(b) != {"enabled"} or not isinstance(b["enabled"], bool): raise HTTPException(400, "Body: {\"enabled\": true|false}")
    db.merge(M.KV(ns="money", key="deferral", value={"enabled": b["enabled"]})); audit(db, a.handle, "finance.deferral.settings", str(b)); db.commit()
    return {"enabled": b["enabled"]}
