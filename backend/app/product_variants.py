"""R72 slice 3 (vibeloop7): colour versions of a Kiosk product (the app shows them as swatches). features.productVariants, OFF.

  GET /store/products/{pid}/variants                  [{id, name, hex, previewUrl}]; empty for every product made before (unchanged)
  PUT /store/products/{pid}/variants {variants: [...]} the seller sets up to 12 (name, #rrggbb, an optional preview picture of theirs)
Stored in KV ns "prodvar" (key = the product id; no migration, the Product table has no JSON field).
Each colour may carry its own price (minor units), stock and file (the seller's own upload); a value it doesn't have is the
product's own. At checkout (POST /store/orders {variantId}) the server takes the colour's price from here, never from the app,
and refuses a colour that is sold out. The chosen colour is kept in KV ns "ordervar", key "<buyer>:<order id or claim-<product>>"
(erased with the buyer, in their download); the paid or claimed colour's file is what /store/products/{pid}/access opens.
Products without colours, and every product while the switch is OFF, work exactly as before."""
import secrets
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user
from .routes_money import gate

router = APIRouter()
NS = "prodvar"


def _on(db: Session, u: M.User):
    from .realtime import feature
    gate(db, u, "store")
    if not feature(db, u, "productVariants"): raise HTTPException(403, "Product colours are turned off")


class VariantIn(BaseModel):
    id: str | None = Field(default=None, pattern=r"^[\w-]{3,20}$"); name: str = Field(min_length=1, max_length=30)
    hex: str = Field(pattern=r"^#[0-9a-fA-F]{6}$"); previewUrl: str | None = Field(default=None, pattern=r"^/media/[\w.-]+$")
    price: int | None = Field(default=None, ge=0, le=10_000_000); stock: int | None = Field(default=None, ge=0); fileUrl: str | None = Field(default=None, pattern=r"^/media/[\w.-]+$")
class VariantsIn(BaseModel): variants: list[VariantIn] = Field(max_length=12)


