"""What LoopVib itself costs (audit E/099, F/88). Staff type in each month's bills; spend that Connect records per call (AI, messages…) is shown beside them for the running month.
Nothing here reads a supplier's account, estimates, or pays. The two are never added up: a bill usually covers the same calls. KV ns "costs", key = "2026-12": {bills: [{service, amount}], budget, v}. Amounts are paise."""
from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import connect as C, models as M
from .db import get_db
from .kvutil import kv_lock
from .perms import perm
from .security import audit

router = APIRouter(tags=["costs"])
NS = "costs"


def _month(key: str, v: dict) -> dict:
    total = sum(b["amount"] for b in v.get("bills", [])); budget = v.get("budget")
    return {"month": key, "bills": v.get("bills", []), "total": total, "budget": budget, "over": bool(budget and total > budget), "v": v.get("v", 0)}

@router.get("/admin/costs")
def costs(a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    """Every month that has something, newest first, and this month's measured spend per service."""
    rows = db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like("20__-__")).order_by(M.KV.key.desc()).limit(600)).all()
    use = [(p, C.usage(p), C.policy(db, p)) for p in C.all_plugs(db)]
    measured = [{"service": p, "spend": u["monthSpendPaise"], "cap": pol["monthlySpendCapPaise"] or None, "callsToday": u["calls"]} for p, u, pol in use if u["monthSpendPaise"] or u["calls"]]
    out = {"now": C._month(), "months": [_month(r.key, r.value or {}) for r in rows], "measured": sorted(measured, key=lambda m: -m["spend"])}
    return {**out, "burn": burn(out)}


def burn(out: dict, now=None) -> dict:
    """L1680 cost burn: this month's measured spend so far, carried on at the same daily pace to the month's end, against the budget staff
    set for this month. A projection from measured calls only (never a supplier's account); it says "early" before the 3rd of the month."""
    import calendar, datetime as dt
    now = now or dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30)))
    days = calendar.monthrange(now.year, now.month)[1]; day = max(now.day - 1 + now.hour / 24 + now.minute / 1440, 1)      # days that have passed (at least one): today counts only as far as it has gone
    spent = sum(m["spend"] for m in out["measured"]); per_day = spent / day
    projected = round(spent + per_day * (days - day))
    budget = next((m["budget"] for m in out["months"] if m["month"] == out["now"]), None)
    return {"spentSoFar": spent, "projectedMonth": projected, "budget": budget, "early": now.day < 3,
            "overBudgetSoon": bool(budget and projected > budget), "perService": [{"service": m["service"], "projected": round(m["spend"] / day * days)} for m in out["measured"]]}

class Bill(BaseModel):
    service: str = Field(min_length=2, max_length=60); amount: int = Field(ge=0, le=100_000_000_000)

class MonthIn(BaseModel):
    bills: list[Bill] = Field(max_length=50); budget: int | None = Field(default=None, ge=1, le=100_000_000_000); v: int = Field(ge=0)   # v: the version the editor started from (0: a new month)

@router.put("/admin/costs/{month}")
def save(b: MonthIn, month: str = Path(pattern=r"^20\d\d-(0[1-9]|1[0-2])$"), a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    if month > C._month(): raise HTTPException(400, "That month hasn't started")
    names = [x.service.strip().lower() for x in b.bills]
    if len(set(names)) != len(names) or any(len(n) < 2 for n in names): raise HTTPException(400, "Name each service once")
    r = kv_lock(db, NS, month); old = r.value or {}
    if old.get("v", 0) != b.v: db.rollback(); raise HTTPException(409, "Somebody changed this month since you opened it. Load it again.")
    r.value = {"bills": [{"service": x.service.strip(), "amount": x.amount} for x in b.bills], "budget": b.budget, "v": b.v + 1}
    was, now = _month(month, old), _month(month, r.value)
    audit(db, a.handle, "costs.save", f"{month}: ₹{was['total'] / 100:,.2f} -> ₹{now['total'] / 100:,.2f}"); db.commit(); return now
