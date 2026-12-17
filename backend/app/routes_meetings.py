"""Official meetings + interview scheduling (HGV2-21, vlq #172; V2 spec §06). Only for legitimate IT, office, business and
recruitment purposes — hosts must be in a professional/organisation account mode or manage a verified workspace. Candidates
never pay; paid business meetings wait for checkout (#157) and are refused until then rather than half-built.

  POST /meetings                            {kind, title, agenda, startsAt, durationMin, mode, place, invite: [handles], applicationId?, recording?}
  GET  /meetings?when=upcoming|past         mine (host or participant) · GET /meetings/{id}
  POST /meetings/{id}/respond               {response?: accept|decline|propose, proposeAt?, recordingConsent?}; the answer about a recording can come alone, until the end
  POST /meetings/{id}/reschedule            host: new time → everyone answers again
  POST /meetings/{id}/cancel                host
  POST /meetings/{id}/join                  participant marks attendance (from 15 min before start to the end)
  POST /meetings/{id}/attendance            host: {userId, attended}
  POST /meetings/{id}/minutes               host: {minutes, actionItems: [{text, owner?, due?}]}
  POST /meetings/{id}/feedback              host side: {userId, rating 1–5, notes, recommend} about a candidate (never shown to them)
  POST /meetings/{id}/complete              host
Recording: off by default; "recordingAllowed" only when every participant consented — and the app shows an indicator.
Retention (owner decision 13): minutes, action items and feedback are removed 1 year after the meeting (prune_meetings).
Reminders: one notice ~1 hour before to everyone who accepted (remind_meetings, from the hiring loop).
"""
import datetime as dt
import secrets
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from . import models_hiring as H
from .ratelimit import write_limit
from .security import current_user, audit

router = APIRouter()
KINDS = ("interview", "business", "it", "office", "recruitment")
JOIN_EARLY_MS = 15 * 60_000
KEEP_MS = 365 * 86_400_000
_CODE = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"


def ist(ms: int) -> str: return dt.datetime.fromtimestamp(ms / 1000, dt.timezone(dt.timedelta(hours=5, minutes=30))).strftime("%d %b %Y, %I:%M %p IST")

def _soon(ms: int):
    if not M.now_ms() + 5 * 60_000 <= ms <= M.now_ms() + KEEP_MS: raise HTTPException(400, "Pick a time from 5 minutes to a year from now")

def _code() -> str:
    s = "".join(secrets.choice(_CODE) for _ in range(8)); return f"VLM-{s[:4]}-{s[4:]}"

def assert_open(db: Session, u: M.User):
    """features.officialMeetings: OFF stops new meetings, interviews and bookings. The ones already made can still be seen, answered, moved and cancelled."""
    from .realtime import feature
    if not feature(db, u, "officialMeetings"): raise HTTPException(403, "New meetings are switched off right now")

def can_host(db: Session, u: M.User) -> tuple[bool, str | None]:
    from .adult import is_known_adult
    from .routes_hiring import poster_org
    if not is_known_adult(u) or u.suspended: return False, None
    if (oid := poster_org(db, u)): return True, oid
    mode = db.get(M.KV, ("acct_mode", u.id))
    return ((mode.value or {}).get("mode") in ("professional", "organisation") if mode else False), None

def _parts(db: Session, mid: str) -> list[H.MeetingParticipant]:
    return db.scalars(select(H.MeetingParticipant).where(H.MeetingParticipant.meeting_id == mid)).all()

def _hidden(db: Session, me: M.User, ids) -> set[str]:
    """Of `ids`, the people `me` doesn't see in a meeting: blocked (either way), suspended, leaving or gone. Nobody is hidden from themselves."""
    from .leaving import gone_for
    from .v2common import blocked_with
    ids = {i for i in ids if i != me.id}
    if not ids: return set()
    users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_(ids)))}
    return blocked_with(db, me.id, ids) | {i for i in ids if gone_for(me, users.get(i))}

