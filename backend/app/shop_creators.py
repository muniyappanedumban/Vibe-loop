"""Buying from a video or a post, and creators in the shop (owner's yes, 16 Dec: shop page "Creators and ads"). Switches shopPosts and shopCreators under `shop`, both OFF.
No new table and no second system: the tags are routes_shoptags (Post.canvas["products"]), a creator's share is creator_affiliate, a creator's own product is a store with one product.
  GET  /shop/taggable                         what I may tag: my own products and my picks from stores that allow it
  POST /posts/{pid}/products/{id}/open        somebody opens a product on a post: the maker of the post counts as the one who showed it
  GET  /shop/products/{id}/posts              videos and posts that show this product
  GET  /shop/corner/{userId}                  a creator's corner: own products and picks · PUT /shop/corner/picks {productId, on}"""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_base as B, shop_view as V
from .db import get_db
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["shop"]); POSTS, CREATORS = "shopPosts", "shopCreators"
DISCLOSE = "The person who shows this may earn when you buy it."


def cards(db: Session, u: M.User, ids: list[str], part: str = POSTS) -> dict[str, dict]:
    """The shop's products among these, as this person may see them. A product of the shop that can't be seen now is simply not there."""
    if not ids or not B.on(db, u, part): return {}
    rows = V.many(db, u, ids); L = V.Look(db, u).load(rows); out = {}
    for i, p, s in rows:
        if i.age18 and not _adult(u): continue
        c = L.card(i, p, s); out[p.id] = {"id": p.id, "creatorId": s.owner_id, "title": p.title, "kind": p.kind, "demo": p.demo, "mediaUrl": None, "price": _inr(c["price"]), "shop": True, "picture": c["picture"], "was": c["was"], "stock": c["stock"], "store": c["store"]}
    return out

def _adult(u: M.User) -> bool:
    from .adult import is_known_adult
    return is_known_adult(u)

def _inr(n: int | None) -> dict:
    from .routes_store import inr
    return inr(n, "INR") if n is not None else {"amount": 0, "currency": "INR", "display": "Ask the price"}


def my_links(db: Session, uid: str) -> list[dict]:
    r = db.get(M.KV, ("aff_by", uid)); codes = list((r.value if r else {}).get("codes") or [])
    return sorted((x.value for x in db.scalars(select(M.KV).where(M.KV.ns == "aff_link", M.KV.key.in_(codes))) if not x.value.get("paused")), key=lambda x: -x["at"]) if codes else []

def may_pick(db: Session, u: M.User, pid: str) -> bool:
    """Somebody else's product: only with my own link to it, which the store allowed, and while the store still allows it."""
    ok = db.get(M.KV, ("aff_prod", pid)); return B.on(db, u, CREATORS) and bool(ok and ok.value.get("on")) and any(x["product"] == pid for x in my_links(db, u.id))


