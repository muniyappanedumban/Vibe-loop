"""The shop: reviews by people who received the product, two to four products side by side, the same product in other stores, its price over time, something like it, and reporting it.
A review is today's row of `reviews` (type "product") with what the shop adds in shop_review_more; there is no second list. Staff hide or delete it in the admin page that exists (routes_reviews).
shop_items.stars_sum and stars_n are counted again after every change, never by adding and taking away."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_base as B, shop_view as V
from .db import get_db
from .leaving import away_sql
from .ratelimit import write_limit
from .routes_shop import WRITE, _cards, _look
from .security import audit, current_user

router = APIRouter(tags=["shop"]); I, ST, P, LN, R, X = S.ShopItem, S.ShopStore, S.ShopOrderPart, S.ShopOrderLine, M.Review, S.ShopReviewMore
MOST = {"full": 2000, "short": 200, "hype": 80, "idea": 500}; PAGE = 20

def recount(db: Session, pid: str) -> None:
    """Called after a review of a product came, changed or went. The product's row is locked first, so two at once are both counted."""
    i = db.scalar(select(I).where(I.product_id == pid).with_for_update().execution_options(populate_existing=True))
    if i is None: return      # a creator's product outside the shop
    db.flush(); i.stars_sum, i.stars_n = db.execute(select(func.coalesce(func.sum(R.rating), 0), func.count()).where(R.type == "product", R.target_id == pid, R.status == "visible")).one(); db.flush()

def changed(db: Session, r: M.Review) -> None:
    """routes_reviews calls this: one review was hidden, shown again or deleted."""
    if r.type == "product": recount(db, r.target_id)
def gone(db: Session, r: M.Review) -> None:
    """Before a person's own review goes: its photos and the store's answer go too, and the order can be reviewed again."""
    from . import shop_store_reviews as SSR
    if r.type not in ("product", *SSR.TYPES): return
    SSR.forget(db, [r.id])      # what it said before goes with it
    if r.status == "hidden":
        if x := db.get(X, r.id): x.media, x.answer = [], None
    else: db.execute(update(LN).where(LN.review_id == r.id).values(review_id=None), execution_options={"synchronize_session": False})

def _received(db: Session, u: M.User, pid: str):
    return select(LN).join(P, P.id == LN.part_id).join(S.ShopOrder, S.ShopOrder.id == P.order_id).where(S.ShopOrder.buyer_id == u.id, S.ShopOrder.way != "outside", P.state == "delivered", LN.product_id == pid).order_by(P.state_at.desc())
def _own(db: Session, u: M.User, pid: str) -> M.Review | None: return db.scalar(select(R).where(R.type == "product", R.author_id == u.id, R.target_id == pid))

def _seen(db: Session, u: M.User, pid: str, line) -> tuple | None:
    """The product when it is in the shop; somebody who received it reaches its reviews also after it left."""
    r = V.one(db, u, pid)
    if not r and line is None: raise HTTPException(404, "This isn't sold any more")
    return r

def _json(r: M.Review, x: S.ShopReviewMore | None, name: str, me: str) -> dict:
    return {"id": r.id, "name": name, "stars": r.rating, "kind": x.kind if x else "short", "text": r.text, "at": r.at, "media": (x.media if x else None) or [], "gifted": bool(x and x.gifted), "mine": r.author_id == me,
            "answer": {"text": x.answer["text"], "at": x.answer["at"]} if x and x.answer else None}

def _list(db: Session, me: str, w: list, off: int) -> list:
    return db.execute(select(R, X, M.User.name).join(M.User, M.User.id == R.author_id).outerjoin(X, X.review_id == R.id).where(*w).order_by(R.at.desc(), R.id).offset(off).limit(PAGE + 1)).all()
def _open(me: str, *types: str) -> tuple: return (R.type.in_(types or ("product",)), R.status == "visible", M.User.suspended.is_(False), M.User.settings["deletedAt"].as_string().is_(None), away_sql(R.author_id, me))

