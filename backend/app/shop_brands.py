"""Brand check and false reviews (owner 16 Dec; shop page "Brand check" and "Reviews can't be bought"). Under `shop`, OFF.

A product that carries a brand stays out of the shop until a person of the staff has seen a paper: the trade mark, or a letter or bill that says the store may sell it.
  GET  /shop/stores/{sid}/brands                     what was sent and what was answered
  POST /shop/stores/{sid}/brands {brand, as, papers}   as: own (I am the brand) | seller (I am allowed to sell it)
  state(db, store_id, brand, title) -> "none" | "ask" | "waiting" | "yes" | "no"     asked by the products file before anything goes live ("none" and "yes" may)
The papers are private: the store's people who sent them and the staff of this desk. They are deleted with the account.
False reviews: signs() only points out; a person hides a review or lets it stay. A store's own people can't review it (own_people)."""
import hashlib, re
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA
from .db import get_db
from .kvutil import kv_lock, kv_put
from .ratelimit import write_limit
from .security import current_user

router = APIRouter(tags=["shop"]); NS, SEEN, DAY = "shopbrand", "shopreviewseen", 86_400_000


def files(db: Session, uid: str | None, urls: list[str], most: int = 6) -> list[str]:
    """Photos that are private. uid: the person's own ones; None: staff may name any photo of the orders."""
    from .routes_media import NAME_RE
    out = []
    for x in dict.fromkeys(urls or []):
        n = NAME_RE.match(x[7:]) if isinstance(x, str) and x.startswith("/media/") else None; f = db.get(M.MediaFile, n[1]) if n else None
        if not f or (uid and f.owner_id != uid) or f.view_once or f.scan_status == "blocked": raise HTTPException(400, "Add a photo of your own" if uid else "That photo isn't there")
        if uid and f.public: raise HTTPException(400, "Take a new photo for this. One that everybody can see can't be used")
        out.append(x)
    if len(out) > most: raise HTTPException(400, f"At most {most} photos")
    return out

def slug(brand: str) -> str: return re.sub(r"[\W_]+", "", (brand or "").casefold())[:60]
def _key(store_id: str, brand: str) -> str: return f"{store_id}:{hashlib.sha256(slug(brand).encode()).hexdigest()[:16]}"

def owned_in(db: Session, title: str, store_id: str) -> str | None:
    """A checked brand of another store that stands in this product's name, though the store didn't say so."""
    words = " " + " ".join(re.findall(r"\w+", (title or "").casefold())) + " "
    for v in db.scalars(select(M.KV.value).where(M.KV.ns == NS, M.KV.value["as"].as_string() == "own", M.KV.value["state"].as_string() == "yes").limit(5000)):
        name = " ".join(re.findall(r"\w+", v["brand"].casefold()))
        if len(name) > 2 and v["storeId"] != store_id and f" {name} " in words: return v["brand"]
    return None

def state(db: Session, store_id: str, brand: str, title: str = "") -> str:
    brand = brand if slug(brand) else owned_in(db, title, store_id) or ""
    if not brand: return "none"
    r = db.get(M.KV, (NS, _key(store_id, brand))); return r.value["state"] if r else "ask"

def _out(v: dict) -> dict: return {"brand": v["brand"], "as": v["as"], "state": v["state"], "why": v.get("why") or None, "papers": len(v["attachments"]), "at": v["at"]}

def _store(db: Session, u: M.User, sid: str) -> S.ShopStore:
    from .shop_base import need, store_of
    s = store_of(db, u, sid, "products"); need(db, u, "shop", s); return s

@router.get("/shop/stores/{sid}/brands")
def mine(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = _store(db, u, sid); return {"items": [_out(v) for v in db.scalars(select(M.KV.value).where(M.KV.ns == NS, M.KV.key.like(f"{s.id}:%")).order_by(M.KV.key).limit(200))]}

class BrandIn(BaseModel):
    brand: str = Field(min_length=2, max_length=60); papers: list[str] = Field(min_length=1, max_length=4)
    way: Literal["own", "seller"] = Field(alias="as")

@router.post("/shop/stores/{sid}/brands")
def send(sid: str, b: BrandIn, u: M.User = Depends(write_limit("shop_case")), db: Session = Depends(get_db)):
    s = _store(db, u, sid); brand = " ".join(b.brand.split())
    if len(slug(brand)) < 2: raise HTTPException(400, "Write the brand's name")
    r = kv_lock(db, NS, _key(s.id, brand)); had = r.value or {}
    if had.get("state") == "yes" and (had["as"] == "own" or b.way == "seller"): raise HTTPException(409, "This brand is checked already")
    if not had and (db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == NS, M.KV.key.like(f"{s.id}:%"))) or 0) > 200: raise HTTPException(409, "That's the most brands one store can send")
    r.value = {"brand": brand, "storeId": s.id, "userId": u.id, "as": b.way, "state": "waiting", "attachments": files(db, u.id, b.papers, 4), "why": "", "at": M.now_ms()}; db.commit(); return _out(r.value)

