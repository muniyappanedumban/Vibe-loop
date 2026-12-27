"""Products and paid posts on a Hood's board (owner's shop page, version 23). It grows from the Tribe Board (town_board.py) and the shop's banners (shop_banners.py); no second board, no second ad system.
  PUT  /towns/{tid}/board/shop {products?, paid?}     the Hood's owner and admins: who may put products here (none, staff, members) and whether paid posts may be shown
  POST /towns/{tid}/board/products {productId, text}  somebody who works in the store of that product; the board's own room, and a number of products for each store
  DELETE /towns/{tid}/board/products/{bid}            the same people take their own away; the Hood's owner and admins remove anything as before
GET /towns/{tid}/board/posts carries the products (board()); a product that can't be seen now takes its post off the list, and it comes back with the product.
Paid: the place "hood" of shop_banners, only in an open Hood (never in a private one), only when its admins did not refuse, and only between posts: less than `every` posts, no paid one.
Switches: shop + shopHoods + townBoard (OFF). Kept: KV townboardshop "<tid>" {products, paid}; the product's id stands with the post in KV townboard. No person is kept."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_base as B, town_board as TB, town_common as C
from .db import get_db
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["shop", "towns"]); PART, CFG = "shopHoods", "townboardshop"; DEF = {"products": "none", "paid": True}
B.NUMBERS.update({"hoodProducts": (3, 1, 20, "Products one store can have on one Hood's board")})


def on(db: Session, u: M.User) -> bool: return B.on(db, u, PART)
def rules(db: Session, tid: str) -> dict: return C.cfg(db, CFG, tid, DEF)

def my_stores(db: Session, u: M.User) -> set[str]: return {s.id for s, role in B.mine(db, u) if role in ("owner", "manager", "products") and s.state == "open"}

def _store_of(db: Session, ids) -> dict[str, str]: return dict(db.execute(select(S.ShopItem.product_id, S.ShopItem.store_id).where(S.ShopItem.product_id.in_(ids))).all()) if ids else {}

def board(db: Session, u: M.User, t: M.Town, role: str, metas: dict) -> tuple[dict, dict]:
    """(post -> its product as this person sees it, what this person may do). A post with a product that isn't in the first part is not shown."""
    from .shop_creators import cards
    if not on(db, u): return {}, {}
    ids = {bid: m["product"] for bid, m in metas.items() if m.get("product")}; seen = cards(db, u, list(set(ids.values())), PART); stores = my_stores(db, u); where = _store_of(db, set(ids.values())); r = rules(db, t.id)
    may = bool(stores) and (r["products"] == "members" or (r["products"] == "staff" and role in C.STAFF))
    return {bid: {**seen[p], "mine": where.get(p) in stores} for bid, p in ids.items() if p in seen}, {"mayShow": may, "open": t.open and not t.approval, **(r if role in C.STAFF else {})}


class RulesIn(BaseModel): products: Literal["none", "staff", "members"] | None = None; paid: bool | None = None

@router.put("/towns/{tid}/board/shop")
def set_rules(tid: str, b: RulesIn, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    TB._on(db, u); B.need(db, u, PART); t, _ = C.staff(db, tid, u); v = {**rules(db, t.id), **b.model_dump(exclude_none=True)}
    db.merge(M.KV(ns=CFG, key=t.id, value=v)); audit(db, u.handle, "town.board_shop", f"{t.id} products={v['products']} paid={v['paid']}"); db.commit(); return v


class ProductIn(BaseModel): productId: str = Field(max_length=40); text: str = Field("", max_length=300)

@router.post("/towns/{tid}/board/products")
def show(tid: str, b: ProductIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .shop_creators import cards
    TB._on(db, u); B.need(db, u, PART); db.get(M.Town, tid, with_for_update=True); t, mem = C.member(db, tid, u); r = rules(db, t.id); st = _store_of(db, [b.productId]).get(b.productId)
    if st not in my_stores(db, u): raise HTTPException(404, "This product is not yours")
    if not (r["products"] == "members" or (r["products"] == "staff" and mem.role in C.STAFF)): raise HTTPException(403, "This Hood doesn't take products")
    card = cards(db, u, [b.productId], PART).get(b.productId)
    if not card: raise HTTPException(409, "This product is not in the shop now")
    TB.check_room(db, u, t); posts = db.scalars(select(M.TownBoard.id).where(M.TownBoard.town_id == t.id)).all()
    here = {k.key: (k.value or {}).get("product") for k in db.scalars(select(M.KV).where(M.KV.ns == TB.NS, M.KV.key.in_(posts)))} if posts else {}; here = {k: p for k, p in here.items() if p}
    if b.productId in here.values(): raise HTTPException(409, "It is on the board already")
    stores = _store_of(db, set(here.values())); most = B.setting(db, "hoodProducts")
    if sum(stores.get(p) == st for p in here.values()) >= most: raise HTTPException(409, f"A store can have {most} on this board. Take one away first")
    text = b.text.strip() or card["title"]; x = M.TownBoard(town_id=t.id, text=text); db.add(x); db.flush()
    if t.open and not t.approval:
        from . import safety_words; safety_words.look(db, u, "hush", text, f"hood:{t.id}:{x.id}")
    db.merge(M.KV(ns=TB.NS, key=x.id, value={"town": t.id, "pinned": False, "product": b.productId})); audit(db, u.handle, "town.board_product", f"{t.id} {x.id} {b.productId}"); db.commit()
    return {"id": x.id, "text": x.text, "at": x.at, "product": {**card, "mine": True}}


@router.delete("/towns/{tid}/board/products/{bid}")
def take_away(tid: str, bid: str, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    """Also when the part or the product is off now: what a store put up, it can always take down."""
    TB._on(db, u); t, _ = C.member(db, tid, u); x = TB._post(db, t, bid); p = TB._meta(db, x.id).get("product"); st = _store_of(db, [p]).get(p) if p else None
    if not st or st not in {s.id for s, role in B.mine(db, u) if role in ("owner", "manager", "products")}: raise HTTPException(404, "Not found")
    TB.forget_post(db, x.id); db.delete(x); audit(db, u.handle, "town.board_product_off", f"{t.id} {bid}"); db.commit(); return {"ok": True}


def paid_here(db: Session, u: M.User, tid: str, every: int) -> bool:
    """May a paid post be shown to this person on this Hood's board? Asked by shop_banners."""
    from .realtime import feature
    if not tid or not on(db, u) or not feature(db, u, "townBoard"): return False
    try: t, _ = C.member(db, tid, u)
    except HTTPException: return False
    return bool(t.open and not t.approval and rules(db, t.id)["paid"]) and (db.scalar(select(func.count()).select_from(M.TownBoard).where(M.TownBoard.town_id == t.id)) or 0) >= max(8, every)