@router.get("/shop/products/{pid}/reviews")
def reviews(pid: str, cursor: str = Query("", max_length=6), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """List, count and average come from the same rows: without whoever is blocked from this person either way, suspended or leaving."""
    B.need(db, u, "shopReviews"); line = db.scalar(_received(db, u, pid).limit(1)); p = _seen(db, u, pid, line); off = int(cursor) if cursor.isdigit() else 0
    w = [*_open(u.id), R.target_id == pid]; by = dict(db.execute(select(R.rating, func.count()).join(M.User, M.User.id == R.author_id).where(*w).group_by(R.rating)).all()); n = sum(by.values()); rows = _list(db, u.id, w, off); own = _own(db, u, pid)
    return {"stars": round(sum(k * v for k, v in by.items()) / n, 1) if n else None, "count": n, "by": {str(k): by.get(k, 0) for k in range(1, 6)}, "items": [_json(r, x, name, u.id) for r, x, name in rows[:PAGE]], "next": str(off + PAGE) if len(rows) > PAGE else None,
            "canWrite": line is not None and (own is None or own.status == "visible") and not (p and B.role_in(db, u, p[2])), "own": _json(own, db.get(X, own.id), u.name, u.id) if own and own.status == "visible" else None}

class MediaIn(BaseModel): url: str = Field(max_length=200); type: Literal["image", "video"] = "image"
class ReviewIn(BaseModel): stars: int = Field(ge=1, le=5); kind: Literal["full", "short", "hype", "idea"] = "short"; text: str = Field("", max_length=2000); media: list[MediaIn] = Field(default_factory=list, max_length=5); gifted: bool = False
@router.post("/shop/products/{pid}/reviews")
def write(pid: str, b: ReviewIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """One review per person and product: writing again changes it. Only for somebody the product was delivered to."""
    from .routes_reviews import may_write, upsert
    B.need(db, u, "shopReviews"); may_write(db, u); lines = list(db.scalars(_received(db, u, pid)))
    if not lines: _seen(db, u, pid, None); raise HTTPException(403, "Only people who received this product can rate it")
    i = db.get(I, pid); s = db.get(ST, i.store_id) if i else None; text = b.text.strip()
    if s and B.role_in(db, u, s): raise HTTPException(400, "You can't review a product of your own store")
    if len(text) > MOST[b.kind]: raise HTTPException(422, f"At most {MOST[b.kind]} letters")
    if b.kind != "short" and not text: raise HTTPException(422, "Write a few words")
    if (old := _own(db, u, pid)) and old.status != "visible": raise HTTPException(409, "Our team took your review down. If you think this is wrong, tell us")
    x = db.get(X, old.id) if old else None; urls = B.files(db, u, [m.url for m in b.media], 5, [m["url"] for m in x.media or []] if x else [])
    r, new = upsert(db, u, "product", pid, b.stars, text, verified_purchase=True)
    if (x := db.get(X, r.id)) is None: x = X(review_id=r.id, line_id=lines[0].id); db.add(x)
    x.kind, x.gifted, x.media = b.kind, b.gifted, [{"url": m.url, "type": m.type} for m in b.media if m.url in urls]
    for line in lines: line.review_id = r.id
    recount(db, pid); audit(db, u.handle, "shop.review.create" if new else "shop.review.update", f"{r.id} {pid} {b.stars}"); out = _json(r, x, u.name, u.id); db.commit(); return out


# ---------------------------------------------------------------- the store's side: it can answer, never hide or delete
@router.get("/shop/stores/{sid}/reviews")
def of_store(sid: str, cursor: str = Query("", max_length=6), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    B.need(db, u, "shopReviews"); s = B.store_of(db, u, sid); off = int(cursor) if cursor.isdigit() else 0; rows = _list(db, u.id, [*_open(u.id), R.target_id.in_(select(I.product_id).where(I.store_id == s.id))], off)
    names = dict(db.execute(select(M.Product.id, M.Product.title).where(M.Product.id.in_({r.target_id for r, _, _ in rows}))).all()) if rows else {}
    return {"items": [{**_json(r, x, n, u.id), "product": {"id": r.target_id, "name": names.get(r.target_id, "")}} for r, x, n in rows[:PAGE]], "next": str(off + PAGE) if len(rows) > PAGE else None}

class AnswerIn(BaseModel): text: str = Field("", max_length=500)
@router.put("/shop/stores/{sid}/reviews/{rid}/answer")
def answer(sid: str, rid: str, b: AnswerIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """One answer per review; an empty text takes it back."""
    from . import shop_store_reviews as SSR
    from .routes_reviews import may_write
    B.need(db, u, "shopReviews"); s = B.store_of(db, u, sid, ("help", "orders")); may_write(db, u); r = db.execute(select(R, M.User).join(M.User, M.User.id == R.author_id).where(R.id == rid, *_open(u.id, "product", *SSR.TYPES), or_((R.type == "product") & R.target_id.in_(select(I.product_id).where(I.store_id == s.id)), SSR.at_store(s.id)))).first()
    if not r: raise HTTPException(404, "Review not found")
    r, text = r[0], b.text.strip(); x = db.get(X, rid, with_for_update=True, populate_existing=True)
    if x is None: x = X(review_id=rid); db.add(x)
    first = not x.answer; x.answer = {"text": text, "at": M.now_ms(), "by": u.id} if text else None
    if text and first: B.tell(db, r.author_id, "The store answered your review", s.name, *(("ShopReviews", r.target_id) if r.type == "product" else ("ShopRatings", s.id)))
    audit(db, u.handle, "shop.review.answer", rid); db.commit(); return {"answer": {"text": text, "at": x.answer["at"]} if text else None}


# ---------------------------------------------------------------- comparing
@router.get("/shop/compare")
def compare(ids: str = Query(max_length=200), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Two to four products; what one store doesn't say is None, never guessed."""
    B.need(db, u, "shopCompare"); want = list(dict.fromkeys(x for x in ids.split(",") if x))
    if not 2 <= len(want) <= 4: raise HTTPException(422, "Choose two to four products")
    rows = V.many(db, u, want); L = _look(db, u)[0].load(rows); full = [L.full(*r) for r in rows]; table: dict[str, list] = {}
    def put(name: str, k: int, v: str | None): table.setdefault(name, [None] * len(full))[k] = v
    for k, f in enumerate(full):
        out = "outside" if f["way"] == "online" else ""
        if L.on("shopReviews"): put("Stars", k, f"{f['stars']} from {f['reviews']}" if f["stars"] else None)
        put("In stock", k, None if out or f["stock"] is None else "Sold out" if f["stock"] <= 0 else str(f["stock"])); put("How it comes", k, "On their own page" if out else ", ".join(w["name"] for w in f["ways"] if w["open"]) or None); put("Returns", k, None if out else f["returns"]["text"])
        for d in f["details"]: put(str(d["name"]), k, str(d["value"]))
    card = [{k: f[k] for k in L.card(*r)} for f, r in zip(full, rows)]; return {"items": card, "rows": [{"name": n, "values": v} for n, v in table.items() if any(v)]}

def _item(db: Session, u: M.User, pid: str, part: str) -> tuple:
    B.need(db, u, part); r = V.one(db, u, pid)
    if not r: raise HTTPException(404, "This isn't sold any more")
    return r

@router.get("/shop/products/{pid}/others")
def others(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The same product in other stores: the same code on the pack, or the same brand and name."""
    i, p, s = _item(db, u, pid, "shopCompare"); same = ([I.barcode == i.barcode] if i.barcode else []) + ([(func.lower(I.brand) == i.brand.lower()) & (func.lower(M.Product.title) == p.title.lower())] if i.brand else [])
    if not same: return []
    rows = db.execute(V.base().where(*V.visible(u), I.store_id != s.id, or_(*same)).order_by(M.Product.price == 0, M.Product.price, I.product_id).limit(20)).all(); return _cards(db, _look(db, u)[0], rows)

@router.get("/shop/products/{pid}/prices")
def prices(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    i, _, _ = r = _item(db, u, pid, "shopCompare"); L = _look(db, u)[0].load([r]); T = S.ShopPrice
    rows = list(db.scalars(select(T).where(T.product_id == pid, T.variant_id == "", T.price > 0).order_by(T.at.desc()).limit(100))); return [{"at": x.at, "price": L.gross(i, x.price)} for x in reversed(rows)]

@router.get("/shop/products/{pid}/like")
def like(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Something of the same kind that can be ordered now: in stock, with a price, from a store that is open."""
    i, _, _ = _item(db, u, pid, "shop")
    if not i.kind_id: return []
    rows = db.execute(V.base().where(*V.visible(u), I.kind_id == i.kind_id, I.product_id != pid, M.Product.price > 0).order_by(I.sold.desc(), I.at.desc(), I.product_id).limit(60)).all(); cards = _cards(db, _look(db, u)[0], [r for r in rows if B.open_now(r[2])["open"]])
    return [c for c in cards if c["stock"] != 0 and c["way"] != "online"][:8]


WHY = {"fake": "Not real or a copy", "unsafe": "Not safe", "wrong": "Wrong picture, price or words", "banned": "Should not be sold"}
class ReportIn(BaseModel): why: Literal["fake", "unsafe", "wrong", "banned"]; text: str = Field("", max_length=500)
@router.post("/shop/products/{pid}/report")
def report(pid: str, b: ReportIn, u: M.User = Depends(write_limit("report")), db: Session = Depends(get_db)):
    """Into the list of reports staff already read. The store isn't told who it was."""
    from .review_account import report_ok
    _item(db, u, pid, "shop"); target = f"product:{pid}"; report_ok(db, u, "report", target)
    if db.scalar(select(M.Report.id).where(M.Report.reporter_id == u.id, M.Report.target == target, M.Report.status == "open").limit(1)): return {"ok": True}      # told already
    db.add(M.Report(reporter_id=u.id, target=target, reason=f"{WHY[b.why]}{': ' + b.text.strip() if b.text.strip() else ''}"[:120], reason_code=b.why)); audit(db, u.handle, "report.create", f"{target} {b.why}"); db.commit(); return {"ok": True}
