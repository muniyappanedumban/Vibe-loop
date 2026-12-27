"""All prices of one store at once, and honest prices (owner 27 Dec, design page "vendor"; shopPriceMany, OFF).
GET  /shop/stores/{sid}/prices          each product with its price now, the lowest price of the last 30 days and its real changes. From ShopPrice, the history routes_shop_store writes; nothing is estimated.
POST /shop/stores/{sid}/prices/change   {percent, key, ids?, seen?}: without `seen` it only shows what would change; with it, it changes exactly that, or says that something moved.
POST /shop/stores/{sid}/prices/undo     puts the last change back for one day, only where nobody changed the price since.
A price never goes over the printed price (MRP): those stay as they are and are named. Open orders keep their price. Everything stays in whole rupees."""
import hashlib, json
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B, shop_checks as CK, shop_prices as H
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .ratelimit import write_limit
from .routes_shop_store import KEY, _may_sell
from .security import current_user

PART = "shopPriceMany"; NS = "shop_price_many"; DAY = 86_400_000; DAYS = 30; MOST = 500
SA.PARTS.setdefault(PART, ("All prices at once", "A store changes all its prices by a percent after a look, puts them back, and sees its lowest price of 30 days.", "Who sells"))
BASE["features"].setdefault(PART, False); META.setdefault(PART, ("core", "vibeloop10", "normal", [SA.MASTER]))
router = APIRouter(tags=["shop"]); I, P, V, T = S.ShopItem, M.Product, S.ShopVariant, S.ShopPrice

class Change(BaseModel):
    percent: int = Field(ge=-50, le=50); key: str = Field(pattern=KEY); ids: list[str] | None = Field(None, min_length=1, max_length=MOST); seen: str | None = Field(None, max_length=64)

