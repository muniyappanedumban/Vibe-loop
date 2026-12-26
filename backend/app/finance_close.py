"""Daily financial close with an exception queue (L1487). features.financeClose, OFF.

For one India day: what was paid (by kind), the platform fees, the refunds processed and the payouts settled that day, the double-entry
book's balance, and the exceptions of that day (orders the gateway never answered, refunds stuck in processing, money that went back
beyond the sale, paid orders without a paid time). Finance closes the day when the exceptions are dealt with, or closes it anyway with
a written note that is kept. A closed day can be reopened with a reason; every close and reopen is in the audit log.
Nothing is changed in the books by closing: it is a record of what finance looked at, and a second look shows what changed since.
  GET  /admin/money/close?days=14          the last days with their state
  GET  /admin/money/close/{day}            the day's figures and exceptions, and what changed since it was closed
  POST /admin/money/close/{day} {note?}    close it (a note is needed while there are exceptions)
  POST /admin/money/close/{day}/reopen {reason}"""
import datetime as dt
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, models_recon as R
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .security import audit

router = APIRouter(tags=["finance"])
BASE["features"].setdefault("financeClose", False); META["financeClose"] = ("money", "vibeloop3", "normal", ["money"])
NS = "finclose"; IST = 19_800_000; DAY = 86_400_000; FIN = perm("finance"); READ = perm("finance.read")


def _on(db: Session):
    from .config_resolver import resolve
    from .turn_on import is_on
    if not is_on(resolve(db, None), "financeClose"): raise HTTPException(404, "Not available")

def _span(day: str) -> tuple[int, int]:
    try: d = dt.date.fromisoformat(day)
    except ValueError: raise HTTPException(422, "day is YYYY-MM-DD")
    s = (d - dt.date(1970, 1, 1)).days * DAY - IST; return s, s + DAY

def figures(db: Session, day: str, book: bool = True) -> dict:
    """The day's money, from the orders, refunds and payouts themselves (live only; test-mode and demo orders apart, and those paid with service credits: the money came with the pack)."""
    s, e = _span(day); O = M.Order; real = (O.test_mode.is_(False), O.provider.not_in(("credits", "parts")), ~O.note.startswith("demo"))
    paid = {k: {"orders": int(n), "amount": int(a or 0), "fees": int(f or 0)} for k, n, a, f in db.execute(
        select(O.kind, func.count(), func.sum(O.amount), func.sum(O.fee)).where(O.status.in_(("paid", "refunded", "chargeback")), O.paid_at >= s, O.paid_at < e, *real).group_by(O.kind))}
    back = int(db.scalar(select(func.coalesce(func.sum(R.Refund.amount), 0)).join(O, O.id == R.Refund.order_id).where(R.Refund.status == "processed", R.Refund.processed_at >= s, R.Refund.processed_at < e, O.status != "voided", *real)) or 0)      # voided: money that was never a sale goes back to its payer (routes_money.owe_back)
    from .payouts import PayoutTransfer as T
    out = int(db.scalar(select(func.coalesce(func.sum(M.Payout.amount_paise), 0)).join(T, T.payout_id == M.Payout.id).where(T.status == "paid", T.settled_at >= s, T.settled_at < e)) or 0)      # payouts are in rupees
    from . import journal, payout_tax as PT
    out -= sum(int(v.get("tax") or 0) for v in PT.many(db, db.scalars(select(T.payout_id).where(T.status == "paid", T.settled_at >= s, T.settled_at < e))).values())      # tax held back did not go out with it
    tb = journal.trial_balance(db) if book else {"balanced": None}      # the whole book is summed once, not for each day of a month
    return {"day": day, "paid": paid, "gross": sum(x["amount"] for x in paid.values()), "fees": sum(x["fees"] for x in paid.values()), "refunded": back, "paidOut": out,
            "journalBalanced": tb["balanced"], "currency": "INR"}

