"""Mission Control analytics: DAU/WAU/MAU, stickiness, retention cohorts and a simple activation funnel.
Read-only; requires the analytics.read permission (owner always)."""
from typing import Literal
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from . import activity as A
from .perms import perm

router = APIRouter()
from . import pulse as _PULSE  # noqa: E402  EM-22 Vibe Pulse overview + aggregate telemetry
router.include_router(_PULSE.router)
READ = perm("analytics.read")


@router.get("/admin/analytics/active")
def active(days: int = Query(30, ge=1, le=365), a: M.User = Depends(READ), db: Session = Depends(get_db)):
    t = A.today()
    dau = A.distinct_between(db, t, t); wau = A.distinct_between(db, A.day_add(t, -6), t); mau = A.distinct_between(db, A.day_add(t, -29), t)
    return {"today": t, "dau": dau, "wau": wau, "mau": mau, "stickiness": round(dau / mau, 3) if mau else 0.0,
            "series": A.series(db, days, t),
            "note": "An account counts as active on a UTC day when it made at least one signed-in request. No content is recorded."}


@router.get("/admin/analytics/retention")
def retention(unit: Literal["day", "week"] = "week", cohorts: int = Query(8, ge=1, le=26), a: M.User = Depends(READ), db: Session = Depends(get_db)):
    """Cohort = the period of a user's first active day. Cell N = % of the cohort active again in period N (period 0 = 100%)."""
    step = 7 if unit == "week" else 1
    t = A.today(); first = A.first_days(db)
    days_by_user: dict[str, set[str]] = {}
    start = A.day_add(t, -(cohorts * step - 1))
    for uid, d in db.execute(select(A.ActiveDay.user_id, A.ActiveDay.day).where(A.ActiveDay.day >= start)).all():
        days_by_user.setdefault(uid, set()).add(d)
    out = []
    for c in range(cohorts):
        c_start = A.day_add(start, c * step); c_end = A.day_add(c_start, step - 1)
        members = [u for u, d in first.items() if c_start <= d <= c_end]
        row = {"cohort": c_start, "size": len(members), "periods": []}
        for p in range(cohorts - c):
            p_start = A.day_add(c_start, p * step); p_end = A.day_add(p_start, step - 1)
            if p_start > t: break
            back = sum(1 for u in members if any(p_start <= d <= p_end for d in days_by_user.get(u, ())))
            row["periods"].append(round(100 * back / len(members), 1) if members else None)
        out.append(row)
    return {"unit": unit, "cohorts": out}


@router.get("/admin/analytics/funnel")
def funnel(days: int = Query(30, ge=1, le=180), a: M.User = Depends(READ), db: Session = Depends(get_db)):
    """New accounts (first active in the window) → came back on another day → posted → sent a chat message."""
    t = A.today(); start = A.day_add(t, -(days - 1))
    new = {u for u, d in A.first_days(db).items() if d >= start}
    if not new: return {"days": days, "steps": [{"step": s, "users": 0, "pct": 0.0} for s in ("new", "returned", "posted", "messaged")]}
    returned = set(db.scalars(select(A.ActiveDay.user_id).where(A.ActiveDay.user_id.in_(new)).group_by(A.ActiveDay.user_id).having(func.count() > 1)))
    posted = set(db.scalars(select(M.Post.author_id).where(M.Post.author_id.in_(new)).distinct()))
    messaged = set(db.scalars(select(M.Message.sender).where(M.Message.sender.in_(new)).distinct()))
    steps = [("new", new), ("returned", returned), ("posted", posted), ("messaged", messaged)]
    return {"days": days, "steps": [{"step": s, "users": len(x), "pct": round(100 * len(x) / len(new), 1)} for s, x in steps]}
