"""Gap part 11 priceHistory (owner OK 19 Dec): a product's price over the last 90 days and a person's price alert.
features.priceHistory (OFF, admin) and each person's own "priceDrop" choice on My shop settings. The history is the existing ShopPrice
(one line at every real change, kept by routes_shop_store); this adds the 90-day lowest/highest and the alert. Nothing is made up."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_base as B
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .ratelimit import write_limit
from .security import current_user

router = APIRouter(tags=["shop"]); WRITE = write_limit("shop"); DAYS = 90; DAY = 86_400_000
BASE["features"].setdefault("priceHistory", False); META.setdefault("priceHistory", ("core", "vibeloop8", "normal", ["shop"]))

def _wants(db: Session, u: M.User) -> bool:
    try: from .shop_me import wants
    except ImportError: return True
    return wants(db, u, "priceDrop")

def noted(db: Session, p: M.Product, old: int) -> int:
    """Called when a store saves a product: tells each person whose alert the new price reached, once; then the alert goes."""
    if p.price == old or not p.price: return 0      # each person's switch is asked below; nobody's alert is told while it is off
    n = 0
    for w in list(db.scalars(select(S.ShopPriceWatch).where(S.ShopPriceWatch.product_id == p.id, S.ShopPriceWatch.below >= p.price))):
        u = db.get(M.User, w.user_id); db.delete(w)
        if u and _wants(db, u) and B.on(db, u, "priceHistory"): B.tell(db, u.id, "Price alert", f"{p.title} is now ₹{p.price / 100:,.0f}", "ShopProduct", p.id); n += 1
    return n

def _product(db: Session, u: M.User, pid: str) -> M.Product:
    B.need(db, u, "priceHistory"); p = db.get(M.Product, pid)
    if not p or not db.scalar(select(S.ShopItem.product_id).where(S.ShopItem.product_id == pid, S.ShopItem.state == "live")): raise HTTPException(404, "Not found")
    return p

@router.get("/shop/products/{pid}/alert")
def price_alert(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = _product(db, u, pid); since = M.now_ms() - DAYS * DAY
    T = S.ShopPrice; vals = [p.price, *db.scalars(select(T.price).where(T.product_id == pid, T.variant_id == "", T.price > 0, T.at >= since))]; w = db.scalar(select(S.ShopPriceWatch.below).where(S.ShopPriceWatch.user_id == u.id, S.ShopPriceWatch.product_id == pid))
    return {"now": p.price, "low": min(vals), "high": max(vals), "days": DAYS, "alert": w, "alertOn": _wants(db, u)}

class WatchIn(BaseModel): below: int = Field(ge=1, le=100_000_000)

@router.put("/shop/products/{pid}/alert", dependencies=[Depends(WRITE)])
def alert(pid: str, b: WatchIn, u: M.User = Depends(write_limit("pref")), db: Session = Depends(get_db)):
    p = _product(db, u, pid)
    if b.below >= p.price: raise HTTPException(422, "Choose a price below today's")
    if db.scalar(select(S.ShopPriceWatch.id).where(S.ShopPriceWatch.user_id == u.id).limit(1).offset(99)): raise HTTPException(409, "You have 100 price alerts already")
    w = db.scalar(select(S.ShopPriceWatch).where(S.ShopPriceWatch.user_id == u.id, S.ShopPriceWatch.product_id == pid))
    if w: w.below = b.below
    else: db.add(S.ShopPriceWatch(user_id=u.id, product_id=pid, below=b.below))
    db.commit(); return {"ok": True, "alert": b.below}

@router.delete("/shop/products/{pid}/alert", dependencies=[Depends(WRITE)])
def alert_no(pid: str, u: M.User = Depends(write_limit("pref")), db: Session = Depends(get_db)):
    db.execute(delete(S.ShopPriceWatch).where(S.ShopPriceWatch.user_id == u.id, S.ShopPriceWatch.product_id == pid)); db.commit(); return {"ok": True}
