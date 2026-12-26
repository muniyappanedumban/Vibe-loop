"""Mission Control analytics: DAU/WAU/MAU, stickiness, retention cohorts and a simple activation funnel.
Read-only; requires the analytics.read permission (owner always)."""
from typing import Literal
from fastapi import APIRouter, Depends, Query
from sqlalchemy import exists, func, or_, select, text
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
            "note": "An account counts as active on an India day when it made at least one signed-in request. No content is recorded."}


@router.get("/admin/analytics/retention")
def retention(unit: Literal["day", "week"] = "week", cohorts: int = Query(8, ge=1, le=26), a: M.User = Depends(READ), db: Session = Depends(get_db)):
    """Cohort = the period of a user's first active day. Cell N = % of the cohort active again in period N (period 0 = 100%)."""
    step = 7 if unit == "week" else 1
    t = A.today(); start = A.day_add(t, -(cohorts * step - 1))
    first = "SELECT user_id, (min(day)::date - CAST(CAST(:start AS text) AS date)) / :step AS c FROM active_days GROUP BY user_id HAVING min(day) >= CAST(:start AS text)"      # counted in the database: never every person in memory
    sizes = dict(db.execute(text(f"SELECT c, count(*) FROM ({first}) f GROUP BY c"), {"start": start, "step": step}).all())
    back = {(c, w): n for c, w, n in db.execute(text(f"""SELECT f.c, (a.day::date - CAST(CAST(:start AS text) AS date)) / :step AS w, count(DISTINCT a.user_id) FROM ({first}) f
        JOIN active_days a ON a.user_id = f.user_id AND a.day <= :today GROUP BY 1, 2"""), {"start": start, "step": step, "today": t})}
    out = [{"cohort": A.day_add(start, c * step), "size": sizes.get(c, 0),
            "periods": [round(100 * back.get((c, c + p), 0) / sizes[c], 1) if sizes.get(c) else None for p in range(cohorts - c)]} for c in range(cohorts)]
    return {"unit": unit, "cohorts": out}


@router.get("/admin/analytics/funnel")
def funnel(days: int = Query(30, ge=1, le=180), a: M.User = Depends(READ), db: Session = Depends(get_db)):
    """New accounts (first active in the window) → came back on another day → posted → sent a chat message."""
    t = A.today(); start = A.day_add(t, -(days - 1))
    new = select(A.ActiveDay.user_id, func.count().label("n")).group_by(A.ActiveDay.user_id).having(func.min(A.ActiveDay.day) >= start).subquery()      # stays in the database: Postgres takes at most 65,535 ids in a list
    ids = select(new.c.user_id); count = lambda col: db.scalar(select(func.count(func.distinct(col))).where(col.in_(ids))) or 0      # noqa: E731
    total, returned = db.execute(select(func.count(), func.count().filter(new.c.n > 1)).select_from(new)).one()
    wrote = or_(exists().where(M.ChatMsg.sender == new.c.user_id, M.ChatMsg.kind != "system", M.ChatMsg.at <= M.now_ms()), exists().where(M.Message.sender == new.c.user_id))      # Hush first; `messages` is the small chat of before, where nearly nobody writes
    steps = [("new", total), ("returned", returned), ("posted", count(M.Post.author_id) if total else 0), ("messaged", (db.scalar(select(func.count()).select_from(new).where(wrote)) or 0) if total else 0)]
    return {"days": days, "steps": [{"step": s, "users": x, "pct": round(100 * x / total, 1) if total else 0.0} for s, x in steps]}
