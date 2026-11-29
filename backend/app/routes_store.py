"""v3 "Stash": creator store. Gated by features money && store.

HGV2-D2 (vlq #147): digital items only — there is no shipping/delivery flow, so physical products are refused (and
existing ones can't be bought). What a buyer pays for is the file: the listing shows it only to its creator, people who
paid (paid order) or claimed it (free item); everyone else sees `locked`. Paid files are never made public — buyers get
a short-lived signed link from GET /store/products/{id}/access; GET /me/purchases lists what you own."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, require, audit
from .routes_money import gate, inr, create_order, order_json

router = APIRouter()
CREATORS = ("creator", "owner")

def owns(db: Session, u: M.User | None, p: M.Product) -> bool:
    if not u: return False
    if u.id == p.creator_id: return True
    if db.get(M.StoreClaim, (u.id, p.id)): return True
    return db.scalar(select(M.Order.id).where(M.Order.user_id == u.id, M.Order.kind == "product", M.Order.ref_id == p.id, M.Order.status == "paid").limit(1)) is not None

def file_link(p: M.Product, db: Session | None = None, u: M.User | None = None) -> str | None:
    if not p.media_url: return None
    from . import paid_files as PF
    if db is not None and (b := PF.bought(db, p, u)): return PF.link_for(b, p.id, u.id) if b.startswith("/media/") else b   # what they paid for, not what it was swapped for
    return _current_link(p, db, u)

def _current_link(p: M.Product, db: Session | None, u: M.User | None) -> str | None:
    from . import paid_files as PF
    m = db.get(M.MediaFile, PF.mid_of(p.media_url) or "") if db is not None else None
    if m and PF.items(db, m): return PF.link(p, u) if PF.may_open(db, u, m, p.id) else None   # also a buyer of an item that is free now
    if p.price > 0: return p.media_url if u and not p.media_url.startswith("/media/") and (u.id == p.creator_id) else None   # an old item with an outside address
    from .routes_media import signed_attachment
    return signed_attachment({"url": p.media_url})["url"]

def product_json(p: M.Product, db: Session | None = None, u: M.User | None = None, owner_view: bool = False) -> dict:
    mine = owner_view or (db is not None and owns(db, u, p))
    return {"id": p.id, "creatorId": p.creator_id, "title": p.title, "desc": p.desc, "price": inr(p.price, p.currency),
            "mediaUrl": file_link(p, db, u) if mine else None, "locked": bool(p.media_url) and not mine, "owned": mine,
            "kind": p.kind, "stock": p.stock, "active": p.active, "demo": p.demo}

@router.get("/store")
def list_store(creator: str | None = Query(default=None, max_length=40), limit: int = Query(100, ge=1), offset: int = Query(0, ge=0),
               u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    gate(db, u, "store")
    q = select(M.Product).where(M.Product.active == True).order_by(M.Product.at.desc(), M.Product.id).offset(offset).limit(min(limit, 100))  # noqa: E712
    if creator: q = q.where(M.Product.creator_id == creator)
    return [product_json(p, db, u) for p in db.scalars(q)]

class ProductIn(BaseModel):
    title: str = Field(min_length=1, max_length=120); desc: str = Field(default="", max_length=2000); price: int = Field(ge=0, le=10_000_000)
    mediaUrl: str | None = Field(default=None, pattern=r"^/media/[\w.-]+$"); kind: Literal["digital", "physical"] = "digital"; stock: int | None = Field(default=None, ge=0)
NO_PHYSICAL = "Physical products aren't supported yet — there is no delivery flow. Sell digital items (files) only."
class ProductPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=120); desc: str | None = Field(default=None, max_length=2000); price: int | None = Field(default=None, ge=0, le=10_000_000)
    mediaUrl: str | None = Field(default=None, pattern=r"^/media/[\w.-]+$"); kind: Literal["digital", "physical"] | None = None; stock: int | None = Field(default=None, ge=0); active: bool | None = None

@router.post("/store/products")
def create_product(b: ProductIn, u: M.User = Depends(require(*CREATORS)), db: Session = Depends(get_db)):
    gate(db, u, "store")
    if b.kind == "physical": raise HTTPException(400, NO_PHYSICAL)
    if b.price > 0 and not b.mediaUrl: raise HTTPException(400, "A paid item needs the file buyers get")
    _own_file(db, b.mediaUrl, u)
    from . import paid_files as PF
    PF.check_file(db, b.mediaUrl, b.price)
    if b.price == 0 and not PF.is_paid(db, PF.mid_of(b.mediaUrl)):
        from .routes_media import mark_public
        mark_public(db, b.mediaUrl, u)  # free items may be public; paid files stay private (signed links for buyers)
    p = M.Product(creator_id=u.id, title=b.title.strip(), desc=b.desc, price=b.price, media_url=b.mediaUrl, kind=b.kind, stock=b.stock)
    db.add(p); db.flush(); audit(db, u.handle, "store.product_create", p.id); db.commit(); return product_json(p, db, u, owner_view=True)

@router.patch("/store/products/{pid}")
def patch_product(pid: str, b: ProductPatch, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    gate(db, u, "store")
    from . import paid_files as PF
    p = PF.lock_item(db, pid)   # two edits at once: the second sees the first one's file and price
    if not p: raise HTTPException(404, "Product not found")
    if p.creator_id != u.id: raise HTTPException(403, "Only the creator can edit this product")
    d = b.model_dump(exclude_unset=True)
    if d.get("kind") == "physical": raise HTTPException(400, NO_PHYSICAL)
    price = d.get("price", p.price)
    from . import paid_files as PF
    PF.before_change(db, p, d.get("mediaUrl", p.media_url), price)
    if "mediaUrl" in d:
        _own_file(db, d["mediaUrl"], u)
        if d["mediaUrl"] != p.media_url or p.price == 0: PF.check_file(db, d["mediaUrl"], price)
        if price == 0 and not PF.is_paid(db, PF.mid_of(d["mediaUrl"])):
            from .routes_media import mark_public
            mark_public(db, d["mediaUrl"], u)
        p.media_url = d.pop("mediaUrl")
    elif price > 0 and p.price == 0: PF.check_file(db, p.media_url, price)
    if price > 0 and not p.media_url: raise HTTPException(400, "A paid item needs the file buyers get")
    for k, v in d.items(): setattr(p, k, v)
    audit(db, u.handle, "store.product_patch", f"{pid} {','.join(b.model_fields_set)}"); db.commit(); return product_json(p, db, u, owner_view=True)

def _own_file(db: Session, url: str | None, u: M.User):
    if not url: return
    mf = db.get(M.MediaFile, url.split("/")[-1].split(".")[0])
    if not mf or mf.owner_id != u.id: raise HTTPException(400, "Upload the file first (your own upload)")

@router.get("/store/products/{pid}/access")
def access(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The file you bought: a short-lived signed link. 403 until the payment is confirmed by the provider."""
    gate(db, u, "store")
    p = db.get(M.Product, pid)
    if not p: raise HTTPException(404, "Product not found")
    if not owns(db, u, p): raise HTTPException(403, "Buy this item to open it")
    if not p.media_url: raise HTTPException(404, "This item has no file")
    from . import paid_files as PF
    url = file_link(p, db, u)
    if not url: raise HTTPException(409, "This free item shares a file people pay for. Ask the creator to upload it separately")
    b = PF.bought(db, p, u)
    return {"productId": p.id, "url": url, **({"newerUrl": _current_link(p, db, u)} if b and b != p.media_url else {})}

