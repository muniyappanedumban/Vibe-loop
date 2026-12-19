"""A store's suppliers, its orders to them, and goods that come back (owner 20 Dec audit; shopSuppliers, shopReturnPickup, both OFF).
Store data, not a person's: kept in KV per store (a short list each). Receiving adds stock with the store's own keys (shop_stock.add), so the same key twice counts once.
  GET  /shop/stores/{sid}/supply                         suppliers + orders to them                              (stock role)
  PUT  /shop/stores/{sid}/suppliers                      {items: [{id?, name, phone?, note?}]}                    (manager)
  POST /shop/stores/{sid}/supply-orders                  {supplier, lines: [{sku, qty, cost?}], key}             (stock role)
  POST /shop/stores/{sid}/supply-orders/{poid}/receive   {lines: [{sku, qty}], key}                              (stock role): stock "in", the order is closed when all came
  POST /shop/stores/{sid}/supply-orders/{poid}/cancel                                                            (manager)
  POST /shop/stores/{sid}/orders/{pid}/problem/{rid}/pickup    {how, when?}       after the store agreed: how the product comes back; the buyer is told
  POST /shop/stores/{sid}/orders/{pid}/problem/{rid}/received  {fine, key}        the product is back: fine goes back on the shelf ("back"), else it is only written down"""
import copy
import secrets
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_base as B, shop_stock as K
from .db import get_db
from .security import audit, current_user

router = APIRouter(tags=["shop-supply"])
NS, BACK = "shop_supply", "shop_return"
KEY = r"^[A-Za-z0-9_-]{8,40}$"
MOST_SUPPLIERS, MOST_ORDERS = 50, 200


def _get(db: Session, sid: str, lock: bool = False) -> M.KV:
    r = db.get(M.KV, (NS, sid), with_for_update=lock, populate_existing=lock)
    if not r: r = M.KV(ns=NS, key=sid, value={"suppliers": [], "orders": []}); db.add(r); db.flush()
    return r

def _sku(db: Session, s: S.ShopStore, sku: str) -> S.ShopItem:
    x = db.scalar(select(S.ShopItem).where(S.ShopItem.store_id == s.id, S.ShopItem.sku == sku))
    if not x: raise HTTPException(404, f"{s.name} has no product with SKU {sku}")
    return x


@router.get("/shop/stores/{sid}/supply")
def supply(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid, "stock"); B.need(db, u, "shopSuppliers", s); v = _get(db, s.id).value; db.commit()
    return {"suppliers": v["suppliers"], "orders": v["orders"][::-1]}

class Supplier(BaseModel):
    id: str | None = Field(None, max_length=20); name: str = Field(min_length=2, max_length=80); phone: str = Field("", max_length=16, pattern=r"^(\+?[0-9]{10,15})?$"); note: str = Field("", max_length=200)
class SuppliersIn(BaseModel): items: list[Supplier] = Field(max_length=MOST_SUPPLIERS)

@router.put("/shop/stores/{sid}/suppliers")
def set_suppliers(sid: str, b: SuppliersIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid, "manager"); B.need(db, u, "shopSuppliers", s); r = _get(db, s.id, True)
    items = [{"id": x.id or "sup_" + secrets.token_hex(4), "name": x.name.strip(), "phone": x.phone, "note": x.note.strip()} for x in b.items]
    if len({x["id"] for x in items}) != len(items): raise HTTPException(422, "The same supplier twice")
    r.value = {**r.value, "suppliers": items}; audit(db, u.handle, "shop.suppliers", f"{s.id} {len(items)}"); db.commit(); return {"suppliers": items}

class Line(BaseModel): sku: str = Field(min_length=1, max_length=60); qty: int = Field(ge=1, le=100_000); cost: int | None = Field(None, ge=0, le=10**10)
class OrderIn(BaseModel): supplier: str = Field(max_length=20); lines: list[Line] = Field(min_length=1, max_length=60); key: str = Field(pattern=KEY)