def check_words(*strict: str, loose: tuple = ()):
    """What the host writes reaches others in a notice. strict: no links, phone numbers, scams or abuse. loose (a meeting link, a phone number to call, minutes): abuse only.
    The rules read 1000 characters at a time, so a long text goes in overlapping pieces."""
    from .ai_abuse import rule as abuse
    from .job_board import _clean
    cut = lambda t: [t[i:i + 1000] for i in range(0, len(t), 900)]
    for t in strict: _clean(*cut(t))
    if any(abuse({"text": x}).get("score", 0) >= 0.8 for t in loose for x in cut(t)): raise HTTPException(422, "Please rephrase: this text looks abusive.")

def _tell(db: Session, m: H.Meeting, uid: str, title: str, body: str, link: bool = True):
    """A notice about a meeting, unless the host and this person no longer see each other."""
    u = db.get(M.User, uid)
    if u and not _hidden(db, u, [m.host_id]):
        db.add(M.Notice(user_id=uid, kind="meeting", title=title, body=body, **({"route": "MyMeetings", "params": {"meetingId": m.id}} if link else {})))

def _mine(db: Session, u: M.User, mid: str, host: bool = False, lock: bool = False) -> tuple[H.Meeting, H.MeetingParticipant]:
    m = db.get(H.Meeting, mid, with_for_update=lock or None)
    p = db.get(H.MeetingParticipant, (mid, u.id)) if m else None
    if not m or not p or (host and p.role != "host") or _hidden(db, u, [m.host_id]): raise HTTPException(404, "Meeting not found")
    return m, p

def _people(db: Session, u: M.User | None, parts: list) -> tuple[dict, set]:
    """The people in these meetings, and which of them u doesn't see."""
    ids = {p.user_id for p in parts}
    return ({x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_(ids)))}, _hidden(db, u, ids)) if parts else ({}, set())

def meeting_json(db: Session, m: H.Meeting, me: H.MeetingParticipant, parts: list | None = None, people: tuple | None = None) -> dict:
    """parts, people: read once for a list."""
    if parts is None: parts = _parts(db, m.id)
    users, gone = people or _people(db, db.get(M.User, me.user_id), parts)
    consent = m.recording and all(p.recording_consent for p in parts)   # asked of everyone, before anyone is hidden
    parts = [p for p in parts if p.user_id not in gone]
    host_side = me.role == "host"
    out = {"id": m.id, "code": m.code, "kind": m.kind, "title": m.title, "agenda": m.agenda, "startsAt": m.starts_at, "durationMin": m.duration_min,
           "endsAt": m.starts_at + m.duration_min * 60_000, "mode": m.mode, "place": m.place, "status": m.status, "myRole": me.role, "myResponse": me.response,
           "recording": m.recording, "recordingAllowed": consent, "myRecordingConsent": me.recording_consent,
           "minutes": m.minutes, "actionItems": m.action_items, "applicationId": m.application_id if host_side else None,
           "participants": [{"userId": p.user_id, "handle": users[p.user_id].handle if p.user_id in users else None, "name": users[p.user_id].name if p.user_id in users else None,
                             "role": p.role, "response": p.response, "proposedAt": p.proposed_at, "attended": p.attended,      # who refused a recording is nobody else's business
                             **({"feedback": p.feedback} if host_side and p.feedback else {})} for p in parts]}
    return out


class MeetIn(BaseModel):
    kind: str = Field(pattern="^(" + "|".join(KINDS) + ")$"); title: str = Field(min_length=3, max_length=120); agenda: str = Field(default="", max_length=4000)
    startsAt: int = Field(ge=0); durationMin: int = Field(default=30, ge=5, le=480); mode: str = Field(pattern="^(video|in_person|phone)$")
    place: str = Field(default="", max_length=300); invite: list[str] = Field(default_factory=list, max_length=50)
    applicationId: str | None = Field(default=None, max_length=40); recording: bool = False; feeInr: int = Field(default=0, ge=0)
    orderId: str | None = Field(default=None, max_length=40)        # R149: the host's paid meeting order, needed while fees.meetingFee is on

