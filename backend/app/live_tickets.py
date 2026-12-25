"""L1659 / L1497: tickets for a scheduled live. The host sets a price while it is still scheduled; a viewer buys through the normal
order flow (kind "ticket", the gateway's test mode until live payments are approved); a paid order makes them a holder; joining a
ticketed live needs a ticket (the host and guests never do). A live with sold tickets can't be cancelled until they are refunded.
Switch: features.liveTickets (money, OFF; needs money and scheduledLive). State: kv ns "live_ticket" key = live id."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models as M
from .config_resolver import BASE
from .db import get_db
from .kvutil import kv_lock
from .security import audit, current_user

router = APIRouter(tags=["live"])
NS = "live_ticket"
BASE["features"].setdefault("liveTickets", False)


def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "liveTickets"): raise HTTPException(404, "Not available")


def ticket(db: Session, lid: str) -> dict | None:
    r = db.get(M.KV, (NS, lid)); v = (r.value if r else None) or {}
    return v if v.get("price") else None


def holds(t: dict | None, uid: str) -> bool: return bool(t) and uid in (t.get("holders") or [])


def need_ticket(db: Session, v: M.LiveEvent, u: M.User, guests: list) -> None:
    """Called when someone joins: a ticketed live lets in the host, its guests and ticket holders."""
    t = ticket(db, v.id)
    if t and u.id != v.author_id and u.id not in guests and not holds(t, u.id):
        raise HTTPException(402, "This live needs a ticket")


def sold(db: Session, lid: str) -> int: return len((ticket(db, lid) or {}).get("holders") or [])


class PriceIn(BaseModel):
    price: int = Field(ge=0, le=10_000_000)      # paise; 0 takes the ticket off


@router.put("/live/{lid}/ticket")
def set_price(lid: str, b: PriceIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    v = db.get(M.LiveEvent, lid)
    if not v or v.author_id != u.id: raise HTTPException(404, "Live not found")
    if v.status != "scheduled": raise HTTPException(409, "Tickets are set before the live starts")
    if 0 < b.price < 100: raise HTTPException(422, "A ticket is at least ₹1")
    r = kv_lock(db, NS, lid, {})
    t = dict(r.value or {})
    if t.get("holders"): raise HTTPException(409, "Tickets are already sold: the price can't change")
    r.value = {**t, "price": b.price, "holders": []} if b.price else {}
    audit(db, u.handle, "live.ticket", f"{lid} {b.price}"); db.commit()
    return {"liveId": lid, "price": b.price}


@router.get("/live/{lid}/ticket")
def get_ticket(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    v = db.get(M.LiveEvent, lid)
    if not v: raise HTTPException(404, "Live not found")
    from .routes_live import _may_watch
    _may_watch(db, v, u)      # a blocked, missing, suspended or leaving host: as if there were no live (leaving sweep)
    t = ticket(db, lid)
    return {"liveId": lid, "price": t["price"] if t else 0, "mine": holds(t, u.id)}


class BuyIn(BaseModel):
    provider: str = Field(default="razorpay", pattern="^(razorpay|cashfree)$")


@router.post("/live/{lid}/ticket/buy")
def buy(lid: str, b: BuyIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .routes_money import create_order, gate
    gate(db, u, "tips")
    v = db.get(M.LiveEvent, lid)
    if not v or v.status not in ("scheduled", "live"): raise HTTPException(404, "Live not found")
    if v.author_id == u.id: raise HTTPException(400, "It's your own live")
    t = ticket(db, lid)
    if not t: raise HTTPException(404, "This live has no ticket")
    if holds(t, u.id): raise HTTPException(409, "You already have a ticket")
    from .routes_creator_money import paused
    if paused(db, v.author_id): raise HTTPException(409, "This creator has paused paid features")
    from . import monetize_eligibility as ME
    host = db.get(M.User, v.author_id)
    if not ME.eligible(db, host): raise HTTPException(409, "This creator can't sell tickets yet")
    from .pay_orders import replay
    if (same := replay(db, u, "ticket", lid, v.author_id, t["price"], "INR", v.title[:200])): return same
    return create_order(db, u, kind="ticket", ref_id=lid, creator_id=v.author_id, amount=t["price"], currency="INR", provider=b.provider,
                        description=f"Ticket: {v.title}"[:120], note=v.title[:200])


def on_ticket_back(db: Session, o: M.Order) -> None:
    """All of the ticket's money went back (a refund or a lost dispute): the seat is free again."""
    r = kv_lock(db, NS, o.ref_id, {}); t = dict(r.value or {})
    if o.user_id not in (t.get("holders") or []): return
    if db.scalar(select(M.Order.id).where(M.Order.kind == "ticket", M.Order.ref_id == o.ref_id, M.Order.user_id == o.user_id, M.Order.id != o.id, M.Order.status == "paid").limit(1)): return      # paid twice, one came back
    t["holders"] = [x for x in t["holders"] if x != o.user_id]; r.value = t


def on_ticket_paid(db: Session, o: M.Order) -> None:
    """From mark_paid: the buyer becomes a holder once (a repeated webhook adds nobody twice)."""
    r = kv_lock(db, NS, o.ref_id, {})
    t = dict(r.value or {})
    if not t.get("price"): return      # taken off meanwhile: the paid order stays for a refund
    if o.user_id not in (t.get("holders") or []): t["holders"] = [*(t.get("holders") or []), o.user_id]; r.value = t
