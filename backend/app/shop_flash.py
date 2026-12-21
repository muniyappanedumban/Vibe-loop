"""Flash sales (vl6, 19 Dec): a store lowers one product's price for a short time and for a set number of pieces.
  GET/PUT /shop/stores/{sid}/products/{pid}/flash  {price, from, until, pieces} the store's own sale; PUT {} ends it.
  The buyer sees the sale price, the end time (a countdown) and the pieces left; the price engine (shop_view.Look.price) uses it.
Switch shopFlash, OFF. Nothing is paid or held here: the order keeps its own price as before."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, shop_admin as SA, shop_base as B
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .ratelimit import write_limit
from .security import current_user

NS = "shop_flash"; router = APIRouter(tags=["shop-flash"]); WRITE = write_limit("shop"); LONGEST = 7 * 86_400_000
PARTS = {"shopFlash": ("Flash sales", "A store sells a product for less, for a short time and a set number of pieces, with a countdown.", "Who sells")}
for _k, _v in PARTS.items(): SA.PARTS.setdefault(_k, _v); BASE["features"].setdefault(_k, False); META.setdefault(_k, ("core", "vibeloop-shop", "normal", [SA.MASTER]))

def live(f: dict | None, now: int) -> bool:
    return bool(f) and f["from"] <= now < f["until"] and f["sold"] < f["pieces"]
def rows(db: Session, pids) -> dict[str, dict]:
    return {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_(list(pids))))} if pids else {}
def shown(f: dict | None, now: int) -> dict | None:
    return {"price": f["price"], "until": f["until"], "left": f["pieces"] - f["sold"]} if live(f, now) else None
def sold(db: Session, pid: str, qty: int) -> None:
    """At an order: the pieces count down; the sale ends by itself at the last piece."""
    r = db.get(M.KV, (NS, pid))
    if r and live(r.value, M.now_ms()):
        r = kv_lock(db, NS, pid, {}); v = dict(r.value); v["sold"] = min(v["pieces"], v["sold"] + qty); r.value = v

class FlashIn(BaseModel):
    price: int | None = Field(None, ge=100, le=10**10); from_: int | None = Field(None, alias="from"); until: int | None = None; pieces: int | None = Field(None, ge=1, le=100_000)

@router.get("/shop/stores/{sid}/products/{pid}/flash")
def get_flash(sid: str, pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_shop_store import _own
    s = B.store_of(db, u, sid, "products"); _own(db, s, pid, False); f = rows(db, [pid]).get(pid)
    return {"on": B.on(db, u, "shopFlash", s), "sale": f, "live": live(f, M.now_ms())}

@router.put("/shop/stores/{sid}/products/{pid}/flash")
def set_flash(sid: str, pid: str, b: FlashIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    from . import routes_shop_store as R
    s = R._may_sell(db, u, sid); i, p = R._own(db, s, pid)
    if not B.on(db, u, "shopFlash", s): raise HTTPException(404, "Not available")
    r = kv_lock(db, NS, pid, {})
    if b.price is None: r.value = {}; db.commit(); return {"sale": None}
    now = M.now_ms(); start = b.from_ or now
    if None in (b.until, b.pieces): raise HTTPException(422, "Give the end time and how many pieces")
    if b.until <= max(start, now) or b.until - start > LONGEST: raise HTTPException(422, "A flash sale ends in the future, within 7 days")
    if p.price is not None and b.price >= p.price: raise HTTPException(422, "The sale price is lower than the usual price")
    r.value = {"price": b.price, "from": start, "until": b.until, "pieces": b.pieces, "sold": 0, "by": u.id}; db.commit(); return {"sale": r.value}
