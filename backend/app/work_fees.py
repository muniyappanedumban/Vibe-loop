"""R149 (owner, 3 Dec): the job posting fee and the meeting fee, set by the admin. Both OFF (fees.jobPostingFee, fees.meetingFee).

The amounts are price-book items the admin already sets (sections jobs / company_jobs and meetings / company_meetings: Admin -> Prices,
with slabs and the book's maker-checker). These two switches only decide whether the fee is asked at all. While one is ON, posting a job
or hosting a meeting needs a PAID order holding a line of that section, and each order buys exactly one posting or one meeting:
the order is marked used in KV ("fee_used", <order id>) under its own lock. Like the company review fee (routes_org): payment buys no
approval (a job still goes through review), a refunded order counts for nothing, and candidates never pay (only the poster or host does).
fees.* keys are money switches: only finance staff and the owner may change them (settings_guard)."""
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M

JOBS = ("jobs.", "company_jobs.")
MEETINGS = ("meetings.", "company_meetings.")


def asked(db: Session, u: M.User, switch: str) -> bool:
    from .user_app import setting
    return setting(db, switch, u) is True


def use_paid_order(db: Session, u: M.User, order_id: str | None, sections: tuple[str, ...], what: str, ref: str, words: str) -> str:
    """Lock the order, check it is this person's, paid, not being refunded, holds a line of `sections` and was never used; then mark it used.
    The caller commits with its own row. Lock order: the order, then its KV marker (as routes_org)."""
    from .price_book import OrderLine
    from .models_recon import Refund
    from .kvutil import kv_lock
    o = db.scalar(select(M.Order).where(M.Order.id == (order_id or "")).with_for_update())
    if not o or o.user_id != u.id or o.status != "paid": raise HTTPException(402, f"Pay the {words} first")
    codes = db.scalars(select(OrderLine.code).where(OrderLine.order_id == o.id, OrderLine.status == "paid")).all()
    if not any(c.startswith(sections) for c in codes): raise HTTPException(402, f"That order doesn't include the {words}")
    if db.scalar(select(Refund.id).where(Refund.order_id == o.id, Refund.status != "failed").limit(1)): raise HTTPException(409, "That payment is being refunded")
    mark = kv_lock(db, "fee_used", o.id, {})
    if (mark.value or {}).get("what"): raise HTTPException(409, "That payment was already used")
    mark.value = {"what": what, "ref": ref, "at": M.now_ms()}      # no person here: the order already says whose it is
    return o.id