@router.get("/me/purchases")
def purchases(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    paid = {o.ref_id: o for o in db.scalars(select(M.Order).where(M.Order.user_id == u.id, M.Order.kind == "product", M.Order.status == "paid"))}
    claimed = set(db.scalars(select(M.StoreClaim.product_id).where(M.StoreClaim.user_id == u.id)))
    ids = set(paid) | claimed
    prods = db.scalars(select(M.Product).where(M.Product.id.in_(ids or {""}))).all()
    return [{**product_json(p, db, u, owner_view=True), "orderId": paid[p.id].id if p.id in paid else None, "paidAt": paid[p.id].paid_at if p.id in paid else None} for p in prods]

class StoreOrderIn(BaseModel): productId: str = Field(max_length=40); provider: Literal["razorpay", "cashfree"] = "razorpay"
@router.post("/store/orders")
def store_order(b: StoreOrderIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    gate(db, u, "store")
    from . import paid_files as PF
    p = PF.lock_item(db, b.productId)
    if not p or not p.active: raise HTTPException(404, "Product not found")
    if p.kind == "physical": raise HTTPException(409, NO_PHYSICAL)
    if p.creator_id == u.id: raise HTTPException(400, "That's your own item")
    if owns(db, u, p): raise HTTPException(409, "You already own this — open it from your purchases")
    if p.stock is not None and p.stock <= 0: raise HTTPException(409, "Sold out")
    if p.price == 0:  # v5: record the claim so free claimers can write Real Talk (no payment order is created)
        if not db.get(M.StoreClaim, (u.id, p.id)):
            db.add(M.StoreClaim(user_id=u.id, product_id=p.id, creator_id=p.creator_id)); audit(db, u.handle, "store.claim_free", p.id); db.commit()
        return {"orderId": None, "status": "free", "payUrl": None, "provider": None, "testMode": False, "message": "This one is free — no payment needed.", "mediaUrl": file_link(p, db, u)}
    return create_order(db, u, kind="product", ref_id=p.id, creator_id=p.creator_id, amount=p.price, currency=p.currency, provider=b.provider, description=p.title, on_created=lambda o: PF.order_time(db, o))

# ---------- admin moderation ----------
from .perms import perm
STAFF = perm("finance")
@router.get("/admin/store")
def admin_store(limit: int = Query(100, ge=1), offset: int = Query(0, ge=0), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    prods = db.scalars(select(M.Product).order_by(M.Product.at.desc(), M.Product.id).offset(offset).limit(min(limit, 100))).all()
    users = {u.id: u.handle for u in db.scalars(select(M.User).where(M.User.id.in_({p.creator_id for p in prods})))} if prods else {}
    return {"products": [{**product_json(p, db, a, owner_view=True), "creatorHandle": users.get(p.creator_id)} for p in prods],
            "orders": [order_json(o) for o in db.scalars(select(M.Order).where(M.Order.kind == "product").order_by(M.Order.at.desc()).limit(100))]}

@router.post("/admin/store/products/{pid}/file")
def admin_file(pid: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """The item's file for staff, for one hour. Written to the audit log each time."""
    from . import paid_files as PF
    p = db.get(M.Product, pid); m = db.get(M.MediaFile, PF.mid_of(p.media_url) or "") if p else None
    if not m: raise HTTPException(404, "This item has no file")
    audit(db, a.handle, "store.file_opened", pid); db.commit()
    if not PF.items(db, m): return {"url": file_link(p, db, a)}
    return {"url": PF.link_for(p.media_url, p.id if p.id in PF.items(db, m) else PF.items(db, m)[0], a.id, staff=True)}

class AdminProductPatch(BaseModel): active: bool
@router.patch("/admin/store/products/{pid}")
def admin_patch_product(pid: str, b: AdminProductPatch, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    p = db.get(M.Product, pid)
    if not p: raise HTTPException(404, "Product not found")
    p.active = b.active; audit(db, a.handle, "store.moderate", f"{pid} active={b.active}"); db.commit(); return product_json(p, db, a, owner_view=True)
