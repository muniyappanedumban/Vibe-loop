"""R67 one person's billing for staff (finance): orders, plans, memberships, refunds, receipts and credit balance. Read-only: the only thing written is the audit row saying who looked.
Not shown: the person's open payment links (anybody could pay or see them) and the words they wrote with a tip or gift. Extending a plan with a reason: POST /admin/subscriptions/{sid}/action.
Switch: features.personBilling (OFF)."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, models_earn as E, models_recon as R
from .config_resolver import BASE
from .db import get_db
from .perms import perm
from .security import audit

BASE["features"].setdefault("personBilling", False)
router = APIRouter(tags=["person-billing"])
PAGE = 50


@router.get("/admin/users/{uid}/billing")
def person_billing(uid: str, before: str | None = Query(None, max_length=80, pattern=r"^\d{1,15}:[\w-]{1,60}$"), a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    from .gst import TaxSnapshot
    from .realtime import feature
    from .refund_requests import rj
    from .routes_my_orders import LABEL, _doc
    from .routes_subs import SubLifecycle
    from .wallet import balance
    if not feature(db, a, "personBilling"): raise HTTPException(404, "Not available")
    u = db.get(M.User, uid)
    if not u: raise HTTPException(404, "No such user")
    q = select(M.Order).where(M.Order.user_id == uid)
    if before:
        t, oid = before.split(":", 1); q = q.where((M.Order.at < int(t)) | ((M.Order.at == int(t)) & (M.Order.id < oid)))
    rows = db.scalars(q.order_by(M.Order.at.desc(), M.Order.id.desc()).limit(PAGE)).all()
    taxed = set(db.scalars(select(TaxSnapshot.ref).where(TaxSnapshot.ref.in_([f"sale:{o.id}" for o in rows] or [""]))))
    doc = lambda o: _doc(db, o, False, taxed) if o.paid_at and o.status in ("paid", "refunded") else None  # noqa: E731
    out: dict = {"orders": [{"id": o.id, "kind": o.kind, "label": LABEL.get(o.kind, o.kind), "amount": o.amount, "currency": o.currency, "provider": o.provider, "status": o.status,
                             "testMode": bool(o.test_mode), "at": o.at, "paidAt": o.paid_at, "receipt": (lambda d: {"id": d["id"], "document": d["document"]} if d else None)(doc(o))} for o in rows],
                 "next": f"{rows[-1].at}:{rows[-1].id}" if len(rows) == PAGE else None}
    if not before:      # the rest belongs to the first page only
        subs = db.scalars(select(M.Subscription).where(M.Subscription.user_id == uid).order_by(M.Subscription.at.desc()).limit(PAGE)).all()
        plans = {p.id: p.name for p in db.scalars(select(M.Plan).where(M.Plan.id.in_([s.plan_id for s in subs] or [""])))}
        ends = {x.sub_id: x.cancel_at_period_end for x in db.scalars(select(SubLifecycle).where(SubLifecycle.sub_id.in_([s.id for s in subs] or [""])))}
        mem = db.execute(select(E.Membership, E.MembershipTier.name, M.User.handle).outerjoin(E.MembershipTier, E.MembershipTier.id == E.Membership.tier_id)
                         .outerjoin(M.User, M.User.id == E.Membership.creator_id).where(E.Membership.member_id == uid).order_by(E.Membership.at.desc()).limit(PAGE)).all()
        sums = db.execute(select(M.Order.currency, func.sum(M.Order.amount), func.count()).where(M.Order.user_id == uid, M.Order.status.in_(("paid", "refunded")), M.Order.test_mode == False, M.Order.provider.not_in(("credits", "parts"))).group_by(M.Order.currency)).all()  # noqa: E712
        back = dict(db.execute(select(M.Order.currency, func.sum(R.Refund.amount)).join(M.Order, M.Order.id == R.Refund.order_id)
                               .where(M.Order.user_id == uid, R.Refund.status == "processed", M.Order.status != "voided", M.Order.test_mode == False, M.Order.provider.not_in(("credits", "parts"))).group_by(M.Order.currency)).all())  # noqa: E712
        out |= {"user": {"id": u.id, "handle": u.handle, "name": u.name}, "walletBalance": balance(db, uid),
                "totals": [{"currency": c, "paid": int(s or 0), "orders": int(n), "refunded": int(back.get(c) or 0)} for c, s, n in sums],      # real payments only
                "subscriptions": [{"id": s.id, "plan": plans.get(s.plan_id, s.plan_id), "status": s.status, "renewsAt": s.renews_at, "cancelAtPeriodEnd": bool(ends.get(s.id)), "at": s.at} for s in subs],
                "memberships": [{"id": m.id, "tier": tier, "creator": h, "status": m.status, "renewsAt": m.renews_at} for m, tier, h in mem],
                "refunds": [{"id": r.id, "orderId": r.order_id, "amount": r.amount, "currency": c, "reason": r.reason, "status": r.status, "at": r.at}
                            for r, c in db.execute(select(R.Refund, M.Order.currency).join(M.Order, M.Order.id == R.Refund.order_id).where(M.Order.user_id == uid).order_by(R.Refund.at.desc()).limit(PAGE))],
                "refundRequests": [rj(db, t, True) for t in db.scalars(select(M.Ticket).where(M.Ticket.reporter_id == uid, M.Ticket.category == "refund").order_by(M.Ticket.at.desc()).limit(PAGE))]}
    audit(db, a.handle, "billing.view", uid); db.commit()      # every page: a made-up cursor must not read the orders unrecorded
    return out