@router.get("/shop/taggable")
def taggable(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not B.on(db, u, POSTS): return {"own": [], "picks": []}
    own = list(db.scalars(select(S.ShopItem.product_id).join(S.ShopStore, S.ShopStore.id == S.ShopItem.store_id).where(S.ShopStore.owner_id == u.id, S.ShopItem.state == "live").order_by(S.ShopItem.at.desc()).limit(100)))
    picks = [x["product"] for x in my_links(db, u.id) if not x.get("hidden")][:100] if B.on(db, u, CREATORS) else []; got = cards(db, u, [*own, *picks])
    return {"own": [got[i] for i in own if i in got], "picks": [got[i] for i in picks if i in got and may_pick(db, u, i)]}


@router.post("/posts/{pid}/products/{prod}/open")
def opened(pid: str, prod: str, u: M.User = Depends(write_limit("pref")), db: Session = Depends(get_db)):
    from .creator_affiliate import note_open
    from .routes_feed import viewable_post
    p = viewable_post(db, pid, u)
    if prod not in ((p.canvas or {}).get("products") or []) or prod not in cards(db, u, [prod]): raise HTTPException(404, "This product isn't sold any more")
    x = next((x for x in my_links(db, p.author_id) if x["product"] == prod), None)
    if x and B.on(db, u, CREATORS): note_open(db, u, x); db.commit()
    return {"id": prod}


@router.get("/shop/products/{prod}/posts")
def seen_in(prod: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The store's own posts and those of people with a link to it; only posts this person may open."""
    from .routes_feed import viewable_post
    mk = B.on(db, u, CREATORS); r = V.one(db, u, prod) if B.on(db, u, POSTS) or mk else None
    if not r: raise HTTPException(404, "This isn't sold any more")
    makers = {r[2].owner_id}
    if mk and (k := db.get(M.KV, ("aff_of", prod))): makers |= set(k.value.get("by") or [])
    out = []
    ok = db.get(M.KV, ("aff_prod", prod)) if mk and r[2].owner_id != u.id else None      # may I add it to my picks: None = the store doesn't allow it, so no button
    pick = any(x["product"] == prod and not x.get("hidden") for x in my_links(db, u.id)) if ok and ok.value.get("on") else None
    if not B.on(db, u, POSTS): return {"items": [], "pick": pick}
    for p in db.scalars(select(M.Post).where(M.Post.author_id.in_(makers), M.Post.canvas.is_not(None)).order_by(M.Post.at.desc()).limit(300)):
        if prod not in ((p.canvas or {}).get("products") or []): continue
        try: viewable_post(db, p.id, u)
        except HTTPException: continue
        a = db.get(M.User, p.author_id); out.append({"id": p.id, "kind": p.kind, "text": (p.text or "")[:120], "by": a.name or a.handle})
        if len(out) == 12: break
    return {"items": out, "pick": pick}


@router.get("/shop/corner/{uid}")
def corner(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .leaving import gone_for
    from .v2common import blocked_between
    B.need(db, u, CREATORS); who = db.get(M.User, uid[:40])
    if not who or who.suspended or gone_for(u, who) or (who.id != u.id and blocked_between(db, u.id, who.id)): raise HTTPException(404, "Not found")
    own = list(db.scalars(select(S.ShopItem.product_id).join(S.ShopStore, S.ShopStore.id == S.ShopItem.store_id).where(S.ShopStore.owner_id == who.id, S.ShopStore.state == "open", S.ShopItem.state == "live").order_by(S.ShopItem.at.desc()).limit(60)))
    links = [x["product"] for x in my_links(db, who.id) if not x.get("hidden")][:60]; on = {k.key for k in db.scalars(select(M.KV).where(M.KV.ns == "aff_prod", M.KV.key.in_(links))) if k.value.get("on")}
    rows = V.many(db, u, [*own, *(i for i in links if i in on)]); L = V.Look(db, u).load(rows); got = {p.id: L.card(i, p, s) for i, p, s in rows if not i.age18 or _adult(u)}
    return {"user": {"id": who.id, "name": who.name or who.handle, "handle": who.handle}, "mine": who.id == u.id, "products": [got[i] for i in own if i in got], "picks": [got[i] for i in links if i in on and i in got], "disclosure": DISCLOSE}


class PickIn(BaseModel): productId: str = Field(max_length=40); on: bool

@router.put("/shop/corner/picks")
def pick(b: PickIn, req: Request, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    """On: my own link to this product (the same one again if I had it). Off: not shown in my corner; what was bought through it stays counted."""
    from .creator_affiliate import LinkIn, make
    from .kvutil import kv_lock
    B.need(db, u, CREATORS)
    if b.on:
        from .adult import need_adult
        need_adult(u, "Picks are for adults")
        if not V.one(db, u, b.productId): raise HTTPException(404, "This isn't sold any more")
        make(LinkIn(productId=b.productId), req, u, db)
    for x in my_links(db, u.id):
        if x["product"] == b.productId: r = kv_lock(db, "aff_link", x["code"], x); r.value = {**r.value, "hidden": not b.on}; audit(db, u.handle, "shop.pick", f"{b.productId} {'on' if b.on else 'off'}")
    db.commit(); return {"productId": b.productId, "on": b.on}
