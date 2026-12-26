"""v5 reviews. Vouches (creator/collab reviews of a person) and Real Talk (product reviews, verified buyers / free claimers only).
Features: `reviews` is the master switch; `vouches` and `productReviews` (also needs money.store) each gate their half → 403 when off."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, or_, and_, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, require, audit
from . import config_resolver as R
from .v2common import are_friends, blocked_between, user_json
from .blink_rule import removed
from .routes_feed import blocked_ids
from .private_account import is_private

router = APIRouter()
from .perms import perm
STAFF = perm("moderation")      # reading: moderation.read, hiding: moderation.write
EMPTY = {"avg": None, "count": 0, "items": []}

def readable(db: Session, u: M.User, type_: str, target: str) -> bool:
    """May u see the reviews of this person (vouch) or product? 404 when it isn't there for u at all: gone, switched off, or a block either way with its owner.
    False: a private person u doesn't follow (their Drops are closed to u too). Product reviews ask about the product, not about a private profile: the shop shelf is public."""
    if type_ == "business": return True   # LoopVib Business step 4: business_more checks the page's own rules (live, closed, blocks) before it asks
    if type_ == "place": return True      # a public place from the map files: no owner, nobody's profile (travel.py checks it exists and its switch)
    if type_ == "home": return True       # a helper's page: home_services.helper checks the page, its switch and blocks
    if type_ == "product":
        p = db.get(M.Product, target)
        if not p or (not p.active and p.creator_id != u.id): raise HTTPException(404, "Product not found")
        owner, words = db.get(M.User, p.creator_id), "Product not found"
    else: owner, words = db.get(M.User, target), "User not found"
    if owner is not None and owner.id == u.id: return True
    if removed(owner) or blocked_between(db, u.id, owner.id): raise HTTPException(404, words)
    return type_ == "product" or not is_private(owner) or db.get(M.Edge, (u.id, "follow", owner.id)) is not None

def may_write(db: Session, u: M.User) -> None:
    """As for a Drop: publishing isn't paused, and the person isn't restricted."""
    from .v2common import publishing_open
    from .routes_trust import assert_not_restricted
    publishing_open(db); assert_not_restricted(u)
def review_on(db: Session, u: M.User | None, kind: str) -> bool:
    f = R.resolve(db, u)["features"]
    if f.get("reviews") is not True: return False
    if kind == "vouch": return f.get("vouches") is True
    if kind == "posted": return f.get("worthit") is True and f.get("worthitReviews") is True      # routes_worthit; no shop is needed, missing is off
    return f.get("productReviews") is True and bool(f.get("money")) and bool(f.get("store"))  # Real Talk needs Stash on
def gate(db, u, kind):
    if not review_on(db, u, kind): raise HTTPException(403, "Not enabled")

def review_json(db: Session, r: M.Review, admin: bool = False) -> dict:
    a = db.get(M.User, r.author_id)
    d = {"id": r.id, "type": r.type, "targetId": r.target_id, "rating": r.rating, "text": r.text, "context": r.context, "verifiedPurchase": r.verified_purchase,
         "at": r.at, "updatedAt": r.updated_at, "author": {"id": a.id, "handle": a.handle, "name": a.name, "hue": a.hue} if a else None}
    if admin: d["status"] = r.status
    return d

def bought_from(db: Session, buyer: str, creator: str) -> bool:
    return (db.scalar(select(M.Order.id).where(M.Order.user_id == buyer, M.Order.creator_id == creator, M.Order.status == "paid").limit(1)) is not None
            or db.scalar(select(M.StoreClaim.product_id).where(M.StoreClaim.user_id == buyer, M.StoreClaim.creator_id == creator).limit(1)) is not None)
def collab_together(db: Session, a: M.User, b: M.User) -> bool:
    ha, hb = a.handle.lstrip("@").lower(), b.handle.lstrip("@").lower()
    q = select(M.Post.id).where(or_(and_(M.Post.author_id == a.id, func.lower(func.ltrim(M.Post.collab, "@")) == hb),
                                    and_(M.Post.author_id == b.id, func.lower(func.ltrim(M.Post.collab, "@")) == ha))).limit(1)
    return db.scalar(q) is not None
def interacted(db: Session, a: M.User, b: M.User) -> bool:
    return are_friends(db, a.id, b.id) or collab_together(db, a, b) or bought_from(db, a.id, b.id) or helped(db, a.id, b.id)

