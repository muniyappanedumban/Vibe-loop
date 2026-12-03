"""EM-11-017 regional business directory: verified organisations, browsable by state and category, with their open-job count.
A company's state comes from its verified GSTIN (the first two digits are the GST state code) — nothing is guessed. Orgs
without a GSTIN are listed under "all India" only. Suspended businesses and unverified orgs never appear.

  GET /companies?state=&category=&q=&limit=&offset=
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user

router = APIRouter()


def org_state(legal: dict) -> str | None:
    from .geo_india import STATES
    g = (legal or {}).get("gstin") or ""
    return next((code for code, _, _, gst in STATES if g[:2] == gst), None) if len(g) == 15 else None

@router.get("/companies")
def directory(state: str | None = None, category: str | None = None, q: str = Query("", max_length=80),
              limit: int = Query(30, ge=1, le=100), offset: int = Query(0, ge=0), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import models_ads as A, models_hiring as H
    from .business_site import GST, GSTIN, businesses, need_pages
    from .routes_hiring import state_code
    need_pages(db, u); st = state_code(state) if state else None
    s = businesses(u.id)      # verified, not stopped, the owner is there and no block between us
    if category: s = s.where(A.Advertiser.category == category)
    if q.strip(): s = s.where(func.lower(A.Advertiser.business_name).contains(q.strip().lower(), autoescape=True))
    if st: s = s.where(func.length(GSTIN) == 15, func.substr(GSTIN, 1, 2) == GST[st])
    total = db.scalar(select(func.count()).select_from(s.subquery())) or 0
    page = [(a, org_state({"gstin": g})) for a, g in db.execute(s.order_by(func.lower(A.Advertiser.business_name), A.Advertiser.id).offset(offset).limit(limit))]
    jobs = dict(db.execute(select(H.Job.org_id, func.count()).where(H.Job.org_id.in_([a.id for a, _ in page]), H.Job.status == "open",
                                                                    H.Job.deadline_at > M.now_ms()).group_by(H.Job.org_id)).all()) if page else {}
    return {"total": total, "offset": offset, "limit": limit,
            "items": [{"id": a.id, "name": a.business_name, "category": a.category, "state": s, "verified": True, "openJobs": jobs.get(a.id, 0)} for a, s in page]}
