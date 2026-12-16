"""The shop for other companies' programs: the same keys, limits, address list and log as the Business API (biz_api, OFF), with rights of their own. A key reaches only the stores of its business.
An order shows no name, no address and no phone: a store's people open those in LoopVib."""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import biz_api as BA, models as M, models_shop as S, routes_shop_store as RS, shop_admin as SA, shop_base as B, shop_orders as OR
from .db import get_db

router = APIRouter(prefix="/business-api/shop", tags=["shop-keys"]); I, P, O = S.ShopItem, S.ShopOrderPart, S.ShopOrder

def _store(db: Session, k: BA.BizApiKey, right: str, sid: str) -> tuple[S.ShopStore, M.User]:
    BA._scope(k, right)
    if not SA.live(db): raise HTTPException(404, "Not available")
    s = db.get(S.ShopStore, sid)
    if not s or s.advertiser_id != k.org_id or s.state in ("blocked", "closed"): raise HTTPException(404, "Store not found")
    if k.test and right.endswith(".write"): raise HTTPException(403, "A test key can't change a real store")
    from .leaving import no_sale
    if no_sale(db, s.owner_id): raise HTTPException(404, "Store not found")
    BA._count(db, k); return s, db.get(M.User, s.owner_id)

@router.get("/stores")
def stores(k: BA.BizApiKey = Depends(BA.api_key), db: Session = Depends(get_db)):
    BA._scope(k, "products.read")
    if not SA.live(db): raise HTTPException(404, "Not available")
    BA._count(db, k); return {"items": [{"id": s.id, "name": s.name, "state": s.state} for s in db.scalars(select(S.ShopStore).where(S.ShopStore.advertiser_id == k.org_id, S.ShopStore.state != "closed"))]}

@router.get("/stores/{sid}/products")
def products(sid: str, cursor: str = Query("", max_length=6), k: BA.BizApiKey = Depends(BA.api_key), db: Session = Depends(get_db)):
    s, _ = _store(db, k, "products.read", sid); off = int(cursor) if cursor.isdigit() else 0; rows = [tuple(r) for r in db.execute(select(I, M.Product).join(M.Product, M.Product.id == I.product_id).where(I.store_id == s.id).order_by(I.at, I.product_id).offset(off).limit(101))]
    return {"items": RS._jsons(db, rows[:100]), "next": str(off + 100) if len(rows) > 100 else None}

@router.post("/stores/{sid}/products")
def add_products(sid: str, b: RS.ManyIn, k: BA.BizApiKey = Depends(BA.api_key), db: Session = Depends(get_db)):
    """Up to 200 at once, like the store's own page: pictures must be in LoopVib already; staff check new products in the same way."""
    s, u = _store(db, k, "products.write", sid); return RS.add_many(s.id, b, u, db)

@router.post("/stores/{sid}/stock")
def stock(sid: str, b: RS.StockIn, k: BA.BizApiKey = Depends(BA.api_key), db: Session = Depends(get_db)):
    s, _ = _store(db, k, "stock.write", sid); out = RS.change_stock(db, s, b, f"key:{k.id}"[:40]); db.commit(); return out

def _order(o: O, p: P, lines: list) -> dict: return {"id": p.id, "number": o.number, "at": p.at, "state": p.state, "service": p.service, "payWay": o.pay_way, "total": p.total, "laterAt": o.later_at, "lines": [{"productId": l.product_id, "variantId": l.variant_id or None, "name": l.name, "qty": l.qty, "price": l.price} for l in lines]}
def _lines(db: Session, pid: str) -> list: return list(db.scalars(select(S.ShopOrderLine).where(S.ShopOrderLine.part_id == pid)))
@router.get("/stores/{sid}/orders")
def orders(sid: str, state: str = Query("", max_length=12), before: int | None = None, k: BA.BizApiKey = Depends(BA.api_key), db: Session = Depends(get_db)):
    s, _ = _store(db, k, "shop_orders.read", sid); rows = db.execute(select(P, O).join(O, O.id == P.order_id).where(P.store_id == s.id, *RS.SEEN, *([P.state == state] if state else []), *([P.at < before] if before else [])).order_by(P.at.desc()).limit(50)).all()
    return {"items": [_order(o, p, _lines(db, p.id)) for p, o in rows]}

class StepIn(BaseModel): why: str = Field("", max_length=300)
@router.post("/stores/{sid}/orders/{pid}/{step}")
def step(sid: str, pid: str, step: str, b: StepIn, k: BA.BizApiKey = Depends(BA.api_key), db: Session = Depends(get_db)):
    """accept, refuse or cancel. Packing needs a photo and handing over needs the buyer's code: people do those in LoopVib."""
    s, _ = _store(db, k, "shop_orders.write", sid); p, o = RS._part(db, s, pid)
    if step not in ("accept", "refuse", "cancel"): raise HTTPException(404, "Not found")
    p = OR.move(db, p.id, RS.STEP[step], f"key:{k.id}"[:40], "S", b.why); out = _order(o, p, _lines(db, p.id)); db.commit(); return out
