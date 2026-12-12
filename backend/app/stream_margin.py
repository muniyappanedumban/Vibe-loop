"""Cost and contribution margin per income stream (owner list L1498). features.streamMargin OFF; staff with finance.read see it.

Nothing is estimated. Income per stream is the journal's (routes_journal.STREAMS: commission, subscriptions, ads), test entries left out.
Costs are the bills staff typed for that month (costs.py). Staff say which stream each service belongs to, or leave it "shared":
  direct cost of a stream = that month's bills of the services given to it;   contribution margin = income - direct cost.
Shared bills and the journal's gateway fees are shown beside the streams and are never split between them by a guess.
  GET /admin/finance/margin?month=YYYY-MM      PUT /admin/finance/margin/allocation {service: stream | "shared"}
KV ns "costs", key "alloc": {service name in lower case: stream key}."""
import datetime as dt
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import journal as J, models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .realtime import feature
from .routes_journal import STREAMS
from .security import audit

BASE["features"].setdefault("streamMargin", False)
META["streamMargin"] = ("money", "vibeloop10", "low", [])
router = APIRouter(tags=["finance"])
NS = "costs"
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))

def _alloc(db: Session) -> dict:
    r = db.get(M.KV, (NS, "alloc")); return {k: v for k, v in ((r.value if r else None) or {}).items() if v in STREAMS}

def _on(db: Session, a: M.User):
    if feature(db, a, "streamMargin") is not True: raise HTTPException(404, "Not available")

@router.get("/admin/finance/margin")
def margin(month: str | None = Query(default=None, pattern=r"^20\d\d-(0[1-9]|1[0-2])$"), a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    _on(db, a)
    now = dt.datetime.now(IST); month = month or f"{now.year:04d}-{now.month:02d}"
    y, m = int(month[:4]), int(month[5:]); start = dt.datetime(y, m, 1, tzinfo=IST); end = dt.datetime(y + (m == 12), m % 12 + 1, 1, tzinfo=IST)
    lo, hi = int(start.timestamp() * 1000), int(end.timestamp() * 1000)
    q = select(J.JournalLine.account, func.sum(J.JournalLine.amount)).join(J.JournalEntry, J.JournalEntry.id == J.JournalLine.entry_id) \
        .where(J.JournalLine.account.in_((*STREAMS, "gateway_fees")), J.JournalEntry.at >= lo, J.JournalEntry.at < hi, J.JournalEntry.test_mode.is_(False)).group_by(J.JournalLine.account)
    sums = {acct: int(amt or 0) for acct, amt in db.execute(q)}
    row = db.get(M.KV, (NS, month)); bills = list(((row.value if row else None) or {}).get("bills") or []); alloc = _alloc(db)
    direct = {s: 0 for s in STREAMS}; shared = []; by_service = []
    for b in bills:
        s = alloc.get(b["service"].strip().lower()); by_service.append({"service": b["service"], "amount": b["amount"], "stream": s or "shared"})
        if s: direct[s] += b["amount"]
        else: shared.append(b)
    streams = []
    for s, label in STREAMS.items():
        inc = -sums.get(s, 0); cost = direct[s]                      # a credit on a revenue account is income
        streams.append({"key": s, "label": label, "income": inc, "directCost": cost, "margin": inc - cost, "marginPct": round((inc - cost) / inc * 100, 1) if inc > 0 else None})
    income = sum(x["income"] for x in streams); dcost = sum(x["directCost"] for x in streams); shared_total = sum(b["amount"] for b in shared); fees = sums.get("gateway_fees", 0)
    return {"month": month, "currency": "INR", "unit": "paise", "streams": streams, "services": by_service,
            "shared": {"bills": shared_total, "gatewayFees": fees},
            "totals": {"income": income, "directCost": dcost, "contribution": income - dcost, "afterShared": income - dcost - shared_total - fees},
            "billsEntered": bool(bills),
            "note": "Income is from the books (journal), test entries left out. Costs are the bills typed for this month under What VibeLoop costs. "
                    "Shared bills and gateway fees are not split between streams. With no bills typed, a margin equals the income and says nothing yet."}

class AllocIn(BaseModel):
    allocation: dict[str, str] = Field(max_length=100)

@router.put("/admin/finance/margin/allocation")
def put_alloc(b: AllocIn, a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    _on(db, a)
    bad = [v for v in b.allocation.values() if v != "shared" and v not in STREAMS]
    if bad: raise HTTPException(422, f"Unknown stream: {bad[0]}")
    if any(not (2 <= len(k.strip()) <= 60) for k in b.allocation): raise HTTPException(422, "A service name has 2 to 60 letters")
    r = kv_lock(db, NS, "alloc", {}); cur = dict(r.value or {})
    for k, v in b.allocation.items():
        k = k.strip().lower()
        if v == "shared": cur.pop(k, None)
        else: cur[k] = v
    r.value = cur; audit(db, a.handle, "finance.margin.alloc", ",".join(sorted(b.allocation))[:200]); db.commit()
    return {"allocation": _alloc(db), "streams": list(STREAMS)}
