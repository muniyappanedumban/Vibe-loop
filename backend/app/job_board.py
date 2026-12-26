"""R90 (vibeloop8) jobs marketplace + official interviews. features.jobs, OFF by default (404 while OFF).
Not app/jobs.py (that is background-worker leadership). Tables job_posts / job_applications (migration a8d3e5f7b901).
  POST   /jobs                         post a job (draft or open)
  GET    /jobs?district=&kind=&cursor= open jobs, newest first; blocked, leaving, suspended posters left out
  GET    /jobs/mine                    my posts with application counts
  GET    /jobs/{id}                    one open job (or my own in any state)
  PATCH  /jobs/{id}                    edit / open / close my post
  POST   /jobs/{id}/apply              apply (note, contact, resume = my own scanned file)
  GET    /jobs/applied                 my applications
  POST   /jobs/applications/{id}/withdraw
  GET    /jobs/{id}/applications       the poster only; contact decrypted only here and for the applicant
  POST   /jobs/applications/{id}/status   the poster: seen|shortlisted|rejected|hired
  POST   /jobs/applications/{id}/interview {at}  the poster: schedules an interview. The meeting reuses call links: the applicant may
                                        call the poster from 15 min before until 2 h after (calls.can_call -> call_links.link_allows).
Pay is free text: no money moves here. Adults only (posting and applying). The note is shown to the poster (the app says so).
A résumé is the applicant's own clean upload; the poster gets only its id through the application, and media access rules decide the rest. Contact details are encrypted at rest (crypto_store) and erased with the account."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .config_resolver import BASE
BASE["features"].setdefault("jobs", False)   # OFF until an admin turns it on
from .security import current_user, audit
from .perms import perm

def _gate(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Runs before the body is read: while OFF every route is a plain 404, never a 422 that shows its shape."""
    from .realtime import feature
    if not feature(db, u, "jobs"): raise HTTPException(404, "Not available")


router = APIRouter(tags=["jobs"], dependencies=[Depends(_gate)])
staff = APIRouter(tags=["jobs-admin"])   # staff routes: perm() refuses non-staff (401/403) first; the OFF 404 is only for members (FULL r213)
KINDS = ("full", "part", "gig", "intern")
PAGE = 30
BEFORE, AFTER = 15 * 60_000, 2 * 3_600_000


def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "jobs"): raise HTTPException(404, "Not available")


import re as _re
URL = _re.compile(r"(?i:\b(?:https?://|www\.)\S)|\b[a-z0-9-]{2,}\.(?:com|in|net|org|io|app|me|co|ly|link|xyz|info|biz|example)\b")   # any link; endings only in lowercase (people type links that way), so "ASP.NET" or "experience.In Chennai" pass
TECH = _re.compile(r"(?i)(?<![\w.])(?:asp\.net|socket\.io|node\.js|vue\.js|react\.js|next\.js|express\.js|d3\.js|three\.js|ado\.net|vb\.net)(?![\w/]|\.\w)")   # only standing alone: "scam.socket.io", "node.js.in", "asp.net/x" stay links; "I know socket.io." is fine


def has_link(t: str) -> bool: return bool(URL.search(TECH.sub(" ", t)))


def _clean(*texts: str | None):
    """Spam/abuse rules (pure, no switch): links, phone numbers, money-scam words, abuse. Contact goes in the encrypted contact field."""
    from .ai_spam import rule as spam
    from .ai_abuse import rule as abuse
    for t in texts:
        if not t or not t.strip(): continue
        r = spam({"text": t})
        if has_link(t) or r["score"] >= 0.8 or {"a phone number", "a chat or short link", "money-scam words"} & set(r["why"]):
            raise HTTPException(422, "Please don't put links, phone numbers or payment requests here; people contact each other through the app.")
        if abuse({"text": t}).get("score", 0) >= 0.8: raise HTTPException(422, "Please rephrase: this text looks abusive.")


