"""Hiring (HGV2-19/20, vlq #170/#171; V2 spec §15). Module name `hiring`. Candidates never pay. Fake jobs, misleading pay and
data resale are prohibited: every new job is reviewed before it goes live, reports pause a job automatically.

Who can post: an owner/admin/manager of a VERIFIED organisation workspace (#154), or an individual with a VERIFIED
professional profile (#153). Adults only. Who can apply: adults who opted in on their professional profile (can_apply).

  POST /hiring/jobs                       create → pending_review           PUT /hiring/jobs/{id}   edit (→ review again)
  POST /hiring/jobs/{id}/{pause|resume|close}
  GET  /hiring/jobs?q=&category=&state=&mode=   Glow listing (open, platform glow|both, before deadline)
  GET  /hiring/jobs/{id}                  any signed-in user for open jobs (Hush jobs travel as links); poster always
  POST /hiring/jobs/{id}/apply            {answers, coverNote, resumeUrl?, source, consent: true} → one application id
  GET  /hiring/me/applications · POST /hiring/applications/{id}/withdraw
  GET  /hiring/employer/jobs · GET /hiring/jobs/{id}/applications · POST /hiring/applications/{id}/status
  GET  /hiring/employer/dashboard         pipeline counts per job, time to first response (#171)
  POST /hiring/jobs/{id}/report           3 distinct reports → job paused for review
  GET  /admin/hiring/jobs?status= · POST /admin/hiring/jobs/{id}/review {decision: approve|reject|remove, note}
Retention (owner decision): resumes and answers are removed 180 days after the job closes (prune_closed).
Switch: Admin → User app → hiring.enabled.
"""
import logging, re, threading
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select, func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .db import get_db, SessionLocal
from . import models as M
from . import models_hiring as H
from .security import current_user, audit
from .perms import perm
from .ratelimit import enforce

router = APIRouter()
CATEGORIES = ("it", "office", "sales", "marketing", "design", "finance", "hr", "operations", "education", "healthcare", "hospitality",
              "retail", "logistics", "manufacturing", "construction", "legal", "media", "customer_support", "other")
FLOW = {"applied": ("shortlisted", "rejected"), "shortlisted": ("interview", "offer", "rejected"), "interview": ("offer", "rejected"),
        "offer": ("hired", "rejected"), "hired": (), "rejected": (), "withdrawn": ()}
CANDIDATE_FEE = re.compile(r"(registration|processing|training|security|joining|application)\s+(fee|charge|deposit)|pay\s+(?:us|₹|rs\.?)", re.I)
REPORTS_TO_PAUSE = 3
RESUME_KEEP_MS = 180 * 86_400_000
DAY = 86_400_000


def _on(db: Session):
    from .user_app import setting
    if not setting(db, "hiring.enabled"): raise HTTPException(503, "Hiring is turned off right now")

def _adult(u: M.User) -> bool:
    from .routes_trust import is_teen
    return not is_teen(u)

def poster_org(db: Session, u: M.User) -> str | None:
    """The verified workspace u may post for (owner/admin/manager), else None."""
    from .routes_org import _org
    from . import models_ads as A
    adv = db.scalar(select(A.Advertiser).where(A.Advertiser.owner_id == u.id))
    if adv: role, oid = "owner", adv.id
    else:
        seat = db.get(M.KV, ("org_seat", u.id)); oid = (seat.value or {}).get("orgId") if seat else None
        role = (_org(db, oid)["members"].get(u.id) or {}).get("role") if oid else None
    if oid and role == "manager":
        from .enterprise import limited
        if limited(db, oid, u.id, role): return None      # only part of the company: never speaks for all of it
    if oid and role in ("owner", "admin", "manager") and _org(db, oid)["verification"].get("status") == "verified": return oid
    return None

def can_post(db: Session, u: M.User) -> tuple[bool, str | None]:
    if not _adult(u) or u.suspended: return False, None
    if (oid := poster_org(db, u)): return True, oid
    v = db.get(M.KV, ("pro_verify", u.id))
    return (bool(v and (v.value or {}).get("status") == "verified"), None)

