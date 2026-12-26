"""v3 "Stash": creator store. Gated by features money && store.

HGV2-D2 (vlq #147): digital items only — there is no shipping/delivery flow, so physical products are refused (and
existing ones can't be bought). What a buyer pays for is the file: the listing shows it only to its creator, people who
paid (paid order) or claimed it (free item); everyone else sees `locked`. Paid files are never made public — buyers get
a short-lived signed link from GET /store/products/{id}/access; GET /me/purchases lists what you own."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, require, audit
from .price_check import note
from .routes_money import gate, inr, create_order, order_json

router = APIRouter()
from . import product_variants as PV  # noqa: E402  R72 colours: price, stock, file
from . import paid_files as PF  # noqa: E402  HGV2-23 preview / history / revoke / watermark / rights
router.include_router(PF.router)
CREATORS = ("creator", "owner")

def owns(db: Session, u: M.User | None, p: M.Product) -> bool:
    if not u: return False
    if u.id == p.creator_id: return True
    if PF.revoked(db, u.id, p.id): return False  # access removed by the creator or finance (chargeback, abuse)
    if db.get(M.StoreClaim, (u.id, p.id)): return True
    return db.scalar(select(M.Order.id).where(M.Order.user_id == u.id, M.Order.kind == "product", M.Order.ref_id == p.id, M.Order.status == "paid").limit(1)) is not None

def owned(db: Session, u: M.User, ps: list[M.Product]) -> set[str]:
    """owns() for a page of products: the same rules, each asked once for all of them."""
    R, O, ids = PF.ProductRevocation, M.Order, [p.id for p in ps]
    gone = set(db.scalars(select(R.product_id).where(R.user_id == u.id, R.product_id.in_(ids))))
    got = set(db.scalars(select(M.StoreClaim.product_id).where(M.StoreClaim.user_id == u.id, M.StoreClaim.product_id.in_(ids)))) \
        | set(db.scalars(select(O.ref_id).where(O.user_id == u.id, O.kind == "product", O.ref_id.in_(ids), O.status == "paid")))
    return {p.id for p in ps if p.creator_id == u.id} | (got - gone)

def file_link(p: M.Product, url: str | None = None) -> str | None:
    url = url or p.media_url
    if not url: return None
    from .routes_media import signed_attachment
    from .config import STORE_LINK_TTL_SEC
    return signed_attachment({"url": url}, STORE_LINK_TTL_SEC)["url"]      # a refund or a block ends it within this time

def product_json(p: M.Product, db: Session | None = None, u: M.User | None = None, owner_view: bool = False, mine: bool | None = None) -> dict:
    if mine is None: mine = owner_view or (db is not None and owns(db, u, p))      # a list has asked for all of its lines: owned()
    return {"id": p.id, "creatorId": p.creator_id, "title": p.title, "desc": p.desc, "price": inr(p.price, p.currency),
            "mediaUrl": file_link(p) if mine else None, "previewUrl": p.preview_url, "rightsDeclared": p.rights_declared_at is not None, "locked": bool(p.media_url) and not mine, "owned": mine,
            "kind": p.kind, "stock": p.stock, "active": p.active, "demo": p.demo}

@router.get("/store")
def list_store(creator: str | None = Query(default=None, max_length=40), limit: int = Query(100, ge=1), offset: int = Query(0, ge=0),
               u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    gate(db, u, "store")
    from .leaving import LIST   # leaving creators are left out inside the query, not from a list of everybody leaving
    q = select(M.Product).where(M.Product.creator_id.not_in(select(M.KV.key).where(M.KV.ns == LIST, M.KV.key != u.id)), M.Product.active == True).order_by(M.Product.at.desc(), M.Product.id).offset(offset).limit(min(limit, 100))  # noqa: E712
    if creator: q = q.where(M.Product.creator_id == (u.id if creator == "me" else creator))
    ps = list(db.scalars(q)); have = owned(db, u, ps)
    return [product_json(p, db, u, mine=p.id in have) for p in ps]

class ProductIn(BaseModel):
    title: str = Field(min_length=1, max_length=120); desc: str = Field(default="", max_length=2000); price: int = Field(ge=0, le=10_000_000)
    mediaUrl: str | None = Field(default=None, pattern=r"^/media/[\w.-]+$"); kind: Literal["digital", "physical"] = "digital"; stock: int | None = Field(default=None, ge=0)
    previewUrl: str | None = Field(default=None, pattern=r"^/media/[\w.-]+$")
    rightsDeclared: bool = False  # "I own or have the rights to sell this file" — required for paid items
RIGHTS = "Confirm you own or have the rights to sell this file (rightsDeclared: true)"
NO_PHYSICAL = "Physical products aren't supported yet — there is no delivery flow. Sell digital items (files) only."
def _physical(db: Session, u: M.User, media: str | None):
    """R163: a shop's things (not files) go in its catalogue and are ordered in a chat, never paid here. features.bizCatalog OFF; only a business."""
    from . import biz_tools as BT
    if not BT._on(db, u, "bizCatalog") or not BT.is_business(db, u.id): raise HTTPException(400, NO_PHYSICAL)
    if media: raise HTTPException(400, "A shop item has no file to download: use a preview picture")
class ProductPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=120); desc: str | None = Field(default=None, max_length=2000); price: int | None = Field(default=None, ge=0, le=10_000_000)
    mediaUrl: str | None = Field(default=None, pattern=r"^/media/[\w.-]+$"); kind: Literal["digital", "physical"] | None = None; stock: int | None = Field(default=None, ge=0); active: bool | None = None
    previewUrl: str | None = Field(default=None, pattern=r"^/media/[\w.-]+$"); rightsDeclared: bool | None = None

@router.post("/store/products")
def create_product(b: ProductIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if b.kind == "digital": require(*CREATORS)(u); gate(db, u, "store")      # a shop item is never paid here: it needs no creator role and no open store
    from .trust import start_activity; start_activity(db, u, "seller")
    if b.kind == "physical": _physical(db, u, b.mediaUrl)
    from .price_book import within_range; within_range(db, "store_item", b.price)      # L865: the admin's range, when set
    if b.kind == "digital" and b.price > 0 and not b.mediaUrl: raise HTTPException(400, "A paid item needs the file buyers get")
    if b.kind == "digital" and b.price > 0 and not b.rightsDeclared: raise HTTPException(400, RIGHTS)
    _own_file(db, b.mediaUrl, u); _own_file(db, b.previewUrl, u)
    if b.previewUrl:
        from .routes_media import mark_public
        mark_public(db, b.previewUrl, u)  # the sample is public by design
    if b.price == 0:
        from .routes_media import mark_public
        mark_public(db, b.mediaUrl, u)  # free items may be public; paid files stay private (signed links for buyers)
    p = M.Product(creator_id=u.id, title=b.title.strip(), desc=b.desc, price=b.price, media_url=b.mediaUrl, kind=b.kind, stock=b.stock,
                  preview_url=b.previewUrl, rights_declared_at=M.now_ms() if b.rightsDeclared else None)
    db.add(p); db.flush()
    from .routes_media import sync_paid; sync_paid(db, [p.media_url])  # R114 port: a paid file opens only for its owner or through a signed link
    audit(db, u.handle, "store.product_create", f"{p.id} rights={'declared' if b.rightsDeclared else 'n/a'}"); db.commit(); return {**product_json(p, owner_view=True), "priceNote": note(db, u, p)}

@router.patch("/store/products/{pid}")
def patch_product(pid: str, b: ProductPatch, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.get(M.Product, pid); thing = bool(p and p.creator_id == u.id and p.kind == "physical" and b.kind in (None, "physical"))
    if not thing: gate(db, u, "store")
    if not p: raise HTTPException(404, "Product not found")
    if p.creator_id != u.id: raise HTTPException(403, "Only the creator can edit this product")
    from .models_shop import ShopItem
    if db.get(ShopItem, pid): raise HTTPException(409, "This product is in your shop. Change it there")      # its name and pictures are checked by staff there
    d = b.model_dump(exclude_unset=True)
    if (d.get("kind") or p.kind) == "physical": _physical(db, u, d.get("mediaUrl"))
    price = d.get("price", p.price); old = p.media_url
    if "price" in d: from .price_book import within_range; within_range(db, "store_item", price)
    if "mediaUrl" in d:
        _own_file(db, d["mediaUrl"], u)
        if price == 0:
            from .routes_media import mark_public
            mark_public(db, d["mediaUrl"], u)
        p.media_url = d.pop("mediaUrl")
    if not thing and price > 0 and not p.media_url: raise HTTPException(400, "A paid item needs the file buyers get")
    if d.pop("rightsDeclared", None): p.rights_declared_at = p.rights_declared_at or M.now_ms()
    if not thing and price > 0 and not p.rights_declared_at: raise HTTPException(400, RIGHTS)
    if "previewUrl" in d:
        _own_file(db, d["previewUrl"], u)
        if d["previewUrl"]:
            from .routes_media import mark_public
            mark_public(db, d["previewUrl"], u)
        p.preview_url = d.pop("previewUrl")
    for k, v in d.items(): setattr(p, k, v)
    db.flush(); from .routes_media import sync_paid; sync_paid(db, [p.media_url, old])   # R114 port: the file sold now, and the one it replaced
    audit(db, u.handle, "store.product_patch", f"{pid} {','.join(b.model_fields_set)}"); db.commit(); return {**product_json(p, owner_view=True), "priceNote": note(db, u, p) if "price" in d else None}

def _own_file(db: Session, url: str | None, u: M.User):
    if not url: return
    mf = db.get(M.MediaFile, url.split("/")[-1].split(".")[0])
    if not mf or mf.owner_id != u.id: raise HTTPException(400, "Upload the file first (your own upload)")

@router.get("/store/products/{pid}/access")
def access(pid: str, mode: Literal["open", "download"] = "open", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The file you bought: a short-lived signed link. 403 until the payment is confirmed by the provider (or after a
    revoke). Every open / download is logged for the buyer's history; the link carries a watermark label."""
    gate(db, u, "store")
    p = db.get(M.Product, pid)
    if not p: raise HTTPException(404, "Product not found")
    if not owns(db, u, p): raise HTTPException(403, "Buy this item to open it")
    if not p.media_url: raise HTTPException(404, "This item has no file")
    if u.id != p.creator_id: PF.log(db, p.id, u.id, mode)
    wm = PF.watermark(db, u, p); db.commit()
    return {"productId": p.id, "url": file_link(p, PV.file_for(db, u, p)), "mode": mode, "watermark": wm,
            "watermarkNote": "Shown over the file in the app to discourage sharing; it can't stop a determined copier."}

@router.get("/me/purchases")
def purchases(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    paid = {o.ref_id: o for o in db.scalars(select(M.Order).where(M.Order.user_id == u.id, M.Order.kind == "product", M.Order.status == "paid"))}
    claimed = set(db.scalars(select(M.StoreClaim.product_id).where(M.StoreClaim.user_id == u.id)))
    ids = set(paid) | claimed; ids -= set(db.scalars(select(PF.ProductRevocation.product_id).where(PF.ProductRevocation.user_id == u.id)))
    prods = db.scalars(select(M.Product).where(M.Product.id.in_(ids or {""}))).all()
    return [{**product_json(p, owner_view=True), "orderId": paid[p.id].id if p.id in paid else None, "paidAt": paid[p.id].paid_at if p.id in paid else None} for p in prods]

STOCK_HOLD_MS = 30 * 60_000   # an opened payment page keeps its item this long; the link itself lives a day

def reserved(db: Session, p: M.Product, but_user: str) -> int:
    """Items others are paying for now, or may have paid (their answer isn't known yet)."""
    from .money_limits import link_ttl_ms
    from .pay_orders import UNRESOLVED
    now = M.now_ms(); O = M.Order
    return db.scalar(select(func.count(func.distinct(O.user_id))).where(O.kind == "product", O.ref_id == p.id, O.user_id != but_user, or_(
        and_(O.status == "created", O.at > now - STOCK_HOLD_MS), and_(O.status.in_(UNRESOLVED), O.at > now - link_ttl_ms(db))))) or 0

def _meet(db: Session, u: M.User, p: M.Product):
    """For anything new between the two; an order that was begun stays as it is."""
    from .leaving import gone_for
    from .v2common import blocked_between
    if gone_for(u, db.get(M.User, p.creator_id)) or blocked_between(db, u.id, p.creator_id): raise HTTPException(404, "Product not found")

def keep_one(db: Session, u: M.User, pid: str, skip_stock: bool = False):
    """Called in the order's own transaction: under the product's lock, so two buyers of the last item take turns. The second gets no order."""
    p = db.get(M.Product, pid, with_for_update=True, populate_existing=True)
    if not p or not p.active: raise HTTPException(404, "Product not found")
    _meet(db, u, p)
    if skip_stock: return      # R72: the chosen colour keeps its own stock (checked in product_variants.pick)
    if p.stock is not None and p.stock <= 0: raise HTTPException(409, "Sold out")
    if p.stock is not None and p.stock <= reserved(db, p, u.id): raise HTTPException(409, "Someone is paying for the last one right now. Try again in half an hour")

class StoreOrderIn(BaseModel): productId: str = Field(max_length=40); provider: Literal["razorpay", "cashfree"] | None = None; variantId: str | None = Field(default=None, max_length=20)   # R72 productVariants
@router.post("/store/orders")
def store_order(b: StoreOrderIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    gate(db, u, "store")
    p = db.get(M.Product, b.productId)
    if not p or not p.active: raise HTTPException(404, "Product not found")
    if p.kind == "physical": raise HTTPException(409, NO_PHYSICAL)
    if p.creator_id == u.id: raise HTTPException(400, "That's your own item")
    if p.kind == "physical": raise HTTPException(409, "Order this in a chat with the shop")
    if PF.revoked(db, u.id, p.id): raise HTTPException(403, "Your access to this item was removed. Contact support")
    if owns(db, u, p): raise HTTPException(409, "You already own this — open it from your purchases")
    v = PV.pick(db, u, p, b.variantId); own_stock = v is not None and v.get("stock") is not None   # R72: a colour's own price and stock (server's, never the app's)
    if not own_stock and p.stock is not None and p.stock <= 0: raise HTTPException(409, "Sold out")
    amount = PV.price(p, v)
    if amount == 0:  # v5: record the claim so free claimers can write Real Talk (no payment order is created)
        _meet(db, u, p)
        p = db.get(M.Product, p.id, with_for_update=True, populate_existing=True)      # one after another: the last one goes to one person, a double tap takes one
        if not p or not p.active or PV.price(p, v) != amount: raise HTTPException(409, "This item has just changed. Please open it again")
        if not db.get(M.StoreClaim, (u.id, p.id)):
            PV.remember(db, u.id, f"claim-{p.id}", p, v)
            if not PV.take_stock(db, u.id, f"claim-{p.id}") and p.stock is not None:
                if p.stock <= 0: raise HTTPException(409, "Sold out")
                p.stock -= 1
            db.add(M.StoreClaim(user_id=u.id, product_id=p.id, creator_id=p.creator_id)); audit(db, u.handle, "store.claim_free", p.id); db.commit()
        return {"orderId": None, "status": "free", "payUrl": None, "provider": None, "testMode": False, "message": "This one is free — no payment needed.", "mediaUrl": file_link(p, PV.file_for(db, u, p))}
    def made(o):
        keep_one(db, u, p.id, skip_stock=own_stock)
        if own_stock: PV.hold(db, u, p, v)      # the colour's own last pieces: open payment pages of others count (money read, vibeloop3)
        PV.remember(db, u.id, o.id, p, v)
    return create_order(db, u, kind="product", ref_id=p.id, creator_id=p.creator_id, amount=amount, currency=p.currency, provider=b.provider, description=p.title + (f" ({v['name']})" if v else ""),
                        on_created=made, same=lambda o: PV.colour_of(db, u.id, o.id) == (v["id"] if v else None))

# ---------- admin moderation ----------
from .perms import perm
STAFF = perm("finance")
@router.get("/admin/store")
def admin_store(limit: int = Query(100, ge=1), offset: int = Query(0, ge=0), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    prods = db.scalars(select(M.Product).order_by(M.Product.at.desc(), M.Product.id).offset(offset).limit(min(limit, 100))).all()
    users = {u.id: u.handle for u in db.scalars(select(M.User).where(M.User.id.in_({p.creator_id for p in prods})))} if prods else {}
    from .models_shop import ShopItem
    theirs = set(db.scalars(select(ShopItem.product_id).where(ShopItem.product_id.in_([p.id for p in prods])))) if prods else set()      # a store's: decided on the Shop page
    from .staff_security import may_see
    cut = {} if may_see(db, a, "finance.write", "content.write") else {"mediaUrl": None}      # a link that opens the paid file
    return {"products": [{**product_json(p, owner_view=True), **cut, "creatorHandle": users.get(p.creator_id), "inShop": p.id in theirs} for p in prods],
            "orders": [order_json(o, staff=True) for o in db.scalars(select(M.Order).where(M.Order.kind == "product").order_by(M.Order.at.desc()).limit(100))]}

class AdminProductPatch(BaseModel): active: bool
@router.patch("/admin/store/products/{pid}")
def admin_patch_product(pid: str, b: AdminProductPatch, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    p = db.get(M.Product, pid)
    if not p: raise HTTPException(404, "Product not found")
    from .models_shop import ShopItem
    if db.get(ShopItem, pid): raise HTTPException(409, "This product belongs to a store. Decide about it on the Shop page, under Products")      # its checks and its reason are kept there
    p.active = b.active; audit(db, a.handle, "store.moderate", f"{pid} active={b.active}"); db.commit(); return product_json(p, owner_view=True)
