"""Official meetings (audit B-33, a port of HGV2-21; features.officialMeetings, OFF): agenda, a time shown in India time, answers, attendance, minutes, and
feedback about a candidate that the candidate never sees. The host is an adult with a professional or organisation account. Nothing is charged here.
An interview's time belongs to job_board.py (one place schedules it); the meeting only follows it.
  POST /meetings   GET /meetings?when=upcoming|past   GET /meetings/{id}
  POST /meetings/{id}/respond | join                                                  a guest (join: from 15 minutes before the start to the end)
  POST /meetings/{id}/reschedule | cancel | attendance | minutes | feedback | complete   the host
Somebody who is leaving, gone or blocked is not shown to the others; a meeting whose host is gone is not there for its guests.
Minutes, action items and feedback go a year after the meeting."""
import datetime as dt
import secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import JSON, BigInteger, Boolean, ForeignKey, Integer, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column
from . import models as M
from .db import Base, get_db
from .ratelimit import write_limit
from .security import audit, current_user

MIN, DAY = 60_000, 86_400_000
EARLY, KEEP, LEAD = 15 * MIN, 365 * DAY, 60 * MIN
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
OVER = ("cancelled", "completed")


class Meeting(Base):
    __tablename__ = "meetings"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("mtg"))
    code: Mapped[str] = mapped_column(String(16), unique=True)                   # the meeting ID people see: VLM-7K3Q-9XWD
    host_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(12)); title: Mapped[str] = mapped_column(String(120)); agenda: Mapped[str] = mapped_column(Text, default="")
    starts_at: Mapped[int] = mapped_column(BigInteger, index=True); duration_min: Mapped[int] = mapped_column(Integer, default=30)
    mode: Mapped[str] = mapped_column(String(10)); place: Mapped[str] = mapped_column(String(300), default="")
    application_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)      # job_applications.id, an interview only
    status: Mapped[str] = mapped_column(String(12), default="scheduled")         # scheduled|confirmed|cancelled|completed
    recording: Mapped[bool] = mapped_column(Boolean, default=False)              # the host asked; allowed only when everybody agrees
    minutes: Mapped[str] = mapped_column(Text, default=""); action_items: Mapped[list] = mapped_column(JSON, default=list)
    reminded: Mapped[bool] = mapped_column(Boolean, default=False); pruned: Mapped[bool] = mapped_column(Boolean, default=False)
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms); updated_at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


