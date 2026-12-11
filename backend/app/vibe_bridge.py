"""R167.19 VibeBridge (bg vibeloop8): one hub of opportunities over what already exists; it keeps nothing of its own and copies no table or route.
features.vibeBridge (OFF) AND the person's own choice (feature_center.may). India only, like the whole platform (routes_money.country_of).
Each part is the module's OWN listing, called for this person, so its switches, blocks, leaving people, age rules and visibility apply as they are;
a part the module refuses (switched off, not for this person) is None:
  jobs     routes_hiring.list_jobs: the newest open jobs (5)
  shifts   loop_sessions.listing(shiftConnect, glow, open): upcoming ShiftConnect shifts (5)
  skills   loop_sessions.listing(skillSwap, glow, open): upcoming SkillSwap sessions (5)
  collab   routes_collab.my_requests: collaboration requests waiting for this person (count + 5); only while collabRequests is on
  leads    for someone who runs a business: how many new leads came in the last 7 days. A number only: leads hold other people's details,
           and the Leads page (with its own checks) shows them
  GET /bridge"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user

router = APIRouter(tags=["bridge"])
SHOW, WEEK = 5, 7 * 86_400_000


def _part(f):
    """A module that refuses (400/403/404, or 503 "turned off": not for this person) leaves its part out; anything else is a real fault and is raised."""
    try: return f()
    except HTTPException as e:
        if e.status_code in (400, 403, 404, 503): return None
        raise


def _jobs(db: Session, u: M.User):
    from .routes_hiring import list_jobs
    return _part(lambda: list_jobs(q="", category=None, state=None, mode=None, type=None, limit=SHOW, offset=0, u=u, db=db)["items"])


def _sessions(db: Session, u: M.User, module: str):
    from .loop_sessions import listing
    r = _part(lambda: listing(module=module, side="glow", view="open", after=None, kind=None, u=u, db=db))
    return None if r is None else r["items"][:SHOW]


def _collab(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "collabRequests"): return None
    from .routes_collab import my_requests
    rows = _part(lambda: my_requests(u=u, db=db))
    return None if rows is None else {"waiting": len(rows), "items": rows[:SHOW]}


def _leads(db: Session, u: M.User):
    """Only for someone the Leads page itself would let in: Ads Manager on, and a business role with leads.read (biz_access.GRANTS)."""
    from .realtime import feature
    from .biz_access import GRANTS, role_in
    from .routes_ad_creatives import AdLead
    if feature(db, u, "adsManager") is not True: return None
    a, role = role_in(db, u)
    if a is None or (role != "owner" and "leads.read" not in GRANTS.get(role, set())): return None
    return {"newThisWeek": db.scalar(select(func.count()).select_from(AdLead).where(AdLead.advertiser_id == a.id, AdLead.at > M.now_ms() - WEEK)) or 0}


@router.get("/bridge")
def bridge(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    from .feature_center import may
    from .routes_money import country_of
    if feature(db, u, "vibeBridge") is not True or not may(db, u, "vibeBridge") or country_of(u) != "IN": raise HTTPException(404, "Not found")
    return {"jobs": _jobs(db, u), "shifts": _sessions(db, u, "shiftConnect"), "skills": _sessions(db, u, "skillSwap"), "collab": _collab(db, u), "leads": _leads(db, u)}
