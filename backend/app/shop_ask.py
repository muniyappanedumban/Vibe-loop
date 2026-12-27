"""Asking for a review after a finished order or a visit (features.shopReviewAsk, OFF; owner's Growth Suite 11, 16 Dec 2026).
Everybody is asked the same way, once, with the same words: also somebody who reported a problem. Nobody is chosen by how happy they are, the store can't ask or skip a person, and nothing is promised for a review.
Left out: only who turned it off (My shop settings, "Ask me for a review"), who can't write one, and who wrote one already.
When: reviewAskH hours after it was finished, the admin's list of times. Where it stands is one moment for the whole shop (KV shop/reviewAsk), so nothing is kept about a person. Switched off for long and on again: older than a day is not asked any more."""
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_base as B
from .config_resolver import BASE
from .feature_registry import META
from .kvutil import kv_lock
from .realtime import feature

KEY = "shopReviewAsk"; BASE["features"].setdefault(KEY, False); META.setdefault(KEY, ("core", "vibeloop8", "normal", ["shop", "shopReviews"]))
B.NUMBERS["reviewAskH"] = (24, 1, 720, "Hours after an order or a visit until we ask for a review")
P, O, BK, ST, MOST = S.ShopOrderPart, S.ShopOrder, S.ShopBooking, S.ShopStore, 500
TITLE, BODY = "How was it at {s}?", "Good or bad, your honest words help others. Only if you like."

def _order(db: Session, p: S.ShopOrderPart, o: S.ShopOrder, s: S.ShopStore) -> bool:
    if o.way == "outside" or db.scalar(select(S.ShopOrderLine.id).where(S.ShopOrderLine.part_id == p.id, S.ShopOrderLine.review_id.is_(None)).limit(1)) is None: return False
    return _ask(db, o.buyer_id, s, "ShopOrder", o.id)
def _visit(db: Session, r: S.ShopBooking, s: S.ShopStore) -> bool:
    """A visit is reviewed on the business's own page: none, or reviews are off there, then there is nothing to ask."""
    if not r.user_id: return False
    u = db.get(M.User, r.user_id)
    if u and not (r.data or {}).get("home") and B.on(db, u, "storeReviews", s): return db.scalar(select(M.Review.id).where(M.Review.type == "visit", M.Review.author_id == u.id, M.Review.target_id == s.id).limit(1)) is None and _ask(db, u.id, s, "ShopBookings", r.id)
    if not s.advertiser_id: return False
    if not u or not feature(db, u, "bizReviews") or db.scalar(select(M.Review.id).where(M.Review.type == "business", M.Review.author_id == u.id, M.Review.target_id == s.advertiser_id).limit(1)): return False
    from . import business_page as BP, models_ads as A
    if BP.visible(db, db.get(A.Advertiser, s.advertiser_id), u) is None: return False
    return _ask(db, u.id, s, "CompanyPage", s.advertiser_id)
def _ask(db: Session, uid: str, s: S.ShopStore, route: str, ref: str) -> bool:
    from .leaving import gone_for
    from .shop_me import wants
    u = db.get(M.User, uid)
    if gone_for(None, u) or not wants(db, u, "ask") or not B.on(db, u, "shopReviews", s): return False
    B.tell(db, u.id, TITLE.format(s=s.name), BODY, route, ref); return True

def sweep(db: Session) -> int:
    """With the shop's clock. Each run takes what was finished between the last moment and reviewAskH ago."""
    if feature(db, None, KEY) is not True: return 0
    now = M.now_ms(); end = now - B.setting(db, "reviewAskH") * B.HOUR; row = kv_lock(db, "shop", "reviewAsk"); was = (row.value or {}).get("until")
    if not isinstance(was, int): row.value = {"until": end}; db.commit(); return 0      # the first run: nobody is asked about old orders
    a = max(was, end - B.DAY)
    if a >= end: db.commit(); return 0
    def due(X, st, hi): return (X.state == st, X.state_at > a, X.state_at <= hi)
    for X, st in ((P, "delivered"), (BK, "came")):      # very many at once: up to the same moment for both, the rest in the next run
        if (at := db.scalar(select(X.state_at).where(*due(X, st, end)).order_by(X.state_at).offset(MOST).limit(1))) is not None: end = at
    n = sum(_order(db, *r) for r in db.execute(select(P, O, ST).join(O, O.id == P.order_id).join(ST, ST.id == P.store_id).where(*due(P, "delivered", end))).all())
    n += sum(_visit(db, *r) for r in db.execute(select(BK, ST).join(ST, ST.id == BK.store_id).where(*due(BK, "came", end))).all())
    row.value = {"until": end}; db.commit(); return n