def _manages(db: Session, u: M.User, j: H.Job) -> bool:
    return j.poster_id == u.id or (j.org_id is not None and poster_org(db, u) == j.org_id)


def jobs_json(rows, db: Session, full: bool = False) -> list[dict]:
    """job_json for a list: employers and numbers of applications in three queries."""
    from . import models_ads as A
    rows = list(rows)
    if not rows: return []
    _held = [*db.scalars(select(A.Advertiser).where(A.Advertiser.id.in_({j.org_id for j in rows if j.org_id}))), *db.scalars(select(M.User).where(M.User.id.in_({j.poster_id for j in rows})))]      # held in a name: SQLAlchemy forgets rows nobody holds, and then asks for each one again
    n = dict(db.execute(select(H.Application.job_id, func.count()).where(H.Application.job_id.in_([j.id for j in rows])).group_by(H.Application.job_id)).all()) if full else {}
    return [job_json(j, db, full, n) for j in rows]


def job_json(j: H.Job, db: Session, full: bool = False, counts: dict | None = None) -> dict:
    out = {"id": j.id, "title": j.title, "category": j.category, "skills": j.skills, "salaryMin": j.salary_min, "salaryMax": j.salary_max,
           "expMin": j.exp_min, "expMax": j.exp_max, "vacancies": j.vacancies, "workMode": j.work_mode, "location": j.location, "state": j.state,
           "deadlineAt": j.deadline_at, "platform": j.platform, "status": j.status, "at": j.at, "orgId": j.org_id, "jobType": j.job_type, "durationMonths": j.duration_months,
           "description": j.description, "screening": j.screening}
    if j.org_id:
        from . import models_ads as A
        adv = db.get(A.Advertiser, j.org_id); out["employer"] = {"name": adv.business_name if adv else None, "verified": True}
    else:
        p = db.get(M.User, j.poster_id); out["employer"] = {"name": p.name if p else None, "handle": p.handle if p else None, "verified": True}
    if full: out.update(reviewNote=j.review_note, reports=len(j.reports or []), closedAt=j.closed_at,
                        applications=counts.get(j.id, 0) if counts is not None else db.scalar(select(func.count()).select_from(H.Application).where(H.Application.job_id == j.id)) or 0)
    return out


class Q(BaseModel): q: str = Field(min_length=3, max_length=200); required: bool = True

class JobIn(BaseModel):
    title: str = Field(min_length=4, max_length=120); category: str; description: str = Field(min_length=30, max_length=8000)
    skills: list[str] = Field(default_factory=list, max_length=30)
    salaryMin: int | None = Field(default=None, ge=0, le=10**12); salaryMax: int | None = Field(default=None, ge=0, le=10**12)
    expMin: int = Field(default=0, ge=0, le=50); expMax: int | None = Field(default=None, ge=0, le=60)
    vacancies: int = Field(default=1, ge=1, le=10_000); workMode: str = Field(pattern="^(onsite|remote|hybrid)$")
    location: str = Field(default="", max_length=120); state: str = Field(default="", max_length=40)
    deadlineDays: int = Field(default=30, ge=1, le=120); screening: list[Q] = Field(default_factory=list, max_length=10)
    platform: str = Field(default="both", pattern="^(hush|glow|both)$")
    jobType: str = Field(default="full_time", pattern="^(full_time|part_time|contract|internship|freelance)$")
    durationMonths: int | None = Field(default=None, ge=1, le=24)   # internships / contracts
    orderId: str | None = Field(default=None, max_length=40)        # R149: the paid posting order, needed while fees.jobPostingFee is on

def _check(b: JobIn):
    if b.category not in CATEGORIES: raise HTTPException(400, "Unknown category")
    if b.salaryMin is not None and b.salaryMax is not None and b.salaryMax < b.salaryMin: raise HTTPException(400, "Maximum salary is below the minimum")
    if b.salaryMax and b.salaryMin and b.salaryMax > 5 * b.salaryMin: raise HTTPException(400, "Salary range is too wide to be meaningful (max ≤ 5 × min)")
    if b.expMax is not None and b.expMax < b.expMin: raise HTTPException(400, "Maximum experience is below the minimum")
    if CANDIDATE_FEE.search(b.title + " " + b.description): raise HTTPException(400, "Jobs can't ask candidates to pay — remove any fee or deposit")
    if b.workMode != "remote" and not b.location.strip(): raise HTTPException(400, "Add the work location")
    b.state = state_code(b.state)
    if b.jobType in ("internship", "contract") and not b.durationMonths: raise HTTPException(400, "Add the duration in months for internships and contracts")

