"""Stars for a store, a visit and a delivery (owner's list of 27 Dec 2026, section 44), and the rules of taking a review down. Both switches OFF.
The rows are today's `reviews` with shop_review_more beside them, as for products; there is no second list and no second page for staff.
  storeReviews   type store = the store after an order that came (target: the store), type visit = a table or another visit after the store checked its code (target: the store),
                 type delivery = how one order was brought (target: that part of the order). One per person and target; writing again changes it. Only for the person it happened to.
                 Everybody sees the words about a store and a visit. Of deliveries only the stars and their number; the words are for the store and the staff.
  reviewRules    staff take a review down for one of the written reasons only, its writer is told which one and can ask for a second look (kind "review" of the appeals that exist),
                 and what a review said before it was changed is kept for its writer and the staff.
  GET  /shop/stores/{sid}/ratings?of=store|visit|delivery&cursor=     POST /shop/ratings {about, id, stars, text, media, gifted}     GET /shop/ratings/{about}/{id}
  GET  /shop/review-rules        the reasons, and the staff's own words once somebody saved them"""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B, shop_reviews as SR, shop_reviews_desk as RD
from .db import get_db
from .feature_registry import META
from .routes_shop import WRITE
from .security import audit, current_user

ON, RULES = "storeReviews", "reviewRules"
for _k in (ON, RULES): META[_k] = ("shop", "vibeloop15", "normal", ["shop", "shopReviews"])
router = APIRouter(tags=["shop"]); R, X, P, O, BK, ST = M.Review, S.ShopReviewMore, S.ShopOrderPart, S.ShopOrder, S.ShopBooking, S.ShopStore
About = Literal["store", "visit", "delivery"]; TYPES = ("store", "visit", "delivery"); WAS, WAS_MOST = "review_was", 20
REASONS = {"rude": "Insults, threats or hate", "private": "A person's number, address or other private details", "ads": "Advertising or a link", "about": "Not about this order, visit or product", "false": "Signs that it was not honest", "law": "Against the law"}


def _parts(sid: str): return select(P.id).where(P.store_id == sid)
def at_store(sid: str): return or_(R.type.in_(("store", "visit")) & (R.target_id == sid), (R.type == "delivery") & R.target_id.in_(_parts(sid)))
def _seen(about: str, sid: str, me: str) -> tuple: return (*SR._open(me, about), R.target_id == sid if about != "delivery" else R.target_id.in_(_parts(sid)))


# ---------------------------------------------------------------- what a review said before
def before(db: Session, r: M.Review, rating: int, text: str) -> None:
    """routes_reviews.upsert calls this before a review changes."""
    if (r.rating, r.text) == (rating, text.strip()) or r.type not in ("product", *TYPES) or not SA.live(db, RULES): return
    from .kvutil import kv_lock
    h = kv_lock(db, WAS, r.id, {"items": []}); h.value = {"items": [*(h.value or {}).get("items", []), {"stars": r.rating, "text": r.text, "at": r.updated_at}][-WAS_MOST:]}
def earlier(db: Session, rid: str) -> list[dict]:
    h = db.get(M.KV, (WAS, rid)); return list((h.value or {}).get("items") or []) if h else []
def forget(db: Session, rids) -> None: db.execute(delete(M.KV).where(M.KV.ns == WAS, M.KV.key.in_(rids)), execution_options={"synchronize_session": False})


# ---------------------------------------------------------------- writing
def _about(db: Session, u: M.User, about: str, ref: str) -> tuple[S.ShopStore, str]:
    """The store and what the stars are kept under, when this really happened to this person."""
    if about == "visit":
        r = db.get(BK, ref); ok = r is not None and r.user_id == u.id and r.state == "came" and not (r.data or {}).get("home")
    else:
        x = db.execute(select(P, O).join(O, O.id == P.order_id).where(P.id == ref, O.buyer_id == u.id)).first(); r = x[0] if x else None
        ok = r is not None and r.state == "delivered" and x[1].way != "outside" and (about == "store" or r.service != "collect")
    s = db.get(ST, r.store_id) if ok else None
    if not s: raise HTTPException(404, "Not found")
    return s, s.id if about != "delivery" else r.id
def _own(db: Session, u: M.User, about: str, target: str) -> M.Review | None: return db.scalar(select(R).where(R.type == about, R.author_id == u.id, R.target_id == target))
def _mine(db: Session, u: M.User, r: M.Review) -> dict: return {**SR._json(r, db.get(X, r.id), u.name, u.id), "before": earlier(db, r.id)}