@router.post("/meetings")
def create(b: MeetIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .adult import is_known_adult
    from .routes_trust import assert_not_restricted
    assert_open(db, u); assert_not_restricted(u)
    ok, oid = can_host(db, u)
    if not ok: raise HTTPException(403, "Official meetings need an adult with a professional or organisation account")
    if b.feeInr:
        if b.kind in ("interview", "recruitment"): raise HTTPException(400, "Candidates never pay for interviews")
        raise HTTPException(409, "Paid meetings open with checkout — not available yet")
    _soon(b.startsAt)
    if b.mode == "in_person" and len(b.place.strip()) < 5: raise HTTPException(400, "Add the address")
    if b.mode == "in_person": check_words(b.title, b.agenda, b.place)
    else: check_words(b.title, b.agenda, loose=(b.place,))
    from .v2common import can_message, find_by_handle
    def open_to(t: M.User) -> bool:      # blocks, people leaving and "who can message me" count here too: an invitation carries the host's words
        try: can_message(db, u, t); return True
        except HTTPException: return False
    guests, cand = [], None
    for h in dict.fromkeys(x.strip() for x in b.invite if x.strip()):
        t = find_by_handle(db, h)
        if not t or t.id == u.id or not is_known_adult(t) or not open_to(t): raise HTTPException(400, f"Can't invite {h}")
        guests.append(t)
    if b.kind == "interview":
        if not b.applicationId: raise HTTPException(400, "Interviews are scheduled from an application")
        a = db.get(H.Application, b.applicationId, with_for_update=True); j = db.get(H.Job, a.job_id) if a else None
        from .routes_hiring import _manages
        if not a or not j or not _manages(db, u, j): raise HTTPException(404, "Application not found")
        if a.status not in ("shortlisted", "interview"): raise HTTPException(409, "Shortlist the candidate first")
        if (o := db.scalar(select(H.Meeting).where(H.Meeting.application_id == a.id, H.Meeting.status.in_(("scheduled", "confirmed")), H.Meeting.starts_at > M.now_ms()).limit(1))):
            raise HTTPException(409, f"There's already an interview on {ist(o.starts_at)}. Change its time instead")
        cand = db.get(M.User, a.applicant_id)
        if not is_known_adult(cand) or _hidden(db, u, [a.applicant_id]): raise HTTPException(409, "This candidate isn't available")
        if a.status == "shortlisted":
            a.status, a.updated_at = "interview", M.now_ms(); a.history = [*a.history, {"at": M.now_ms(), "status": "interview", "by": u.handle}]
    m = None
    for _ in range(5):
        m = H.Meeting(code=_code(), host_id=u.id, org_id=oid, kind=b.kind, title=b.title.strip(), agenda=b.agenda.strip(), starts_at=b.startsAt,
                      duration_min=b.durationMin, mode=b.mode, place=b.place.strip(), application_id=b.applicationId if b.kind == "interview" else None, recording=b.recording)
        db.add(m)
        try: db.flush(); break
        except IntegrityError: db.rollback(); m = None
    if not m: raise HTTPException(503, "Try again")
    db.add(H.MeetingParticipant(meeting_id=m.id, user_id=u.id, role="host", response="accepted", recording_consent=True if b.recording else None))
    people = [(g, "guest") for g in guests if not cand or g.id != cand.id] + ([(cand, "candidate")] if cand else [])
    for t, role in people:
        db.add(H.MeetingParticipant(meeting_id=m.id, user_id=t.id, role=role))
        db.add(M.Notice(user_id=t.id, kind="meeting", title=f"Meeting invite: {m.title}", body=f"{u.name} invited you · {ist(m.starts_at)} · ID {m.code}" + (" · will be recorded if everyone agrees" if b.recording else ""),
                        route="MyMeetings", params={"meetingId": m.id}))
    from . import work_fees as WF      # after the code retry above (its rollback would drop the order's lock); the host pays, never the people invited
    if WF.asked(db, u, "fees.meetingFee"): audit(db, u.handle, "meeting.fee", f"{m.code} {WF.use_paid_order(db, u, b.orderId, WF.MEETINGS, 'meeting', m.id, 'meeting fee')}")
    audit(db, u.handle, "meeting.create", f"{m.code} {m.kind} people={len(people)}"); db.commit()
    return meeting_json(db, m, db.get(H.MeetingParticipant, (m.id, u.id)))

@router.get("/meetings")
def list_mine(when: str = Query("upcoming", pattern="^(upcoming|past)$"), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    now = M.now_ms()
    s = select(H.Meeting, H.MeetingParticipant).join(H.MeetingParticipant, H.MeetingParticipant.meeting_id == H.Meeting.id).where(H.MeetingParticipant.user_id == u.id)
    ends = H.Meeting.starts_at + H.Meeting.duration_min * 60_000      # one that is running is still upcoming
    s = s.where(ends >= now).order_by(H.Meeting.starts_at) if when == "upcoming" else s.where(ends < now).order_by(H.Meeting.starts_at.desc())
    rows = db.execute(s.limit(100)).all(); gone = _hidden(db, u, {m.host_id for m, _ in rows})
    rows = [(m, p) for m, p in rows if m.host_id not in gone]; by: dict = {m.id: [] for m, _ in rows}
    parts = db.scalars(select(H.MeetingParticipant).where(H.MeetingParticipant.meeting_id.in_(by))).all() if by else []
    for x in parts: by[x.meeting_id].append(x)
    people = _people(db, u, parts)
    return {"items": [meeting_json(db, m, p, by[m.id], people) for m, p in rows], "canHost": feature(db, u, "officialMeetings") and can_host(db, u)[0]}

@router.get("/meetings/{mid}")
def get_one(mid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    m, p = _mine(db, u, mid); return meeting_json(db, m, p)


def _confirm_if_ready(db: Session, m: H.Meeting):
    parts = _parts(db, m.id)   # a booked service starts with the host (provider) pending too — everyone must accept
    gone = _hidden(db, db.get(M.User, m.host_id), [p.user_id for p in parts])   # who declined, left or is blocked doesn't keep the others waiting
    host = [p for p in parts if p.role == "host"]; there = [p for p in parts if p.role != "host" and p.response != "declined" and p.user_id not in gone]
    m.status = "confirmed" if there and all(p.response == "accepted" for p in host + there) else "scheduled"

def _one_at_a_time(db: Session, host_id: str):
    from sqlalchemy import text
    db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"), {"k": f"meethost:{host_id}"})

def _busy(db: Session, m: H.Meeting) -> bool:
    """Has the provider already said yes to somebody else at this time? Two people ask for the same hour; one gets it.
    Asked when the provider says yes to a request. Moving a meeting already accepted, or being there (join), isn't stopped: somebody may put two of their own meetings together."""
    end = m.starts_at + m.duration_min * 60_000
    rows = db.scalars(select(H.Meeting).join(H.MeetingParticipant, H.MeetingParticipant.meeting_id == H.Meeting.id).where(
        H.Meeting.host_id == m.host_id, H.Meeting.id != m.id, H.Meeting.status.in_(("scheduled", "confirmed")), H.MeetingParticipant.user_id == m.host_id,
        H.MeetingParticipant.response == "accepted", H.Meeting.starts_at < end, H.Meeting.starts_at + H.Meeting.duration_min * 60_000 > m.starts_at)).all()
    host = db.get(M.User, m.host_id)
    for x in rows:
        guests = [p.user_id for p in _parts(db, x.id) if p.role != "host" and p.response != "declined"]
        if set(guests) - _hidden(db, host, guests): return True      # somebody is still coming
    return False

class RespondIn(BaseModel):
    response: str | None = Field(default=None, pattern="^(accept|decline|propose)$"); proposeAt: int | None = None; recordingConsent: bool | None = None

@router.post("/meetings/{mid}/respond")
def respond(mid: str, b: RespondIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    m, p = _mine(db, u, mid, lock=True)
    if p.role == "host" and p.response != "pending": raise HTTPException(400, "You're hosting this meeting")   # pending host = a booking request to accept
    if m.status in ("cancelled", "completed"): raise HTTPException(409, f"This meeting is {m.status}")
    from .adult import is_known_adult
    if b.response != "decline" and (b.response or b.recordingConsent) and not is_known_adult(u): raise HTTPException(403, "Official meetings are for adults (18+)")      # the date of birth may have been corrected since
    if not b.response and b.recordingConsent is None: raise HTTPException(400, "Choose an answer")
    if M.now_ms() > m.starts_at + m.duration_min * 60_000 and (b.response or b.recordingConsent): raise HTTPException(409, "This meeting is over")      # taking back an agreement to record stays possible
    if b.response == "propose": _soon(b.proposeAt or 0)
    if m.recording and p.recording_consent and b.recordingConsent is False: _tell(db, m, m.host_id, f"{u.name} doesn't agree to a recording any more · {m.title}", f"{ist(m.starts_at)} · Meeting {m.code}")      # the host stops it
    if p.role == "host" and b.response == "propose": return reschedule(mid, RescheduleIn(startsAt=b.proposeAt), u, db)      # the provider's other time: the guest answers it
    if p.role == "host" and b.response == "accept":
        _one_at_a_time(db, m.host_id)
        if _busy(db, m): raise HTTPException(409, "You already have a meeting at this time. Choose another time or decline")
    if b.recordingConsent is not None: p.recording_consent = b.recordingConsent
    if b.response:
        was = (p.response, p.proposed_at)
        p.response, p.proposed_at = {"accept": "accepted", "decline": "declined", "propose": "proposed"}[b.response], b.proposeAt if b.response == "propose" else None
        host = p if p.role == "host" else db.get(H.MeetingParticipant, (mid, m.host_id))
        from . import service_pay as SP
        if b.response == "decline" and host and (p is host or (host.response == "pending" and len(_parts(db, m.id)) == 2) or SP.paid(db, m)):      # a booking request: the provider said no, or who asked took it back
            _cancel(db, m, but=u.id); audit(db, u.handle, "meeting.respond", f"{m.code} declined"); db.commit()
            return meeting_json(db, m, p)
        _confirm_if_ready(db, m)
        if b.response == "accept" and was[0] != "accepted": SP.accepted(db, m)
        notify = [x.user_id for x in _parts(db, m.id) if x.user_id != u.id] if p.role == "host" else [m.host_id]
        for to in notify if was != (p.response, p.proposed_at) else (): _tell(db, m, to, f"{u.name} {p.response} · {m.title}", f"{ist(p.proposed_at or m.starts_at)} · Meeting {m.code}")      # the same answer again tells nobody
    m.updated_at = M.now_ms()
    audit(db, u.handle, "meeting.respond", f"{m.code} {p.response}"); db.commit()
    return meeting_json(db, m, p)

class RescheduleIn(BaseModel): startsAt: int; durationMin: int | None = Field(default=None, ge=5, le=480)

@router.post("/meetings/{mid}/reschedule")
def reschedule(mid: str, b: RescheduleIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_trust import assert_not_restricted
    assert_not_restricted(u); m, me = _mine(db, u, mid, host=True, lock=True)
    if m.status in ("cancelled", "completed"): raise HTTPException(409, f"This meeting is {m.status}")
    if m.starts_at <= M.now_ms(): raise HTTPException(409, "This meeting has started. Set a new one")      # it keeps its time, attendance and minutes
    _soon(b.startsAt)
    m.starts_at, m.status, m.reminded, m.updated_at = b.startsAt, "scheduled", False, M.now_ms()
    if b.durationMin: m.duration_min = b.durationMin
    if me.response != "accepted":      # a booking request: choosing another time is the provider's yes to it
        _one_at_a_time(db, m.host_id)
        if _busy(db, m): raise HTTPException(409, "You already have a meeting at this time. Choose another time")
    me.response, me.proposed_at = "accepted", None
    for p in _parts(db, m.id):
        if p.role != "host":
            p.response, p.proposed_at = "pending", None
            _tell(db, m, p.user_id, f"Rescheduled: {m.title}", f"New time: {ist(m.starts_at)} · Meeting {m.code}. Please answer again.")
    audit(db, u.handle, "meeting.reschedule", m.code); db.commit()
    return meeting_json(db, m, me)

def _cancel(db: Session, m: H.Meeting, but: str | None = None):
    from .realtime import feature
    page = feature(db, None, "meetingPages")      # the page of one meeting shows a cancelled one; the older list doesn't say enough
    m.status, m.updated_at = "cancelled", M.now_ms()
    from .service_pay import ended; ended(db, m, f"Booking {m.code} was cancelled")      # what was paid for it is asked back for the person
    for p in _parts(db, m.id):
        if p.user_id != but: _tell(db, m, p.user_id, f"Cancelled: {m.title}", f"Meeting {m.code} on {ist(m.starts_at)} was cancelled.", link=page)

def end_interviews(db: Session, aid: str, by: str | None = None):
    """The application is over (withdrawn or rejected): its interviews that haven't started are cancelled. One that took place stays. The caller commits."""
    for m in db.scalars(select(H.Meeting).where(H.Meeting.application_id == aid, H.Meeting.status.in_(("scheduled", "confirmed")), H.Meeting.starts_at > M.now_ms()).with_for_update()).all():
        _cancel(db, m, but=by)

@router.post("/meetings/{mid}/cancel")
def cancel(mid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    m, me = _mine(db, u, mid, host=True, lock=True)
    if m.status in ("cancelled", "completed"): raise HTTPException(409, f"Already {m.status}")
    if m.starts_at <= M.now_ms(): raise HTTPException(409, "This meeting has started. Mark it as completed instead")
    _cancel(db, m, but=u.id)
    audit(db, u.handle, "meeting.cancel", m.code); db.commit()
    return meeting_json(db, m, me)

@router.post("/meetings/{mid}/join")
def join(mid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    m, p = _mine(db, u, mid, lock=True)
    now = M.now_ms()
    if m.status in ("cancelled", "completed"): raise HTTPException(409, f"This meeting is {m.status}")
    if not (m.starts_at - JOIN_EARLY_MS <= now <= m.starts_at + m.duration_min * 60_000): raise HTTPException(409, "You can join from 15 minutes before the start until the end")
    if p.response == "declined": raise HTTPException(409, "You declined this meeting")
    p.attended, p.joined_at = True, p.joined_at or now
    if p.response != "accepted": p.response, p.proposed_at = "accepted", None; _confirm_if_ready(db, m)      # coming is a yes
    audit(db, u.handle, "meeting.join", m.code); db.commit()
    return meeting_json(db, m, p)

class AttIn(BaseModel): userId: str; attended: bool

@router.post("/meetings/{mid}/attendance")
def attendance(mid: str, b: AttIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    m, me = _mine(db, u, mid, host=True)
    p = db.get(H.MeetingParticipant, (mid, b.userId))
    if not p or _hidden(db, u, [b.userId]): raise HTTPException(404, "Not a participant")
    if m.starts_at > M.now_ms(): raise HTTPException(409, "Attendance is recorded once the meeting has started")
    p.attended = b.attended; audit(db, u.handle, "meeting.attendance", f"{m.code} {b.userId}={b.attended}"); db.commit()
    return meeting_json(db, m, me)

class Item(BaseModel): text: str = Field(min_length=1, max_length=300); owner: str | None = Field(default=None, max_length=60); due: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
class MinutesIn(BaseModel): minutes: str = Field(default="", max_length=20_000); actionItems: list[Item] = Field(default_factory=list, max_length=50)

@router.post("/meetings/{mid}/minutes")
def minutes(mid: str, b: MinutesIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    m, me = _mine(db, u, mid, host=True)
    if m.starts_at > M.now_ms() or m.status == "cancelled": raise HTTPException(409, "Minutes can be written once the meeting has started")
    if m.pruned: raise HTTPException(409, "Minutes are kept for a year")
    check_words(loose=(b.minutes, *(x for i in b.actionItems for x in (i.text, i.owner or ""))))
    m.minutes, m.action_items, m.updated_at = b.minutes, [i.model_dump() for i in b.actionItems], M.now_ms()
    audit(db, u.handle, "meeting.minutes", m.code); db.commit()
    return meeting_json(db, m, me)

class FeedbackIn(BaseModel):
    userId: str; rating: int = Field(ge=1, le=5); notes: str = Field(default="", max_length=3000); recommend: str = Field(pattern="^(hire|maybe|no)$")

@router.post("/meetings/{mid}/feedback")
def feedback(mid: str, b: FeedbackIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    m, me = _mine(db, u, mid, host=True)
    p = db.get(H.MeetingParticipant, (mid, b.userId))
    if not p or p.role != "candidate" or _hidden(db, u, [b.userId]): raise HTTPException(404, "Feedback is for the candidate in an interview")
    if m.starts_at > M.now_ms(): raise HTTPException(409, "Feedback after the interview has started")
    if m.pruned: raise HTTPException(409, "Feedback is kept for a year")
    p.feedback = {"rating": b.rating, "notes": b.notes, "recommend": b.recommend, "by": u.handle, "at": M.now_ms()}
    audit(db, u.handle, "meeting.feedback", f"{m.code} {b.userId} {b.rating}"); db.commit()
    return meeting_json(db, m, me)

@router.post("/meetings/{mid}/complete")
def complete(mid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    m, me = _mine(db, u, mid, host=True, lock=True)
    if m.status in ("cancelled", "completed"): raise HTTPException(409, f"Already {m.status}")
    if m.starts_at > M.now_ms(): raise HTTPException(409, "The meeting hasn't started yet")
    m.status, m.updated_at = "completed", M.now_ms(); audit(db, u.handle, "meeting.complete", m.code); db.commit()
    return meeting_json(db, m, me)


# ---------- background (called from the hiring loop) ----------
def remind_meetings(db: Session) -> int:
    now, n = M.now_ms(), 0
    _unanswered(db, now)
    for m in db.scalars(select(H.Meeting).where(H.Meeting.status.in_(("scheduled", "confirmed")), H.Meeting.reminded == False, H.Meeting.starts_at.between(now, now + 3_600_000))  # noqa: E712
                        .with_for_update(skip_locked=True).execution_options(populate_existing=True)).all():      # not while it is being moved or cancelled
        yes = [p for p in _parts(db, m.id) if p.response == "accepted"]      # somebody who hasn't answered doesn't cost the others their reminder
        for p in yes if len(yes) > 1 else (): _tell(db, m, p.user_id, f"Starting within an hour: {m.title}", f"{ist(m.starts_at)} · Meeting {m.code}")
        m.reminded = True; n += 1
    db.commit(); return n

def _unanswered(db: Session, now: int):
    """A booking request the provider hadn't answered when its time was over: it ends, and who asked hears it. Not one that took place (somebody came), and only the last two days."""
    P = H.MeetingParticipant; end = H.Meeting.starts_at + H.Meeting.duration_min * 60_000
    came = select(P.meeting_id).where(P.attended.is_(True), P.meeting_id == H.Meeting.id).correlate(H.Meeting).exists()
    for m in db.scalars(select(H.Meeting).join(P, P.meeting_id == H.Meeting.id).where(H.Meeting.status == "scheduled", end.between(now - 2 * 86_400_000, now), P.user_id == H.Meeting.host_id, P.response.in_(("pending", "proposed")), ~came)
                        .with_for_update(of=H.Meeting, skip_locked=True).execution_options(populate_existing=True)).all():
        m.status, m.updated_at = "cancelled", now
        from .service_pay import ended; ended(db, m, f"Booking {m.code} was not answered in time")
        for p in _parts(db, m.id):
            if p.role != "host": _tell(db, m, p.user_id, f"Not answered: {m.title}", f"Your request {m.code} wasn't answered in time. You can ask for another time.", link=False)
    db.commit()

def prune_meetings(db: Session) -> int:
    cut, n = M.now_ms() - KEEP_MS, 0
    for m in db.scalars(select(H.Meeting).where(H.Meeting.starts_at < cut, H.Meeting.pruned == False)):  # noqa: E712
        m.minutes, m.action_items, m.pruned = "", [], True
        for p in _parts(db, m.id): p.feedback = None
        n += 1
    db.commit(); return n


# ---------- report targets in the one staff queue (vibeloop3 #386 registry; no-op until it is merged) ----------
def _register_report_targets():
    try: from .routes_speakup import register_target
    except ImportError: return
    def job_info(db, i):
        j = db.get(H.Job, i); return j and {"label": j.title, "userId": j.poster_id, "status": j.status}
    def job_remove(db, i):
        j = db.get(H.Job, i)
        if j: j.status = "removed"; return f"removed job:{i}"
    register_target("job", info=job_info, visible=lambda db, u, i: (j := db.get(H.Job, i)) is not None and j.status in ("open", "paused"), remove=job_remove)
    def mtg_info(db, i):
        m = db.get(H.Meeting, i); return m and {"label": f"{m.title} ({m.code})", "userId": m.host_id, "status": m.status}
    register_target("meeting", info=mtg_info, visible=lambda db, u, i: db.get(H.MeetingParticipant, (i, u.id)) is not None, remove=None)

_register_report_targets()
