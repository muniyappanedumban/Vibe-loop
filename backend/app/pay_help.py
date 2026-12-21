"""Payment help centre (owner 22 Dec payment spec add-on, vl5). Switches, all OFF, admin + per person + per state:
  payHelpDesk     one page of the person's OWN payment records: why a payment didn't go through, refund requests and their state,
                  this month's statement link, GST invoices, and "write to finance" (the existing pay-problem ticket, pay_direct).
                  RAJI 1.0 reads the same summary (GET /rji/pay/help, also behind rajiPayHelp): never a card, bank, UPI PIN,
                  gateway reference or key goes to RAJI or into this page.
  payBankTransfer the company's bank account (number + IFSC, typed by the admin in pay modes) is shown ONLY to people this switch is on
                  for (per person in the Feature Center), for paying by bank transfer. Everyone else never receives it.
The company UPI ID, payee name and QR picture stay in pay_direct (KV money/direct), typed or uploaded by the admin; never in code.
  GET /me/pay/help        GET /rji/pay/help        GET /me/pay/bank-transfer"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .security import current_user

BASE["features"].setdefault("payHelpDesk", False); META.setdefault("payHelpDesk", ("money", "vibeloop5", "money", []))
BASE["features"].setdefault("payBankTransfer", False); META.setdefault("payBankTransfer", ("money", "vibeloop5", "money", ["payDirectUpi"]))
router = APIRouter(tags=["money"])
WHY = {"failed": "The payment didn't go through. No money was taken, or the bank gives it back by itself within 5–7 working days.",
       "created": "The payment was started and not finished.", "voided": "This payment was cancelled; nothing can pay it now.",
       "refunded": "This payment was given back.", "charged_back": "Your bank reversed this payment."}


def _on(db: Session, u: M.User, k: str) -> bool:
    from .realtime import feature
    return feature(db, u, k) is True

def summary(db: Session, u: M.User) -> dict:
    """Only the person's own records; plain words; no references, cards, banks or keys."""
    from .refund_requests import rj
    os = db.scalars(select(M.Order).where(M.Order.user_id == u.id, M.Order.test_mode.is_(False)).order_by(M.Order.at.desc()).limit(15)).all()
    orders = [{"id": o.id, "kind": o.kind, "amount": o.amount, "status": o.status, "at": o.at, "why": WHY.get(o.status)} for o in os]
    refunds = [{k: v for k, v in rj(db, t).items() if k in ("id", "ticket", "orderId", "orderAmount", "status", "reason", "message", "at")}
               for t in db.scalars(select(M.Ticket).where(M.Ticket.reporter_id == u.id, M.Ticket.category == "refund").order_by(M.Ticket.at.desc()).limit(10))]
    paid = [o["id"] for o in orders if o["status"] == "paid"]
    return {"orders": orders, "refunds": refunds, "invoices": paid[:10], "statement": "/me/wallet/statement",
            "ask": {"route": "/me/pay-problems", "what": ["paid_not_seen", "no_refund", "wrong_amount"]}}

@router.get("/me/pay/help")
def my_help(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u, "payHelpDesk"): raise HTTPException(404, "Not found")
    return summary(db, u)

@router.get("/rji/pay/help")
def raji_help(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not (_on(db, u, "payHelpDesk") and _on(db, u, "rajiPayHelp")): raise HTTPException(404, "Not found")
    return summary(db, u)

@router.get("/me/pay/bank-transfer")
def bank_transfer(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u, "payBankTransfer"): raise HTTPException(404, "Not found")
    from .pay_config import account
    from .pay_direct import _kv
    from .security import audit
    d = _kv(db, "direct"); n = account(d)
    if not n or not d.get("ifsc"): raise HTTPException(404, "Not set")
    audit(db, u.handle, "pay.bank_details_seen", "bank transfer details shown"); db.commit()      # every look is logged, never the number
    return {"payee": d.get("payee") or "", "accountNo": n, "ifsc": d["ifsc"], "bank": d.get("bank") or "",
            "note": "Write your order number in the transfer note. Finance marks it paid when the bank statement shows it."}


# ---------------------------------------------------------------- an order's status history (pay_orders.history, append-only)
@router.get("/me/orders/{oid}/history")
def my_history(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u, "payHelpDesk"): raise HTTPException(404, "Not found")
    o = db.get(M.Order, oid)
    if not o or o.user_id != u.id: raise HTTPException(404, "Not found")      # only your own, checked on the server
    from .pay_orders import history
    return {"orderId": oid, "status": o.status, "steps": [{k: v for k, v in x.items() if k != "unexpected"} for x in history(db, oid)]}

@router.get("/admin/money/orders/{oid}/history")
def staff_history(oid: str, a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    from .pay_orders import history
    o = db.get(M.Order, oid)
    if not o: raise HTTPException(404, "Not found")
    return {"orderId": oid, "status": o.status, "steps": history(db, oid)}

@router.get("/admin/money/order-history/unexpected")
def unexpected(a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    """Daily control check: status moves outside the allowed ones (pay_orders.ALLOWED), newest first."""
    from .pay_orders import HIST
    out = [{"orderId": r.key, **x} for r in db.scalars(select(M.KV).where(M.KV.ns == HIST).limit(20000)) for x in (r.value or {}).get("steps", []) if x.get("unexpected")]
    return {"items": sorted(out, key=lambda x: -x["at"])[:500]}