FEE = _re.compile(r"(?i)\b(?:registration|processing|training|security|joining|application|interview|uniform|document(?:ation)?|placement|onboarding)\s+(?:fees?|charges?|deposits?)\b")
NO_FEE = _re.compile(r"(?i)\b(?:no|without|zero|free of|(?:never|not|don't|do not|won't)(?:\s+(?:ask|charge|take|collect|pay|want|need)(?:\s+for)?)?)\s+(?:(?:an?|any|the)\s+)?(?:\w+\s+(?:fees?|charges?|deposits?)\s*(?:,|or|and|/)\s*)*$")


def _no_fee(*texts: str | None):
    """Who applies never pays (the owner's hiring rule; R114 port of routes_hiring): a job that asks for a fee or a deposit isn't posted. "No registration fee" may stand there."""
    for t in texts:
        for m in FEE.finditer(t or ""):
            if not NO_FEE.search(t[:m.start()]): raise HTTPException(422, "People who apply must never pay. Please take out the fee or deposit.")


def _adult_writer(u: M.User):
    """Posting and applying: adults only for now (child/adolescent labour limits; no teen-suitable flag yet), not while restricted."""
    from .adult import need_adult
    from .routes_trust import assert_not_restricted
    need_adult(u, "Jobs are for adults (18+) for now")
    assert_not_restricted(u)


def _away(db: Session, u: M.User):
    from .leaving import Away
    return Away(db, u.id)


def _visible_owner(db: Session, u: M.User, owner_id: str) -> bool:
    from .leaving import gone_for
    return owner_id == u.id or (owner_id not in _away(db, u) and not gone_for(u, db.get(M.User, owner_id)))


def _job_json(j: M.JobPost, n: int | None = None) -> dict:
    d = {"id": j.id, "ownerId": j.owner_id, "title": j.title, "body": j.body, "place": j.place, "district": j.district, "pay": j.pay_text,
         "kind": j.kind, "status": j.status, "createdAt": j.created_at, "closedAt": j.closed_at}
    if n is not None: d["applications"] = n
    return d


def _app_json(a: M.JobApplication, contact: bool) -> dict:
    from .crypto_store import decrypt
    d = {"id": a.id, "jobId": a.job_id, "applicantId": a.applicant_id, "note": a.note, "resumeMediaId": a.resume_media_id,
         "status": a.status, "interviewAt": a.interview_at, "at": a.at}
    if contact: d["contact"] = decrypt(a.contact_enc)
    return d


class JobIn(BaseModel):
    title: str = Field(min_length=3, max_length=120); body: str = Field(default="", max_length=5000)
    place: str | None = Field(default=None, max_length=120); district: str | None = Field(default=None, max_length=90)
    pay: str | None = Field(default=None, max_length=80); kind: Literal[KINDS] = "full"  # type: ignore[valid-type]
    open: bool = False


class JobPatch(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=120); body: str | None = Field(default=None, max_length=5000)
    place: str | None = Field(default=None, max_length=120); district: str | None = Field(default=None, max_length=90)
    pay: str | None = Field(default=None, max_length=80); kind: Literal[KINDS] | None = None  # type: ignore[valid-type]
    status: Literal["draft", "open", "closed"] | None = None


@router.post("/jobs")
def create(b: JobIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); _adult_writer(u); _clean(b.title, b.body, b.place, b.pay); _no_fee(b.title, b.body, b.pay)
    from .trust import start_activity; start_activity(db, u, "job_poster")
    from .user_app import limit
    most = limit(db, "limits.jobsOpenPerPerson", 20, 1, 500)          # R96: admin key
    if db.scalar(select(func.count()).select_from(M.JobPost).where(M.JobPost.owner_id == u.id, M.JobPost.status == "open")) >= most:
        raise HTTPException(429, f"You can have {most} open jobs")
    j = M.JobPost(owner_id=u.id, title=" ".join(b.title.split()), body=b.body.strip(), place=b.place, district=b.district, pay_text=b.pay,
                  kind=b.kind, status="open" if b.open else "draft")
    db.add(j); db.flush()
    from . import work_fees as WF
    if WF.asked(db, u, "fees.jobPostingFee"): audit(db, u.handle, "jobs.fee", f"{j.id} {WF.use_paid_order(db, u, b.orderId, WF.JOBS, 'board_job', j.id, 'job posting fee')}")
    audit(db, u.handle, "jobs.create", j.id); db.commit()
    return _job_json(j)


