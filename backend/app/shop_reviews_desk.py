"""The Reviews desk of the Shop page (owner 16 Dec): what buyers wrote about products of a store, with the proof of buying, reports, and Take down or Show.
The rows are today's reviews (routes_reviews); shop_review_more adds the bought line and the pictures. Stars are never changed here, only a whole review is shown or not."""
from sqlalchemy import func, or_, select
from . import models as M, shop_admin as SA
from .models_shop import ShopItem, ShopReviewMore, ShopStore

KINDS = {"short": "Short", "full": "Full", "hype": "Hype", "idea": "Idea"}
TABS = [("waiting", "Waiting"), ("reported", "Reported"), ("hidden", "Taken down"), ("all", "All")]

def _of(w: SA.Where):
    q = (select(M.Review, ShopStore, M.Product.title, ShopReviewMore).join(ShopItem, ShopItem.product_id == M.Review.target_id).join(ShopStore, ShopStore.id == ShopItem.store_id)
         .join(M.Product, M.Product.id == M.Review.target_id).outerjoin(ShopReviewMore, ShopReviewMore.review_id == M.Review.id).where(M.Review.type == "product"))
    f = w.sql(ShopStore.state_code, ShopStore.district); return q if f is None else q.where(f)

def _reported():      # the open reports on reviews, read once: asked again for each review, 30,000 reviews ran into the time limit (vibeloop2, 26 Dec)
    return M.Review.id.in_(select(func.substr(M.Report.target, 8)).where(M.Report.status == "open", M.Report.target.startswith("review:", autoescape=True)))
def _kind(m) -> str: return ", ".join([KINDS.get(m.kind, m.kind) if m else "Short", *(["photo or video"] if m and m.media else [])])
def _state(r) -> str: return {"visible": "Shown", "hidden": "Taken down"}.get(r.status, "Waiting")

@SA.desk("reviews", "Reviews", area="shop_help", group="Products")
def read(db, a, q: SA.Ask) -> dict:
    s = _of(q.where); tab = q.tab or "waiting"
    if tab == "waiting": s = s.where(M.Review.status.not_in(("visible", "hidden")))
    elif tab == "reported": s = s.where(_reported())
    elif tab == "hidden": s = s.where(M.Review.status == "hidden")
    if q.state: s = s.where(ShopStore.state_code == q.state)
    if q.district: s = s.where(ShopStore.district == q.district)
    if q.q: s = s.where(or_(M.Product.title.icontains(q.q, autoescape=True), ShopStore.name.icontains(q.q, autoescape=True), M.Review.text.icontains(q.q, autoescape=True)))
    at, _, rid = q.after.partition("_")
    if at.isdigit(): s = s.where(or_(M.Review.at < int(at), (M.Review.at == int(at)) & (M.Review.id < rid)))
    rows = db.execute(s.order_by(M.Review.at.desc(), M.Review.id.desc()).limit(q.limit + 1)).all(); last = rows[q.limit - 1][0] if len(rows) > q.limit else None
    return {"tabs": TABS, "head": ["Product", "Store", "Stars", "Kind", "Bought here", "When", "State"], "next": f"{last.at}_{last.id}" if last else None,
            "rows": [{"id": r.id, "cells": [t, st.name, r.rating, _kind(m), "Yes" if r.verified_purchase or (m and m.line_id) else "No", {"at": r.at}, _state(r)]} for r, st, t, m in rows[:q.limit]]}

@SA.one("reviews")
def one(db, a, rid) -> dict | None:
    x = db.execute(_of(SA.Where()).where(M.Review.id == rid)).first()
    if not x: return None
    r, st, title, m = x; n = db.scalar(select(func.count()).select_from(M.Report).where(M.Report.target == f"review:{rid}", M.Report.status == "open")) or 0
    facts = [["Words", "", r.text or "No words"], ["Stars", "", r.rating], ["Bought here", "", "Yes" if r.verified_purchase or (m and m.line_id) else "No"], ["Reports", "", n], ["Written", "", {"at": r.at}]]
    if m and m.gifted: facts.append(["Got the product free", "Shown with the review", "Yes"])
    if m and m.answer: facts.append(["The store's answer", "", str(m.answer.get("text", ""))])
    from .shop_store_reviews import hides, more_facts
    facts += more_facts(db, rid)
    acts = ([] if r.status == "visible" else [{"key": "show", "name": "Show"}]) + ([] if r.status == "hidden" else hides(db)) + ([{"key": "keep", "name": "Reports are not right"}] if n and r.status == "visible" else [])
    return {"title": title, "tags": [st.name, _kind(m), _state(r)], "place": {"state": st.state_code, "district": st.district}, "facts": facts, "actions": acts}

@SA.act("reviews")
def act(db, a, rid, action, reason, values) -> dict:
    from .routes_reviews import _told
    r = db.get(M.Review, rid)
    why = ""
    if action.startswith("hide-"):      # one of the written reasons (reviewRules)
        from .shop_store_reviews import REASONS
        why, action = REASONS[action[5:]], "hide"
    if action == "hide":
        if r.status == "visible": _told(db, r, why)
        r.status = "hidden"
    elif action == "show": r.status = "visible"
    if action in ("hide", "show"):      # the stars count only what is shown
        from .shop_reviews import changed
        db.flush(); changed(db, r)
    for p in db.scalars(select(M.Report).where(M.Report.target == f"review:{rid}", M.Report.status == "open")): p.status = "closed"
    return {"said": {"hide": "Taken down. The person was told.", "show": "Shown again.", "keep": "It stays. The reports are closed."}[action]}

@SA.tile
def waiting(db, a, w) -> dict | None:
    n = db.scalar(select(func.count()).select_from(_of(w).where(or_(M.Review.status.not_in(("visible", "hidden")), _reported())).with_only_columns(M.Review.id).subquery()))
    return {"name": "Reviews to look at", "value": n, "desk": "reviews"}
