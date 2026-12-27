"""Thank-you to the delivery person (owner 19 Dec, food and shop compared with the food apps; shopDriverTips, OFF).
The food apps let a buyer tip the rider. Payments stay hidden, so like shopHomeTips and liftTips the buyer only NOTES a tip they gave
by hand or UPI, once per delivered job; the delivery person is told and sees their week. LoopVib takes no money and moves none.
Kept in KV "drivertip" under <buyer>:<driver>:<job>; it goes when either leaves (erase_extra BY_PERSON)."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from . import shop_base as B
from .db import get_db
from .models_shop_drivers import ShopJob
from .ratelimit import write_limit
from .security import current_user

KEY, NS, WEEK = "shopDriverTips", "drivertip", 7 * 86_400_000
router = APIRouter(tags=["shop"])


class TipIn(BaseModel): amount: int = Field(ge=100, le=200_000)      # paise; it must be one of the admin's choices (shop_times tip1..tip4)


def _job(db: Session, u: M.User, ref: str) -> ShopJob:
    j = db.get(ShopJob, ref) or db.scalar(select(ShopJob).where(ShopJob.order_ref == ref))      # the job, or the order part it carries (what the buyer's track page knows)
    if j is None or j.buyer_id != u.id or not j.driver_id: raise HTTPException(404, "Not found")
    return j

def choices(db: Session, j: ShopJob) -> list[int]:
    """The admin's amounts in rupees, the closest setting to the store winning (All times in one place)."""
    from .models_shop import ShopStore
    st = db.get(ShopStore, j.store_id) if j.store_id else None
    return sorted({int(v) for k in ("tip1", "tip2", "tip3", "tip4") if (v := B.rule(db, k, st)) and v > 0})


@router.get("/shop/jobs/{jid}/tip")
def ask(jid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    B.need(db, u, KEY); j = _job(db, u, jid); return {"choices": choices(db, j), "done": db.get(M.KV, (NS, f"{u.id}:{j.driver_id}:{j.id}")) is not None}


@router.post("/shop/jobs/{jid}/tip")
def tip(jid: str, b: TipIn, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    B.need(db, u, KEY); j = _job(db, u, jid)
    if j.state != "delivered": raise HTTPException(409, "You can say thank-you once the order has come")
    if b.amount % 100 or b.amount // 100 not in choices(db, j): raise HTTPException(422, "Choose one of the amounts shown")
    k = f"{u.id}:{j.driver_id}:{j.id}"
    if db.get(M.KV, (NS, k)): raise HTTPException(409, "You already said thank-you for this order")
    db.add(M.KV(ns=NS, key=k, value={"amount": b.amount, "at": M.now_ms()}))
    db.add(M.Notice(user_id=j.driver_id, kind="orders", title="A thank-you", body=f"A buyer said they gave you ₹{b.amount / 100:g}", route="DriverWork", params={"id": j.id}))
    db.commit(); return {"ok": True, "amount": b.amount}


@router.get("/shop/drivers/me/tips")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    B.need(db, u, KEY); since = M.now_ms() - WEEK
    rows = [r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like(f"%:{u.id}:%")).limit(500)) if isinstance(r.value, dict) and r.value.get("at", 0) >= since]
    return {"week_paise": sum(int(v.get("amount") or 0) for v in rows), "count": len(rows)}