@router.get("/store/products/{pid}/variants")
def get_variants(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    p = db.get(M.Product, pid[:40])
    if not p or (not p.active and p.creator_id != u.id): raise HTTPException(404, "Product not found")
    mine = p.creator_id == u.id
    return {"variants": [v if mine else {k: x for k, x in v.items() if k != "fileUrl"} | {"hasFile": bool(v.get("fileUrl"))} for v in variants_of(db, p.id)]}


@router.put("/store/products/{pid}/variants")
def put_variants(pid: str, b: VariantsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    p = db.get(M.Product, pid[:40])
    if not p or p.creator_id != u.id: raise HTTPException(404, "Product not found")
    for v in b.variants:
        for url in (v.previewUrl, v.fileUrl):
            if not url: continue
            mf = db.get(M.MediaFile, url.split("/")[-1].split(".")[0])
            if not mf or mf.owner_id != u.id: raise HTTPException(400, "Use a file you uploaded")
    out = [{"id": v.id or secrets.token_hex(4), "name": v.name.strip(), "hex": v.hex.upper(), "previewUrl": v.previewUrl, "price": v.price, "stock": v.stock, "fileUrl": v.fileUrl} for v in b.variants]
    r = db.get(M.KV, (NS, p.id))
    if not out:
        if r: db.delete(r)
    elif r: r.value = {"owner": u.id, "variants": out}
    else: db.add(M.KV(ns=NS, key=p.id, value={"owner": u.id, "variants": out}))      # owner: erased with the seller (erase_extra.BY_OWNER)
    db.commit(); return {"variants": out}


# ---------- checkout, payment and the file (called by routes_store / routes_money) ----------
ORDER_NS = "ordervar"

def on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return feature(db, u, "productVariants")

def variants_of(db: Session, pid: str) -> list[dict]:
    r = db.get(M.KV, (NS, pid)); return list((r.value or {}).get("variants") or []) if r else []

def pick(db: Session, u: M.User, p: M.Product, vid: str | None) -> dict | None:
    """The colour asked for at checkout, or None (no colour: the product as before). Refuses an unknown or sold-out colour."""
    if not vid: return None
    if not on(db, u): raise HTTPException(400, "Colours are turned off")
    v = next((x for x in variants_of(db, p.id) if x.get("id") == vid), None)
    if not v: raise HTTPException(404, "That colour isn't available")
    if v.get("stock") is not None and v["stock"] <= 0: raise HTTPException(409, "This colour is sold out")
    return v

def price(p: M.Product, v: dict | None) -> int:
    return int(v["price"]) if v and v.get("price") is not None else p.price

def remember(db: Session, uid: str, ref: str, p: M.Product, v: dict | None):
    if v: db.merge(M.KV(ns=ORDER_NS, key=f"{uid}:{ref}"[:80], value={"product": p.id, "variant": v["id"], "name": v["name"], "hex": v["hex"], "at": M.now_ms()}))

def colour_of(db: Session, uid: str, ref: str) -> str | None: r = db.get(M.KV, (ORDER_NS, f"{uid}:{ref}"[:80])); return (r.value or {}).get("variant") if r else None

def hold(db: Session, u: M.User, p: M.Product, v: dict):
    """keep_one for a colour with its own stock: under the colours row's lock, the open payment pages of others for this colour
    count as taken (as plain products: a created order for STOCK_HOLD_MS, an unresolved one for the link's life). Refuses as keep_one does."""
    from sqlalchemy import select
    from .money_limits import link_ttl_ms
    from .pay_orders import UNRESOLVED
    from .routes_store import STOCK_HOLD_MS
    pv = db.get(M.KV, (NS, p.id), with_for_update=True, populate_existing=True)
    cur = next((x for x in ((pv.value or {}).get("variants") or []) if x.get("id") == v["id"]), None) if pv else None
    if not cur: raise HTTPException(409, "This item has just changed. Please open it again")
    if cur.get("stock") is None: return
    if cur["stock"] <= 0: raise HTTPException(409, "This colour is sold out")
    now, held = M.now_ms(), 0
    for r in db.scalars(select(M.KV).where(M.KV.ns == ORDER_NS, M.KV.value["product"].as_string() == p.id, M.KV.value["variant"].as_string() == v["id"])):
        uid, ref = r.key.split(":", 1)
        if uid == u.id: continue
        o = db.get(M.Order, ref)
        if o and ((o.status == "created" and o.at > now - STOCK_HOLD_MS) or (o.status in UNRESOLVED and o.at > now - link_ttl_ms(db))): held += 1
    if cur["stock"] <= held: raise HTTPException(409, "Someone is paying for the last one right now. Try again in half an hour")


def take_stock(db: Session, uid: str, ref: str, sold_out=None) -> bool:
    """One of the chosen colour is gone (claimed or paid). True when the colour keeps its own stock (the product's stays as it is).
    sold_out(): called when the colour had none left by then (mark_paid's alert, as for a plain product)."""
    r = db.get(M.KV, (ORDER_NS, f"{uid}:{ref}"[:80]))
    if not r: return False
    pv = db.get(M.KV, (NS, (r.value or {}).get("product")), with_for_update=True, populate_existing=True)
    if not pv: return False
    vs = [dict(x) for x in (pv.value or {}).get("variants") or []]; hit = False      # copies: an in-place change to the JSON is not seen as a change
    for v in vs:
        if v.get("id") == (r.value or {}).get("variant") and v.get("stock") is not None:
            if v["stock"] <= 0 and sold_out: sold_out()
            v["stock"] = max(0, v["stock"] - 1); hit = True
    if hit: pv.value = {**(pv.value or {}), "variants": vs}
    return hit

def file_for(db: Session, u: M.User, p: M.Product) -> str | None:
    """The file of the colour this person paid for or claimed; else the product's own."""
    from sqlalchemy import select
    if u.id != p.creator_id:
        paid = list(db.scalars(select(M.Order.id).where(M.Order.user_id == u.id, M.Order.kind == "product", M.Order.ref_id == p.id, M.Order.status == "paid")))
        for ref in [*paid, f"claim-{p.id}"]:
            r = db.get(M.KV, (ORDER_NS, f"{u.id}:{ref}"[:80]))
            if r:
                v = next((x for x in variants_of(db, p.id) if x.get("id") == (r.value or {}).get("variant")), None)
                if v and v.get("fileUrl"): return v["fileUrl"]
    return p.media_url
