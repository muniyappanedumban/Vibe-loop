"""A real test of our own UPI ID (owner, 27 Dec): one rupee through the same steps as every payment to it, before people can pay there.
A normal payment (pay_direct: provider "upi_direct") of the kind "upi_test": the QR code with the amount, the UTR, a person of finance confirms, then it can go back on the Refunds page.
It works while the switches for paying are still off, only for finance, and opens nothing. The server's own lock and "Stop all payments" hold here too.
The money is real, so the books show it: in the bank, and owed back to whoever paid ("to_give_back"), never as income and without GST. Everywhere else the payment is marked as a test (test_mode), so no figure of sales counts it.

  GET  /admin/money/upi-test         finance.read: my newest test and where it stands
  POST /admin/money/upi-test         {upiId?: id in the list}   finance write: a new one of 1 rupee, or the one that is open
  POST /admin/money/upi-test/utr     {utr}   the number my UPI app shows; also of a payment I made before this test
What finance does with it is the ordinary check: POST /admin/money/utr-checks/{oid}."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, pay_direct as PD
from .db import get_db
from .kvutil import kv_lock
from .perms import perm
from .security import audit

router = APIRouter(tags=["money"]); KIND, AMOUNT = "upi_test", 100

def _mine(db: Session, u: M.User) -> M.Order | None:
    return db.scalar(select(M.Order).where(M.Order.user_id == u.id, M.Order.kind == KIND, M.Order.status != "voided").order_by(M.Order.at.desc()).limit(1))

def view(db: Session, u: M.User) -> dict:
    from . import routes_recon as RC
    from .first_release import no_payments
    o = _mine(db, u); out = {"amount": AMOUNT, "can": bool(PD._kv(db, "direct").get("upiId")) and not PD.stopped(db) and not no_payments(), "locked": no_payments(), "stopped": PD.stopped(db), "test": None}
    if not o: return out
    r = db.get(M.KV, (PD.NS, o.id)); v = (r.value if r else None) or {}; x = PD.intent(db, o) if o.status == "created" and v.get("state") != "waiting" else None
    done, coming = RC.refunded_sum(db, o.id), RC.refunded_sum(db, o.id, ("requested", "processing"))
    return {**out, "test": {"orderId": o.id, "amount": o.amount, "at": o.at, "status": o.status, "utr": v.get("utr"), "check": v.get("state"), "paidAt": o.paid_at, "back": done, "coming": coming,
                            **({"upiId": x["upiId"], "payee": x["payee"], "until": x["until"], "picture": PD.picture(x["qr"])} if x else {})}}

@router.get("/admin/money/upi-test")
def read(a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)): return view(db, a)

class StartIn(BaseModel): upiId: str | None = Field(None, max_length=20)

@router.post("/admin/money/upi-test")
def begin(b: StartIn, a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    from .first_release import payments_closed
    from .pay_accounts import active, show
    payments_closed()
    if PD.stopped(db): raise HTTPException(409, "All payments are stopped. Allow them again first")
    from .money_settled import may_begin; may_begin(db, a.id)      # the one who pays the rupee is the staff member: nothing begins for an account that is leaving
    ids = active(db); x = next((i for i in ids if i["id"] == b.upiId), None) if b.upiId else ids[0] if ids else None
    if not x: raise HTTPException(409, "Add your UPI ID first" if not b.upiId else "This UPI ID is off or not in the list any more")
    kv_lock(db, "upi_test", a.id)      # two taps: one payment
    o = _mine(db, a); sent = PD.sent((r.value if (r := db.get(M.KV, (PD.NS, o.id))) else None)) if o else []
    if not o or o.status != "created":
        o = M.Order(user_id=a.id, kind=KIND, ref_id="own", creator_id=None, amount=AMOUNT, currency="INR", provider=PD.PROVIDER, test_mode=True, note="test of our own UPI ID", status="created"); db.add(o); db.flush(); sent = []
        audit(db, a.handle, "pay.upi_test", f"{o.id} {AMOUNT} to {x['upiId']}")
    if not sent: show(db, o.id, x)
    db.commit(); return view(db, a)

@router.post("/admin/money/upi-test/utr")
def utr(b: PD.UtrIn, a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    o = _mine(db, a)
    if not o: raise HTTPException(404, "Start the test first")
    PD.give_utr(o.id, b, a, db); return view(db, a)

# ---------------------------------------------------------------- the books (called by routes_money.mark_paid and ledger.record_refund, with the order's lock)
def on_paid(db: Session, o: M.Order) -> None:
    from .journal import post, till
    post(db, "own_upi_test", [(till(o), None, o.amount), ("to_give_back", None, -o.amount)], idem=f"upitest:{o.id}", ref=o.id, memo=f"TEST of our own UPI ID, real money, to give back: {o.id}", currency=o.currency)
    row = kv_lock(db, "money", "goLive", {}); row.value = {**(row.value or {}), "trial": {"gateway": "upi", "reference": o.id, "amount": o.amount, "ok": True, "note": "found in the bank", "by": "finance", "at": M.now_ms()}}      # "one small real payment" is done: a person found it in the bank

def returned(db: Session, o: M.Order, refund_id: str, amount: int) -> None:
    from .journal import post, till
    post(db, "own_upi_test_back", [("to_give_back", None, amount), (till(o), None, -amount)], idem=f"refund:{refund_id}", ref=refund_id, memo=f"back of the TEST {o.id}", currency=o.currency)
