"""L282 / L1499 churn, win-back size and ARPU (tab vibeloop9). Staff analytics only (perm "analytics"), counts and averages, never a person.

  GET /admin/pulse/churn?window=30   people active in the window before last (days 2W..W ago) and not in the last one = churned;
                                     returned with the rate and the size of the win-back group (churned people still here, not erased or
                                     suspended). Win-back messages are NOT sent here: a broadcast to real people waits for the owner.
  GET /admin/pulse/arpu?months=6     per India calendar month: paid revenue (orders paid, test mode excluded, platform fee shown apart)
                                     divided by people active that month. Live payments are OFF, so this is 0 until they are on: no
                                     invented figures. Retention cohorts (D1/D7/D30) stay in pulse.py /admin/pulse/retention."""
import datetime as dt
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .perms import perm

router = APIRouter()
ANA = perm("analytics")
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


def _day(d: dt.datetime) -> str: return d.strftime("%Y-%m-%d")


@router.get("/admin/pulse/churn")
def churn(window: int = Query(30, ge=7, le=90), a: M.User = Depends(ANA), db: Session = Depends(get_db)):
    from .activity import ActiveDay as A
    now = dt.datetime.now(IST); cut = _day(now - dt.timedelta(days=window)); start = _day(now - dt.timedelta(days=2 * window))
    before = select(A.user_id).where(A.day >= start, A.day < cut).distinct().subquery()
    recent = select(A.user_id).where(A.day >= cut).distinct().subquery()
    prev_n = db.scalar(select(func.count()).select_from(before)) or 0
    gone = select(before.c.user_id).where(before.c.user_id.not_in(select(recent.c.user_id)))
    churned = db.scalar(select(func.count()).select_from(gone.subquery())) or 0
    winback = db.scalar(select(func.count()).select_from(M.User).where(M.User.id.in_(gone), M.User.suspended == False, M.User.settings["deletedAt"].as_string().is_(None))) or 0  # noqa: E712
    return {"windowDays": window, "activeBefore": prev_n, "churned": churned, "churnRate": round(churned / prev_n, 4) if prev_n else None,
            "winBackGroup": winback, "note": "Win-back messages are not sent from here; a message to real people waits for the owner."}


@router.get("/admin/pulse/arpu")
def arpu(months: int = Query(6, ge=1, le=24), a: M.User = Depends(ANA), db: Session = Depends(get_db)):
    from .activity import ActiveDay as A
    now = dt.datetime.now(IST); out = []
    y, m = now.year, now.month
    for _ in range(months):
        first = dt.datetime(y, m, 1, tzinfo=IST); nxt = dt.datetime(y + (m == 12), m % 12 + 1, 1, tzinfo=IST)
        lo, hi = int(first.timestamp() * 1000), int(nxt.timestamp() * 1000)
        rev, fee = db.execute(select(func.coalesce(func.sum(M.Order.amount), 0), func.coalesce(func.sum(M.Order.fee), 0))
                              .where(M.Order.status == "paid", M.Order.test_mode == False, M.Order.provider != "credits", M.Order.kind != "part", M.Order.paid_at >= lo, M.Order.paid_at < hi)).one()  # noqa: E712
        active = db.scalar(select(func.count(func.distinct(A.user_id))).where(A.day >= _day(first), A.day < _day(nxt))) or 0
        out.append({"month": f"{y}-{m:02d}", "revenuePaise": int(rev), "platformFeePaise": int(fee), "activePeople": active,
                    "arpuPaise": round(rev / active) if active else None})
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    return {"months": out, "currency": "INR", "note": "Only verified, non-test payments count. Live payments are OFF, so revenue is 0 until they are on."}