def helped(db: Session, a: str, b: str) -> bool:
    """R155: a post one of them published and the other was chosen for, done, and both said so."""
    from .loop_posts import LoopPost as P, LoopReply as R
    return bool(db.scalar(select(P.id).join(R, and_(R.post_id == P.id, R.user_id == P.chosen_id)).where(P.status == "done", R.confirmed.is_(True),
                          or_(and_(P.owner_id == a, P.chosen_id == b), and_(P.owner_id == b, P.chosen_id == a))).limit(1)))

def upsert(db: Session, u: M.User, type_: str, target: str, rating: int, text: str, **kw) -> tuple[M.Review, bool]:
    q = select(M.Review).where(M.Review.type == type_, M.Review.author_id == u.id, M.Review.target_id == target)
    r = db.scalar(q); new = r is None
    if new:
        r = M.Review(type=type_, author_id=u.id, target_id=target, rating=rating)
        try:
            with db.begin_nested(): db.add(r); db.flush()
        except IntegrityError: r, new = db.scalar(q), False   # tapped twice: the other one was first, this one changes it
        if r is None: raise HTTPException(409, "Please try again")
    if not new: from . import shop_store_reviews as SSR; SSR.before(db, r, rating, text)
    r.rating, r.text, r.updated_at = rating, text.strip(), M.now_ms()
    for k, v in kw.items(): setattr(r, k, v)
    db.flush()
    owner = target if type_ == "vouch" else db.get(M.Post, target).author_id if type_ == "posted" else None
    if r.status == "visible" and not (owner and is_private(db.get(M.User, owner))):      # public text: staff are told about a match, nothing is blocked (features.safetyWords OFF)
        from . import safety_words; safety_words.look(db, u, "glow", r.text, f"review:{r.id}")
    return r, new

def summary(db: Session, u: M.User, type_: str, target: str) -> dict:
    """List, count and average come from the same rows: without whoever is blocked from u, either way, suspended or deleted (else the missing stars could be worked out)."""
    if not readable(db, u, type_, target): return dict(EMPTY)
    w = (M.Review.type == type_, M.Review.target_id == target, M.Review.status == "visible", M.User.suspended == False, M.User.settings["deletedAt"].as_string().is_(None),  # noqa: E712
         __import__("app.leaving", fromlist=["away_sql"]).away_sql(M.Review.author_id, u.id))
    j = (M.User, M.User.id == M.Review.author_id)
    avg, n = db.execute(select(func.avg(M.Review.rating), func.count()).select_from(M.Review).join(*j).where(*w)).one()  # aggregate in SQL; items capped at 100
    rows = db.scalars(select(M.Review).join(*j).where(*w).order_by(M.Review.at.desc()).limit(100)).all()
    _people = db.scalars(select(M.User).where(M.User.id.in_({r.author_id for r in rows}))).all() if rows else []      # held in a name: SQLAlchemy forgets rows nobody holds, and then asks for each one again
    return {"avg": round(float(avg), 2) if n else None, "count": n, "items": [review_json(db, r) for r in rows]}

# ---------- Vouches ----------
class VouchIn(BaseModel):
    userId: str = Field(max_length=40); rating: int = Field(ge=1, le=5); text: str = Field(default="", max_length=500); context: Literal["collab", "creator"] = "creator"