def _new(price: int, percent: int) -> int: return max(100, (price * (100 + percent) + 5_000) // 10_000 * 100)      # paise, to the nearest whole rupee

def _rows(db: Session, s: S.ShopStore, ids: list[str] | None = None, lock: bool = False) -> list[tuple]:
    q = select(I, P).join(P, P.id == I.product_id).where(I.store_id == s.id, I.state != "blocked", *([I.product_id.in_(ids)] if ids else [])).order_by(I.product_id).limit(MOST)
    return [tuple(r) for r in db.execute(q.with_for_update() if lock else q)]
def _sizes(db: Session, ids: list[str]) -> dict[str, list]:
    out: dict = {}
    for v in db.scalars(select(V).where(V.product_id.in_(ids), V.active.is_(True), V.price.is_not(None)).order_by(V.product_id, V.pos)): out.setdefault(v.product_id, []).append(v)
    return out

def _plan(db: Session, rows: list, percent: int) -> tuple[list[dict], list[dict]]:
    """What changes and what stays because of the MRP. A size without its own price follows the product."""
    go, stay = [], []; sizes = _sizes(db, [p.id for _, p in rows])
    for i, p in rows:
        for v, old, mrp, name in [(None, p.price, i.was, p.title), *((v, v.price, v.was if v.was is not None else i.was, f"{p.title}, {v.name}") for v in sizes.get(p.id, []))]:
            if not old or (new := _new(old, percent)) == old: continue
            (stay if mrp is not None and new > mrp else go).append({"productId": p.id, "variantId": v.id if v else "", "name": name, "old": old, "new": new})
    return go, stay
def _print(go: list[dict]) -> str: return hashlib.sha256(json.dumps([[x["productId"], x["variantId"], x["old"], x["new"]] for x in go]).encode()).hexdigest()

def _set(db: Session, s: S.ShopStore, rows: dict, line: dict, to: int) -> None:
    i, p = rows[line["productId"]]; size = db.get(V, line["variantId"]) if line["variantId"] else None
    CK.jumped(db, s, p.id, f"{p.title}, {size.name}" if size else p.title, size.price if size else p.price, to, True, line["variantId"])      # the store saw the list before it said yes; staff see a jump as with one price
    if size: size.price = to
    else: old = p.price; p.price = to; H.noted(db, p, old)      # who waits for this price is told, as with a change by hand
    db.add(T(product_id=p.id, variant_id=line["variantId"], price=to)); i.updated_at = M.now_ms()

@router.get("/shop/stores/{sid}/prices")
def prices(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = B.store_of(db, u, sid, "products"); B.need(db, u, PART, s); rows = _rows(db, s); ids = [p.id for _, p in rows]; since = M.now_ms() - DAYS * DAY; past: dict = {}
    for r in db.scalars(select(T).where(T.product_id.in_(ids), T.variant_id == "", T.price > 0, T.at >= since - 365 * DAY).order_by(T.at)): past.setdefault(r.product_id, []).append(r)
    out = []
    for i, p in rows:
        if not p.price: continue
        all_ = past.get(p.id, []); before = [r for r in all_ if r.at < since][-1:]; here = [r for r in all_ if r.at >= since]      # the price it had when the 30 days began counts too
        out.append({"id": p.id, "name": p.title, "picture": (i.pictures or [None])[0], "price": p.price, "was": i.was, "low": min([p.price, *(r.price for r in before + here)]), "changes": [{"at": r.at, "price": r.price} for r in here][-12:]})
    last = db.get(M.KV, (NS, sid)); v = last.value if last else {}
    return {"days": DAYS, "items": out, "undo": {"at": v["at"], "percent": v["percent"], "n": len(v["rows"])} if v.get("rows") and v["at"] > M.now_ms() - DAY else None}

@router.post("/shop/stores/{sid}/prices/change")
def change(sid: str, b: Change, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    s = _may_sell(db, u, sid); B.need(db, u, PART, s)
    if not b.percent: raise HTTPException(422, "Choose how much")
    kv = kv_lock(db, NS, sid, {}) if b.seen else None
    if kv is not None and (kv.value or {}).get("key") == b.key: return {"done": True, "n": len(kv.value["rows"])}      # the same tap again
    rows = _rows(db, s, b.ids, lock=bool(b.seen)); go, stay = _plan(db, rows, b.percent); mark = _print(go)
    if kv is None: db.rollback(); return {"done": False, "seen": mark, "n": len(go), "items": go[:20], "stay": stay[:20], "stays": len(stay)}
    if mark != b.seen: raise HTTPException(409, "A price changed in between. Look at the list again")
    if not go: raise HTTPException(422, "Nothing changes")
    by = {p.id: (i, p) for i, p in rows}
    for x in go: _set(db, s, by, x, x["new"])
    kv.value = {"key": b.key, "at": M.now_ms(), "percent": b.percent, "rows": [[x["productId"], x["variantId"], x["old"], x["new"]] for x in go]}
    db.commit(); return {"done": True, "n": len(go)}

@router.post("/shop/stores/{sid}/prices/undo")
def undo(sid: str, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    s = _may_sell(db, u, sid); B.need(db, u, PART, s); kv = kv_lock(db, NS, sid, {}); v = kv.value or {}
    if not v.get("rows") or v["at"] < M.now_ms() - DAY: raise HTTPException(409, "There is nothing to put back")
    by = {p.id: (i, p) for i, p in _rows(db, s, sorted({r[0] for r in v["rows"]}), lock=True)}; n = 0
    for pid, vid, old, new in v["rows"]:
        if pid not in by: continue
        size = db.get(V, vid) if vid else None; now = size.price if size else None if vid else by[pid][1].price; mrp = size.was if size and size.was is not None else by[pid][0].was
        if now != new or (mrp is not None and old > mrp): continue      # changed by hand since
        _set(db, s, by, {"productId": pid, "variantId": vid}, old); n += 1
    kv.value = {**v, "rows": []}; db.commit(); return {"n": n, "left": len(v["rows"]) - n}

def erase(db: Session, uid: str) -> None: db.execute(delete(M.KV).where(M.KV.ns == NS, M.KV.key.in_(select(S.ShopStore.id).where(S.ShopStore.owner_id == uid))))