def erase(db: Session, uid: str) -> None:
    """Who leaves: the papers they sent, and everything of their own stores."""
    mine = set(db.scalars(select(S.ShopStore.id).where(S.ShopStore.owner_id == uid)))
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, or_(M.KV.value["userId"].as_string() == uid, M.KV.value["storeId"].as_string().in_(mine)))): db.delete(r)


SAYS = {"waiting": "To check", "yes": "Yes", "no": "No"}; AS = {"own": "Is the brand", "seller": "May sell it"}

@SA.desk("brands", "Brand check", area="shop_stores", group="Products")
def _desk(db: Session, a: M.User, q: SA.Ask) -> dict:
    V, T = M.KV.value, S.ShopStore; sel = select(M.KV, T).join(T, T.id == V["storeId"].as_string()).where(M.KV.ns == NS, V["state"].as_string() == (q.tab if q.tab in SAYS else "waiting"))
    if (w := q.where.sql(T.state_code, T.district)) is not None: sel = sel.where(w)
    if q.state: sel = sel.where(T.state_code == q.state)
    if q.district: sel = sel.where(T.district == q.district)
    if q.q: sel = sel.where(or_(V["brand"].as_string().icontains(q.q, autoescape=True), T.name.icontains(q.q, autoescape=True)))
    if q.after: sel = sel.where(M.KV.key > q.after)
    rows = db.execute(sel.order_by(M.KV.key).limit(q.limit + 1)).all()
    return {"head": ["Brand", "Store", "Says", "Papers", "Since"], "tabs": [["", "To check"], ["yes", "Yes"], ["no", "No"]], "rows": [{"id": r.key, "cells": [r.value["brand"], s.name, AS[r.value["as"]], len(r.value["attachments"]), {"at": r.value["at"]}]} for r, s in rows[:q.limit]],
            "next": rows[q.limit - 1][0].key if len(rows) > q.limit else None}

@SA.one("brands")
def _one(db: Session, a: M.User, rid: str) -> dict | None:
    from .routes_media import signed_attachment
    r = db.get(M.KV, (NS, rid)); s = db.get(S.ShopStore, r.value["storeId"]) if r else None
    if not s: return None
    v = r.value; other = [x["storeId"] for x in db.scalars(select(M.KV.value).where(M.KV.ns == NS, M.KV.key.like(f"%:{rid.partition(':')[2]}"), M.KV.key != rid)) if x["state"] == "yes" and x["as"] == "own"]
    return {"title": v["brand"], "tags": [SAYS[v["state"]]], "place": {"state": s.state_code or None, "district": s.district or None}, "facts": [["Store", "", s.name], ["Says", "", AS[v["as"]]], *([["Careful", "", "Another store is already checked as this brand"]] if other and v["as"] == "own" else []), *([["Answer", "", v["why"]]] if v.get("why") else [])],
            "pictures": [signed_attachment({"url": x})["url"] for x in v["attachments"]], "actions": [] if s.owner_id == a.id or v["userId"] == a.id else [*([{"key": "yes", "name": "The paper is right"}] if v["state"] != "yes" else []), *([{"key": "no", "name": "No", "danger": True}] if v["state"] != "no" else [])]}

@SA.act("brands")
def _act(db: Session, a: M.User, rid: str, action: str, reason: str, values: dict) -> dict:
    r = kv_lock(db, NS, rid); v = {**r.value, "state": action, "why": "" if action == "yes" else reason, "by": a.id, "decidedAt": M.now_ms()}; r.value = v; n = 0
    if action == "no":      # what is live with this brand waits again
        for i in db.scalars(select(S.ShopItem).where(S.ShopItem.store_id == v["storeId"], S.ShopItem.state == "live", S.ShopItem.brand != "").with_for_update()):
            if slug(i.brand) == slug(v["brand"]): i.state, i.reason = "waiting", f"The brand {v['brand']} was not accepted"; n += 1
    db.add(M.Notice(user_id=v["userId"], kind="account", title=f"Brand check: {v['brand']}"[:120], body="Your paper is right. Products of this brand can be shown after their own check." if action == "yes" else reason[:300], route="ShopBrands", params={"id": v["storeId"]}))
    return {"said": "Saved" + (f". {n} products wait again" if n else "")}