@router.post("/shop/stores/{sid}/supply-orders")
def order(sid: str, b: OrderIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid, "stock"); B.need(db, u, "shopSuppliers", s); r = _get(db, s.id, True); v = r.value
    if same := next((o for o in v["orders"] if o["key"] == b.key), None): return same      # the same key again
    if not any(x["id"] == b.supplier for x in v["suppliers"]): raise HTTPException(404, "Add this supplier first")
    if len({x.sku for x in b.lines}) != len(b.lines): raise HTTPException(422, "The same SKU twice")
    for x in b.lines: _sku(db, s, x.sku)
    if sum(o["state"] == "open" for o in v["orders"]) >= MOST_ORDERS: raise HTTPException(409, "Too many open orders. Close some first")
    o = {"id": "po_" + secrets.token_hex(5), "key": b.key, "supplier": b.supplier, "state": "open", "at": M.now_ms(), "by": u.id,
         "lines": [{"sku": x.sku, "qty": x.qty, "cost": x.cost, "came": 0} for x in b.lines]}
    r.value = {**v, "orders": [*[x for x in v["orders"] if x["state"] == "open"], *[x for x in v["orders"] if x["state"] != "open"][-(MOST_ORDERS // 2):], o]}
    audit(db, u.handle, "shop.supply.order", f"{s.id} {o['id']}"); db.commit(); return o

def _po(v: dict, poid: str) -> dict:
    o = next((x for x in v["orders"] if x["id"] == poid), None)
    if not o: raise HTTPException(404, "Not found")
    return o

class Came(BaseModel): sku: str = Field(min_length=1, max_length=60); qty: int = Field(ge=1, le=100_000)
class ReceiveIn(BaseModel): lines: list[Came] = Field(min_length=1, max_length=60); key: str = Field(pattern=KEY)

@router.post("/shop/stores/{sid}/supply-orders/{poid}/receive")
def receive(sid: str, poid: str, b: ReceiveIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid, "stock"); B.need(db, u, "shopSuppliers", s); r = _get(db, s.id, True); v = copy.deepcopy(r.value); o = _po(v, poid)
    if b.key in o.get("keys", []): return o      # the same key again
    if o["state"] != "open": raise HTTPException(409, "This order is closed")
    by = {x["sku"]: x for x in o["lines"]}
    for c in b.lines:
        ln = by.get(c.sku)
        if not ln: raise HTTPException(422, f"{c.sku} is not in this order")
        if ln["came"] + c.qty > ln["qty"]: raise HTTPException(409, f"Only {ln['qty'] - ln['came']} more of {c.sku} were ordered")
        K.add(db, s, _sku(db, s, c.sku).product_id, "", c.qty, "in", f"po:{poid}:{b.key}:{c.sku}", u.id, f"from supplier, {poid}"); ln["came"] += c.qty
    o["keys"] = [*o.get("keys", []), b.key][-50:]
    if all(x["came"] >= x["qty"] for x in o["lines"]): o["state"] = "received"
    r.value = v; audit(db, u.handle, "shop.supply.receive", f"{s.id} {poid}"); db.commit(); return o

@router.post("/shop/stores/{sid}/supply-orders/{poid}/cancel")
def cancel(sid: str, poid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid, "manager"); B.need(db, u, "shopSuppliers", s); r = _get(db, s.id, True); v = copy.deepcopy(r.value); o = _po(v, poid)
    if o["state"] != "open": raise HTTPException(409, "This order is closed")
    o["state"] = "cancelled"; r.value = v; audit(db, u.handle, "shop.supply.cancel", f"{s.id} {poid}"); db.commit(); return o


# ---------------------------------------------------------------- goods that come back
def _problem(db: Session, u: M.User, sid: str, pid: str, rid: str):
    s = B.store_of(db, u, sid, ("orders", "help")); B.need(db, u, "shopReturnPickup", s)
    p = db.get(S.ShopOrderPart, pid); r = db.get(S.ShopProblem, rid)
    if not p or p.store_id != s.id or not r or r.part_id != p.id: raise HTTPException(404, "Not found")
    if r.state != "agreed" or not r.line_id: raise HTTPException(409, "Agree to the return of one product first")
    return s, p, r

def return_of(db: Session, rid: str) -> dict | None:
    """For the order pages: how the product comes back and whether it came."""
    x = db.get(M.KV, (BACK, rid)); return x.value if x else None

class PickupIn(BaseModel): how: Literal["buyer_brings", "store_collects", "courier"]; when: int | None = Field(None, ge=0)

@router.post("/shop/stores/{sid}/orders/{pid}/problem/{rid}/pickup")
def pickup(sid: str, pid: str, rid: str, b: PickupIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s, p, r = _problem(db, u, sid, pid, rid); x = db.get(M.KV, (BACK, rid), with_for_update=True)
    if x and x.value.get("came"): raise HTTPException(409, "The product is back already")
    v = {"how": b.how, "when": b.when, "at": M.now_ms(), "came": None}
    if x: x.value = v
    else: db.add(M.KV(ns=BACK, key=rid, value=v))
    o = db.get(S.ShopOrder, p.order_id); words = {"buyer_brings": "Please bring the product to the store", "store_collects": "The store will collect the product from you", "courier": "A courier will collect the product from you"}[b.how]
    B.tell(db, o.buyer_id, "Your return", f"{o.number}: {words}", "ShopOrder", o.id); audit(db, u.handle, "shop.return.pickup", f"{rid} {b.how}"); db.commit(); return v

class CameIn(BaseModel): fine: bool; note: str = Field("", max_length=200); key: str = Field(pattern=KEY)

@router.post("/shop/stores/{sid}/orders/{pid}/problem/{rid}/received")
def received(sid: str, pid: str, rid: str, b: CameIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s, p, r = _problem(db, u, sid, pid, rid); x = db.get(M.KV, (BACK, rid), with_for_update=True)
    if x and x.value.get("came"): return x.value      # once
    ln = db.get(S.ShopOrderLine, r.line_id); it = db.get(S.ShopItem, ln.product_id) if ln else None
    if b.fine and it: K.add(db, s, it.product_id, ln.variant_id or "", ln.qty, "back", f"ret:{rid}", u.id, "returned by the buyer")
    v = {**(x.value if x else {"how": None, "when": None, "at": M.now_ms()}), "came": M.now_ms(), "fine": b.fine, "note": b.note.strip()}
    if x: x.value = v
    else: db.add(M.KV(ns=BACK, key=rid, value=v))
    o = db.get(S.ShopOrder, p.order_id); B.tell(db, o.buyer_id, "Your return", f"{o.number}: the store has the product back", "ShopOrder", o.id)
    audit(db, u.handle, "shop.return.came", f"{rid} {b.fine}"); db.commit(); return v