@router.get("/jobs")
def browse(district: str | None = Query(None, max_length=90), kind: str | None = Query(None, max_length=16), cursor: int | None = Query(None, ge=0),
           u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    q = select(M.JobPost).where(M.JobPost.status == "open")
    if district: q = q.where(func.lower(func.trim(M.JobPost.district)) == district.strip().lower())
    if kind: q = q.where(M.JobPost.kind == kind)
    if cursor: q = q.where(M.JobPost.created_at < cursor)
    from .leaving import away_sql
    q = q.where(away_sql(M.JobPost.owner_id, u.id))
    got = db.scalars(q.order_by(M.JobPost.created_at.desc()).limit(PAGE)).all()
    from .leaving import gone_for
    owners = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_({j.owner_id for j in got} or {""})))}   # one query for the page
    rows = [j for j in got if j.owner_id == u.id or not gone_for(u, owners.get(j.owner_id))]
    return {"items": [_job_json(j) for j in rows], "next": got[-1].created_at if len(got) == PAGE else None}      # counted before people are left out


@router.get("/jobs/mine")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    jobs = db.scalars(select(M.JobPost).where(M.JobPost.owner_id == u.id).order_by(M.JobPost.created_at.desc()).limit(200)).all()
    counts = dict(db.execute(select(M.JobApplication.job_id, func.count()).where(M.JobApplication.job_id.in_([j.id for j in jobs] or [""]),
                                                                                 M.JobApplication.status != "withdrawn").group_by(M.JobApplication.job_id)).all())
    return {"items": [_job_json(j, counts.get(j.id, 0)) for j in jobs]}


