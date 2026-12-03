"""Professional hub: one call for the app's Professional page, what there is and what this person can do next (R114 port of routes_pro_hub.py, 74cf111b4, on the job board there is today; features.proHub,
OFF: 404). Every number is a query, about the person who asks only. Jobs appear only while features.jobs is ON. Left out: meetings (vibeloop8 builds them) and services.
GET /pro/home → {adult, profile, jobs, nextSteps}"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, routes_pro_profile as PP
from .adult import is_known_adult
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .security import current_user

router = APIRouter(tags=["professional"])
BASE["features"].setdefault("proHub", False); META["proHub"] = ("business", "vibeloop2", "normal", [])

@router.get("/pro/home")
def home(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "proHub"): raise HTTPException(404, "Not found")
    if not is_known_adult(u): return {"adult": False, "profile": None, "jobs": None, "nextSteps": [{"id": "adults_only"}]}      # hiring is 18+: nothing else is said
    p, v = PP.get(db, u.id), (PP._verification(db, u.id) or {}).get("status"); jobs = None; steps = []
    if not p: steps.append({"id": "create_profile"})
    elif v not in ("verified", "pending"): steps.append({"id": "verify"})
    if feature(db, u, "jobs"):
        from .leaving import away_sql
        A, J = M.JobApplication, M.JobPost; by = lambda m, who: dict(db.execute(select(m.status, func.count()).where(who == u.id).group_by(m.status)).all())   # noqa: E731
        waiting = db.scalar(select(func.count()).select_from(A).join(J, J.id == A.job_id).where(J.owner_id == u.id, J.status == "open", A.status == "sent", away_sql(A.applicant_id, u.id))) or 0
        jobs = {"applied": by(A, A.applicant_id), "posted": by(J, J.owner_id), "newApplications": waiting}
        if waiting: steps.insert(0, {"id": "answer_applications", "count": waiting})
    return {"adult": True, "profile": {"exists": bool(p), "verification": v}, "jobs": jobs, "nextSteps": steps}
