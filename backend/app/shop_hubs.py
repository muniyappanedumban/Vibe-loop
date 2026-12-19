"""Quick-delivery stock hubs (owner 19 Dec, item 13; shopHubs OFF). A hub is a branch of a store (shopBranches) that the owner marks as a hub:
it keeps its own stock (shop_stock rows of its own products, as every store) and serves quick orders near it. Stock moves between the hubs of one
owner by SKU: out of one ("moved"), into the other ("in"), each line with its key. The admin sees every hub with its stock.
  PUT  /shop/stores/{sid}/hub        {on}                          the owner; only a branch
  POST /shop/stores/{sid}/hub-move   {to, sku, qty, key}           the owner (stock role); from this store to another of theirs
  GET  /admin/shop/hubs              hubs, units on hand, products counted, low ones      (config.read)"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_base as B, shop_stock as K
from .db import get_db
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["shop-hubs"])
ST, I = S.ShopStore, S.ShopItem
def is_hub(s: ST) -> bool: return bool((s.settings or {}).get("hub"))

class HubIn(BaseModel): on: bool

@router.put("/shop/stores/{sid}/hub")
def set_hub(sid: str, b: HubIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid, "manager", lock=True); B.need(db, u, "shopHubs", s)
    if b.on and not s.parent_id: raise HTTPException(409, "Only a branch can be a hub. Make it a branch of your main store first")
    s.settings = {**(s.settings or {}), "hub": b.on}; audit(db, u.handle, "shop.hub", f"{sid} {b.on}"); db.commit(); return {"hub": b.on}

class MoveIn(BaseModel):
    to: str = Field(max_length=40); sku: str = Field(min_length=1, max_length=60); qty: int = Field(ge=1, le=100_000); key: str = Field(min_length=8, max_length=40, pattern=r"^[A-Za-z0-9_-]+$")

def _item(db: Session, s: ST, sku: str) -> I:
    x = db.scalar(select(I).where(I.store_id == s.id, I.sku == sku))
    if not x: raise HTTPException(404, f"{s.name} has no product with SKU {sku}")
    return x

@router.post("/shop/stores/{sid}/hub-move")
def move(sid: str, b: MoveIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a = B.store_of(db, u, sid, "stock"); c = B.store_of(db, u, b.to, "stock"); B.need(db, u, "shopHubs", a)
    if a.id == c.id or a.owner_id != c.owner_id or not (is_hub(a) or is_hub(c)): raise HTTPException(409, "Stock moves between a store and its hubs")
    if (a.parent_id or a.id) != (c.parent_id or c.id): raise HTTPException(409, "Both must belong to the same main store")
    x, y = _item(db, a, b.sku), _item(db, c, b.sku)
    K.add(db, a, x.product_id, "", b.qty, "moved", f"hub:{b.key}:out", u.id, f"to {c.name}")
    K.add(db, c, y.product_id, "", b.qty, "in", f"hub:{b.key}:in", u.id, f"from {a.name}")
    audit(db, u.handle, "shop.hub.move", f"{a.id}->{c.id} {b.sku} {b.qty}"); db.commit(); return {"moved": b.qty}

@router.get("/admin/shop/hubs")
def hubs(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    out = []
    for s in db.scalars(select(ST).where(ST.parent_id.is_not(None)).order_by(ST.name)):
        if not is_hub(s): continue
        n, units, low = db.execute(select(func.count(), func.coalesce(func.sum(S.ShopStock.on_hand - S.ShopStock.held), 0),
                                          func.count().filter(S.ShopStock.low_at.is_not(None) & (S.ShopStock.on_hand - S.ShopStock.held <= S.ShopStock.low_at))).where(S.ShopStock.store_id == s.id)).one()
        out.append({"id": s.id, "name": s.name, "main": s.parent_id, "town": s.district, "products": n, "units": int(units), "low": low, "open": s.state == "open"})
    return {"items": out}