@router.get("/jobs/applied")
def applied(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    rows = db.scalars(select(M.JobApplication).where(M.JobApplication.applicant_id == u.id).order_by(M.JobApplication.at.desc()).limit(200)).all()
    jobs = {j.id: j for j in db.scalars(select(M.JobPost).where(M.JobPost.id.in_({a.job_id for a in rows})))} if rows else {}
    away = _away(db, u); away.load(j.owner_id for j in jobs.values())
    def more(j):      # also after the post is closed: what one applied for, and whom to call (nobody who left or is blocked)
        return {"jobTitle": j.title if j else None, "ownerId": j.owner_id if j and j.owner_id not in away else None}
    return {"items": [{**_app_json(a, contact=True), **more(jobs.get(a.job_id))} for a in rows]}


def _job(db: Session, u: M.User, jid: str, own: bool = False) -> M.JobPost:
    j = db.get(M.JobPost, jid)
    if not j or (own and j.owner_id != u.id): raise HTTPException(404, "Job not found")
    if j.owner_id != u.id and (j.status != "open" or not _visible_owner(db, u, j.owner_id)): raise HTTPException(404, "Job not found")
    return j


@router.get("/jobs/{jid}")
def one(jid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); j = _job(db, u, jid)
    mine_app = db.scalar(select(M.JobApplication).where(M.JobApplication.job_id == jid, M.JobApplication.applicant_id == u.id))
    return {**_job_json(j), "mine": j.owner_id == u.id, "myApplication": _app_json(mine_app, contact=True) if mine_app else None}


@router.patch("/jobs/{jid}")
def edit(jid: str, b: JobPatch, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    if b.model_dump(exclude_none=True) != {"status": "closed"}: _adult_writer(u)      # taking one's own post down is always possible
    _clean(b.title, b.body, b.place, b.pay); _no_fee(b.title, b.body, b.pay)   # every edit, so a restricted account can't reopen a post
    j = db.get(M.JobPost, jid, with_for_update=True)
    if not j or j.owner_id != u.id: raise HTTPException(404, "Job not found")
    if j.status == "held": raise HTTPException(409, "This job is on hold by moderators")
    for k, col in (("title", "title"), ("body", "body"), ("place", "place"), ("district", "district"), ("pay", "pay_text"), ("kind", "kind")):
        v = getattr(b, k)
        if v is not None: setattr(j, col, v.strip() if isinstance(v, str) else v)
    if b.status and b.status != j.status:
        j.status = b.status; j.closed_at = M.now_ms() if b.status == "closed" else None
    audit(db, u.handle, "jobs.edit", j.id); db.commit()
    return _job_json(j)


class ApplyIn(BaseModel):
    note: str = Field(default="", max_length=1000); contact: str | None = Field(default=None, max_length=200)
    resumeMediaId: str | None = Field(default=None, max_length=40)


@router.post("/jobs/{jid}/apply")
def apply(jid: str, b: ApplyIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); _adult_writer(u); j = _job(db, u, jid)
    if j.owner_id == u.id: raise HTTPException(400, "You can't apply to your own job")
    from .v2common import blocked_between
    if blocked_between(db, u.id, j.owner_id): raise HTTPException(404, "Job not found")
    _clean(b.note)
    if b.resumeMediaId:
        mf = db.get(M.MediaFile, b.resumeMediaId)
        if not mf or mf.owner_id != u.id: raise HTTPException(400, "Pick one of your own files")
        if mf.scan_status != "clean": raise HTTPException(400, "That file is still being checked")
    old = db.scalar(select(M.JobApplication).where(M.JobApplication.job_id == jid, M.JobApplication.applicant_id == u.id).with_for_update())
    if old and old.status != "withdrawn": raise HTTPException(409, "You've already applied")
    from .crypto_store import encrypt
    enc = encrypt(b.contact.strip()) if b.contact and b.contact.strip() else None
    if old: old.note, old.contact_enc, old.resume_media_id, old.status, old.interview_at, old.call_link_id, old.at = b.note.strip(), enc, b.resumeMediaId, "sent", None, None, M.now_ms(); a = old
    else: a = M.JobApplication(job_id=jid, applicant_id=u.id, note=b.note.strip(), contact_enc=enc, resume_media_id=b.resumeMediaId); db.add(a)
    db.flush(); audit(db, u.handle, "jobs.apply", f"{jid} {a.id}"); db.commit()
    return _app_json(a, contact=True)


def _application(db: Session, aid: str) -> tuple[M.JobApplication, M.JobPost]:
    a = db.get(M.JobApplication, aid, with_for_update=True)
    j = db.get(M.JobPost, a.job_id) if a else None
    if not a or not j: raise HTTPException(404, "Application not found")
    return a, j


@router.post("/jobs/applications/{aid}/withdraw")
def withdraw(aid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); a, j = _application(db, aid)
    if a.applicant_id != u.id: raise HTTPException(404, "Application not found")
    _end_interview(db, a, j)
    a.status = "withdrawn"; a.contact_enc = None; db.commit()   # contact goes with the withdrawal
    return _app_json(a, contact=True)


@router.get("/jobs/{jid}/applications")
def applications(jid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); j = db.get(M.JobPost, jid)
    if not j or j.owner_id != u.id: raise HTTPException(404, "Job not found")
    away = _away(db, u)
    rows = db.scalars(select(M.JobApplication).where(M.JobApplication.job_id == jid, M.JobApplication.status != "withdrawn").order_by(M.JobApplication.at.desc()).limit(500)).all()
    away.load(a.applicant_id for a in rows)
    rows = [a for a in rows if a.applicant_id not in away]
    who = {i: {"applicantName": n, "applicantHandle": h} for i, n, h in db.execute(select(M.User.id, M.User.name, M.User.handle).where(M.User.id.in_({a.applicant_id for a in rows})))} if rows else {}
    from .assessments import shown_results
    from .r78_rewards import on
    tests = shown_results(db, *who) if on(db, u, "assessments") else {}
    return {"items": [{**_app_json(a, contact=True), **who.get(a.applicant_id, {}), "tests": tests.get(a.applicant_id, [])[:10]} for a in rows]}


class StatusIn(BaseModel): status: Literal["seen", "shortlisted", "rejected", "hired"]


@router.post("/jobs/applications/{aid}/status")
def set_status(aid: str, b: StatusIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); a, j = _application(db, aid)
    if j.owner_id != u.id or a.status == "withdrawn": raise HTTPException(404, "Application not found")
    if b.status == "rejected": _end_interview(db, a, j)
    a.status = b.status; audit(db, u.handle, "jobs.status", f"{aid} {b.status}"); db.commit()
    return _app_json(a, contact=True)


class InterviewIn(BaseModel): at: int = Field(gt=0)


def _grant_key(j: M.JobPost, a: M.JobApplication) -> str: return f"grant:{j.owner_id}:{a.applicant_id}"


def _end_interview(db: Session, a: M.JobApplication, j: M.JobPost):
    if a.call_link_id:
        r = db.get(M.KV, ("calllink", a.call_link_id))
        if r and (r.value or {}).get("job") == a.id: db.delete(r)   # only this application's grant, never another's with the same pair
    a.call_link_id = None; a.interview_at = None


@router.post("/jobs/applications/{aid}/interview")
def interview(aid: str, b: InterviewIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The meeting is a call-link grant (call_links.link_allows): the applicant may ring the poster around the time. Blocks,
    suspensions and whoCanCall=nobody still win (calls.can_call), as for every call link."""
    _on(db, u); a, j = _application(db, aid)
    if j.owner_id != u.id or a.status in ("withdrawn", "rejected"): raise HTTPException(404, "Application not found")
    now = M.now_ms()
    from .user_app import limit
    days = limit(db, "limits.jobsInterviewDaysAhead", 90, 1, 365)
    if not now < b.at < now + days * 86_400_000: raise HTTPException(400, f"Pick a time in the next {days} days")
    from .v2common import blocked_between
    if blocked_between(db, u.id, a.applicant_id): raise HTTPException(404, "Application not found")
    key = _grant_key(j, a)
    r = db.get(M.KV, ("calllink", key), with_for_update=True)
    other = (r.value or {}).get("job") if r else None
    if other and other != a.id and (r.value or {}).get("until", 0) > now:
        raise HTTPException(409, "There's already an interview with this person; finish or cancel that one first")
    _end_interview(db, a, j)
    r = db.get(M.KV, ("calllink", key)); v = {"until": b.at + limit(db, "limits.jobsInterviewCallAfterMin", 120, 15, 1440) * 60_000, "from": b.at - limit(db, "limits.jobsInterviewCallBeforeMin", 15, 0, 240) * 60_000, "job": a.id}
    if r: r.value = v
    else: db.add(M.KV(ns="calllink", key=key, value=v))
    a.interview_at, a.call_link_id, a.status = b.at, key, "interview"
    text = f"{j.title[:80]} · {_ist(b.at)}"
    db.add(M.Notice(user_id=a.applicant_id, kind="jobs", title="Interview scheduled", body=text))      # stays in the list when the push is gone; "jobs" sends no push by itself
    audit(db, u.handle, "jobs.interview", f"{aid} {b.at}"); db.commit()
    try:
        from .push import queue
        queue(a.applicant_id, "jobs", "Interview scheduled", text, {"route": "Notifications"})      # the app has no screen for these applications (MyApplications lists /hiring ones)
    except Exception: pass
    return _app_json(a, contact=True)


def _ist(ms: int) -> str:
    import datetime as dt
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone(dt.timedelta(hours=5, minutes=30))).strftime("%d %b, %I:%M %p IST")


class HoldIn(BaseModel): hold: bool; reason: str = Field(min_length=3, max_length=200)


@staff.post("/admin/jobs/{jid}/hold")
def hold(jid: str, b: HoldIn, a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    """Moderators hold a job (reports name it "job:<id>"): hidden from everyone but its owner, who can't reopen it; released back to closed."""
    j = db.get(M.JobPost, jid, with_for_update=True)
    if not j: raise HTTPException(404, "Job not found")
    j.status = "held" if b.hold else "closed"; j.closed_at = M.now_ms()
    audit(db, a.handle, "jobs.hold" if b.hold else "jobs.release", f"{jid} {b.reason}"); db.commit()
    return _job_json(j)