@router.post("/hiring/jobs")
def create_job(b: JobIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db); enforce("hiring", "post:" + u.id)
    ok, oid = can_post(db, u)
    if not ok: raise HTTPException(403, "Posting jobs needs a verified organisation workspace or a verified professional profile")
    _check(b)
    j = H.Job(poster_id=u.id, org_id=oid, title=b.title.strip(), category=b.category, description=b.description.strip(),
              skills=[s.strip()[:40] for s in b.skills if s.strip()], salary_min=b.salaryMin, salary_max=b.salaryMax, exp_min=b.expMin, exp_max=b.expMax,
              vacancies=b.vacancies, work_mode=b.workMode, location=b.location.strip(), state=b.state.strip(), deadline_at=M.now_ms() + b.deadlineDays * DAY,
              screening=[q.model_dump() for q in b.screening], platform=b.platform, job_type=b.jobType, duration_months=b.durationMonths, status="pending_review")
    db.add(j); db.flush()
    from . import work_fees as WF
    if WF.asked(db, u, "fees.jobPostingFee"): j_order = WF.use_paid_order(db, u, b.orderId, WF.JOBS, "hiring_job", j.id, "job posting fee"); audit(db, u.handle, "hiring.job_fee", f"{j.id} {j_order}")
    audit(db, u.handle, "hiring.job_create", f"{j.id} {j.title[:60]}"); db.commit()
    return job_json(j, db, True)

def _my_job(db: Session, u: M.User, jid: str, lock: bool = False) -> H.Job:
    j = db.get(H.Job, jid, with_for_update=lock or None)
    if not j or not _manages(db, u, j): raise HTTPException(404, "Job not found")
    return j

@router.put("/hiring/jobs/{jid}")
def edit_job(jid: str, b: JobIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db); j = _my_job(db, u, jid, lock=True)
    if j.status in ("closed", "removed"): raise HTTPException(409, "This job is closed")
    if j.status == "held": raise HTTPException(409, "This job is on hold while we check it")
    _check(b)
    j.title, j.category, j.description, j.skills = b.title.strip(), b.category, b.description.strip(), [s.strip()[:40] for s in b.skills if s.strip()]
    j.salary_min, j.salary_max, j.exp_min, j.exp_max, j.vacancies = b.salaryMin, b.salaryMax, b.expMin, b.expMax, b.vacancies
    j.work_mode, j.location, j.state, j.screening, j.platform, j.job_type = b.workMode, b.location.strip(), b.state.strip(), [q.model_dump() for q in b.screening], b.platform, b.jobType
    j.duration_months = b.durationMonths
    j.status, j.updated_at = "pending_review", M.now_ms()   # a material edit goes back through review (spec §02)
    audit(db, u.handle, "hiring.job_edit", j.id); db.commit()
    return job_json(j, db, True)

def waits(j: H.Job) -> bool:
    """Paused by people's reports, not by its employer: staff decide."""
    return j.status == "paused" and not j.reviewed_by and len({r["by"] for r in j.reports or []}) >= REPORTS_TO_PAUSE

def job_action(jid: str, action: str, u: M.User, db: Session):
    j = _my_job(db, u, jid, lock=True)
    allowed = {"pause": ("open",), "resume": ("paused",), "close": ("open", "paused", "pending_review")}[action]
    if j.status not in allowed: raise HTTPException(409, f"Can't {action} a job that is {j.status}")
    if action == "resume" and waits(j): raise HTTPException(409, "Paused after reports — waiting for review")
    j.status = {"pause": "paused", "resume": "open", "close": "closed"}[action]; j.updated_at = M.now_ms()
    if action == "close": j.closed_at = M.now_ms()
    audit(db, u.handle, f"hiring.job_{action}", j.id); db.commit()
    return job_json(j, db, True)


