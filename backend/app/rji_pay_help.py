"""RAJI help with payments (owner yes 21 Dec via vibeloop1: "RAJI 1.0 control" of money parts). features.rajiPayHelp OFF.
RAJI only wraps vibeloop5's own endpoints (pay_direct, routes_my_orders), so every money rule stays theirs (payDirectUpi etc.).
RAJI reads your order, and cancels, records a UPI reference or reports a problem ONLY after you confirm, and the reference only
when you typed it. RAJI never pays, never says an order is paid, never sees a PIN, card or key, and never decides for staff."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from . import models as M
from .security import current_user
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm

BASE["features"].setdefault("rajiPayHelp", False); META["rajiPayHelp"] = ("core", "vibeloop10", "high", ["rji"])
router = APIRouter(tags=["rji"])
STATE = {"pending": "waiting for the payment check", "paid": "confirmed by our payment check", "failed": "not completed",
         "refunded": "refunded", "cancelled": "cancelled", "expired": "expired (no payment came)"}


def _on(db: Session, u: M.User) -> None:
    from .realtime import feature
    from .rji_ai import on_for
    if not on_for(db, u) or feature(db, u, "rajiPayHelp") is not True: raise HTTPException(404, "Not available")


def _sure(ok: bool) -> None:
    if ok is not True: raise HTTPException(409, "Please confirm first. RAJI does this only after you say yes.")


@router.get("/rji/pay/order/{oid}")
def order(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .routes_my_orders import my_order
    o = my_order(oid, u, db); st = o.get("status")
    return {"order": o, "say": f"Order {oid}: {STATE.get(st, st)}.", "raji": "reads only"}


class CancelIn(BaseModel): confirm: bool = False; why: str = Field("I changed my mind", min_length=3, max_length=200)
class UtrIn(BaseModel): confirm: bool = False; typed: bool = False; utr: str = Field(min_length=12, max_length=12, pattern=r"^\d{12}$")
class ProblemIn(BaseModel): confirm: bool = False; orderId: str = Field(min_length=3, max_length=40); what: str; text: str = Field(min_length=5, max_length=500)


@router.post("/rji/pay/order/{oid}/cancel")
def cancel(oid: str, b: CancelIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); _sure(b.confirm)
    from .pay_direct import VoidIn, cancel_mine
    return {"result": cancel_mine(oid, VoidIn(why=b.why), u, db), "say": "Cancel asked. Your order page shows what happened."}


@router.post("/rji/pay/order/{oid}/utr")
def utr(oid: str, b: UtrIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); _sure(b.confirm)
    if b.typed is not True: raise HTTPException(422, "Please type the 12-digit UPI reference yourself.")
    from .pay_direct import UtrIn as V5, give_utr
    return {"result": give_utr(oid, V5(utr=b.utr), u, db), "say": "Reference sent for checking. A person checks it; this does not mean it is paid."}


@router.post("/rji/pay/problem")
def problem(b: ProblemIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); _sure(b.confirm)
    from .pay_direct import ProblemIn as V5, tell_problem
    return {"result": tell_problem(V5(orderId=b.orderId, what=b.what, text=b.text), u, db), "say": "Your problem is with our team. They will answer on the order."}


@router.get("/admin/rji/pay-summary")
def summary(db: Session = Depends(get_db), staff: M.User = Depends(perm("finance.read"))):
    from .realtime import feature
    if not feature(db, staff, "rajiPayHelp"): raise HTTPException(404, "Not available")
    from .pay_direct import checks, problems
    w = checks("waiting", staff, db)["items"]; p = problems("open", staff, db)["items"]
    return {"utrWaiting": len(w), "problemsOpen": len(p), "say": f"{len(w)} UPI references wait for a person; {len(p)} payment problems are open. Decisions stay with staff.", "readOnly": True}
