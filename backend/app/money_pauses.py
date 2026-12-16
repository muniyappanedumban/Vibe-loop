"""Four small stops for money (R67 "micro switches"), next to the big ones (payments, plans, coupons, gateways). Nothing is paused until finance says so.

  purchases       nothing new can be ordered, ad wallet top-ups included (renewals go on)
  renewals        a plan can't be renewed now
  refundRequests  no new refund requests in the app; what was asked is still decided, and finance can always refund
  receipts        receipts and invoices can't be opened; the list stays

A payment that was already started can still be finished: its page is at the gateway. 409, not 503: released apps take a 503 for maintenance.

  GET /admin/money/pauses · PUT /admin/money/pauses {what, paused, reason}"""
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
# R193 owner spec §13: one stop per kind of payment. It stops NEW payments of that kind only: what was already paid keeps its
# receipt / tax invoice and stays downloadable (a paid sale without its invoice would break GST rules).
KINDS = ("subscription", "membership", "product", "shop", "tip", "gift", "ad_topup", "coaching", "service", "ticket", "shop_order", "shop_fee", "shop_wallet", "shop_banner", "lift_fee", "booking")
for _k in KINDS: SAYS[f"buy.{_k}"] = "This kind of payment is paused right now. Nothing was charged. Please try again later."


def paused(db: Session) -> dict:
    r = db.get(M.KV, ("money", "pauses")); return (r.value if r else None) or {}

def check(db: Session, what: str):
    if what in paused(db): raise HTTPException(409, SAYS[what])

def check_order(db: Session, kind: str, note: str | None):
    """The kind as well: the note of a tip is typed by the person."""
    check(db, "renewals" if kind == "subscription" and (note or "").startswith("renewal:") else "purchases")
    if kind in KINDS: check(db, f"buy.{kind}")


class PauseIn(BaseModel):
    what: str = Field(pattern=r"^(purchases|renewals|refundRequests|receipts|buy\.(" + "|".join(KINDS) + r"))$"); paused: bool; reason: str = Field(min_length=5, max_length=300)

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


# ---------- currency (owner row 557 and 12 Dec #3: India only, rupees only) ----------
# There is no second currency to switch on: every order is INR, integer paise. Admin sees the rule; create_order asks check_currency.
def check_currency(db: Session, currency: str | None):
    if (currency or "").upper() != "INR": raise HTTPException(400, "LoopVib takes payments in Indian Rupees (INR) only")

@router.get("/admin/money/currencies")
def get_currencies(a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    return {"indiaOnly": True, "taken": ["INR"], "country": "IN"}
