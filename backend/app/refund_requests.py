"""EM-17-114/115 · Refund requests from the person who paid, and their status.

A request is a case, not a refund: it lands in the finance queue as a ticket (category "refund", target = the order) and
nothing moves until finance approves it. Approving goes through the existing refund path (POST /admin/money/refunds
logic: refundable amount, maker-checker above the limit, provider refund, ledger reversal, notice). Rejecting needs a
reason the person sees.

  POST /me/refund-requests {orderId, reason, note}   eligible: your paid order, inside the window, not fully refunded,
                                                      no other open request for it
  GET  /me/refund-requests                            yours: status, amount, provider refund id once processed
  GET  /admin/money/refund-requests?status=open       finance
  POST /admin/money/refund-requests/{id}/approve {amount?} · /reject {reason}
Window: KV money/refundRequests.windowDays (default 7 days after payment)."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from . import models_recon as R
from .security import audit, current_user
from .perms import perm

router = APIRouter()
from . import money_pauses as _MP  # noqa: E402
router.include_router(_MP.router)
FIN = perm("finance")
REASONS = ("not_received", "duplicate_charge", "not_as_described", "accidental", "cancelled_service", "other")
DEFAULTS = {"windowDays": 7}
DAY = 86_400_000


def settings(db: Session) -> dict:
    r = db.get(M.KV, ("money", "refundRequests")); return {**DEFAULTS, **((r.value if r else None) or {})}

def _refund_of(t: M.Ticket) -> str | None:
    return next((h["refundId"] for h in reversed(t.history or []) if h.get("refundId")), None)

def rj(db: Session, t: M.Ticket, staff: bool = False) -> dict:
    o = db.get(M.Order, t.target_id); rid = _refund_of(t); r = db.get(R.Refund, rid) if rid else None
    if r and r.status == "failed":      # one that was done again is told as the later one; one written down by mistake was none
        from .routes_recon import over
        done = over(db, [r.order_id])
        while r and r.status == "failed" and r.id in done: r = db.get(R.Refund, done[r.id])
    state = {"open": "requested", "actioned": "approved", "closed": "rejected"}.get(t.status, t.status)
    if r: state = {"requested": "approved", "processing": "approved", "processed": "refunded", "failed": "failed"}.get(r.status, r.status)
    d = {"id": t.id, "ticket": t.code, "orderId": t.target_id, "orderAmount": o.amount if o else None, "orderKind": o.kind if o else None,
         "reason": (t.details or "").split("\n", 1)[0], "status": state, "refund": {"id": r.id, "amount": r.amount, "status": r.status, "providerRef": r.provider_ref} if r else None, "credits": bool(o) and o.provider == "credits",
         "message": next((h.get("public") for h in reversed(t.history or []) if h.get("public")), None), "at": t.at}
    if staff: d["note"] = (t.details or "").split("\n", 1)[1] if "\n" in (t.details or "") else ""; d["userId"] = t.reporter_id
    return d

class ReqIn(BaseModel):
    orderId: str = Field(max_length=40); reason: Literal[REASONS]; note: str = Field(default="", max_length=1000)  # type: ignore[valid-type]

@router.post("/me/refund-requests")
def create(b: ReqIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .ratelimit import enforce_write, client_ip
    from .routes_recon import refunded_sum
    from .routes_speakup import new_code
    enforce_write("report", u.id, client_ip(req))
    from .pay_orders import locked
    o = locked(db, b.orderId)      # two requests at once: the second waits, then finds the first one's ticket
    if not o or o.user_id != u.id: raise HTTPException(404, "Order not found")
    if o.status != "paid": raise HTTPException(409, "Only paid orders can be refunded")
    _MP.check(db, "refundRequests")
    w = settings(db)["windowDays"]
    if (o.paid_at or o.at) < M.now_ms() - w * DAY: raise HTTPException(409, f"Refund requests are accepted within {w} days of payment — contact support")
    if refunded_sum(db, o.id, ("requested", "processing", "processed")) >= o.amount: raise HTTPException(409, "This order is already refunded")
    if db.scalar(select(M.Ticket.id).where(M.Ticket.category == "refund", M.Ticket.target_id == o.id, M.Ticket.status == "open")):
        raise HTTPException(409, "You already asked for a refund on this order")
    now = M.now_ms()
    t = M.Ticket(code=new_code(db), reporter_id=u.id, category="refund", target_type="order", target_id=o.id, details=f"{b.reason}\n{b.note.strip()}",
                 evidence=[], priority="high", status="open", at=now, updated_at=now,
                 history=[{"at": now, "status": "open", "public": "We got your refund request. Finance reviews it, usually within 3 working days."}])
    db.add(t); db.flush(); audit(db, u.handle, "refund_request.create", f"{t.code} order {o.id} {b.reason}")
    from .rji_auto import on_ticket; on_ticket(db, o, t.code); db.commit()
    return rj(db, t)

def open_for(db: Session, o: M.Order, why: str) -> M.Ticket | None:
    """What was paid for won't happen: the buyer's request is made for them, whatever the window. The caller commits. Finance still decides and pays it back."""
    from .routes_speakup import new_code
    if o.status != "paid" or db.scalar(select(M.Ticket.id).where(M.Ticket.category == "refund", M.Ticket.target_id == o.id, M.Ticket.status.in_(("open", "actioned")))): return None
    now = M.now_ms()
    t = M.Ticket(code=new_code(db), reporter_id=o.user_id, category="refund", target_type="order", target_id=o.id, details=f"cancelled_service\n{why}"[:1000], evidence=[], priority="high",
                 status="open", at=now, updated_at=now, history=[{"at": now, "status": "open", "public": "We asked for your money back for you. Finance reviews it, usually within 3 working days."}])
    db.add(t); db.flush(); audit(db, "system", "refund_request.create", f"{t.code} order {o.id}"); return t

@router.get("/me/refund-requests")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return [rj(db, t) for t in db.scalars(select(M.Ticket).where(M.Ticket.reporter_id == u.id, M.Ticket.category == "refund").order_by(M.Ticket.at.desc()).limit(100))]

@router.get("/admin/money/refund-requests")
def queue(status: Literal["open", "actioned", "closed", "all"] = "open", a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    q = select(M.Ticket).where(M.Ticket.category == "refund").order_by(M.Ticket.at.asc() if status == "open" else M.Ticket.at.desc()).limit(500)
    if status != "all": q = q.where(M.Ticket.status == status)
    w = waiting(db); rows = db.scalars(q).all()
    keep = [*db.scalars(select(M.Order).where(M.Order.id.in_({t.target_id for t in rows}))), *db.scalars(select(R.Refund).where(R.Refund.id.in_({_refund_of(t) for t in rows} - {None})))]      # noqa: F841  held, so rj() finds them without asking
    return [{**rj(db, t, True), "waiting": t.status == "open" and t.id in w} for t in rows]

def _case(db: Session, tid: str) -> M.Ticket:
    t = db.get(M.Ticket, tid, with_for_update=True, populate_existing=True)
    if not t or t.category != "refund": raise HTTPException(404, "Request not found")
    if t.status != "open": raise HTTPException(409, "Already decided")
    return t

def _made(db: Session, t: M.Ticket) -> R.Refund | None:
    """The refund this case already led to. 409 while a second person still has to approve one. The reason names the case."""
    from . import makerchecker as MC
    why = f"user request {t.code}:"
    if db.scalar(select(MC.ApprovalRequest.id).where(MC.ApprovalRequest.target == "refund.create", MC.ApprovalRequest.status.in_(("pending", "executing", "unclear")),
                                                    MC.ApprovalRequest.summary.contains(why, autoescape=True)).limit(1)): raise HTTPException(409, "A refund for this request is waiting in Approvals")
    return db.scalar(select(R.Refund).where(R.Refund.order_id == t.target_id, R.Refund.status != "failed", R.Refund.reason.startswith(why, autoescape=True)).limit(1))

def waiting(db: Session) -> set[str]:
    """Requests whose refund waits for a second person."""
    from . import makerchecker as MC
    MC.expire_old(db)
    return {p.get("ticket") for p in db.scalars(select(MC.ApprovalRequest.payload).where(MC.ApprovalRequest.target == "refund.create", MC.ApprovalRequest.status == "pending"))} - {None}

def case_for(db: Session, o: M.Order, tid: str) -> M.Ticket:
    """Called by create_refund with the order locked (order first, then the request: the same order everywhere)."""
    t = _case(db, tid)
    if t.target_id != o.id: raise HTTPException(400, "That request is about another order")
    if tid in waiting(db): raise HTTPException(409, "A refund for this request is already waiting for a second person")
    return t

def open_case(db: Session, o: M.Order) -> M.Ticket | None:
    return db.scalar(select(M.Ticket).where(M.Ticket.category == "refund", M.Ticket.target_id == o.id, M.Ticket.status == "open").with_for_update())

def close(db: Session, t: M.Ticket, r: R.Refund, by: str):
    """In the same commit as the refund itself."""
    now = M.now_ms(); t.status, t.updated_at = "actioned", now
    t.history = [*(t.history or []), {"at": now, "by": by, "status": "actioned", "refundId": r.id, "public": f"Approved: ₹{r.amount / 100:g} will be returned to your original payment method."}]
    db.add(M.Notice(user_id=t.reporter_id, kind="payment", title="Refund approved", body=f"₹{r.amount / 100:g} will be returned to you.", route="Payments"))
    audit(db, by, "refund_request.approve", f"{t.code} refund {r.id}")

def again(db: Session, r: R.Refund, by: str) -> None:
    """The refund that closed a request was written down by mistake: the request is open again, and the person is told. In the same commit."""
    t = next((t for t in db.scalars(select(M.Ticket).where(M.Ticket.category == "refund", M.Ticket.target_id == r.order_id, M.Ticket.status == "actioned").with_for_update()) if _refund_of(t) == r.id), None)
    if not t: return
    now = M.now_ms(); t.status, t.updated_at = "open", now
    t.history = [*(t.history or []), {"at": now, "by": by, "status": "open", "public": "The refund was written down by mistake and was not sent. Our team looks at your request again."}]
    db.add(M.Notice(user_id=t.reporter_id, kind="payment", title="Your refund request is open again", body=f"₹{r.amount / 100:g} was approved by mistake and was not sent. Our team looks at your request again.", route="Payments"))

class ApproveIn(BaseModel): amount: int | None = Field(default=None, gt=0); line: str | None = Field(default=None, max_length=120)

@router.post("/admin/money/refund-requests/{tid}/approve")
def approve(tid: str, b: ApproveIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    from fastapi.responses import JSONResponse
    from .routes_recon import create_refund, RefundIn
    t = db.get(M.Ticket, tid)
    if not t or t.category != "refund": raise HTTPException(404, "Request not found")
    if t.status != "open": raise HTTPException(409, "Already decided")
    if old := _made(db, t):   # a refund from before requests closed with theirs: the case is closed with that one, never a second one
        t = _case(db, tid); close(db, t, old, a.handle); db.commit(); return rj(db, t, True)
    reason = (t.details or "").split("\n", 1)[0]
    res = create_refund(RefundIn(orderId=t.target_id, amount=b.amount, line=b.line, reason=f"user request {t.code}: {reason}"[:200], ticket=tid), a, db)
    if isinstance(res, JSONResponse): return res  # needs a second finance admin (maker-checker); their yes makes the refund and closes the request
    return rj(db, db.get(M.Ticket, tid, populate_existing=True), True)

class RejectIn(BaseModel): reason: str = Field(min_length=5, max_length=300)

@router.post("/admin/money/refund-requests/{tid}/reject")
def reject(tid: str, b: RejectIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    t = _case(db, tid); now = M.now_ms()
    if _made(db, t): raise HTTPException(409, "This request already has a refund. Approve it to close the case")
    t.status, t.updated_at = "closed", now
    t.history = [*(t.history or []), {"at": now, "by": a.handle, "status": "closed", "public": f"Not approved: {b.reason.strip()}"}]
    db.add(M.Notice(user_id=t.reporter_id, kind="payment", title="Refund request not approved", body=b.reason.strip(), route="Payments"))
    audit(db, a.handle, "refund_request.reject", f"{t.code} {b.reason}"[:300]); db.commit(); return rj(db, t, True)

@router.put("/admin/money/refund-requests/settings")
def put_settings(b: dict, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    w = b.get("windowDays")
    if isinstance(w, bool) or not isinstance(w, int) or not 1 <= w <= 180: raise HTTPException(400, "windowDays: 1–180")
    db.merge(M.KV(ns="money", key="refundRequests", value={"windowDays": w})); audit(db, a.handle, "refund_request.settings", str(w)); db.commit(); return settings(db)
