"""EM-11-017 regional business directory: verified organisations, browsable by state and category, with their open-job count.
A company's state comes from its verified GSTIN or, as no business needs one, from its verified address (business_site.AREA). Suspended businesses and unverified orgs never appear.

  GET /companies?state=&category=&q=&limit=&offset=
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user

router = APIRouter()


@router.get("/companies")
def directory(state: str | None = None, category: str | None = None, q: str = Query("", max_length=80),
              limit: int = Query(30, ge=1, le=100), offset: int = Query(0, ge=0), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import models_ads as A, models_hiring as H
    from .business_site import AREA, GST, STATE, businesses, need_pages
    from .routes_hiring import state_code
    need_pages(db, u); st = state_code(state) if state else None
    s = businesses(u.id)      # verified, not stopped, the owner is there and no block between us
    from . import glow_business as GB
    if GB.on(db):      # R169 5.2: a business that turned Business Discovery (or, for a search, Search Eligibility) off isn't listed
        off = lambda k: select(M.KV.key).where(M.KV.ns == GB.NS, M.KV.value[k].as_string() == "false")      # noqa: E731
        s = s.where(A.Advertiser.id.not_in(off("businessDiscovery")))
        if q.strip(): s = s.where(A.Advertiser.id.not_in(off("searchEligibility")))
    if category: s = s.where(A.Advertiser.category == category)
    if q.strip(): s = s.where(func.lower(A.Advertiser.business_name).contains(q.strip().lower(), autoescape=True))
    if st: s = s.where(AREA == GST[st])
    total = db.scalar(select(func.count()).select_from(s.subquery())) or 0
    page = [(a, STATE.get(g or "")) for a, g in db.execute(s.order_by(func.lower(A.Advertiser.business_name), A.Advertiser.id).offset(offset).limit(limit))]
    jobs = dict(db.execute(select(H.Job.org_id, func.count()).where(H.Job.org_id.in_([a.id for a, _ in page]), H.Job.status == "open",
                                                                    H.Job.deadline_at > M.now_ms()).group_by(H.Job.org_id)).all()) if page else {}
    return {"total": total, "offset": offset, "limit": limit,
            "items": [{"id": a.id, "name": a.business_name, "category": a.category, "state": s, "verified": True, "openJobs": jobs.get(a.id, 0)} for a, s in page]}
