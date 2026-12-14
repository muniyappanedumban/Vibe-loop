"""Hood extras (audit A HD2/HD4/HD5; vibeloop8). features.hoodPlus, OFF: every route 404 until an admin turns it on.

  GET  /towns/{tid}/rules                    {rules, accepted, acceptedAt}: accepted is false again once the rules change
  POST /towns/{tid}/rules/accept             a member accepts the CURRENT rules (stored as a hash of the text)
  GET  /towns/{tid}/events                   upcoming events (members; open Hoods: anyone who can see the Hood), with my RSVP and counts
  POST /towns/{tid}/events                   {title, at, endAt?, place?, about?}   moderators, admins, the owner
  DELETE /towns/{tid}/events/{eid}           the one who made it, or a moderator+
  POST /towns/{tid}/events/{eid}/rsvp        {answer: yes|maybe|no|clear}  members only
  GET  /towns/{tid}/reputation/{uid}         badges worked out from what is there (never stored): Founder, Moderator, Regular,
                                             Old-timer, Event-goer. Members only, about members only; nobody who is gone or blocked.

Storage is KV (no new table): hoodrules "<tid>:<uid>", hoodrsvp "<eid>:<uid>" (both erased with the person, erase_extra.BY_PERSON),
hoodevent "<tid>:<eid>" with value.by: erase() removes a maker's events with everyone's RSVPs to them; forget_town() a Hood's."""
import hashlib
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .config_resolver import BASE
from .security import current_user, audit

