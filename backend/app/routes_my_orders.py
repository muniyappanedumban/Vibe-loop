"""My payments (EM-17-110/111/113; owner spec 28 Nov §4): the payer's own orders — history, status after checkout,
receipt detail and safe retry.

Read-only over M.Order. Status is whatever the server recorded: an order becomes `paid` only through the verified
provider webhook (routes_money.mark_paid) — never because the app came back from checkout. "Retry" on an unpaid order
re-opens the SAME order's hosted payment link (one order, so a retry can never charge twice); a failed or expired order
is not re-opened, the person starts again from the thing they were buying. Price-book service orders have their own
receipts (/me/service-orders, PR #278); refund requests live in /me/refund-requests (PR #340).
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models as M
from .db import get_db
from .security import current_user

router = APIRouter()

LABEL = {"subscription": "Backstage Pass", "membership": "Membership", "product": "Kiosk purchase", "tip": "Props (tip)", "gift": "Gift",
         "ad_topup": "Ad wallet top-up", "coaching": "Coaching session", "service": "VibeLoop services"}
# Where the person starts again after a failed / expired payment (app route names; the web portal maps ad_topup itself).
RESTART = {"subscription": "Money", "membership": "Money", "product": "Money", "tip": "Money", "gift": "Money", "ad_topup": "BusinessBilling", "coaching": "Earnings", "service": "Money"}
STATE = {"created": "pending", "creating": "pending", "unknown": "pending", "paid": "paid", "failed": "failed", "refunded": "refunded", "voided": "cancelled"}
PENDING_TTL_MS = 24 * 3_600_000  # hosted links are not re-offered after a day; start again instead


def status_note(o: M.Order) -> str | None:
    age = M.now_ms() - o.at; real = not (o.provider_ref or "").startswith("sbx_")
    if o.status not in ("creating", "unknown") and not (o.status == "created" and real and age > PENDING_TTL_MS): return None
    if o.status != "created" and age < 2 * PENDING_TTL_MS: return "We're still confirming this payment. If money left your account, don't pay again: check here first."
    return (f"We couldn't confirm this payment automatically. Contact support@dendo.store with {o.id}. If money left your account, "
            "our team will check it and either complete the order or have it returned.")


def order_json(o: M.Order, full: bool = False) -> dict:
    from .first_release import open_link
    state = STATE.get(o.status, o.status)
    sandbox = (o.provider_ref or "").startswith("sbx_")
    # A real link is "expired" only once the gateway says so (pay_orders.sweep): until then it might still have been paid.
    if o.status == "created" and sandbox and M.now_ms() - o.at > PENDING_TTL_MS: state = "expired"
    d = {"id": o.id, "kind": o.kind, "label": LABEL.get(o.kind, o.kind.replace("_", " ").title()), "amount": o.amount, "currency": o.currency,
         "status": state, "testMode": bool(o.test_mode), "at": o.at, "paidAt": o.paid_at,
         "canRetry": state == "pending" and o.status == "created" and bool(open_link(o.pay_url)) and M.now_ms() - o.at <= PENDING_TTL_MS, "restartRoute": RESTART.get(o.kind)}
    if full:
        d.update({"statusNote": status_note(o), "providerRef": o.provider_ref,   # ONE LIST 684: no gateway name in the person's own view
                  "note": o.note or "",
                  # What the payer paid; the creator/platform split is internal and not a tax invoice (GST invoices: ads → /business/invoices).
                  "receipt": {"number": f"RCPT-{o.id.removeprefix('ord_').upper()}", "paidTotal": o.amount if state in ("paid", "refunded") else 0,
                              "isTaxInvoice": False} if state in ("paid", "refunded") else None,
                  "support": "support@dendo.store"})
    return d


@router.get("/me/orders")
def my_orders(status: str | None = Query(default=None, pattern="^(pending|paid|failed|refunded|cancelled|expired)$"),
              before: int | None = None, limit: int = Query(default=30, ge=1, le=100),
              u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    q = select(M.Order).where(M.Order.user_id == u.id)
    if before: q = q.where(M.Order.at < before)
    rows = [order_json(o) for o in db.scalars(q.order_by(M.Order.at.desc()).limit(limit * 3 if status else limit))]
    if status: rows = [r for r in rows if r["status"] == status][:limit]
    return {"orders": rows, "next": rows[-1]["at"] if len(rows) == limit else None}


def own(db: Session, u: M.User, oid: str) -> M.Order:
    o = db.get(M.Order, oid)
    if not o or o.user_id != u.id: raise HTTPException(404, "Payment not found")  # same answer for someone else's order
    return o


@router.get("/me/orders/{oid}")
def my_order(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return order_json(own(db, u, oid), full=True)


CHECK_GAP_MS = 10_000

@router.post("/me/orders/{oid}/check")
def check_again(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """"Check again": asks the gateway (at most once every 10 s per order, and only where pay_orders.may_ask allows); otherwise the stored status."""
    from . import pay_orders as PO
    from .kvutil import kv_lock
    o = own(db, u, oid)
    if o.status in PO.OPEN and PO.may_ask(db, o):
        k = kv_lock(db, "paycheck", o.id); now = M.now_ms()
        if now - (k.value or {}).get("at", 0) >= CHECK_GAP_MS:
            k.value = {"at": now}; db.commit(); o, _ = PO.check(db, oid, u.handle)
    k = db.get(M.KV, ("paycheck", oid), populate_existing=True); at = k.value.get("at") if k else None
    db.commit(); return {**order_json(own(db, u, oid), full=True), "checkedAt": at}


@router.post("/me/orders/{oid}/retry")
def retry(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Re-open the same order's checkout. Never creates a second order or charge."""
    from .first_release import payments_closed; payments_closed()
    o = own(db, u, oid); d = order_json(o)
    if d["status"] == "paid": raise HTTPException(409, "Already paid — nothing to retry")
    if not d["canRetry"]: raise HTTPException(409, "This payment can't be reopened. Start again from where you were buying.")
    return {"orderId": o.id, "payUrl": o.pay_url, "testMode": bool(o.test_mode)}