@router.post("/vouches")
def vouch(b: VouchIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    gate(db, u, "vouch"); may_write(db, u)
    t = db.get(M.User, b.userId)
    if not t or t.suspended: raise HTTPException(404, "User not found")
    if t.id == u.id: raise HTTPException(400, "You can't vouch for yourself")
    if blocked_between(db, u.id, t.id): raise HTTPException(403, "You can't vouch for this person")
    if not interacted(db, u, t): raise HTTPException(403, "Vouch only for people you've actually worked with — be friends, collab on a Drop, or buy from their Stash first")
    r, new = upsert(db, u, "vouch", t.id, b.rating, b.text, context=b.context)
    audit(db, u.handle, "vouch.create" if new else "vouch.update", f"{r.id} → {t.handle} {b.rating}★"); db.commit()
    return review_json(db, r)

@router.get("/users/{uid}/vouches")
def user_vouches(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    gate(db, u, "vouch")
    from .v2common import blocked_between
    if uid != u.id and blocked_between(db, u.id, uid): raise HTTPException(404, "User not found")
    return summary(db, u, "vouch", uid)

# ---------- Real Talk ----------
class ProductReviewIn(BaseModel): rating: int = Field(ge=1, le=5); text: str = Field(default="", max_length=1000)
@router.post("/store/products/{pid}/reviews")
def product_review(pid: str, b: ProductReviewIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    gate(db, u, "product"); may_write(db, u); readable(db, u, "product", pid)
    p = db.get(M.Product, pid)
    if p.creator_id == u.id: raise HTTPException(400, "You can't review your own product")
    paid = db.scalar(select(M.Order.id).where(M.Order.user_id == u.id, M.Order.kind == "product", M.Order.ref_id == pid, M.Order.status == "paid").limit(1))
    claimed = db.get(M.StoreClaim, (u.id, pid))
    if not paid and not claimed: raise HTTPException(403, "Real Talk is for people who bought (or claimed) this — get it first")
    r, new = upsert(db, u, "product", pid, b.rating, b.text, verified_purchase=bool(paid))
    audit(db, u.handle, "realtalk.create" if new else "realtalk.update", f"{r.id} {pid} {b.rating}★"); db.commit()
    return review_json(db, r)

@router.get("/store/products/{pid}/reviews")
def product_reviews(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    gate(db, u, "product")
    return summary(db, u, "product", pid)

@router.delete("/me/reviews/{rid}")
def delete_mine(rid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always possible, also when reviews are switched off. One that staff hid loses its words and stays hidden, or it could simply be written again."""
    r = db.get(M.Review, rid)
    if not r or r.author_id != u.id: raise HTTPException(404, "Review not found")
    if r.type == "business" and (x := db.get(M.KV, ("bizrev_reply", rid))): db.delete(x)      # the business's answer goes with the review it answered
    from . import shop_reviews as SR; SR.gone(db, r)
    if r.status == "hidden": r.text = ""
    else: db.delete(r); db.flush(); SR.changed(db, r)
    audit(db, u.handle, "review.delete_own", f"{rid} {r.type} {r.target_id}"); db.commit(); return {"ok": True}

# ---------- admin ----------
@router.get("/admin/reviews")
def admin_reviews(type: Literal["vouch", "product", "partner", "place", "store", "visit", "delivery"] | None = None, status: Literal["visible", "hidden"] | None = None, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    q = select(M.Review).order_by(M.Review.at.desc()).limit(100)
    if type: q = q.where(M.Review.type == type)
    if status: q = q.where(M.Review.status == status)
    rs = db.scalars(q).all(); ids = {r.target_id for r in rs} | {r.author_id for r in rs}
    users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_(ids)))} if rs else {}
    prods = {p.id: p.title for p in db.scalars(select(M.Product).where(M.Product.id.in_(ids)))} if rs else {}
    out = []
    for r in rs:
        d = review_json(db, r, True)
        d["targetLabel"] = prods.get(r.target_id, r.target_id) if r.type == "product" else (users[r.target_id].handle if r.target_id in users else r.target_id)
        out.append(d)
    return out

def _told(db: Session, r: M.Review, why: str = "") -> None:
    if why: db.add(M.Notice(user_id=r.author_id, kind="system", title="Your review was taken down", body=f"The reason: {why}. Others can't see it any more. If you think this is wrong, ask for a second look here.", route="AccountStanding")); return
    db.add(M.Notice(user_id=r.author_id, kind="system", title="Your review was taken down", body="Our team took it down, so others can't see it any more. If you think this is wrong, tell us.", route="SpeakUp"))

class ReviewPatch(BaseModel): status: Literal["visible", "hidden"]
@router.patch("/admin/reviews/{rid}")
def admin_patch_review(rid: str, b: ReviewPatch, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    r = db.get(M.Review, rid)
    if not r: raise HTTPException(404, "Review not found")
    if (r.status, b.status) == ("visible", "hidden"): _told(db, r)
    r.status = b.status; db.flush(); from . import shop_reviews as SR; SR.changed(db, r); audit(db, a.handle, "review.moderate", f"{rid} {b.status}"); db.commit(); return review_json(db, r, True)

@router.delete("/admin/reviews/{rid}")
def admin_delete_review(rid: str, a: M.User = Depends(perm("moderation.delete")), db: Session = Depends(get_db)):
    r = db.get(M.Review, rid)
    if not r: raise HTTPException(404, "Review not found")
    if r.status == "visible": _told(db, r)      # a hidden one: they know already
    db.delete(r); db.flush(); from . import shop_reviews as SR; SR.changed(db, r); audit(db, a.handle, "review.delete", f"{rid} {r.type} {r.target_id}"); db.commit(); return {"ok": True}
