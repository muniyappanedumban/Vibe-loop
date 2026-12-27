"""Split shipments and part cancels of a shop order (owner 19 Dec, gap part 10; orderSplit OFF, per store and per person).
Extends shop_orders / routes_shop: an order already has one part per store; this cuts lines out of a part and lets a store send some lines later.

  POST /shop/orders/{oid}/parts/{pid}/lines/{lid}/cancel      {qty}  the buyer, before the store packs it
  POST /shop/stores/{sid}/parts/{pid}/lines/{lid}/cancel      {qty, why}  the store (out of stock), before it is picked up
  POST /shop/stores/{sid}/parts/{pid}/split                   {lineIds, why, days}  these lines come later, in a second packet
  POST /shop/stores/{sid}/parts/{pid}/later                   {state: sent|brought}  how far the second packet is; the buyer is told. Also after the switch was turned off
  GET  /shop/orders/{oid}/parts/{pid}/ships                   the packets and what was cut
Both order pages carry the same as "packets" (packets_of) when an order was cut or split, whatever the switch says now.

A paid order gets back what was cut the way of all money back (shop_pay.less): the price after the discount, on the refunds page: staff send it, nothing moves from here.
"""
from fastapi import APIRouter, Depends, HTTPException
from typing import Literal
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_base as B, shop_orders as OR
from .db import get_db
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["shop-split"]); WRITE = write_limit("shop")
BUYER_UNTIL = ("placed", "accepted"); STORE_UNTIL = ("placed", "accepted", "packed")


def _lock(db: Session, pid: str) -> S.ShopOrderPart:
    p = db.scalar(select(S.ShopOrderPart).where(S.ShopOrderPart.id == pid).with_for_update().execution_options(populate_existing=True))
    if not p: raise HTTPException(404, "Not found")
    return p
def _line(db: Session, p: S.ShopOrderPart, lid: str) -> S.ShopOrderLine:
    ln = db.scalar(select(S.ShopOrderLine).where(S.ShopOrderLine.id == lid, S.ShopOrderLine.part_id == p.id).with_for_update())
    if not ln: raise HTTPException(404, "That product is not in this order")
    return ln
def _need(db: Session, u: M.User, p: S.ShopOrderPart) -> S.ShopStore:
    st = db.get(S.ShopStore, p.store_id)
    if not B.on(db, u, "orderSplit", st): raise HTTPException(404, "Not available")
    return st

def _cut(db: Session, o: S.ShopOrder, p: S.ShopOrderPart, ln: S.ShopOrderLine, qty: int, by: str, who: str, why: str) -> dict:
    if qty > ln.qty: raise HTTPException(422, f"Only {ln.qty} in the order")
    left = sum(x.qty for x in db.scalars(select(S.ShopOrderLine).where(S.ShopOrderLine.part_id == p.id))) - qty
    if left <= 0: raise HTTPException(409, "That is everything: cancel the whole order instead")
    from . import shop_pay as SP
    x = SP.less(db, o, p, ln.id, f"{qty} × {ln.name} taken out", f"cut:{ln.id}:{len((p.quote or {}).get('cut', []))}", by, qty=qty)
    paise = x["gross"] if x else ln.price * qty; ln.qty -= qty; q = dict(p.quote or {})
    q["cut"] = [*q.get("cut", []), {"line": ln.id, "name": ln.name, "qty": qty, "paise": paise, "by": who, "why": why[:200], "at": M.now_ms()}]; p.quote = q
    refund = (x or {}).get("refundId")
    if not x:
        SP.lower(o, p, paise)
        if o.pay_state == "paid" and o.pay_order_id: refund = SP.start_refund(db, o.pay_order_id, paise, f"{o.number}: {qty} × {ln.name} cut")
    audit(db, by, "shop.order.cut", f"{p.id} {ln.id} {qty}"); db.flush(); return {"paise": paise, "refund": refund is not None}

