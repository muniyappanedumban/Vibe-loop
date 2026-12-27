"""S20 user 360 (owner audit 20 Dec, vl5): one page per person for staff, opened from any admin place (#...?person=<id>).
Builds on GET /admin/users/{uid} (routes_profile): this adds what the person does across LoopVib, each part only for staff with that right.
A part the staff member may not see comes back as {"hidden": true}: never a number they could guess from.
  GET /admin/users/{uid}/360
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S
from .db import get_db
from .models_shop_drivers import ShopJob
from .perms import perm, user_perms

router = APIRouter(tags=["user360"])
HIDDEN = {"hidden": True}


@router.get("/admin/users/{uid}/360")
def three60(uid: str, a: M.User = Depends(perm("users")), db: Session = Depends(get_db)):
    u = db.get(M.User, uid)
    if not u: raise HTTPException(404, "Not found")
    from .routes_security import looked; looked(db, a, "users.view360", uid)
    has = (lambda area: True) if a.role == "owner" else (lambda area, P=user_perms(db, a): f"{area}.read" in P or f"{area}.write" in P)
    n = lambda m, *w: db.scalar(select(func.count()).select_from(m).where(*w)) or 0      # noqa: E731
    s = lambda col, *w: db.scalar(select(func.coalesce(func.sum(col), 0)).where(*w)) or 0      # noqa: E731
    real = (M.Order.user_id == uid, M.Order.status == "paid", M.Order.test_mode.is_(False), M.Order.provider.not_in(("credits", "parts")))      # money that came in: no test payment, none paid from credits
    money = {"payments": n(M.Order, *real), "paid": s(M.Order.amount, *real),
             "payouts": n(M.Payout, M.Payout.creator_id == uid), "paidOut": s(M.Payout.amount_paise, M.Payout.creator_id == uid, M.Payout.status == "paid")} if has("finance") else HIDDEN
    shop = {"orders": n(S.ShopOrder, S.ShopOrder.buyer_id == uid),
            "stores": [{"id": x.store_id, "role": x.role} for x in db.scalars(select(S.ShopStaff).where(S.ShopStaff.user_id == uid)).all()]} if has("shop_stores") else HIDDEN
    delivery = {"jobs": n(ShopJob, ShopJob.driver_id == uid), "delivered": n(ShopJob, ShopJob.driver_id == uid, ShopJob.state == "delivered")} if has("shop_drivers") else HIDDEN
    from .report_target import of_person
    about = or_(*(M.Report.target.in_(q) for q in of_person(uid)))      # their profile and everything they made
    safety = {"reportsMade": n(M.Report, M.Report.reporter_id == uid), **({"reportsAbout": n(M.Report, about), "reportsOpen": n(M.Report, about, M.Report.status.in_(("open", "escalated")))} if uid != a.id or a.role == "owner" else {})} if has("moderation") else HIDDEN      # nobody reads here that they were reported themselves
    db.commit(); return {"id": uid, "money": money, "shop": shop, "delivery": delivery, "safety": safety}