@router.post("/hiring/jobs/{jid}/pause")
def pause_job(jid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return job_action(jid, "pause", u, db)
@router.post("/hiring/jobs/{jid}/resume")
def resume_job(jid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return job_action(jid, "resume", u, db)
@router.post("/hiring/jobs/{jid}/close")
def close_job(jid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return job_action(jid, "close", u, db)


@router.get("/hiring/jobs")
def list_jobs(q: str = Query("", max_length=80), category: str | None = None, state: str | None = None, mode: str | None = None, type: str | None = None,
              limit: int = Query(30, ge=1, le=100), offset: int = Query(0, ge=0), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db)
    s = select(H.Job).where(H.Job.status == "open", H.Job.platform.in_(("glow", "both")), H.Job.deadline_at > M.now_ms())
    if q.strip(): s = s.where(or_(H.Job.title.ilike(f"%{q.strip()}%"), H.Job.description.ilike(f"%{q.strip()}%")))
    if category: s = s.where(H.Job.category == category)
    if state: s = s.where(H.Job.state == state_code(state))
    if mode: s = s.where(H.Job.work_mode == mode)
    if type: s = s.where(H.Job.job_type == type)
    rows = db.scalars(s.order_by(H.Job.at.desc()).offset(offset).limit(limit)).all()
    return {"items": jobs_json(rows, db), "offset": offset, "limit": limit}

def state_code(v: str) -> str:
    """Job/company region as the 2-letter state/UT code (accepts the code or the full name). Empty stays empty."""
    from .geo_india import STATES
    v = (v or "").strip()
    if not v: return ""
    for code, name, *_ in STATES:
        if v.upper() == code or v.lower() == name.lower(): return code
    raise HTTPException(400, "Unknown state — use a state/UT code like TN or its full name")

@router.get("/hiring/jobs/local")
def local_jobs(limit: int = Query(30, ge=1, le=100), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """EM-11-012 local job opportunities: open jobs in your home state (profile region), on-site/hybrid first, then remote
    jobs open to anyone. No region set → ask for one; we never infer it from device location."""
    _on(db)
    st = (u.state or "").upper()
    if not st: return {"needsRegion": True, "state": None, "items": []}
    base = select(H.Job).where(H.Job.status == "open", H.Job.platform.in_(("glow", "both")), H.Job.deadline_at > M.now_ms())
    near = db.scalars(base.where(H.Job.state == st, H.Job.work_mode != "remote").order_by(H.Job.at.desc()).limit(limit)).all()
    remote = db.scalars(base.where(H.Job.work_mode == "remote").order_by(H.Job.at.desc()).limit(max(0, limit - len(near)))).all()
    return {"needsRegion": False, "state": st, "items": [{**d, "local": i < len(near)} for i, d in enumerate(jobs_json([*near, *remote], db))]}

@router.get("/hiring/jobs/{jid}")
def get_job(jid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    j = db.get(H.Job, jid)
    if not j: raise HTTPException(404, "Job not found")
    if _manages(db, u, j): return job_json(j, db, True)
    if j.status != "open": raise HTTPException(404, "Job not found")
    out = job_json(j, db)
    mine = db.scalar(select(H.Application).where(H.Application.job_id == j.id, H.Application.applicant_id == u.id))
    out["myApplication"] = {"id": mine.id, "status": mine.status} if mine else None
    return out


class ApplyIn(BaseModel):
    answers: list[str] = Field(default_factory=list, max_length=10); coverNote: str = Field(default="", max_length=2000)
    resumeUrl: str | None = Field(default=None, pattern=r"^/media/[\w.-]+$"); source: str = Field(default="glow", pattern="^(hush|glow|link)$")
    consent: bool

@router.post("/hiring/jobs/{jid}/apply")
def apply(jid: str, b: ApplyIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db); enforce("hiring", "apply:" + u.id)
    from .routes_pro_profile import can_apply
    j = db.get(H.Job, jid)
    if not j or j.status != "open" or j.deadline_at < M.now_ms(): raise HTTPException(404, "This job isn't taking applications")
    if _manages(db, u, j): raise HTTPException(400, "You can't apply to your own job")
    from .v2common import blocked_between
    if blocked_between(db, u.id, j.poster_id): raise HTTPException(404, "This job isn't taking applications")
    if not can_apply(db, u): raise HTTPException(403, "Turn on 'Open to job applications' in your professional profile first (adults only)")
    if not b.consent: raise HTTPException(400, "Agree to share your professional profile with this employer to apply")
    for i, q in enumerate(j.screening or []):
        if q.get("required") and not (i < len(b.answers) and b.answers[i].strip()): raise HTTPException(400, f"Answer: {q['q']}")
    if b.resumeUrl:
        from .routes_uploads import media_for
        mf = media_for(db, b.resumeUrl)
        if not mf or mf.owner_id != u.id: raise HTTPException(400, "The resume must be your own upload")
    a = H.Application(job_id=j.id, applicant_id=u.id, answers=[x.strip()[:1000] for x in b.answers], cover_note=b.coverNote.strip(),
                      resume_url=b.resumeUrl, source=b.source, history=[{"at": M.now_ms(), "status": "applied", "by": u.handle}])
    db.add(a)
    try: db.flush()
    except IntegrityError:
        db.rollback(); mine = db.scalar(select(H.Application).where(H.Application.job_id == j.id, H.Application.applicant_id == u.id))
        raise HTTPException(409, {"message": "You already applied to this job", "applicationId": mine.id if mine else None})
    db.add(M.Notice(user_id=j.poster_id, kind="hiring", title=f"New applicant for {j.title}", body=f"{u.name} applied via {b.source}.", route="Applicants", params={"id": j.id}))
    audit(db, u.handle, "hiring.apply", f"{j.id} {a.id} {b.source}"); db.commit()
    return {"id": a.id, "jobId": j.id, "status": a.status}

def app_json(a: H.Application, db: Session, employer: bool) -> dict:
    out = {"id": a.id, "jobId": a.job_id, "status": a.status, "source": a.source, "at": a.at, "updatedAt": a.updated_at, "history": a.history}
    if employer:
        p = db.get(M.User, a.applicant_id)
        from .routes_pro_profile import get as pro
        out.update(applicant={"id": a.applicant_id, "handle": p.handle if p else None, "name": p.name if p else None, "profile": pro(db, a.applicant_id)},
                   answers=a.answers, coverNote=a.cover_note, resumeUrl=a.resume_url, pruned=a.pruned)
        out["history"] = [{k: v for k, v in h.items() if k != "privateNote"} | ({"note": h.get("privateNote")} if h.get("privateNote") else {}) for h in a.history]
    else:
        j = db.get(H.Job, a.job_id); out["job"] = {"title": j.title if j else None, "status": j.status if j else None}
        out["history"] = [{k: v for k, v in h.items() if k not in ("privateNote", "by")} for h in a.history]
    return out

@router.get("/hiring/me/applications")
def my_applications(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(H.Application).where(H.Application.applicant_id == u.id).order_by(H.Application.at.desc()).limit(200)).all()
    _jobs = db.scalars(select(H.Job).where(H.Job.id.in_({a.job_id for a in rows}))).all() if rows else []      # held in a name: SQLAlchemy forgets rows nobody holds, and then asks for each one again
    return {"items": [app_json(a, db, False) for a in rows]}

@router.post("/hiring/applications/{aid}/withdraw")
def withdraw(aid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a = db.get(H.Application, aid, with_for_update=True)
    if not a or a.applicant_id != u.id: raise HTTPException(404, "Application not found")
    if a.status in ("hired", "rejected", "withdrawn"): raise HTTPException(409, f"Already {a.status}")
    a.status, a.updated_at = "withdrawn", M.now_ms(); a.history = [*a.history, {"at": M.now_ms(), "status": "withdrawn", "by": u.handle}]
    from .routes_meetings import end_interviews; end_interviews(db, a.id, by=u.id)
    audit(db, u.handle, "hiring.withdraw", a.id); db.commit()
    return app_json(a, db, False)


@router.get("/hiring/employer/jobs")
def employer_jobs(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    oid = poster_org(db, u)
    s = select(H.Job).where(or_(H.Job.poster_id == u.id, H.Job.org_id == oid) if oid else H.Job.poster_id == u.id).order_by(H.Job.at.desc()).limit(200)
    return {"items": jobs_json(db.scalars(s), db, True)}

@router.get("/hiring/jobs/{jid}/applications")
def job_applications(jid: str, status: str | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    j = _my_job(db, u, jid)
    s = select(H.Application).where(H.Application.job_id == j.id)
    if status: s = s.where(H.Application.status == status)
    from .leaving import Leaving, pre
    gone = Leaving(db, but=u.id)   # an applicant who is leaving is not shown to the employer (cancelling brings the application back)
    rows = [a for a in pre(gone, db.scalars(s.order_by(H.Application.at)), "applicant_id") if a.applicant_id not in gone]
    from .routes_pro_profile import NS as PRO
    ids = [a.applicant_id for a in rows]; _held = [*db.scalars(select(M.User).where(M.User.id.in_(ids))), *db.scalars(select(M.KV).where(M.KV.ns == PRO, M.KV.key.in_(ids)))] if ids else []
    from .assessments import shown_results
    from .r78_rewards import on
    tests = shown_results(db, *{a.applicant_id for a in rows if a.status not in ("withdrawn", "rejected") and not a.pruned}) if on(db, u, "assessments") else {}      # only what each person chose to show, while they apply
    return {"job": job_json(j, db, True), "items": [{**app_json(a, db, True), "tests": tests.get(a.applicant_id, [])[:10] if a.status not in ("withdrawn", "rejected") and not a.pruned else []} for a in rows]}

class StatusIn(BaseModel):
    status: str = Field(pattern="^(shortlisted|interview|offer|hired|rejected)$"); note: str = Field(default="", max_length=500)
    messageToCandidate: str = Field(default="", max_length=500)

@router.post("/hiring/applications/{aid}/status")
def set_status(aid: str, b: StatusIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a = db.get(H.Application, aid, with_for_update=True)
    j = db.get(H.Job, a.job_id) if a else None
    if not a or not j or not _manages(db, u, j): raise HTTPException(404, "Application not found")
    if b.status not in FLOW.get(a.status, ()): raise HTTPException(409, f"Can't move from {a.status} to {b.status}")
    a.status, a.updated_at = b.status, M.now_ms()
    a.history = [*a.history, {"at": M.now_ms(), "status": b.status, "by": u.handle, **({"privateNote": b.note} if b.note else {}),
                              **({"message": b.messageToCandidate} if b.messageToCandidate else {})}]
    titles = {"shortlisted": "You're shortlisted", "interview": "Interview stage", "offer": "You have an offer", "hired": "You're hired", "rejected": "Application update"}
    db.add(M.Notice(user_id=a.applicant_id, kind="hiring", title=f"{titles[b.status]} — {j.title}", body=b.messageToCandidate or "Open Hiring to see the update.",
                    route="MyApplications", params={"applicationId": a.id}))
    if b.status == "rejected":
        from .routes_meetings import end_interviews; end_interviews(db, a.id, by=u.id)
    audit(db, u.handle, "hiring.status", f"{a.id} → {b.status}"); db.commit()
    return app_json(a, db, True)

@router.get("/hiring/employer/dashboard")
def dashboard(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    jobs = employer_jobs(u, db)["items"]; ids = [j["id"] for j in jobs]
    counts: dict[str, dict] = {i: {} for i in ids}
    if ids:
        for jid, st, n in db.execute(select(H.Application.job_id, H.Application.status, func.count()).where(H.Application.job_id.in_(ids)).group_by(H.Application.job_id, H.Application.status)):
            counts[jid][st] = n
    waits = []
    for a in (db.scalars(select(H.Application).where(H.Application.job_id.in_(ids))) if ids else []):
        first = next((h for h in a.history[1:] if h.get("status") not in ("withdrawn",)), None)
        if first: waits.append(first["at"] - a.at)
    tot = {k: sum(c.get(k, 0) for c in counts.values()) for k in FLOW}
    return {"jobs": [{"id": j["id"], "title": j["title"], "status": j["status"], "pipeline": counts[j["id"]], "total": sum(counts[j["id"]].values())} for j in jobs],
            "totals": tot, "openJobs": sum(1 for j in jobs if j["status"] == "open"),
            "medianFirstResponseHours": round(sorted(waits)[len(waits) // 2] / 3_600_000, 1) if waits else None}


class ReportIn(BaseModel): reason: str = Field(pattern="^(fake|fee_asked|misleading_pay|scam|offensive|other)$"); details: str = Field(default="", max_length=500)

@router.post("/hiring/jobs/{jid}/report")
def report(jid: str, b: ReportIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    enforce("hiring", "report:" + u.id)
    j = db.get(H.Job, jid, with_for_update=True)
    if not j or j.status not in ("open", "paused"): raise HTTPException(404, "Job not found")
    if any(r["by"] == u.id for r in j.reports or []): return {"reported": True}
    j.reports = [*(j.reports or []), {"by": u.id, "reason": b.reason, "details": b.details, "at": M.now_ms()}]
    if len({r["by"] for r in j.reports}) >= REPORTS_TO_PAUSE and j.status == "open":
        j.status, j.reviewed_by = "paused", None
        db.add(M.Notice(user_id=j.poster_id, kind="hiring", title=f"'{j.title}' paused for review", body="Several people reported this job. Our team will review it."))
    audit(db, u.handle, "hiring.report", f"{j.id} {b.reason}"); db.commit()
    return {"reported": True}


ADMIN = perm("moderation")

@router.get("/admin/hiring/jobs")
def admin_jobs(status: str = "pending_review", a: M.User = Depends(ADMIN), db: Session = Depends(get_db)):
    s = select(H.Job).order_by(H.Job.at).limit(500)
    if status == "reported": s = s.where(func.json_array_length(H.Job.reports) > 0)
    elif status != "all": s = s.where(H.Job.status == status)
    js = db.scalars(s).all()
    from .staff_security import may_see
    who = may_see(db, a, "moderation.write")      # who reported it: for those who decide
    return {"items": [{**d, "reportList": [x if who or not isinstance(x, dict) else {**x, "by": None} for x in j.reports or []], "waits": waits(j)} for j, d in zip(js, jobs_json(js, db, True))]}

class ReviewIn(BaseModel): decision: str = Field(pattern="^(approve|reject|remove|hold)$"); note: str = Field(min_length=3, max_length=300)

@router.post("/admin/hiring/jobs/{jid}/review")
def admin_review(jid: str, b: ReviewIn, a: M.User = Depends(ADMIN), db: Session = Depends(get_db)):
    j = db.get(H.Job, jid, with_for_update=True)
    if not j: raise HTTPException(404, "Job not found")
    if j.poster_id == a.id: raise HTTPException(403, "You can't review your own job")
    if b.decision == "approve" and not waits(j) and j.status not in ("pending_review", "rejected", "removed", "open", "held"): raise HTTPException(409, f"This job is {j.status}. Only its employer can open it again")
    if b.decision == "hold" and j.status != "open" and not waits(j): raise HTTPException(409, f"This job is {j.status}: there is nothing to hold")      # hidden while staff look into it; its employer can't reopen it
    j.status = {"approve": "open", "reject": "rejected", "remove": "removed", "hold": "held"}[b.decision]
    j.review_note, j.reviewed_by, j.updated_at = b.note, a.handle, M.now_ms()
    if b.decision == "approve": j.reports, j.closed_at = [], None      # open again: the 180 days for its CVs start at the next closing
    said = {"approve": "is live", "reject": "was rejected", "remove": "was removed", "hold": "is on hold while we check it"}[b.decision]
    db.add(M.Notice(user_id=j.poster_id, kind="hiring", title=f"'{j.title}' {said}", body=b.note))
    if b.decision == "remove":
        for ap in db.scalars(select(H.Application).where(H.Application.job_id == j.id, H.Application.status.in_(("applied", "shortlisted", "interview", "offer")))):
            db.add(M.Notice(user_id=ap.applicant_id, kind="hiring", title=f"'{j.title}' was removed", body="This job broke our rules and was taken down. Never pay anyone to get a job."))
    audit(db, a.handle, f"admin.hiring_{b.decision}", f"{j.id} · {b.note[:120]}"); db.commit()
    return job_json(j, db, True)


# ---------- retention (owner decision: resumes 180 days after the job closes) ----------
def prune_closed(db: Session) -> int:
    cut = M.now_ms() - RESUME_KEEP_MS; n = 0
    for j in db.scalars(select(H.Job).where(H.Job.status.in_(("closed", "removed", "rejected")), H.Job.closed_at.is_not(None), H.Job.closed_at < cut)):
        for a in db.scalars(select(H.Application).where(H.Application.job_id == j.id, H.Application.pruned == False)):  # noqa: E712
            a.resume_url, a.answers, a.cover_note, a.pruned = None, [], "", True; n += 1
    db.commit(); return n

def each(db: Session, *jobs):
    """One that fails doesn't stop the rest, and nobody is told about work that was rolled back (ls_out: loop_sessions.done)."""
    for f in jobs:
        try: f(db)
        except Exception: db.rollback(); db.info.pop("ls_out", None); logging.getLogger("vibeloop").exception("%s.%s", f.__module__, f.__name__)

def hiring_loop(stop: threading.Event, every_sec: int = 600):   # 10 min: meeting reminders go out ~1 h ahead
    while not stop.wait(every_sec):
        db = SessionLocal()
        try:
            # deadline passed → closed (so retention can start counting)
            for j in db.scalars(select(H.Job).where(H.Job.status.in_(("open", "paused", "held")), H.Job.deadline_at < M.now_ms())): j.status, j.closed_at = "closed", M.now_ms()
            db.commit(); prune_closed(db)
            from . import loop_alerts, loop_chat, loop_posts, loop_queue, loop_sessions
            from .routes_meetings import remind_meetings, prune_meetings
            from .routes_creator_money import remind_sessions
            from .addons.routes_addons_b5 import remind_office
            from .addons.routes_addons_b14 import flame_warn      # L1567: a Chat Flame that ends tonight (flameExpiryPush, OFF)
            each(db, remind_meetings, prune_meetings, remind_sessions, remind_office, flame_warn, loop_sessions.tidy, loop_posts.tidy, loop_chat.tidy, loop_alerts.tidy, loop_queue.tidy)
        except Exception: db.rollback()
        finally: db.close()


# ---------- public company page (EM-15-005) ----------
@router.get("/companies/{oid}")
def company_page(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A verified organisation's public page: name, verified legal identity, departments, open jobs. Unverified → 404."""
    from .business_site import one
    from .routes_org import _org
    from . import business_page as BP, models_ads as A
    oid = BP.resolve(db, oid, u); adv = db.get(A.Advertiser, oid); page = BP.visible(db, adv, u)
    try: adv = one(db, u, oid)
    except HTTPException:
        if not page: raise
        # R153: no papers needed for a page; nothing nobody checked is shown as if it were
        return {"id": oid, "name": adv.business_name, "legalName": None, "verified": False, "category": adv.category, "website": None, "departments": [],
                "registrations": {}, "openJobs": [], "page": BP.public_json(db, adv, page, u, False)}
    org = _org(db, oid)
    legal = org.get("legal") or {}
    jobs = db.scalars(select(H.Job).where(H.Job.org_id == oid, H.Job.status == "open", H.Job.platform.in_(("glow", "both")),
                                          H.Job.deadline_at > M.now_ms()).order_by(H.Job.at.desc()).limit(50)).all()
    return {"id": oid, "name": adv.business_name, "legalName": legal.get("legalName"), "verified": True, "category": adv.category,
            "website": adv.website or None, "departments": org.get("departments", []),
            "registrations": {k: bool(legal.get(k)) for k in ("cin", "udyam", "gstin")},   # which registrations were verified — not the numbers
            "openJobs": jobs_json(jobs, db), "page": BP.public_json(db, adv, page, u, True) if page else None}