class CutIn(BaseModel): qty: int = Field(ge=1, le=1000); why: str = Field("", max_length=200)
@router.post("/shop/orders/{oid}/parts/{pid}/lines/{lid}/cancel")
def buyer_cut(oid: str, pid: str, lid: str, b: CutIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    o = db.get(S.ShopOrder, oid)
    if not o or o.buyer_id != u.id: raise HTTPException(404, "Not found")
    p = _lock(db, pid)
    if p.order_id != o.id: raise HTTPException(404, "Not found")
    st = _need(db, u, p)
    if p.state not in BUYER_UNTIL: raise HTTPException(409, "The store has packed it already")
    x = _cut(db, o, p, _line(db, p, lid), b.qty, u.handle, "B", b.why)
    for uid in B.people_of(db, st, "orders"): B.tell(db, uid, "A buyer took something out", o.number, "ShopStoreOrders", st.id)
    out = {**OR.order_json(db, o, u), "cut": x}; db.commit(); return out

@router.post("/shop/stores/{sid}/parts/{pid}/lines/{lid}/cancel")
def store_cut(sid: str, pid: str, lid: str, b: CutIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    st = B.store_of(db, u, sid, "orders"); p = _lock(db, pid)
    if p.store_id != st.id: raise HTTPException(404, "Not found")
    _need(db, u, p)
    if p.state not in STORE_UNTIL: raise HTTPException(409, "It has left the store")
    if len(b.why.strip()) < 3: raise HTTPException(422, "Say why, the buyer reads it")
    o = db.get(S.ShopOrder, p.order_id); x = _cut(db, o, p, _line(db, p, lid), b.qty, u.handle, "S", b.why.strip())
    B.tell(db, o.buyer_id, "The store took something out of your order", b.why.strip()[:200], "ShopOrder", o.id); db.commit(); return {"ok": True, **x}

class SplitIn(BaseModel): lineIds: list[str] = Field(min_length=1, max_length=100); why: str = Field(min_length=3, max_length=200); days: int = Field(1, ge=1, le=30)
@router.post("/shop/stores/{sid}/parts/{pid}/split")
def split(sid: str, pid: str, b: SplitIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    st = B.store_of(db, u, sid, "orders"); p = _lock(db, pid)
    if p.store_id != st.id: raise HTTPException(404, "Not found")
    _need(db, u, p)
    if p.state not in ("placed", "accepted"): raise HTTPException(409, "Split it before packing")
    lines = {x.id: x for x in db.scalars(select(S.ShopOrderLine).where(S.ShopOrderLine.part_id == p.id)) if x.qty > 0}
    later = sorted(set(b.lineIds))
    if any(x not in lines for x in later): raise HTTPException(404, "That product is not in this order")
    if len(later) >= len(lines): raise HTTPException(409, "At least one product goes now")
    q = dict(p.quote or {}); q["later"] = {"lines": later, "why": b.why.strip(), "by": M.now_ms() + b.days * B.DAY, "at": M.now_ms(), "state": "waiting"}; p.quote = q
    o = db.get(S.ShopOrder, p.order_id); B.tell(db, o.buyer_id, "Your order comes in two packets", b.why.strip(), "ShopOrder", o.id); audit(db, u.handle, "shop.order.split", f"{p.id} {len(later)}"); db.commit(); return ships_of(db, p)

class LaterIn(BaseModel): state: Literal["sent", "brought"]
@router.post("/shop/stores/{sid}/parts/{pid}/later")
def later_step(sid: str, pid: str, b: LaterIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    st = B.store_of(db, u, sid, "orders"); p = _lock(db, pid); lt = (p.quote or {}).get("later")
    if p.store_id != st.id or not lt: raise HTTPException(404, "Not found")
    if p.state in S.OVER and p.state != "delivered": raise HTTPException(409, "This order has ended")
    if (lt["state"], b.state) not in (("waiting", "sent"), ("sent", "brought")): raise HTTPException(409, "That step isn't next")
    now = M.now_ms(); p.quote = {**p.quote, "later": {**lt, "state": b.state, "stateAt": now}}
    if b.state == "brought" and p.state == "delivered": p.report_days = (p.report_days or B.rule(db, "reportDays", st)) + (now - p.state_at) // B.DAY      # the days to say that something is wrong count from the second packet
    o = db.get(S.ShopOrder, p.order_id); B.tell(db, o.buyer_id, "Your second packet is on the way" if b.state == "sent" else "Your second packet has come", o.number if b.state == "sent" else f"{o.number}. Didn't get it? Open the order and tell the store", "ShopOrder", o.id)
    audit(db, u.handle, "shop.order.later", f"{p.id} {b.state}"); db.commit(); return ships_of(db, p)

def packets_of(db: Session, p: S.ShopOrderPart) -> dict:
    """For both order pages: nothing for an ordinary order."""
    return {"packets": ships_of(db, p)} if (p.quote or {}).get("later") or (p.quote or {}).get("cut") else {}

def ships_of(db: Session, p: S.ShopOrderPart) -> dict:
    q = p.quote or {}; lt = q.get("later"); lines = list(db.scalars(select(S.ShopOrderLine).where(S.ShopOrderLine.part_id == p.id)))
    name = {x.id: {"id": x.id, "name": x.name, "qty": x.qty} for x in lines if x.qty > 0}
    ships = [{"n": 1, "lines": [v for k, v in name.items() if not lt or k not in lt["lines"]], "state": p.state}]
    if lt: ships.append({"n": 2, "lines": [name[k] for k in lt["lines"] if k in name], "state": lt["state"], "by": lt["by"], "why": lt["why"]})
    return {"ships": ships, "cut": [{k: c[k] for k in ("name", "qty", "paise", "by", "why", "at")} for c in q.get("cut", [])]}

@router.get("/shop/orders/{oid}/parts/{pid}/ships")
def ships(oid: str, pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    o = db.get(S.ShopOrder, oid); p = db.get(S.ShopOrderPart, pid)
    if not o or o.buyer_id != u.id or not p or p.order_id != o.id: raise HTTPException(404, "Not found")
    _need(db, u, p); return ships_of(db, p)
