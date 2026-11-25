"""Payments reconciliation + refunds (finance admin).

- Refunds: staff record a refund against a paid order, then mark it processed (with the provider's refund id) once the
  money has actually been returned in the Razorpay/Cashfree dashboard. Nothing here moves money by itself, so the
  ledger never claims a refund the provider has not made.
- Reconciliation: ledger self-checks, plus an optional comparison with a provider settlement export.
"""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from . import models_recon as R
from .security import audit
from .perms import perm

router = APIRouter()
FIN = perm("finance")
STALE_MS = 24 * 3_600_000
LIVE = ("requested", "processed")  # refunds that hold back part of the order amount


def refund_json(r: R.Refund) -> dict:
    return {"id": r.id, "orderId": r.order_id, "amount": r.amount, "reason": r.reason, "status": r.status, "providerRef": r.provider_ref,
            "requestedBy": r.requested_by, "processedBy": r.processed_by, "at": r.at, "processedAt": r.processed_at}


def refunded_sum(db: Session, order_id: str, statuses=("processed",)) -> int:
    return db.scalar(select(func.coalesce(func.sum(R.Refund.amount), 0)).where(R.Refund.order_id == order_id, R.Refund.status.in_(statuses))) or 0


# ---------- refunds ----------
class RefundIn(BaseModel):
    orderId: str = Field(max_length=40)
    amount: int | None = Field(default=None, gt=0)  # None = full remaining amount
    reason: str = Field(default="", max_length=200)

