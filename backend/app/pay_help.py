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


def _on(db: Session, u: M.User, k: str) -> bool:
    from .realtime import feature
    return feature(db, u, k) is True

def summary(db: Session, u: M.User) -> dict:
    """Only the person's own records; plain words; no references, cards, banks or keys."""
    from . import pay_words as W
    from .refund_requests import rj
    os = db.scalars(select(M.Order).where(M.Order.user_id == u.id, M.Order.test_mode.is_(False)).order_by(M.Order.at.desc()).limit(15)).all()
    back = W.given(db, [o.id for o in os if o.status == "paid"]); said = {o.id: W.of(db, o, back) for o in os}
    orders = [{"id": o.id, "kind": o.kind, "amount": o.amount, "status": o.status, "at": o.at, "why": said[o.id]["say"], "phase": said[o.id]["phase"], "back": said[o.id]["back"]} for o in os]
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
    from . import pay_words as W
    t = W.of(db, o); return {"orderId": oid, "status": o.status, "steps": history(db, oid), "payer": {"title": t["title"], "say": t["say"]}}      # payer: what this person reads about it now

@router.get("/admin/money/order-history/unexpected")
def unexpected(a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    """Daily control check: status moves outside the allowed ones (pay_orders.ALLOWED), newest first."""
    from .pay_orders import odd_moves
    return {"items": odd_moves(db)}


# ---------------------------------------------------------------- daily control checks (owner spec §14), features.payDailyChecks OFF
BASE["features"].setdefault("payDailyChecks", False); META.setdefault("payDailyChecks", ("money", "vibeloop5", "money", []))

@router.get("/admin/money/daily-checks")
def daily_checks(a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    """One page of what needs a person today. Reads only; each row says where it is worked. Counts, never card or bank data."""
    from .realtime import feature
    if feature(db, None, "payDailyChecks") is not True: raise HTTPException(404, "Not found")
    from sqlalchemy import BigInteger, cast, func
    from . import journal as J, ledger as L, pay_orders as PO
    from .models_recon import Refund as RF
    now = M.now_ms(); DAY = 86_400_000; out = []
    def row(key, n, where, detail=""): out.append({"check": key, "count": int(n or 0), "ok": not n, "where": where, "detail": detail})
    issues = J.integrity_issues(db)
    row("unbalanced_journals", sum(1 for i in issues if i.get("kind") == "journal_unbalanced"), "Journal → integrity")
    row("journal_other_issues", sum(1 for i in issues if i.get("kind") != "journal_unbalanced"), "Journal → integrity")
    row("duplicate_postings", db.scalar(select(func.count()).select_from(select(L.LedgerEntry.order_id, L.LedgerEntry.kind, L.LedgerEntry.account).where(L.LedgerEntry.order_id.is_not(None), L.LedgerEntry.kind != "refund").group_by(L.LedgerEntry.order_id, L.LedgerEntry.kind, L.LedgerEntry.account, L.LedgerEntry.creator_id).having(func.count() > 1).subquery())), "Ledger")
    neg = db.scalar(select(func.count()).select_from(select(L.LedgerEntry.creator_id).where(L.LedgerEntry.account == "creator").group_by(L.LedgerEntry.creator_id).having(func.sum(L.LedgerEntry.net) < 0).subquery()))
    row("negative_balances", neg, "Ledger → creators")
    row("stale_pending_payments", db.scalar(select(func.count()).select_from(M.Order).where(M.Order.status.in_(("created", "creating", "unknown")), M.Order.at < now - DAY)), "Reconciliation")
    row("overdue_refunds", db.scalar(select(func.count()).select_from(RF).where(RF.status.in_(("requested", "processing")), RF.at < now - 5 * DAY)), "Refunds")
    left = lambda ns, state, days: db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == ns, M.KV.value["state"].as_string() == state, cast(M.KV.value["at"].as_string(), BigInteger) < now - days * DAY))      # counted by the database: a list cut off at 5,000 rows would miss the newest
    row("unmatched_upi_over_a_day", left("utr_check", "waiting", 1), "UTRs to check")
    al = db.get(M.KV, ("utr_alerts", "v")); row("statement_alerts_24h", sum(1 for x in ((al.value or {}).get("items", []) if al else []) if x.get("at", 0) > now - DAY), "UTR statement alerts")
    row("unexpected_status_moves_24h", len(PO.odd_moves(db, now - DAY, 5000)), "Order history")
    row("payment_tickets_over_2_days", left("pay_problem", "open", 2), "Problems with payments")
    from .routes_money import AFTER
    from .models_recon import Refund
    owed = dict(db.execute(select(M.KV.key, M.KV.value["amount"].as_integer()).where(M.KV.ns == AFTER)).all()); back = dict(db.execute(select(Refund.order_id, func.sum(Refund.amount)).where(Refund.status == "processed", Refund.order_id.in_(select(M.KV.key).where(M.KV.ns == AFTER))).group_by(Refund.order_id)).all())
    row("money_after_cancel", sum(1 for k, n in owed.items() if int(back.get(k) or 0) < n), "Refunds: money of cancelled payments, to give back")
    row("settlements_not_booked", db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == "settle_wait")), "Ledger → payouts of the payment companies")
    from .pay_more import coming
    late = coming(db)["late"] or 0; row("bank_payouts_late", 1 if late >= 100 else 0, "Finance Centre → Money on its way to the bank", f"₹{late / 100:,.2f}" if late >= 100 else "")
    row("payout_exceptions", db.scalar(select(func.count()).select_from(M.Payout).where(M.Payout.status.in_(("failed", "reversed", "unclear")))), "Payouts")
    row("audit_log_gap_24h", 0 if db.scalar(select(func.count()).select_from(M.Audit).where(M.Audit.at > now - DAY)) else 1, "Action log", "no action written in 24 h")
    return {"at": now, "items": out, "allOk": all(x["ok"] for x in out)}