BASE["features"].setdefault("hoodPlus", False)
def _gate(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Runs before the body is read: while OFF every route is a plain 404, never a 422 that shows its shape."""
    _on(db, u)


router = APIRouter(tags=["hood-plus"], dependencies=[Depends(_gate)])
RANK = {"member": 0, "moderator": 1, "admin": 2, "owner": 3}
DAY = 86_400_000
MAX_EVENTS = 50          # upcoming per Hood
REGULAR_MSGS, OLD_DAYS, EVENTS_YES = 50, 365, 3


def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "hoodPlus"): raise HTTPException(404, "Not available")


def _town(db: Session, tid: str, u: M.User, member: bool = True):
    from .routes_chat import get_town
    _on(db, u); t, mem = get_town(db, tid, u)
    if member and not mem: raise HTTPException(403, "Join the Hood first")
    return t, mem


def _hash(rules: str | None) -> str | None: return hashlib.sha256(rules.encode()).hexdigest()[:32] if rules else None


@router.get("/towns/{tid}/rules")
def rules(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t, mem = _town(db, tid, u, member=False)
    r = db.get(M.KV, ("hoodrules", f"{t.id}:{u.id}")); v = r.value if r and isinstance(r.value, dict) else {}
    ok = bool(t.rules) and v.get("hash") == _hash(t.rules)
    return {"rules": t.rules, "accepted": ok or not t.rules, "acceptedAt": v.get("at") if ok else None}


@router.post("/towns/{tid}/rules/accept")
def accept(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t, _ = _town(db, tid, u)
    if not t.rules: raise HTTPException(409, "This Hood has no rules to accept")
    key, v = f"{t.id}:{u.id}", {"hash": _hash(t.rules), "at": M.now_ms()}
    r = db.get(M.KV, ("hoodrules", key), with_for_update=True)
    if r: r.value = v
    else: db.add(M.KV(ns="hoodrules", key=key, value=v))
    db.commit(); return {"accepted": True, "acceptedAt": v["at"]}


class EventIn(BaseModel):
    title: str = Field(min_length=3, max_length=100); at: int = Field(gt=0); endAt: int | None = Field(default=None, gt=0)
    place: str | None = Field(default=None, max_length=120); about: str = Field(default="", max_length=1000)


KEEP_PAST = 30 * DAY     # ended events stay this long (reputation counts them), then go with their RSVPs


def _end(v: dict) -> int: return v.get("endAt") or v.get("at", 0) + 3 * 3_600_000


def _events(db: Session, tid: str) -> list[M.KV]:
    """The Hood's events; those that ended over KEEP_PAST ago are removed here (with their RSVPs), so the rows never pile up."""
    rows, now = list(db.scalars(select(M.KV).where(M.KV.ns == "hoodevent", M.KV.key.startswith(f"{tid}:", autoescape=True)))), M.now_ms()
    from .user_app import limit
    keep = limit(db, "limits.hoodEventsKeepDays", 30, 1, 365) * DAY
    old = [r for r in rows if not isinstance(r.value, dict) or _end(r.value) < now - keep]
    for r in old:
        eid = r.key.split(":", 1)[1]
        for k in db.scalars(select(M.KV).where(M.KV.ns == "hoodrsvp", M.KV.key.startswith(f"{eid}:", autoescape=True))): db.delete(k)
        db.delete(r)
    if old: db.commit()
    return [r for r in rows if r not in old]


def _members(db: Session, tid: str) -> set[str]:
    return set(db.scalars(select(M.TownMember.user_id).where(M.TownMember.town_id == tid)))


def _rsvps(db: Session, eid: str) -> dict[str, str]:
    return {k.key.split(":", 1)[1]: (k.value or {}).get("a") for k in db.scalars(select(M.KV).where(M.KV.ns == "hoodrsvp", M.KV.key.startswith(f"{eid}:", autoescape=True)))}


def _event_json(db: Session, r: M.KV, u: M.User, away: set[str]) -> dict:
    v = r.value; eid = r.key.split(":", 1)[1]; tid = r.key.split(":", 1)[0]
    here = _members(db, tid)                                     # people who left the Hood no longer count
    rs = {k: a for k, a in _rsvps(db, eid).items() if k not in away and k in here}
    return {"id": eid, "title": v["title"], "at": v["at"], "endAt": v.get("endAt"), "place": v.get("place"), "about": v.get("about", ""),
            "mine": v.get("by") == u.id, "rsvp": rs.get(u.id), "going": sum(a == "yes" for a in rs.values()), "maybe": sum(a == "maybe" for a in rs.values())}


@router.get("/towns/{tid}/events")
def events(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t, _ = _town(db, tid, u, member=False)   # get_town: a closed Hood is 404 to non-members
    from .leaving import Away
    now, away = M.now_ms(), Away(db, u.id)
    evs = [r for r in _events(db, t.id) if isinstance(r.value, dict) and _end(r.value) > now]
    away.load([r.value.get("by") for r in evs] + [k for r in evs for k in _rsvps(db, r.key.split(":", 1)[1])])
    rows = [r for r in evs if r.value.get("by") not in away]
    return {"items": [_event_json(db, r, u, away) for r in sorted(rows, key=lambda r: r.value["at"])]}


@router.post("/towns/{tid}/events")
def create_event(tid: str, b: EventIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t, mem = _town(db, tid, u)
    if RANK.get(mem.role, 0) < 1: raise HTTPException(403, "Only Hood moderators, admins and the owner can add events")
    from .trust import start_activity; start_activity(db, u, "event_organiser")
    now = M.now_ms()
    if not now < b.at < now + 365 * DAY: raise HTTPException(400, "Pick a time in the next year")
    if b.endAt is not None and not b.at < b.endAt <= b.at + 7 * DAY: raise HTTPException(400, "The end must be after the start, within 7 days")
    from .job_board import _clean
    _clean(f"{b.title}\n{b.about}\n{b.place or ''}")
    db.get(M.Town, t.id, with_for_update=True)   # one creator at a time per Hood: two moderators at once can't both pass the cap
    if sum(1 for r in _events(db, t.id) if isinstance(r.value, dict) and r.value.get("at", 0) > now) >= (most := __import__("app.user_app", fromlist=["limit"]).limit(db, "limits.hoodEventsUpcoming", 50, 1, 1000)): raise HTTPException(429, f"A Hood can have {most} upcoming events")
    eid = M.nid("hev")
    r = M.KV(ns="hoodevent", key=f"{t.id}:{eid}", value={"by": u.id, "title": b.title.strip(), "at": b.at, "endAt": b.endAt, "place": (b.place or "").strip() or None, "about": b.about.strip()})
    db.add(r); audit(db, u.handle, "town.event", f"{t.id} {eid}"); db.commit()
    return _event_json(db, r, u, set())


def _get_event(db: Session, t: M.Town, eid: str) -> M.KV:
    r = db.get(M.KV, ("hoodevent", f"{t.id}:{eid}"))
    if not r or not isinstance(r.value, dict): raise HTTPException(404, "Event not found")
    return r


@router.delete("/towns/{tid}/events/{eid}")
def delete_event(tid: str, eid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t, mem = _town(db, tid, u); r = _get_event(db, t, eid)
    if r.value.get("by") != u.id and RANK.get(mem.role, 0) < 1: raise HTTPException(403, "Only its maker or a Hood moderator can remove it")
    for k in db.scalars(select(M.KV).where(M.KV.ns == "hoodrsvp", M.KV.key.startswith(f"{eid}:", autoescape=True))): db.delete(k)
    db.delete(r); audit(db, u.handle, "town.event_delete", f"{t.id} {eid}"); db.commit(); return {"ok": True}


class RsvpIn(BaseModel): answer: Literal["yes", "maybe", "no", "clear"]


@router.post("/towns/{tid}/events/{eid}/rsvp")
def rsvp(tid: str, eid: str, b: RsvpIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t, _ = _town(db, tid, u); r = _get_event(db, t, eid)
    if _end(r.value) <= M.now_ms(): raise HTTPException(409, "This event is over")
    if b.answer == "clear":
        if k := db.get(M.KV, ("hoodrsvp", f"{eid}:{u.id}"), with_for_update=True): db.delete(k)
    else:
        from .kvutil import kv_put
        kv_put(db, "hoodrsvp", f"{eid}:{u.id}", {"a": b.answer, "at": M.now_ms()})      # a double tap is one answer
    db.commit(); return _event_json(db, r, u, set())


@router.get("/towns/{tid}/reputation/{uid}")
def reputation(tid: str, uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t, _ = _town(db, tid, u)
    from .leaving import gone_for
    who = db.get(M.User, uid); mem = db.get(M.TownMember, (t.id, uid))
    if not who or not mem or (uid != u.id and (uid in __import__("app.leaving", fromlist=["Away"]).Away(db, u.id) or gone_for(u, who))): raise HTTPException(404, "Not a member")
    msgs = db.scalar(select(func.count()).select_from(M.TownMessage).join(M.TownChannel, M.TownChannel.id == M.TownMessage.channel_id)
                     .where(M.TownChannel.town_id == t.id, M.TownMessage.sender == uid)) or 0
    eids = {r.key.split(":", 1)[1] for r in _events(db, t.id)}   # at most the last 30 days of past events plus upcoming ones
    went = sum(1 for k in db.scalars(select(M.KV).where(M.KV.ns == "hoodrsvp", M.KV.key.in_([f"{e}:{uid}" for e in eids]))) if (k.value or {}).get("a") == "yes") if eids else 0
    days = max(0, (M.now_ms() - mem.at) // DAY)
    from .user_app import limit
    reg, old_d, yes = limit(db, "limits.hoodRegularMessages", 50, 1, 100000), limit(db, "limits.hoodOldTimerDays", 365, 1, 3650), limit(db, "limits.hoodEventGoerEvents", 3, 1, 1000)
    badges = [b for b, ok in (("founder", mem.role == "owner"), ("moderator", mem.role in ("moderator", "admin")), ("regular", msgs >= reg),
                              ("oldTimer", days >= old_d), ("eventGoer", went >= yes)) if ok]
    return {"userId": uid, "role": mem.role, "memberDays": days, "messages": msgs, "eventsGoing": went, "badges": badges}


def _drop(db: Session, rows) -> None:
    for r in list(rows):
        eid = r.key.split(":", 1)[1]
        for k in db.scalars(select(M.KV).where(M.KV.ns == "hoodrsvp", M.KV.key.startswith(f"{eid}:", autoescape=True))): db.delete(k)
        db.delete(r)


def erase(db: Session, uid: str) -> None:
    """Account erasure (erase_extra.run): the events this person made, and every RSVP to them (others' answers would point at nothing)."""
    _drop(db, db.scalars(select(M.KV).where(M.KV.ns == "hoodevent", M.KV.value["by"].as_string() == uid)).all())


def forget_town(db: Session, tid: str) -> None:
    """Whatever removes a Hood must call this: its events, their RSVPs and the members' rule accepts. (No route deletes a Hood today: they are suspended.)"""
    _drop(db, db.scalars(select(M.KV).where(M.KV.ns == "hoodevent", M.KV.key.startswith(f"{tid}:", autoescape=True))).all())
    for k in db.scalars(select(M.KV).where(M.KV.ns == "hoodrules", M.KV.key.startswith(f"{tid}:", autoescape=True))): db.delete(k)
    from . import group_perms; group_perms.forget_town(db, tid)