class MeetingPerson(Base):
    __tablename__ = "meeting_participants"
    meeting_id: Mapped[str] = mapped_column(ForeignKey("meetings.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True)
    role: Mapped[str] = mapped_column(String(10), default="guest")               # host|guest|candidate
    response: Mapped[str] = mapped_column(String(10), default="pending")         # pending|accepted|declined|proposed
    proposed_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    recording_consent: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    attended: Mapped[bool | None] = mapped_column(Boolean, nullable=True); joined_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    feedback: Mapped[dict | None] = mapped_column(JSON, nullable=True)           # about a candidate; the host only


def person(u: M.User = Depends(current_user), db: Session = Depends(get_db)) -> M.User:
    from .realtime import feature
    if not feature(db, u, "officialMeetings"): raise HTTPException(404, "Not available")
    return u

router = APIRouter(tags=["meetings"], dependencies=[Depends(person)])


def ist(ms: int) -> str: return dt.datetime.fromtimestamp(ms / 1000, IST).strftime("%d %b %Y, %I:%M %p IST")

def _people(db: Session, mid: str) -> list[MeetingPerson]: return list(db.scalars(select(MeetingPerson).where(MeetingPerson.meeting_id == mid).order_by(MeetingPerson.user_id)))

def _hidden(db: Session, me: M.User, uid: str) -> bool:
    from .leaving import gone_for
    from .v2common import blocked_between
    return uid != me.id and (gone_for(me, db.get(M.User, uid)) or blocked_between(db, me.id, uid))

def _mine(db: Session, u: M.User, mid: str, host: bool = False) -> tuple[Meeting, MeetingPerson]:
    p = db.get(MeetingPerson, (mid, u.id))
    aid = db.scalar(select(Meeting.application_id).where(Meeting.id == mid)) if p and host else None
    if aid: db.get(M.JobApplication, aid, with_for_update=True)                  # job_board.py takes the application first, then the meeting: so does this
    m = db.get(Meeting, mid, with_for_update=True, populate_existing=True) if p else None
    if not m or (host and p.role != "host") or _hidden(db, u, m.host_id): raise HTTPException(404, "Meeting not found")
    return m, p

def _open(m: Meeting):
    if m.status in OVER: raise HTTPException(409, f"This meeting is {m.status}")

def _started(m: Meeting):
    if m.status == "cancelled" or m.starts_at > M.now_ms(): raise HTTPException(409, "The meeting hasn't started yet" if m.status != "cancelled" else "This meeting is cancelled")

def _soon(ms: int):
    if not M.now_ms() + 5 * MIN <= ms <= M.now_ms() + 365 * DAY: raise HTTPException(400, "Pick a time from 5 minutes to a year from now")

def _tell(db: Session, m: Meeting, uid: str, title: str, body: str = ""):
    u = db.get(M.User, uid)
    if u and not _hidden(db, u, m.host_id): db.add(M.Notice(user_id=uid, kind="meeting", title=title[:120], body=body or f"{ist(m.starts_at)} · ID {m.code}", route="Notifications"))

def view(db: Session, m: Meeting, u: M.User) -> dict:
    ps = _people(db, m.id); me = next(p for p in ps if p.user_id == u.id); host = me.role == "host"
    ok = m.recording and all(p.recording_consent for p in ps)                    # asked of everybody, also of those this viewer can't see
    out = []
    for p in ps:
        if _hidden(db, u, p.user_id): continue
        x = db.get(M.User, p.user_id)
        out.append({"userId": x.id, "handle": x.handle, "name": x.name, "role": p.role, "response": p.response, "proposedAt": p.proposed_at, "attended": p.attended,
                    **({"feedback": p.feedback} if host and p.feedback else {})})
    return {"id": m.id, "code": m.code, "kind": m.kind, "title": m.title, "agenda": m.agenda, "startsAt": m.starts_at, "startsIst": ist(m.starts_at), "durationMin": m.duration_min,
            "mode": m.mode, "place": m.place, "status": m.status, "myRole": me.role, "myResponse": me.response, "recording": m.recording, "recordingAllowed": ok,
            "minutes": m.minutes, "actionItems": m.action_items, **({"applicationId": m.application_id} if host else {}), "participants": out}


class MeetIn(BaseModel):
    kind: Literal["interview", "business", "it", "office", "recruitment"]; title: str = Field(min_length=3, max_length=120); agenda: str = Field(default="", max_length=4000)
    startsAt: int; durationMin: int = Field(default=30, ge=5, le=480); mode: Literal["video", "in_person", "phone"]; place: str = Field(default="", max_length=300)
    invite: list[str] = Field(default_factory=list, max_length=50); applicationId: str | None = Field(default=None, max_length=40); recording: bool = False

@router.post("/meetings")
def create(b: MeetIn, u: M.User = Depends(person), _: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from . import job_board as JB
    from .adult import is_known_adult
    from .routes_account_mode import account_mode
    from .routes_trust import assert_not_restricted
    from .v2common import can_message, find_by_handle
    def open_to(t: M.User) -> bool:                                              # "who can message me" counts here too: an invitation carries the host's words
        try: can_message(db, u, t); return True
        except HTTPException: return False
    assert_not_restricted(u)
    if not is_known_adult(u) or account_mode(db, u) not in ("professional", "organisation"): raise HTTPException(403, "Official meetings need an adult with a professional or organisation account")
    _soon(b.startsAt); JB._clean(b.title, b.agenda)
    if b.mode == "in_person" and len(b.place.strip()) < 5: raise HTTPException(400, "Add the address")
    if (b.kind == "interview") != bool(b.applicationId): raise HTTPException(400, "An interview is set from a job application")
    guests: dict[str, str] = {}
    for h in b.invite:
        t = find_by_handle(db, h)
        if not t or t.id == u.id or _hidden(db, u, t.id) or not is_known_adult(t) or not open_to(t): raise HTTPException(400, f"Can't invite {h[:40]}")   # one answer: it doesn't say why
        guests[t.id] = "guest"
    if b.applicationId:
        waiting = select(Meeting.id).where(Meeting.application_id == b.applicationId, Meeting.status.not_in(OVER)); taken = HTTPException(409, "This application already has an interview meeting")
        if db.scalar(waiting.where(Meeting.starts_at > M.now_ms())): raise taken      # one that took place doesn't stand in the way of the next round
        a = JB.interview(b.applicationId, JB.InterviewIn(at=b.startsAt), u, db); guests[a["applicantId"]] = "candidate"      # its own rules: the poster, the time, blocks
        db.get(M.JobApplication, b.applicationId, with_for_update=True)          # it has committed: two requests at once take turns here
        if db.scalar(waiting): raise taken
    s = "".join(secrets.choice("23456789ABCDEFGHJKMNPQRSTUVWXYZ") for _ in range(8))
    m = Meeting(code=f"VLM-{s[:4]}-{s[4:]}", host_id=u.id, kind=b.kind, title=b.title.strip(), agenda=b.agenda.strip(), starts_at=b.startsAt, duration_min=b.durationMin, mode=b.mode,
                place=b.place.strip(), application_id=b.applicationId, recording=b.recording)
    db.add(m); db.flush()
    db.add(MeetingPerson(meeting_id=m.id, user_id=u.id, role="host", response="accepted", recording_consent=True if b.recording else None))
    for uid, role in guests.items(): db.add(MeetingPerson(meeting_id=m.id, user_id=uid, role=role))
    db.flush()
    for uid in guests: _tell(db, m, uid, f"Meeting invite: {m.title}")
    audit(db, u.handle, "meeting.create", f"{m.code} {m.kind} people={len(guests)}"); db.commit()
    return view(db, m, u)

@router.get("/meetings")
def mine(when: Literal["upcoming", "past"] = "upcoming", u: M.User = Depends(person), db: Session = Depends(get_db)):
    q = select(Meeting).join(MeetingPerson, MeetingPerson.meeting_id == Meeting.id).where(MeetingPerson.user_id == u.id); cut = M.now_ms() - 8 * 60 * MIN      # the longest meeting
    q = q.where(Meeting.starts_at >= cut).order_by(Meeting.starts_at) if when == "upcoming" else q.where(Meeting.starts_at < cut).order_by(Meeting.starts_at.desc())
    return {"items": [view(db, m, u) for m in db.scalars(q.limit(50)).all() if not _hidden(db, u, m.host_id)]}

@router.get("/meetings/{mid}")
def one(mid: str, u: M.User = Depends(person), db: Session = Depends(get_db)): return view(db, _mine(db, u, mid)[0], u)


class AnswerIn(BaseModel): response: Literal["accept", "decline", "propose"]; proposeAt: int | None = None; recordingConsent: bool | None = None

@router.post("/meetings/{mid}/respond")
def respond(mid: str, b: AnswerIn, u: M.User = Depends(person), _: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    m, p = _mine(db, u, mid); _open(m)
    if p.role == "host": raise HTTPException(400, "You're hosting this meeting")
    if b.response == "propose": _soon(b.proposeAt or 0)
    was = (p.response, p.proposed_at)
    p.response = {"accept": "accepted", "decline": "declined", "propose": "proposed"}[b.response]; p.proposed_at = b.proposeAt if b.response == "propose" else None
    if b.recordingConsent is not None: p.recording_consent = b.recordingConsent
    db.flush(); h = db.get(M.User, m.host_id)                                    # who declined, left or is blocked doesn't keep the others waiting
    there = [x for x in _people(db, m.id) if x.role != "host" and x.response != "declined" and not _hidden(db, h, x.user_id)]
    m.status = "confirmed" if there and all(x.response == "accepted" for x in there) else "scheduled"; m.updated_at = M.now_ms()
    if was != (p.response, p.proposed_at): _tell(db, m, m.host_id, f"{u.name[:40]} {p.response}: {m.title}")
    db.commit(); return view(db, m, u)

def moved(db: Session, a: M.JobApplication):
    """job_board.py calls this whenever an application's interview changes: the meeting follows (no time = cancelled). One that has started took place: it keeps its time, attendance and minutes. The caller commits."""
    m = db.scalar(select(Meeting).where(Meeting.application_id == a.id, Meeting.status.not_in(OVER)).with_for_update())
    if m and m.starts_at <= M.now_ms(): m.status, m.updated_at = "completed", M.now_ms()
    elif m and m.starts_at != a.interview_at: _move(db, m, a.interview_at)

def _move(db: Session, m: Meeting, at: int | None):
    m.updated_at = M.now_ms()
    if at is None: m.status = "cancelled"
    else: m.starts_at, m.status, m.reminded = at, "scheduled", False
    for p in _people(db, m.id):
        if p.role == "host": continue
        if at is not None: p.response, p.proposed_at = "pending", None
        _tell(db, m, p.user_id, f"{'Cancelled' if at is None else 'New time'}: {m.title}")

class MoveIn(BaseModel): startsAt: int

@router.post("/meetings/{mid}/reschedule")
def reschedule(mid: str, b: MoveIn, u: M.User = Depends(person), db: Session = Depends(get_db)):
    m, _ = _mine(db, u, mid, host=True); _open(m); _soon(b.startsAt)
    if m.starts_at <= M.now_ms(): raise HTTPException(409, "This meeting has started. Set a new one")
    if m.application_id:
        from . import job_board as JB
        JB.interview(m.application_id, JB.InterviewIn(at=b.startsAt), u, db)      # moves the meeting too (moved)
    else: _move(db, m, b.startsAt)
    audit(db, u.handle, "meeting.reschedule", m.code); db.commit(); return view(db, m, u)

@router.post("/meetings/{mid}/cancel")
def cancel(mid: str, u: M.User = Depends(person), db: Session = Depends(get_db)):
    m, _ = _mine(db, u, mid, host=True); _open(m)
    if m.starts_at <= M.now_ms(): raise HTTPException(409, "This meeting has started. Mark it as completed instead")
    if m.application_id and (a := db.get(M.JobApplication, m.application_id)):
        from . import job_board as JB
        JB._end_interview(db, a, db.get(M.JobPost, a.job_id))
    _move(db, m, None); audit(db, u.handle, "meeting.cancel", m.code); db.commit(); return view(db, m, u)

@router.post("/meetings/{mid}/join")
def join(mid: str, u: M.User = Depends(person), db: Session = Depends(get_db)):
    m, p = _mine(db, u, mid); _open(m)
    if not m.starts_at - EARLY <= M.now_ms() <= m.starts_at + m.duration_min * MIN: raise HTTPException(409, "You can join from 15 minutes before the start until the end")
    if p.response == "declined": raise HTTPException(409, "You declined this meeting")
    p.attended, p.joined_at = True, p.joined_at or M.now_ms(); db.commit(); return view(db, m, u)


def _guest(db: Session, u: M.User, mid: str, uid: str) -> MeetingPerson:
    p = db.get(MeetingPerson, (mid, uid))
    if not p or _hidden(db, u, uid): raise HTTPException(404, "Not in this meeting")
    return p

class AttendIn(BaseModel): userId: str = Field(max_length=40); attended: bool

@router.post("/meetings/{mid}/attendance")
def attendance(mid: str, b: AttendIn, u: M.User = Depends(person), db: Session = Depends(get_db)):
    m, _ = _mine(db, u, mid, host=True); _started(m); _guest(db, u, mid, b.userId).attended = b.attended; db.commit(); return view(db, m, u)

class Item(BaseModel): text: str = Field(min_length=1, max_length=300); owner: str | None = Field(default=None, max_length=60); due: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
class MinutesIn(BaseModel): minutes: str = Field(default="", max_length=20_000); actionItems: list[Item] = Field(default_factory=list, max_length=50)

@router.post("/meetings/{mid}/minutes")
def minutes(mid: str, b: MinutesIn, u: M.User = Depends(person), db: Session = Depends(get_db)):
    m, _ = _mine(db, u, mid, host=True); _started(m)
    if m.pruned: raise HTTPException(409, "Minutes are kept for a year")
    m.minutes, m.action_items, m.updated_at = b.minutes, [i.model_dump() for i in b.actionItems], M.now_ms(); db.commit(); return view(db, m, u)

class FeedbackIn(BaseModel): userId: str = Field(max_length=40); rating: int = Field(ge=1, le=5); notes: str = Field(default="", max_length=3000); recommend: Literal["hire", "maybe", "no"]

@router.post("/meetings/{mid}/feedback")
def feedback(mid: str, b: FeedbackIn, u: M.User = Depends(person), db: Session = Depends(get_db)):
    m, _ = _mine(db, u, mid, host=True); _started(m); p = _guest(db, u, mid, b.userId)
    if p.role != "candidate" or m.pruned: raise HTTPException(409, "Feedback is for the candidate of an interview, for a year")
    p.feedback = {"rating": b.rating, "notes": b.notes, "recommend": b.recommend, "at": M.now_ms()}
    audit(db, u.handle, "meeting.feedback", m.code); db.commit(); return view(db, m, u)

@router.post("/meetings/{mid}/complete")
def complete(mid: str, u: M.User = Depends(person), db: Session = Depends(get_db)):
    m, _ = _mine(db, u, mid, host=True); _open(m); _started(m)
    m.status, m.updated_at = "completed", M.now_ms(); audit(db, u.handle, "meeting.complete", m.code); db.commit(); return view(db, m, u)


def tick(db: Session) -> dict:
    """One reminder in the last hour before a meeting, to everybody who accepted (while the switch is on), and the yearly clean-up (always)."""
    from .realtime import feature
    now = M.now_ms(); n = {"reminded": 0, "pruned": 0}
    if feature(db, None, "officialMeetings"):
        for m in db.scalars(select(Meeting).where(Meeting.status.not_in(OVER), Meeting.reminded.is_(False), Meeting.starts_at.between(now, now + LEAD)).limit(500).with_for_update(skip_locked=True)).all():
            m.reminded = True; n["reminded"] += 1
            yes = [p for p in _people(db, m.id) if p.response == "accepted"]
            for p in yes if len(yes) > 1 else (): _tell(db, m, p.user_id, f"Starting soon: {m.title}")
    for m in db.scalars(select(Meeting).where(Meeting.starts_at < now - KEEP, Meeting.pruned.is_(False)).limit(500).with_for_update(skip_locked=True)).all():
        m.minutes, m.action_items, m.pruned = "", [], True; n["pruned"] += 1
        for p in _people(db, m.id): p.feedback = None
    db.commit(); return n

def meetings_loop(stop):
    from . import jobs
    from .db import SessionLocal
    while not stop.is_set():
        db = SessionLocal()
        try: tick(db)
        except Exception: db.rollback()
        finally: db.close()
        jobs.beat("meetings", 300); stop.wait(300)
