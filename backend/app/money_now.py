"""The money block of the main dashboard (owner, 26 Dec 2026): what is waiting, which plans run, what failed and what ads brought in. Counts only,
from the orders, plans and refunds themselves; every line opens the page where it is worked on. Test payments are left out."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import models as M

DAY = 86_400_000


def now(db: Session) -> dict:
    """One count for everybody, kept for 30 seconds. Staff limited to some states or brands get their own, and it is never kept for the others."""
    if db.info.get("staff_near") or db.info.get("brand_near"): return _count(db)
    from .cache import cache
    return cache.get_or_set("overview:money", 30, lambda: _count(db))


def _count(db: Session) -> dict:
    from .models_recon import Refund
    from .pay_direct import NS
    O, S, t = M.Order, M.Subscription, M.now_ms()
    n = lambda *w: func.count().filter(*w)  # noqa: E731
    running, late, ended = db.execute(select(n(S.status == "active"), n(S.status == "past_due"), n(S.status.in_(("expired", "cancelled")))).select_from(S)).one()
    waiting = db.scalar(select(func.count()).select_from(O).where(O.status.in_(("created", "creating", "unknown")), O.at >= t - DAY, O.test_mode.is_(False))) or 0
    check = db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == NS, M.KV.value["state"].as_string() == "waiting")) or 0
    asked = db.scalar(select(func.count()).select_from(M.Ticket).join(O, O.id == M.Ticket.target_id).where(M.Ticket.category == "refund", M.Ticket.status == "open", O.test_mode.is_(False))) or 0      # people asked, nobody has answered
    back = db.scalar(select(func.count()).select_from(Refund).join(O, O.id == Refund.order_id).where(Refund.status == "requested", O.test_mode.is_(False), O.provider != "credits")) or 0      # said yes to, not paid back yet
    return {"plansRunning": running, "plansLate": late, "plansEnded": ended, "paymentsWaiting": waiting, "paymentsToCheck": check, "refundsAsked": asked, "refundsWaiting": back}


def of_time(db: Session, lo: int, hi: int | None = None) -> dict:
    """Failed payments, and what advertisers paid in, since `lo` (and before `hi`)."""
    O = M.Order; hi = hi or M.now_ms() + 60_000
    failed = db.scalar(select(func.count()).select_from(O).where(O.status == "failed", O.at >= lo, O.at < hi, O.test_mode.is_(False))) or 0
    ads = db.scalar(select(func.coalesce(func.sum(O.amount), 0)).where(O.kind == "ad_topup", O.paid_at >= lo, O.paid_at < hi, O.status == "paid", O.test_mode.is_(False))) or 0
    return {"failed": failed, "adsPaise": int(ads)}
