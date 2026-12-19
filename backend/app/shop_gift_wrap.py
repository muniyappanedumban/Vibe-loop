"""Gift wrap and a gift note on a shop order (owner 19 Dec, compare gaps; shopGiftWrap OFF, per store and per person).
No price is invented: wrapping is asked of the store, which may say no; nothing is charged here.

  PUT /shop/orders/{oid}/gift                 {wrap, note, hidePrice}  the buyer, before any store has packed
  GET /shop/orders/{oid}/gift                 the buyer
  GET /shop/stores/{sid}/parts/{pid}/gift     the store's order people: what to wrap, the note to put in, no price slip
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_base as B
from .db import get_db
from .kvutil import kv_lock
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["shop-gift-wrap"]); NS = "shopgiftwrap"


def _parts(db: Session, oid: str) -> list[S.ShopOrderPart]: return list(db.scalars(select(S.ShopOrderPart).where(S.ShopOrderPart.order_id == oid)))
def _open(db: Session, u: M.User, parts: list[S.ShopOrderPart]) -> bool: return any(B.on(db, u, "shopGiftWrap", db.get(S.ShopStore, p.store_id)) for p in parts)
def _view(r: M.KV | None) -> dict:
    v = r.value if r and r.value else {}
    return {"wrap": bool(v.get("wrap")), "note": B.unseal(v["note"]).get("t", "") if v.get("note") else "", "hidePrice": bool(v.get("hidePrice"))}

class GiftIn(BaseModel): wrap: bool = False; note: str = Field("", max_length=200); hidePrice: bool = False
@router.put("/shop/orders/{oid}/gift")
def put_gift(oid: str, b: GiftIn, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    o = db.get(S.ShopOrder, oid)
    if not o or o.buyer_id != u.id: raise HTTPException(404, "Not found")
    ps = _parts(db, oid)
    if not _open(db, u, ps): raise HTTPException(404, "Not available")
    if any(p.state not in ("placed", "accepted") for p in ps): raise HTTPException(409, "A store has packed it already")
    r = kv_lock(db, NS, f"{u.id}:{oid}"); r.value = {"wrap": b.wrap, "hidePrice": b.hidePrice, "note": B.seal({"t": b.note.strip()}) if b.note.strip() else None, "at": M.now_ms()}
    for p in ps:
        s = db.get(S.ShopStore, p.store_id)
        for uid in B.people_of(db, s, "orders"): B.tell(db, uid, "A buyer asks for a gift", o.number, "ShopStoreOrders", s.id)
    audit(db, u.handle, "shop.gift_wrap", oid); db.commit(); return _view(r)

@router.get("/shop/orders/{oid}/gift")
def get_gift(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    o = db.get(S.ShopOrder, oid)
    if not o or o.buyer_id != u.id or not _open(db, u, _parts(db, oid)): raise HTTPException(404, "Not found")
    return _view(db.get(M.KV, (NS, f"{u.id}:{oid}")))

@router.get("/shop/stores/{sid}/parts/{pid}/gift")
def store_gift(sid: str, pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid, "orders"); p = db.get(S.ShopOrderPart, pid)
    if not p or p.store_id != s.id or not B.on(db, u, "shopGiftWrap", s): raise HTTPException(404, "Not found")
    o = db.get(S.ShopOrder, p.order_id); return _view(db.get(M.KV, (NS, f"{o.buyer_id}:{o.id}")))