def exceptions(db: Session, day: str) -> list[dict]:
    """What finance must look at for that day before closing it. Each names the order or refund."""
    s, e = _span(day); O = M.Order; out = []; real = (O.test_mode.is_(False), O.provider.not_in(("credits", "parts")), ~O.note.startswith("demo"))      # as figures(): test-mode and demo orders apart
    for o in db.scalars(select(O).where(O.status.in_(("creating", "unknown")), O.at >= s, O.at < e, *real).limit(500)):
        out.append({"kind": "payment_unknown", "id": o.id, "detail": "The gateway never gave a clear answer. Use Recheck"})
    for o in db.scalars(select(O).where(O.status == "paid", O.paid_at.is_(None), O.at >= s, O.at < e, *real).limit(500)):
        out.append({"kind": "paid_without_time", "id": o.id, "detail": "Paid, but no paid time"})
    for r in db.scalars(select(R.Refund).join(O, O.id == R.Refund.order_id).where(R.Refund.status.in_(("requested", "processing")), R.Refund.at >= s, R.Refund.at < e, *real).limit(500)):
        out.append({"kind": "refund_open", "id": r.id, "detail": f"Refund {r.status} for order {r.order_id}"})
    day_orders = select(O.id).where(O.paid_at >= s, O.paid_at < e, *real)      # only that day's orders, not every refund ever (vibeloop5)
    over = select(R.Refund.order_id, func.sum(R.Refund.amount).label("n")).where(R.Refund.status == "processed", R.Refund.order_id.in_(day_orders)).group_by(R.Refund.order_id).subquery()
    for oid, n, amt in db.execute(select(O.id, over.c.n, O.amount).join(over, over.c.order_id == O.id).where(over.c.n > O.amount, O.paid_at >= s, O.paid_at < e).limit(500)):
        out.append({"kind": "over_refunded", "id": oid, "detail": f"Refunded {int(n)} of {int(amt)}"})
    return out

def _today() -> str: return dt.datetime.fromtimestamp((M.now_ms() + IST) / 1000, dt.timezone.utc).date().isoformat()

def _day_json(db: Session, day: str) -> dict:
    r = db.get(M.KV, (NS, day)); v = (r.value if r else None) or {}; now = figures(db, day); ex = exceptions(db, day)
    changed = None
    if v.get("closed"): changed = {k: now[k] - v["figures"].get(k, 0) for k in ("gross", "fees", "refunded", "paidOut") if now[k] != v["figures"].get(k, 0)} or None
    return {"day": day, "closed": bool(v.get("closed")), "closedBy": v.get("by"), "closedAt": v.get("at"), "note": v.get("note"), "figures": now, "exceptions": ex,
            "closedWith": v.get("exceptions"), "changedSinceClose": changed, "history": v.get("history", [])}

@router.get("/admin/money/close")
def days(days: int = Query(14, ge=1, le=62), a: M.User = Depends(READ), db: Session = Depends(get_db)):
    _on(db); t = dt.date.fromisoformat(_today()); out = []
    rows = {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key >= (t - dt.timedelta(days=days)).isoformat()))}
    for i in range(1, days + 1):
        d = (t - dt.timedelta(days=i)).isoformat(); v = rows.get(d) or {}
        out.append({"day": d, "closed": bool(v.get("closed")), "closedBy": v.get("by"), "exceptions": len(exceptions(db, d))})
    return out

@router.get("/admin/money/close/{day}")
def one(day: str, a: M.User = Depends(READ), db: Session = Depends(get_db)):
    _on(db); return _day_json(db, day)

class CloseIn(BaseModel): note: str = Field(default="", max_length=500)

@router.post("/admin/money/close/{day}")
def close(day: str, b: CloseIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    _on(db); _span(day)
    if day >= _today(): raise HTTPException(409, "Only a day that has ended can be closed")
    r = kv_lock(db, NS, day); v = dict(r.value or {})
    if v.get("closed"): raise HTTPException(409, "This day is closed already")
    ex = exceptions(db, day)
    if ex and len(b.note.strip()) < 10: raise HTTPException(409, {"message": "There are exceptions. Deal with them, or write why the day closes anyway (10 characters or more)", "exceptions": len(ex)})
    now = M.now_ms(); v.update(closed=True, by=a.handle, at=now, note=b.note.strip() or None, figures=figures(db, day), exceptions=[x["id"] for x in ex],
                               history=[*(v.get("history") or []), {"at": now, "by": a.handle, "what": "closed", "note": b.note.strip()[:200]}])
    r.value = v; audit(db, a.handle, "finance.close", f"{day} exceptions {len(ex)}"); db.commit(); return _day_json(db, day)

class ReopenIn(BaseModel): reason: str = Field(min_length=10, max_length=300)

@router.post("/admin/money/close/{day}/reopen")
def reopen(day: str, b: ReopenIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    _on(db); _span(day); r = kv_lock(db, NS, day); v = dict(r.value or {})
    if not v.get("closed"): raise HTTPException(409, "This day isn't closed")
    v.update(closed=False, history=[*(v.get("history") or []), {"at": M.now_ms(), "by": a.handle, "what": "reopened", "note": b.reason.strip()}])
    r.value = v; audit(db, a.handle, "finance.reopen", f"{day}: {b.reason.strip()}"); db.commit(); return _day_json(db, day)
