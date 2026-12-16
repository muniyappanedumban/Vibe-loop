"""Professional service offerings (EM-21-013, folded into HGV2-03 profile + HGV2-21 meetings by agreement with vibeloop1).

A verified professional (or a verified organisation) lists services — title, description, duration, price — and people book
them as official meeting requests. Price is in paise; 0 = free. A booking with a price is paid after the
professional said yes to the time, through the checkout of every other order (service_pay.py, features.servicePay OFF); while that is closed it is refused. State: kv ns "pro_services" (key = owner user id).

  GET/PUT /me/services                         [{id?, title, description, durationMin, pricePaise, mode, active}]  (≤ 20)
  GET     /users/{handle}/services             active offerings (verified providers only)
  POST    /users/{handle}/services/{sid}/book  {startsAt, note?}  → meeting request (provider must accept)
"""
import secrets
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .ratelimit import write_limit
from .security import current_user, audit

router = APIRouter()
NS = "pro_services"


class ServiceIn(BaseModel):
    id: str | None = Field(default=None, max_length=20); title: str = Field(min_length=3, max_length=100); description: str = Field(default="", max_length=2000)
    durationMin: int = Field(default=30, ge=10, le=480); pricePaise: int = Field(default=0, ge=0, le=10_000_000)
    mode: str = Field(default="video", pattern="^(video|in_person|phone)$"); active: bool = True

def _verified_provider(db: Session, u: M.User) -> bool:
    from .routes_hiring import poster_org
    v = db.get(M.KV, ("pro_verify", u.id))
    return bool((v and (v.value or {}).get("status") == "verified") or poster_org(db, u))

def _list(db: Session, uid: str) -> list[dict]:
    r = db.get(M.KV, (NS, uid)); return list((r.value or {}).get("items", [])) if r else []

@router.get("/me/services")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return {"eligible": _verified_provider(db, u), "items": _list(db, u.id)}

@router.put("/me/services")
def put_mine(items: list[ServiceIn], u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _verified_provider(db, u): raise HTTPException(403, "Offering services needs a verified professional profile or organisation")
    if len(items) > 20: raise HTTPException(400, "Up to 20 services")
    from .price_book import within_range
    for i in items: within_range(db, "service", i.pricePaise)      # L865
    out = [{**i.model_dump(), "id": i.id or "svc_" + secrets.token_hex(4)} for i in items]
    from .kvutil import kv_put
    kv_put(db, NS, u.id, {"items": out})   # race-safe
    audit(db, u.handle, "services.save", f"{len(out)} offerings"); db.commit()
    return mine(u, db)

@router.get("/users/{handle}/services")
def theirs(handle: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .v2common import find_by_handle
    t = find_by_handle(db, handle)
    from .adult import is_known_adult
    from .routes_meetings import _hidden
    if not t or t.suspended or not _verified_provider(db, t) or (t.id != u.id and (not is_known_adult(t) or _hidden(db, u, [t.id]))): raise HTTPException(404, "No services")      # as the booking
    from .realtime import feature
    from .service_pay import ready; pay = ready(db, u)      # a service with a price can be booked only while it can be paid
    open_ = feature(db, u, "officialMeetings")      # a booking is a meeting: nothing to book while new ones are off
    return {"provider": {"handle": t.handle, "name": t.name, "verified": True}, "items": [{**i, "canBook": not i.get("pricePaise") or pay} for i in _list(db, t.id) if i.get("active")] if open_ else []}

class BookIn(BaseModel): startsAt: int; note: str = Field(default="", max_length=500)

@router.post("/users/{handle}/services/{sid}/book")
def book(handle: str, sid: str, b: BookIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .v2common import find_by_handle
    from . import models_hiring as H
    from .routes_meetings import _code, assert_open
    assert_open(db, u)
    t = find_by_handle(db, handle)
    if not t or t.suspended or t.id == u.id or not _verified_provider(db, t): raise HTTPException(404, "No such service")
    svc = next((i for i in _list(db, t.id) if i["id"] == sid and i.get("active")), None)
    if not svc: raise HTTPException(404, "No such service")
    from .adult import is_known_adult
    from .routes_meetings import _hidden, check_words
    from .routes_trust import assert_not_restricted
    if _hidden(db, u, [t.id]) or not is_known_adult(t): raise HTTPException(404, "No such service")      # blocked either way, leaving, or not known to be an adult
    if not is_known_adult(u): raise HTTPException(403, "Bookings are for adults (18+)")
    assert_not_restricted(u); check_words(b.note)
    from . import service_pay as SP
    if svc["pricePaise"] and not SP.ready(db, u): raise HTTPException(409, "Paid bookings open with checkout — not available yet")
    if b.startsAt < M.now_ms() + 30 * 60_000: raise HTTPException(400, "Pick a time at least 30 minutes from now")
    from .routes_meetings import _busy, _one_at_a_time
    _one_at_a_time(db, t.id)
    from sqlalchemy import select
    old = db.scalar(select(H.Meeting).join(H.MeetingParticipant, H.MeetingParticipant.meeting_id == H.Meeting.id).where(H.Meeting.host_id == t.id, H.Meeting.starts_at == b.startsAt,
        H.Meeting.title == svc["title"][:120], H.Meeting.status.in_(("scheduled", "confirmed")), H.MeetingParticipant.user_id == u.id, H.MeetingParticipant.response != "declined").limit(1))
    if old: return {"meetingId": old.id, "code": old.code, "status": old.status}      # a double tap, or pressed again after a lost answer: one request
    m = H.Meeting(code=_code(), host_id=t.id, kind="business", title=svc["title"][:120], agenda=(b.note or "")[:4000], starts_at=b.startsAt,
                  duration_min=svc["durationMin"], mode=svc["mode"], place="")
    if _busy(db, m): raise HTTPException(409, "This time is taken. Please pick another one")
    db.add(m); db.flush()
    db.add(H.MeetingParticipant(meeting_id=m.id, user_id=t.id, role="host", response="pending"))   # the provider must accept
    db.add(H.MeetingParticipant(meeting_id=m.id, user_id=u.id, role="guest", response="accepted"))
    if svc["pricePaise"]: SP.keep(db, u, t, m, svc)      # the price of this moment; paid after the professional says yes
    db.add(M.Notice(user_id=t.id, kind="meeting", title=f"Booking request: {svc['title']}", body=f"{u.name} asked for {m.code}" + (f" · ₹{svc['pricePaise'] / 100:g}, paid after you say yes" if svc["pricePaise"] else ""), route="MyMeetings", params={"meetingId": m.id}))
    audit(db, u.handle, "services.book", f"{t.handle} {sid} {m.code}"); db.commit()
    return {"meetingId": m.id, "code": m.code, "status": m.status}
