"""Professional hub (EM-15-001): one call for the app's Professional section — what this person can do next and where they
stand, built from the real modules (account mode, professional profile, organisation, hiring, meetings, services).

  GET /pro/home → {mode, profile, organisation, hiring: {candidate, employer}, meetings, services, nextSteps: [...]}
Nothing here is a counter for show: every number is a query, and nextSteps lists only actions the person is eligible for.
"""
from fastapi import APIRouter, Depends
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from . import models_ads as A, models_hiring as H
from .security import current_user

router = APIRouter()


@router.get("/pro/home")
def pro_home(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .adult import is_known_adult
    from .routes_pro_profile import get as pro_get
    from .routes_hiring import poster_org, can_post
    now = M.now_ms(); adult = is_known_adult(u)
    mode = (db.get(M.KV, ("acct_mode", u.id)).value or {}).get("mode", "general") if db.get(M.KV, ("acct_mode", u.id)) else "general"
    prof = pro_get(db, u.id); ver = db.get(M.KV, ("pro_verify", u.id)); vstatus = (ver.value or {}).get("status") if ver else None
    seat = db.get(M.KV, ("org_seat", u.id)); oid = poster_org(db, u)
    my_apps = dict(db.execute(select(H.Application.status, func.count()).where(H.Application.applicant_id == u.id).group_by(H.Application.status)).all())
    ok_post, _ = can_post(db, u)
    s = select(H.Job.status, func.count()).where(H.Job.poster_id == u.id) if not oid else select(H.Job.status, func.count()).where((H.Job.poster_id == u.id) | (H.Job.org_id == oid))
    my_jobs = dict(db.execute(s.group_by(H.Job.status)).all())
    upcoming = db.scalar(select(func.count()).select_from(H.MeetingParticipant).join(H.Meeting, H.Meeting.id == H.MeetingParticipant.meeting_id)
                         .where(H.MeetingParticipant.user_id == u.id, H.Meeting.starts_at > now, H.Meeting.status.in_(("scheduled", "confirmed")))) or 0
    pending = db.scalar(select(func.count()).select_from(H.MeetingParticipant).join(H.Meeting, H.Meeting.id == H.MeetingParticipant.meeting_id)
                        .where(H.MeetingParticipant.user_id == u.id, H.MeetingParticipant.response == "pending", H.Meeting.status == "scheduled", H.Meeting.starts_at > now)) or 0
    svc = db.get(M.KV, ("pro_services", u.id)); services = len([i for i in ((svc.value or {}).get("items", []) if svc else []) if i.get("active")])
    steps = []
    if not adult: steps.append({"id": "adults_only", "text": "Professional tools are for adults with a date of birth on their account."})
    else:
        if not prof: steps.append({"id": "create_profile", "text": "Create your professional profile", "route": "ProProfile"})
        elif not prof.get("jobApplicationsOptIn"): steps.append({"id": "opt_in", "text": "Turn on 'Open to job applications' to apply", "route": "ProProfile"})
        if prof and vstatus not in ("verified", "pending"): steps.append({"id": "verify", "text": "Get your profile verified (documents reviewed by our team)", "route": "ProVerify"})
        if mode == "general" and prof: steps.append({"id": "switch_mode", "text": "Switch to a Professional account to host meetings", "route": "AccountMode"})
        if pending: steps.append({"id": "answer_meetings", "text": f"Answer {pending} meeting request(s)", "route": "Meetings"})
        if ok_post and not my_jobs: steps.append({"id": "post_job", "text": "Post your first job (reviewed before it goes live)", "route": "HiringNewJob"})
    own = db.scalar(select(A.Advertiser.id).where(A.Advertiser.owner_id == u.id).limit(1))      # one read: the owner's own business, also before it is verified
    return {"mode": mode, "adult": adult,
            "profile": {"exists": bool(prof), "verification": vstatus, "optIn": bool(prof and prof.get("jobApplicationsOptIn"))},
            "organisation": {"orgId": ((seat.value or {}).get("orgId") if seat else oid) or own,      # the owner's own business also before it is verified (legal details, verification)
                             "verified": bool(oid), "canPostForOrg": bool(oid),
                             "owner": bool(own)},
            "hiring": {"candidate": {"applications": sum(my_apps.values()), "byStatus": my_apps},
                       "employer": {"canPost": ok_post, "jobs": sum(my_jobs.values()), "byStatus": my_jobs}},
            "meetings": {"upcoming": upcoming, "awaitingMyAnswer": pending}, "services": {"active": services},
            "nextSteps": steps}