@router.post("/admin/money/refunds")
def create_refund(b: RefundIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    o = db.get(M.Order, b.orderId)
    if not o: raise HTTPException(404, "Order not found")
    if o.status != "paid": raise HTTPException(409, f"Only paid orders can be refunded (status: {o.status})")
    remaining = o.amount - refunded_sum(db, o.id, LIVE)
    amount = b.amount or remaining
    if remaining <= 0: raise HTTPException(409, "Order is already fully refunded or has refunds pending")
    if amount > remaining: raise HTTPException(400, f"Refund exceeds refundable amount ({remaining})")
    r = R.Refund(order_id=o.id, amount=amount, reason=b.reason.strip(), requested_by=a.handle)
    db.add(r); db.flush()
    audit(db, a.handle, "refund.request", f"{r.id} order {o.id} amount {amount}"); db.commit()
    return {**refund_json(r), "remaining": remaining - amount,
            "message": "Recorded. Return the money in the provider dashboard, then mark this refund processed with the provider refund id."}

class RefundUpdate(BaseModel):
    status: Literal["processed", "failed"]
    providerRef: str = Field(default="", max_length=80)

@router.put("/admin/money/refunds/{rid}")
def update_refund(rid: str, b: RefundUpdate, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    r = db.get(R.Refund, rid)
    if not r: raise HTTPException(404, "Refund not found")
    if r.status != "requested": raise HTTPException(409, f"Refund is already {r.status}")
    if b.status == "processed" and not b.providerRef.strip(): raise HTTPException(400, "providerRef (the provider's refund id) is required")
    r.status, r.provider_ref, r.processed_by, r.processed_at = b.status, (b.providerRef.strip() or None), a.handle, M.now_ms()
    o = db.get(M.Order, r.order_id)
    db.flush()
    if b.status == "processed" and o:
        from . import ledger; ledger.record_refund(db, o, r.id, r.amount)  # reverse creator + platform shares proportionally
    if b.status == "processed" and o and refunded_sum(db, o.id) >= o.amount:
        o.status = "refunded"
        if o.kind == "subscription":
            for s in db.scalars(select(M.Subscription).where(M.Subscription.order_id == o.id, M.Subscription.status == "active")): s.status = "cancelled"
    audit(db, a.handle, f"refund.{b.status}", f"{r.id} order {r.order_id} ref {r.provider_ref or '-'}"); db.commit()
    return {**refund_json(r), "orderStatus": o.status if o else None}

@router.get("/admin/money/refunds")
def list_refunds(status: str | None = None, orderId: str | None = None, limit: int = 100, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    q = select(R.Refund).order_by(R.Refund.at.desc()).limit(max(1, min(limit, 500)))
    if status: q = q.where(R.Refund.status == status)
    if orderId: q = q.where(R.Refund.order_id == orderId)
    return [refund_json(r) for r in db.scalars(q)]


# ---------- reconciliation ----------
def _issue(kind: str, severity: str, order_id: str | None, detail: str) -> dict:
    return {"kind": kind, "severity": severity, "orderId": order_id, "detail": detail}

def ledger_check(db: Session) -> tuple[dict, list]:
    now = M.now_ms(); issues: list[dict] = []
    orders = db.scalars(select(M.Order).where(~M.Order.note.startswith("demo"))).all()
    processed: dict[str, int] = dict(db.execute(select(R.Refund.order_id, func.sum(R.Refund.amount)).where(R.Refund.status == "processed").group_by(R.Refund.order_id)).all())
    subs = set(db.scalars(select(M.Subscription.order_id).where(M.Subscription.order_id.is_not(None))))
    for o in orders:
        ref = processed.get(o.id, 0)
        if o.status == "created" and o.at < now - STALE_MS:
            issues.append(_issue("stale_unpaid", "info", o.id, "Created over 24h ago and never confirmed paid — expire or check the provider"))
        if o.status in ("paid", "refunded"):
            if not o.paid_at: issues.append(_issue("paid_without_time", "warn", o.id, "Paid order has no paid_at"))
            if o.fee < 0 or o.fee > o.amount: issues.append(_issue("bad_fee", "error", o.id, f"Fee {o.fee} outside 0..{o.amount}"))
            if o.kind == "subscription" and o.id not in subs: issues.append(_issue("subscription_missing", "error", o.id, "Paid subscription order has no subscription row"))
            if o.test_mode: issues.append(_issue("test_mode_paid", "info", o.id, "Paid in provider test mode — no real money"))
        if ref > o.amount: issues.append(_issue("over_refunded", "error", o.id, f"Refunded {ref} > amount {o.amount}"))
        if o.status == "refunded" and ref < o.amount: issues.append(_issue("refund_status_mismatch", "error", o.id, f"Marked refunded but only {ref} of {o.amount} processed"))
        if o.status == "paid" and o.amount and ref >= o.amount: issues.append(_issue("refund_status_mismatch", "warn", o.id, "Fully refunded but still marked paid"))
    real = [o for o in orders if o.status in ("paid", "refunded") and not o.test_mode]
    gross = sum(o.amount for o in real); refunds = sum(processed.get(o.id, 0) for o in real)
    summary = {"orders": len(orders), "paidOrders": len(real), "gross": gross, "fees": sum(o.fee for o in real), "refunded": refunds,
               "net": gross - refunds, "pendingRefunds": db.scalar(select(func.count()).select_from(R.Refund).where(R.Refund.status == "requested")) or 0,
               "issues": len(issues), "errors": sum(1 for i in issues if i["severity"] == "error"), "currency": "INR",
               "note": "Live-mode orders only in money totals; test-mode and labelled demo orders are excluded."}
    return summary, issues

def _save(db: Session, a: M.User, kind: str, summary: dict, issues: list) -> dict:
    run = R.ReconRun(by=a.handle, kind=kind, summary=summary, issues=issues[:2000])
    db.add(run); audit(db, a.handle, f"recon.{kind}", f"{run.id} issues {len(issues)}"); db.commit()
    return {"id": run.id, "kind": kind, "at": run.at, "summary": summary, "issues": issues}

@router.post("/admin/money/reconcile")
def reconcile(a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    summary, issues = ledger_check(db)
    return _save(db, a, "ledger", summary, issues)

class SettlementRow(BaseModel):
    orderId: str = Field(max_length=40)
    amount: int = Field(ge=0)  # minor units actually settled for this order (before provider fees)

class SettlementIn(BaseModel):
    provider: Literal["razorpay", "cashfree"]
    rows: list[SettlementRow] = Field(max_length=20000)
    fromMs: int | None = None  # with toMs: our paid orders in this window must appear in the file
    toMs: int | None = None

@router.post("/admin/money/reconcile/settlement")
def reconcile_settlement(b: SettlementIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    issues: list[dict] = []; seen: set[str] = set(); matched = 0
    for row in b.rows:
        if row.orderId in seen: issues.append(_issue("duplicate_in_settlement", "warn", row.orderId, "Order appears more than once in the file")); continue
        seen.add(row.orderId)
        o = db.get(M.Order, row.orderId)
        if not o or o.provider != b.provider: issues.append(_issue("missing_in_ledger", "error", row.orderId, f"Settled by {b.provider} but not in our ledger")); continue
        if o.status not in ("paid", "refunded"): issues.append(_issue("unpaid_in_ledger", "error", o.id, f"Settled but our status is {o.status} — a webhook may have been missed")); continue
        expected = o.amount - refunded_sum(db, o.id)
        if row.amount not in (o.amount, expected): issues.append(_issue("amount_mismatch", "error", o.id, f"Settled {row.amount}, ledger {o.amount} (after refunds {expected})"))
        else: matched += 1
    if b.fromMs is not None and b.toMs is not None:
        q = select(M.Order).where(M.Order.provider == b.provider, M.Order.status == "paid", M.Order.test_mode.is_(False),
                                  M.Order.paid_at >= b.fromMs, M.Order.paid_at <= b.toMs, ~M.Order.note.startswith("demo"))
        for o in db.scalars(q):
            if o.id not in seen: issues.append(_issue("missing_in_settlement", "warn", o.id, "Paid in our ledger but not in the settlement file"))
    summary = {"provider": b.provider, "rows": len(b.rows), "matched": matched, "issues": len(issues), "errors": sum(1 for i in issues if i["severity"] == "error")}
    return _save(db, a, "settlement", summary, issues)

@router.get("/admin/money/reconcile/runs")
def runs(limit: int = 20, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    q = select(R.ReconRun).order_by(R.ReconRun.at.desc()).limit(max(1, min(limit, 100)))
    return [{"id": r.id, "kind": r.kind, "by": r.by, "at": r.at, "summary": r.summary, "issueCount": len(r.issues or [])} for r in db.scalars(q)]

@router.get("/admin/money/reconcile/runs/{run_id}")
def run_detail(run_id: str, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    r = db.get(R.ReconRun, run_id)
    if not r: raise HTTPException(404, "Run not found")
    return {"id": r.id, "kind": r.kind, "by": r.by, "at": r.at, "summary": r.summary, "issues": r.issues}
