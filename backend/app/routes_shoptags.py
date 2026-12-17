"""Shopping tags on Drops (vlq #118): a post's author tags up to 5 Stash products; viewers tap a tag to open the product.

No new table: tags live in Post.canvas["products"] as product ids (canvas is the post's layer JSON).
Rules:
- Switch features.shoppingTags (and Stash itself, features.store). Off → tags are neither saved nor shown.
- Only the author tags. Each product must be active and belong to the author, to the post's collab co-creator, or be a pick of the author from a store that allows it (shop_creators).
- Viewers only get products that are still active; inactive/deleted products silently drop out.
- Teens can't tag products (no commerce on under-18 posts), and tags never appear on Hush.

  PUT /posts/{pid}/products {productIds: [...≤5]}   (author)  → {products:[...]}
  GET /posts/{pid}/products                          (anyone who can see the post) → {products:[...]}
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit
from .ratelimit import write_limit

router = APIRouter()
MAX_TAGS = 5


def _on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return feature(db, u, "shoppingTags") and (feature(db, u, "store") or _shop(db, u))

def _shop(db: Session, u: M.User) -> bool:
    from .shop_base import on
    return on(db, u, "shopPosts")

def _cards(db: Session, ids: list[str], u: M.User) -> list[dict]:
    """Products of the Stash, and products of the shop as this person may see them now (shop_creators.cards)."""
    from .models_shop import ShopItem
    from .realtime import feature
    from .routes_store import product_json
    from .shop_creators import cards
    if not ids: return []
    shop = set(db.scalars(select(ShopItem.product_id).where(ShopItem.product_id.in_(ids)))); got = cards(db, u, [i for i in ids if i in shop])
    rows = {p.id: p for p in db.scalars(select(M.Product).where(M.Product.id.in_(ids), M.Product.id.not_in(shop), M.Product.active == True))} if feature(db, u, "store") else {}  # noqa: E712
    return [got[i] if i in got else {k: v for k, v in product_json(rows[i]).items() if k in ("id", "creatorId", "title", "price", "mediaUrl", "kind", "demo")} | ({"orderInChat": True} if rows[i].kind == "physical" else {}) for i in ids if i in got or i in rows]      # R164: a shop's thing opens its cart, never a payment

class TagsIn(BaseModel): productIds: list[str] = Field(default_factory=list, max_length=20)   # the hard ceiling; the admin value is checked in set_tags (R96)

@router.put("/posts/{pid}/products")
def set_tags(pid: str, b: TagsIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    if not _on(db, u): raise HTTPException(403, "Shopping tags are switched off")
    p = db.get(M.Post, pid)
    if not p or p.author_id != u.id: raise HTTPException(404, "Post not found")
    from .adult import need_adult; need_adult(u, "Product tags are for adults")
    ids = list(dict.fromkeys(i.strip() for i in b.productIds if i.strip()))
    from .user_app import setting as _st
    mx = int(_st(db, "limits.shopTagsMax", u) or MAX_TAGS)   # R96: admin value
    if len(ids) > mx: raise HTTPException(422, f"At most {mx} product tags per post")
    from .shop_creators import may_pick
    owners = {u.id}
    if p.collab:
        from .v2common import find_by_handle
        if (co := find_by_handle(db, p.collab)): owners.add(co.id)
    if ids:
        rows = {x.id: x for x in db.scalars(select(M.Product).where(M.Product.id.in_(ids)))}
        for i in ids:
            pr = rows.get(i)
            if not pr or not pr.active: raise HTTPException(400, f"Product {i} isn't available")
            if pr.creator_id not in owners and not may_pick(db, u, i): raise HTTPException(403, "You can tag only your own products or your collab partner's")
    cv = dict(p.canvas or {})
    if ids: cv["products"] = ids
    else: cv.pop("products", None)
    p.canvas = cv or None
    audit(db, u.handle, "post.products", f"{pid} {','.join(ids) or '-'}"); db.commit()
    return {"products": _cards(db, ids, u)}

@router.get("/posts/{pid}/products")
def get_tags(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u): return {"products": []}
    from .routes_feed import viewable_post
    p = viewable_post(db, pid, u)
    return {"products": _cards(db, list((p.canvas or {}).get("products") or []), u)}