# ---------------------------------------------------------------- false reviews
def own_people(db: Session, store_id: str) -> set[str]:
    s = db.get(S.ShopStore, store_id); return {s.owner_id, *db.scalars(select(S.ShopStaff.user_id).where(S.ShopStaff.store_id == store_id))} if s else set()

def may_review(db: Session, u: M.User, product_id: str) -> None:
    i = db.get(S.ShopItem, product_id)
    if i and u.id in own_people(db, i.store_id): raise HTTPException(403, "You work for this store, so you can't review its products")

def signs(db: Session, days: int = 30, most: int = 5000) -> dict[str, list[str]]:
    """{review: why it looks false}. Hints only, and never shown to anybody but the staff."""
    R = M.Review; rows = db.execute(select(R.id, R.author_id, R.rating, R.text, R.at, S.ShopItem.store_id, M.User.created_at, S.ShopReviewMore.line_id).join(S.ShopItem, S.ShopItem.product_id == R.target_id).join(M.User, M.User.id == R.author_id).outerjoin(S.ShopReviewMore, S.ShopReviewMore.review_id == R.id)
                                    .where(R.type == "product", R.status == "visible", R.at > M.now_ms() - days * DAY).order_by(R.at.desc()).limit(most)).all()
    from .shop_store_reviews import ON, sign_rows
    if SA.live(db, ON): rows = [*rows, *sign_rows(db, M.now_ms() - days * DAY, most)]
    out: dict[str, list[str]] = {}; words: dict[str, list] = {}; pair: dict[tuple, list] = {}; burst: dict[tuple, list] = {}; team: dict[str, set] = {}
    def add(rs, why):
        for r in rs: out.setdefault(r.id, []).append(why)
    for r in rows:
        if r.store_id not in team: team[r.store_id] = own_people(db, r.store_id)
        if r.author_id in team[r.store_id]: add([r], "Works for the store")
        t = " ".join(re.findall(r"\w+", (r.text or "").casefold()))
        if len(t) >= 25: words.setdefault(t, []).append(r)
        if r.rating in (1, 5):
            pair.setdefault((r.author_id, r.store_id, r.rating), []).append(r)
            if not r.line_id and r.at - r.created_at < 7 * DAY: burst.setdefault((r.store_id, r.rating, r.at // DAY), []).append(r)
    for rs in words.values():
        if len({r.author_id for r in rs}) >= 3: add(rs, "The same words from several people")
    for rs in pair.values():
        if len(rs) >= 5: add(rs, "One person, many equal reviews for one store")
    for rs in burst.values():
        if len(rs) >= 5: add(rs, "Many new accounts on one day")
    seen = set(db.scalars(select(M.KV.key).where(M.KV.ns == SEEN, M.KV.key.in_(out)))) if out else set()
    return {k: v for k, v in out.items() if k not in seen}

@SA.desk("false-reviews", "False reviews", area="shop_help", group="Support", part="shopReviews", by_place=False)
def _reviews(db: Session, a: M.User, q: SA.Ask) -> dict:
    why = signs(db); rows = db.execute(select(M.Review, M.Product.title).select_from(M.Review).outerjoin(M.Product, M.Product.id == M.Review.target_id).where(M.Review.id.in_(why)).order_by(M.Review.at.desc()).limit(q.limit)).all() if why else []
    return {"head": ["Product", "Stars", "Words", "Why we ask", "When"], "note": "These are hints. Open one and decide.", "rows": [{"id": r.id, "cells": [t or "A store or a delivery", r.rating, r.text[:120], " · ".join(why[r.id]), {"at": r.at}]} for r, t in rows]}

@SA.one("false-reviews")
def _review(db: Session, a: M.User, rid: str) -> dict | None:
    r = db.get(M.Review, rid); p = db.get(M.Product, r.target_id) if r and r.type == "product" and db.get(S.ShopItem, r.target_id) else None
    if not p and not (r and r.type in ("store", "visit", "delivery")): return None
    return {"title": p.title if p else "A store or a delivery", "tags": [r.status], "facts": [["Stars", "", r.rating], ["Words", "", r.text], ["Why we ask", "", " · ".join(signs(db).get(rid, [])) or "Nothing"]], "actions": [] if r.author_id == a.id or r.status != "visible" else [{"key": "hide", "name": "Hide this review", "danger": True}, {"key": "keep", "name": "It is real"}]}

@SA.act("false-reviews")
def _review_act(db: Session, a: M.User, rid: str, action: str, reason: str, values: dict) -> dict:
    if action == "keep": kv_put(db, SEEN, rid, {"by": a.id, "at": M.now_ms()}); return {"said": "It stays"}
    from .routes_reviews import ReviewPatch, admin_patch_review
    admin_patch_review(rid, ReviewPatch(status="hidden"), a, db); return {"said": "Hidden"}