@router.get("/shop/ratings/{about}/{ref}")
def one(about: About, ref: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What this person can write about one order or visit of theirs, and what they wrote before."""
    s, target = _about(db, u, about, ref[:40]); B.need(db, u, ON, s); own = _own(db, u, about, target)
    return {"store": {"id": s.id, "name": s.name}, "canWrite": (own is None or own.status == "visible") and not B.role_in(db, u, s), "own": _mine(db, u, own) if own and own.status == "visible" else None}

class RatingIn(BaseModel):
    about: About; id: str = Field(max_length=40); stars: int = Field(ge=1, le=5); text: str = Field("", max_length=1000); media: list[SR.MediaIn] = Field(default_factory=list, max_length=5); gifted: bool = False
@router.post("/shop/ratings")
def write(b: RatingIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    from .routes_reviews import may_write, upsert
    s, target = _about(db, u, b.about, b.id); B.need(db, u, ON, s); may_write(db, u); text = b.text.strip()
    if B.role_in(db, u, s): raise HTTPException(400, "You can't review your own store")
    if (old := _own(db, u, b.about, target)) and old.status != "visible": raise HTTPException(409, "Our team took your review down. If you think this is wrong, tell us")
    x = db.get(X, old.id) if old else None; urls = B.files(db, u, [m.url for m in b.media], 5, [m["url"] for m in x.media or []] if x else [])
    r, new = upsert(db, u, b.about, target, b.stars, text, verified_purchase=True)
    if (x := db.get(X, r.id)) is None: x = X(review_id=r.id); db.add(x)
    x.kind, x.gifted, x.media = "full" if len(text) > 200 else "short", b.gifted, [{"url": m.url, "type": m.type} for m in b.media if m.url in urls]
    db.flush(); audit(db, u.handle, f"shop.{b.about}_review.{'create' if new else 'update'}", f"{r.id} {target} {b.stars}"); out = _mine(db, u, r); db.commit(); return out


# ---------------------------------------------------------------- reading
def _sum(db: Session, w: tuple) -> dict:
    by = dict(db.execute(select(R.rating, func.count()).join(M.User, M.User.id == R.author_id).where(*w).group_by(R.rating)).all()); n = sum(by.values())
    return {"stars": round(sum(k * v for k, v in by.items()) / n, 1) if n else None, "count": n, "by": {str(k): by.get(k, 0) for k in range(1, 6)}}

@router.get("/shop/stores/{sid}/ratings")
def ratings(sid: str, of: About = "store", cursor: str = Query("", max_length=6), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The numbers of all three, and the words of one of them. Numbers and list come from the same rows, without whoever is blocked from this person."""
    s = db.get(ST, sid[:40]); team = bool(s and B.role_in(db, u, s))
    if not s or not (team or (s.state in ("open", "paused") and not B.seller_gone(db, u, s))): raise HTTPException(404, "Not found")
    B.need(db, u, ON, s); off = int(cursor) if cursor.isdigit() else 0
    rows = SR._list(db, u.id, [*_seen(of, s.id, u.id)], off) if of != "delivery" or team else []
    return {"name": s.name, "team": team, **{k: _sum(db, _seen(k, s.id, u.id)) for k in TYPES}, "items": [SR._json(r, x, name, u.id) for r, x, name in rows[:SR.PAGE]], "next": str(off + SR.PAGE) if len(rows) > SR.PAGE else None}

@router.get("/shop/review-rules")
def rules(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    B.need(db, u, RULES); return {"reasons": list(REASONS.values()), "words": words(db)}


# ---------------------------------------------------------------- the staff
def words(db: Session) -> str:
    r = db.get(M.KV, ("shop", "reviewRules")); return str((r.value or {}).get("words") or "") if r else ""

def hides(db: Session) -> list[dict]:
    """One button for each written reason; without the rules the one button there was."""
    return [{"key": f"hide-{k}", "name": f"Take down: {w}", "danger": True} for k, w in REASONS.items()] if SA.live(db, RULES) else [{"key": "hide", "name": "Take down", "danger": True}]

def _of(w: SA.Where):
    q = select(R, ST, X).select_from(R).join(ST, or_(R.type.in_(("store", "visit")) & (ST.id == R.target_id), (R.type == "delivery") & (ST.id == select(P.store_id).where(P.id == R.target_id).scalar_subquery()))).outerjoin(X, X.review_id == R.id).where(R.type.in_(TYPES))
    f = w.sql(ST.state_code, ST.district); return q if f is None else q.where(f)
NAMES = {"store": "The store", "visit": "A visit", "delivery": "A delivery"}

@SA.desk("store-reviews", "Reviews of stores and deliveries", area="shop_help", group="Products", part=ON)
def read(db, a, q: SA.Ask) -> dict:
    s = _of(q.where); tab = q.tab or "reported"
    if tab == "reported": s = s.where(RD._reported())
    elif tab == "hidden": s = s.where(R.status == "hidden")
    elif tab in TYPES: s = s.where(R.type == tab)
    if q.state: s = s.where(ST.state_code == q.state)
    if q.district: s = s.where(ST.district == q.district)
    if q.q: s = s.where(or_(ST.name.icontains(q.q, autoescape=True), R.text.icontains(q.q, autoescape=True)))
    at, _, rid = q.after.partition("_")
    if at.isdigit(): s = s.where(or_(R.at < int(at), (R.at == int(at)) & (R.id < rid)))
    rows = db.execute(s.order_by(R.at.desc(), R.id.desc()).limit(q.limit + 1)).all(); last = rows[q.limit - 1][0] if len(rows) > q.limit else None
    return {"tabs": [("reported", "Reported"), ("hidden", "Taken down"), *[(k, n) for k, n in NAMES.items()], ("all", "All")], "head": ["Store", "About", "Stars", "Words", "When", "State"], "next": f"{last.at}_{last.id}" if last else None,
            "settings": [{"key": "words", "name": "Our rules for reviews", "note": "Shown to everybody next to the fixed reasons. Write it yourself or let a lawyer read it first. Empty: only the reasons are shown.", "kind": "text", "value": words(db)}] if SA.live(db, RULES) else [],
            "rows": [{"id": r.id, "cells": [st.name, NAMES[r.type], r.rating, r.text[:120], {"at": r.at}, RD._state(r)]} for r, st, _ in rows[:q.limit]]}

@SA.one("store-reviews")
def look(db, a, rid) -> dict | None:
    x = db.execute(_of(SA.Where()).where(R.id == rid)).first()
    if not x: return None
    r, st, m = x; n = db.scalar(select(func.count()).select_from(M.Report).where(M.Report.target == f"review:{rid}", M.Report.status == "open")) or 0
    facts = [["Words", "", r.text or "No words"], ["Stars", "", r.rating], ["Reports", "", n], ["Written", "", {"at": r.at}], *more_facts(db, rid)]
    if m and m.gifted: facts.append(["Got it free", "Shown with the review", "Yes"])
    if m and m.answer: facts.append(["The store's answer", "", str(m.answer.get("text", ""))])
    acts = [{"key": "show", "name": "Show"}] if r.status == "hidden" else [*hides(db), *([{"key": "keep", "name": "Reports are not right"}] if n else [])]
    return {"title": st.name, "tags": [NAMES[r.type], RD._state(r)], "place": {"state": st.state_code or None, "district": st.district or None}, "facts": facts, "actions": acts}

def more_facts(db: Session, rid: str) -> list: return [["It said before", f"{x['stars']} stars", x["text"] or "No words"] for x in reversed(earlier(db, rid))]

@SA.act("store-reviews")
def act(db, a, rid, action, reason, values) -> dict: return RD.act(db, a, rid, action, reason, values)

@SA.save("store-reviews")
def save(db, a, values) -> None:
    from .kvutil import kv_put
    t = values.get("words")
    if not isinstance(t, str) or len(t) > 5000: raise HTTPException(400, "At most 5,000 letters")
    kv_put(db, "shop", "reviewRules", {"words": t.strip(), "by": a.id, "at": M.now_ms()})


# ---------------------------------------------------------------- a second look, in the appeals that exist (routes_trust)
def taken(db: Session, u: M.User) -> list[dict]:
    """This person's reviews that staff took down, for the page Account standing."""
    if not SA.live(db, RULES): return []
    return [{"id": r.id, "text": r.text[:140] or f"{r.rating} stars", "at": r.updated_at} for r in db.scalars(select(R).where(R.author_id == u.id, R.type.in_(("product", *TYPES)), R.status == "hidden").order_by(R.updated_at.desc()).limit(50))]
def may_appeal(db: Session, u: M.User, rid: str) -> bool:
    r = db.get(R, rid[:40]); return SA.live(db, RULES) and r is not None and r.author_id == u.id and r.type in ("product", *TYPES) and r.status == "hidden"
def reverse(db: Session, rid: str) -> bool:
    r = db.get(R, rid, with_for_update=True, populate_existing=True)
    if r is None: return False
    r.status = "visible"; db.flush(); SR.changed(db, r); return True


def sign_rows(db: Session, since: int, most: int) -> list:
    """For shop_brands.signs: the same columns as for a product."""
    return db.execute(select(R.id, R.author_id, R.rating, R.text, R.at, ST.id.label("store_id"), M.User.created_at, R.target_id.label("line_id")).select_from(R).join(ST, or_(R.type.in_(("store", "visit")) & (ST.id == R.target_id), (R.type == "delivery") & (ST.id == select(P.store_id).where(P.id == R.target_id).scalar_subquery())))
                      .join(M.User, M.User.id == R.author_id).where(R.type.in_(TYPES), R.status == "visible", R.at > since).order_by(R.at.desc()).limit(most)).all()
