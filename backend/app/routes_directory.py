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
    from .routes_hiring import state_code
    from .routes_feed import blocked_ids
    st = state_code(state) if state else None
    blocked = blocked_ids(db, u); out = []
    orgs = {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == "org", M.KV.value["verification"]["status"].as_string() == "verified"))}
    advs = {a.id: a for a in db.scalars(select(A.Advertiser).where(A.Advertiser.id.in_(orgs)))} if orgs else {}
    for k, v in orgs.items():
        adv = advs.get(k)
        if not adv or adv.status == "suspended" or adv.owner_id in blocked: continue
        if category and adv.category != category: continue
        if q.strip() and q.strip().lower() not in (adv.business_name or "").lower(): continue
        ost = org_state(v.get("legal"))
        if st and ost != st: continue
        out.append((adv, ost))
    out.sort(key=lambda x: (x[0].business_name or "").lower())
    page = out[offset:offset + limit]
    jobs = dict(db.execute(select(H.Job.org_id, func.count()).where(H.Job.org_id.in_([a.id for a, _ in page]), H.Job.status == "open",
                                                                    H.Job.deadline_at > M.now_ms()).group_by(H.Job.org_id)).all()) if page else {}
    return {"total": len(out), "offset": offset, "limit": limit,
            "items": [{"id": a.id, "name": a.business_name, "category": a.category, "state": s, "verified": True, "openJobs": jobs.get(a.id, 0)} for a, s in page]}
