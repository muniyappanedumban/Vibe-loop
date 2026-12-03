"""Four small stops for money (R67 "micro switches"), next to the big ones (payments, plans, coupons, gateways). Nothing is paused until finance says so.

  purchases       nothing new can be ordered (renewals go on)
  renewals        a plan can't be renewed now
  refundRequests  no new refund requests in the app; what was asked is still decided, and finance can always refund
  receipts        receipts and invoices can't be opened; the list stays

A payment page somebody already has open is at the gateway and can still be paid. 409, not 503: released apps take a 503 for maintenance.

  GET /admin/money/pauses · PUT /admin/money/pauses {what, paused, reason}"""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import audit
from .perms import perm

router = APIRouter()
FIN = perm("finance")
SAYS = {"purchases": "New purchases are paused right now. Nothing was charged. Please try again later.",
        "renewals": "Renewals are paused right now. Nothing was charged. Please try again later.",
        "refundRequests": "Refund requests are paused right now. Please write to support if it can't wait.",
        "receipts": "Receipts can't be opened right now. Please try again later."}


def paused(db: Session) -> dict:
    r = db.get(M.KV, ("money", "pauses")); return (r.value if r else None) or {}

def check(db: Session, what: str):
    if what in paused(db): raise HTTPException(409, SAYS[what])

def check_order(db: Session, note: str | None): check(db, "renewals" if (note or "").startswith("renewal:") else "purchases")


class PauseIn(BaseModel):
    what: Literal["purchases", "renewals", "refundRequests", "receipts"]; paused: bool; reason: str = Field(min_length=5, max_length=300)

@router.get("/admin/money/pauses")
def get_pauses(a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    p = paused(db); return [{"what": k, "paused": k in p, **p.get(k, {})} for k in SAYS]

@router.put("/admin/money/pauses")
def put_pause(b: PauseIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    r = kv_lock(db, "money", "pauses"); v = dict(r.value or {})
    if b.paused: v[b.what] = {"by": a.handle, "at": M.now_ms(), "reason": b.reason.strip()}
    else: v.pop(b.what, None)
    r.value = v; audit(db, a.handle, "money.pause" if b.paused else "money.unpause", f"{b.what}: {b.reason.strip()}"[:300]); db.commit()
    return get_pauses(a, db)
