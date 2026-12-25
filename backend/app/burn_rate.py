"""Burn Rate (owner, 25 Dec): money out and money in per month, and how many months the money in the bank lasts. Finance staff only.
Nothing is estimated: money out = the bills staff typed (costs.py) plus the gateway fees in the books; money in = the journal's income
(routes_journal.STREAMS), test entries left out. The bank balance is typed by staff. A month without bills is not counted in the average.
  GET /admin/finance/burn-rate      PUT /admin/finance/burn-rate {cash, asOf, v}      KV ns "burn", key "cash". Amounts are paise."""
import datetime as dt
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import journal as J, models as M
from .db import get_db
from .kvutil import kv_lock
from .perms import perm
from .routes_journal import STREAMS
from .security import audit

router = APIRouter(tags=["finance"])
IST = dt.timezone(dt.timedelta(hours=5, minutes=30)); MONTHS = 6

def _start(y: int, m: int) -> int: return int(dt.datetime(y, m, 1, tzinfo=IST).timestamp() * 1000)

def summary(months: list[dict], cash: int | None) -> dict:
    """The average of up to three finished months that have bills; runway only when more goes out than comes in."""
    used = [x for x in months if not x["running"] and x["bills"]][:3]
    if not used: return {"months": 0, "out": None, "in": None, "burn": None, "runway": None}
    out, inn = (round(sum(x[k] for x in used) / len(used)) for k in ("out", "in")); burn = out - inn
    return {"months": len(used), "out": out, "in": inn, "burn": burn, "runway": round(cash / burn, 1) if cash is not None and burn > 0 else None}

@router.get("/admin/finance/burn-rate")
def read(a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    now = dt.datetime.now(IST); y, m = now.year, now.month; rows = []
    for i in range(MONTHS + 1):
        key = f"{y:04d}-{m:02d}"; end = _start(y + (m == 12), m % 12 + 1)
        q = select(J.JournalLine.account, func.sum(J.JournalLine.amount)).join(J.JournalEntry, J.JournalEntry.id == J.JournalLine.entry_id).where(
            J.JournalLine.account.in_((*STREAMS, "gateway_fees")), J.JournalEntry.at >= _start(y, m), J.JournalEntry.at < end, J.JournalEntry.test_mode.is_(False)).group_by(J.JournalLine.account)
        s = {k: int(v or 0) for k, v in db.execute(q)}; r = db.get(M.KV, ("costs", key)); bills = sum(b["amount"] for b in ((r.value if r else None) or {}).get("bills") or [])
        fees = s.get("gateway_fees", 0); inn = -sum(v for k, v in s.items() if k in STREAMS)      # a credit on an income account is money in
        rows.append({"month": key, "running": i == 0, "bills": bills, "fees": fees, "out": bills + fees, "in": inn, "burn": bills + fees - inn}); y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    c = db.get(M.KV, ("burn", "cash")); v = (c.value if c else None) or {}
    return {"months": rows, "cash": v.get("cash"), "asOf": v.get("asOf"), "v": v.get("v", 0), "average": summary(rows, v.get("cash"))}

class CashIn(BaseModel): cash: int = Field(ge=0, le=10_000_000_000_000); asOf: dt.date; v: int = Field(ge=0)

@router.put("/admin/finance/burn-rate")
def save(b: CashIn, a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    if b.asOf > dt.datetime.now(IST).date(): raise HTTPException(422, "That day hasn't come yet")
    r = kv_lock(db, "burn", "cash", {}); old = dict(r.value or {})
    if old.get("v", 0) != b.v: db.rollback(); raise HTTPException(409, "Somebody changed the bank balance since you opened it. Load it again.")
    r.value = {"cash": b.cash, "asOf": b.asOf.isoformat(), "v": b.v + 1}; audit(db, a.handle, "burn.cash", f"{old.get('cash')} -> {b.cash} paise, {b.asOf}"); db.commit(); return read(a, db)
