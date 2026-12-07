"""VibeLoop add-ons, batch 10 (Glow) — each one switchable in User App Settings (addons.glow.*).

  Sunrise Notes      write a short note tonight; the server schedules it for tomorrow's sunrise (your chosen time + UTC offset);
                     it shows on your profile for 24 hours.
  Remix Relay        a chain story: the owner writes line one, everyone else adds one line continuing the last; the owner
                     sets the most links; the relay closes itself when full.
  Neighbour Nod      set your area (same text as Local Pulse); nod at people in that area anonymously — names are revealed
                     only when both of you have nodded.
  Creator Polls Board a creator pins up to N open questions with options; fans vote (changeable); the creator closes each
                     one with an outcome note that is pushed to voters.
  Compliment Cards   pick a card template + a message for a friend; the recipient decides whether it goes on their profile shelf.
  Event Countdowns   public countdowns to your events; followers subscribe and get a push one day before.
"""
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import String, Integer, BigInteger, Boolean, JSON, ForeignKey, UniqueConstraint, Index, select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, Mapped, mapped_column
from ..leaving import gone_for
from ..adult import is_known_adult, may_meet, need_adult
from ..db import get_db
from ..private_account import is_private
from ..v2common import by_itself
from .. import models as M
from ..models import Base, nid, now_ms
from ..security import current_user, require, audit
from ..routes_addons import on, need, push, who, DAY
from ..v2common import are_friends, find_by_handle
from ..leaving import blocked_between

router = APIRouter()
from ..perms import perm
STAFF = perm("moderation")
HOUR = 3_600_000
def _fk(): return ForeignKey("users.id", ondelete="CASCADE")

F_SUN, F_RELAY, F_NOD = "addons.glow.sunriseNotes", "addons.glow.remixRelay", "addons.glow.neighbourNod"
F_POLLS, F_CARDS, F_COUNT = "addons.glow.creatorPollsBoard", "addons.glow.complimentCards", "addons.glow.eventCountdowns"

# =====================================================================
# Models
# =====================================================================
class B10SunriseNote(Base):
    __tablename__ = "b10_sunrise_notes"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("sun"))
    user_id: Mapped[str] = mapped_column(_fk(), index=True)
    text: Mapped[str] = mapped_column(String(200))
    show_at: Mapped[int] = mapped_column(BigInteger, index=True); hide_at: Mapped[int] = mapped_column(BigInteger, index=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B10Relay(Base):
    __tablename__ = "b10_relays"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("rly"))
    owner_id: Mapped[str] = mapped_column(_fk(), index=True)
    title: Mapped[str] = mapped_column(String(80)); max_links: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(10), default="open", index=True)  # open | closed
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B10RelayLink(Base):
    __tablename__ = "b10_relay_links"
    __table_args__ = (UniqueConstraint("relay_id", "position", name="uq_b10_relay_pos"), UniqueConstraint("relay_id", "user_id", name="uq_b10_relay_user"))
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("rln"))
    relay_id: Mapped[str] = mapped_column(ForeignKey("b10_relays.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str] = mapped_column(_fk(), index=True)
    position: Mapped[int] = mapped_column(Integer); line: Mapped[str] = mapped_column(String(200))
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B10NodArea(Base):
    __tablename__ = "b10_nod_areas"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("nda"))
    user_id: Mapped[str] = mapped_column(_fk(), unique=True, index=True)
    area: Mapped[str] = mapped_column(String(60)); area_key: Mapped[str] = mapped_column(String(60), index=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B10Nod(Base):
    __tablename__ = "b10_nods"
    __table_args__ = (UniqueConstraint("from_id", "to_id", name="uq_b10_nod_pair"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("nod"))
    from_id: Mapped[str] = mapped_column(_fk(), index=True); to_id: Mapped[str] = mapped_column(_fk(), index=True)
    area_key: Mapped[str] = mapped_column(String(60))
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B10PollQuestion(Base):
    __tablename__ = "b10_poll_questions"
    __table_args__ = (Index("ix_b10_pollq_creator_status", "creator_id", "status"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("cpq"))
    creator_id: Mapped[str] = mapped_column(_fk(), index=True)
    question: Mapped[str] = mapped_column(String(200))
    options: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    votes: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)  # {userId: optionIndex}
    status: Mapped[str] = mapped_column(String(10), default="open")  # open | closed
    outcome: Mapped[str] = mapped_column(String(300), default="")
    closed_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B10Card(Base):
    __tablename__ = "b10_compliment_cards"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("cc"))
    from_id: Mapped[str] = mapped_column(_fk(), index=True); to_id: Mapped[str] = mapped_column(_fk(), index=True)
    template: Mapped[str] = mapped_column(String(20)); message: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(10), default="pending", index=True)  # pending | shown | hidden
    decided_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B10Countdown(Base):
    __tablename__ = "b10_countdowns"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("cd"))
    owner_id: Mapped[str] = mapped_column(_fk(), index=True)
    title: Mapped[str] = mapped_column(String(80)); event_at: Mapped[int] = mapped_column(BigInteger, index=True)
    subscribers: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    reminded: Mapped[bool] = mapped_column(Boolean, default=False)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

# =====================================================================
# Shared helpers
# =====================================================================
def not_restricted(u: M.User):
    from ..routes_trust import assert_not_restricted
    assert_not_restricted(u)

def blocked_ids(db: Session, uid: str) -> set[str]:
    """Everyone I blocked or who blocked me."""
    from ..leaving import Away     # away_ids() ∪ pending deletions == away_ids() (it holds them): asked about the people in hand, no platform-wide set
    return Away(db, uid)

def following(db: Session, uid: str) -> set[str]:
    from ..v2common import followed_by
    return set(followed_by(db, uid))

def profile_owner(db: Session, uid: str, me: M.User) -> M.User:
    """The profile `uid` as `me` may see it: 404 when missing / suspended / blocked, 403 when private and not followed."""
    t = db.get(M.User, me.id if uid == "me" else uid)
    if gone_for(me, t) or (t.id != me.id and blocked_between(db, me.id, t.id)): raise HTTPException(404, "Profile not found")
    if t.id != me.id and is_private(t) and not db.get(M.Edge, (me.id, "follow", t.id)):
        raise HTTPException(403, "This profile is private")
    return t

def can_view(db: Session, owner_id: str, me: M.User, blocked: set[str], follows: set[str]) -> bool:
    if owner_id == me.id: return True
    if owner_id in blocked: return False
    t = db.get(M.User, owner_id)
    if gone_for(me, t): return False
    return not is_private(t) or owner_id in follows

def norm(s: str) -> str: return " ".join(s.lower().split())

# =====================================================================
# Sunrise Notes
# =====================================================================
def sunrise_at(hhmm: str, tz_offset_min: int, now: int | None = None) -> int:
    """Tomorrow (in the writer's local calendar) at hh:mm local, as UTC epoch ms."""
    h, m = (int(x) for x in hhmm.split(":"))
    tz = timezone(timedelta(minutes=tz_offset_min))
    local_now = datetime.fromtimestamp((now or now_ms()) / 1000, tz)
    tmr = (local_now + timedelta(days=1)).date()
    return int(datetime(tmr.year, tmr.month, tmr.day, h, m, tzinfo=tz).timestamp() * 1000)

def sun_json(n: B10SunriseNote, now: int) -> dict:
    state = "scheduled" if n.show_at > now else "live" if n.hide_at > now else "faded"
    return {"id": n.id, "text": n.text, "showAt": n.show_at, "hideAt": n.hide_at, "at": n.at, "state": state}

class SunIn(BaseModel):
    text: str = Field(min_length=1, max_length=200)
    time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    tzOffset: int = Field(default=0, ge=-720, le=840)  # minutes east of UTC

@router.post("/addons/b10/sunrise")
def sunrise_create(b: SunIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_SUN, "Sunrise Notes"); not_restricted(u)
    text = " ".join(b.text.split())
    if not text: raise HTTPException(400, "Write something for the morning")
    if not 4 <= int(b.time[:2]) <= 8: raise HTTPException(400, "Pick a sunrise time between 04:00 and 08:59")
    t = now_ms()
    pending = db.scalar(select(func.count()).select_from(B10SunriseNote).where(B10SunriseNote.user_id == u.id, B10SunriseNote.hide_at > t)) or 0
    if pending >= (cap := on(db, u, "addons.glow.sunriseNotesPending")):
        raise HTTPException(429, f"You can have {cap} sunrise note{'s' if cap != 1 else ''} waiting or live at once")
    show = sunrise_at(b.time, b.tzOffset, t)
    if db.scalar(select(B10SunriseNote.id).where(B10SunriseNote.user_id == u.id, B10SunriseNote.show_at == show)):
        raise HTTPException(409, "You already have a note for that sunrise")
    n = B10SunriseNote(user_id=u.id, text=text, show_at=show, hide_at=show + DAY); db.add(n); db.commit()
    return sun_json(n, now_ms())

@router.get("/addons/b10/sunrise")
def sunrise_mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_SUN, "Sunrise Notes"); t = now_ms()
    rows = db.scalars(select(B10SunriseNote).where(B10SunriseNote.user_id == u.id).order_by(B10SunriseNote.show_at.desc()).limit(30)).all()
    js = [sun_json(n, t) for n in rows]
    return {"scheduled": [x for x in js if x["state"] == "scheduled"], "live": [x for x in js if x["state"] == "live"],
            "faded": [x for x in js if x["state"] == "faded"][:10], "maxPending": on(db, u, "addons.glow.sunriseNotesPending")}

@router.get("/addons/b10/sunrise/following")
def sunrise_following(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Live sunrise notes from people you follow."""
    need(db, u, F_SUN, "Sunrise Notes"); t = now_ms()
    fl = (lambda f: f - blocked_ids(db, u.id).among(f))(following(db, u.id))
    if not fl: return []
    rows = db.scalars(select(B10SunriseNote).where(B10SunriseNote.user_id.in_(fl), B10SunriseNote.show_at <= t, B10SunriseNote.hide_at > t)
                      .order_by(B10SunriseNote.show_at.desc()).limit(50)).all()
    return [{**sun_json(n, t), "user": who(db, n.user_id)} for n in rows if not gone_for(u, db.get(M.User, n.user_id))]

@router.get("/addons/b10/sunrise/u/{uid}")
def sunrise_profile(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What a profile shows right now — only live notes, never scheduled ones."""
    need(db, u, F_SUN, "Sunrise Notes"); t = profile_owner(db, uid, u); n = now_ms()
    rows = db.scalars(select(B10SunriseNote).where(B10SunriseNote.user_id == t.id, B10SunriseNote.show_at <= n, B10SunriseNote.hide_at > n)
                      .order_by(B10SunriseNote.show_at.desc())).all()
    return {"user": who(db, t.id), "notes": [sun_json(x, n) for x in rows]}

@router.delete("/addons/b10/sunrise/{sid}")
def sunrise_delete(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_SUN, "Sunrise Notes")
    n = db.get(B10SunriseNote, sid)
    if not n or n.user_id != u.id: raise HTTPException(404, "Note not found")
    db.delete(n); db.commit(); return {"ok": True}

@router.delete("/admin/addons/b10/sunrise/{sid}")
def admin_sunrise_delete(sid: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if n := db.get(B10SunriseNote, sid): db.delete(n)
    audit(db, a.handle, "addons.b10_sunrise_remove", sid); db.commit(); return {"ok": True}

# =====================================================================
# Remix Relay
# =====================================================================
def links_of(db: Session, rid: str) -> list[B10RelayLink]:
    return list(db.scalars(select(B10RelayLink).where(B10RelayLink.relay_id == rid).order_by(B10RelayLink.position)))

def relay_json(db: Session, r: B10Relay, me: M.User, full: bool = False) -> dict:
    links = links_of(db, r.id)
    last = links[-1] if links else None
    mine = any(l.user_id == me.id for l in links)
    out = {"id": r.id, "title": r.title, "owner": who(db, r.owner_id), "mineRelay": r.owner_id == me.id, "maxLinks": r.max_links,
           "count": len(links), "status": r.status, "at": r.at, "joined": mine,
           "canAdd": r.status == "open" and not mine and len(links) < r.max_links,
           "lastLine": last.line if last and last.user_id not in blocked_ids(db, me.id) else ("…" if last else None)}
    if full:
        bl = blocked_ids(db, me.id)
        out["links"] = [{"id": l.id, "position": l.position, "at": l.at, "mine": l.user_id == me.id,
                         "user": None if l.user_id in bl else who(db, l.user_id), "line": "(hidden)" if l.user_id in bl else l.line} for l in links]
    return out

def get_relay(db: Session, rid: str, u: M.User) -> B10Relay:
    r = db.get(B10Relay, rid)
    if not r: raise HTTPException(404, "Relay not found")
    try: profile_owner(db, r.owner_id, u)  # blocked, suspended or private-and-not-followed owners hide their relays
    except HTTPException: raise HTTPException(404, "Relay not found")
    return r

class RelayIn(BaseModel):
    title: str = Field(min_length=3, max_length=80); firstLine: str = Field(min_length=2, max_length=200); maxLinks: int = Field(ge=2, le=100)

@router.post("/addons/b10/relays")
def relay_create(b: RelayIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_RELAY, "Twist Relay"); not_restricted(u)
    if b.maxLinks > (cap := on(db, u, "addons.glow.remixRelayMaxLinks")): raise HTTPException(400, f"A relay can have at most {cap} links")
    title, line = " ".join(b.title.split()), b.firstLine.strip()
    if len(title) < 3 or len(line) < 2: raise HTTPException(400, "Add a title and a first line")
    r = B10Relay(owner_id=u.id, title=title, max_links=b.maxLinks, status="open"); db.add(r); db.flush()
    db.add(B10RelayLink(relay_id=r.id, user_id=u.id, position=1, line=line)); db.commit()
    return relay_json(db, r, u, True)

@router.get("/addons/b10/relays")
def relay_list(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_RELAY, "Twist Relay"); bl = blocked_ids(db, u.id); fl = following(db, u.id)
    rows = db.scalars(select(B10Relay).order_by(B10Relay.at.desc()).limit(60)).all()
    rows = __import__("app.leaving", fromlist=["pre"]).pre(bl, rows, "owner_id"); js = [relay_json(db, r, u) for r in rows if can_view(db, r.owner_id, u, bl, fl)]
    return {"open": [x for x in js if x["status"] == "open"], "closed": [x for x in js if x["status"] == "closed"][:20]}

@router.get("/addons/b10/relays/{rid}")
def relay_get(rid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_RELAY, "Twist Relay"); return relay_json(db, get_relay(db, rid, u), u, True)

class LinkIn(BaseModel): line: str = Field(min_length=2, max_length=200)
@router.post("/addons/b10/relays/{rid}/links")
def relay_add(rid: str, b: LinkIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_RELAY, "Twist Relay"); not_restricted(u)
    r = get_relay(db, rid, u)
    if r.status != "open": raise HTTPException(409, "This relay is closed")
    links = links_of(db, r.id)
    if any(l.user_id == u.id for l in links): raise HTTPException(409, "You've already added your line to this relay")
    if len(links) >= r.max_links: raise HTTPException(409, "This relay is full")
    line = b.line.strip()
    if len(line) < 2: raise HTTPException(400, "Write a line to continue the story")
    db.add(B10RelayLink(relay_id=r.id, user_id=u.id, position=len(links) + 1, line=line))
    full = len(links) + 1 >= r.max_links
    if full: r.status = "closed"
    try: db.commit()
    except IntegrityError:
        db.rollback(); raise HTTPException(409, "Someone added a line at the same moment — refresh and try again")
    if r.owner_id != u.id: push(r.owner_id, f"New line in “{r.title}”", line[:120], "RemixRelayChain", {"id": r.id})
    if full:
        for uid in {l.user_id for l in links} | {r.owner_id}:
            if uid != u.id: push(uid, f"“{r.title}” is complete", f"All {r.max_links} links are in — read the whole relay", "RemixRelayChain", {"id": r.id})
    return relay_json(db, r, u, True)

@router.post("/addons/b10/relays/{rid}/close")
def relay_close(rid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_RELAY, "Twist Relay"); r = get_relay(db, rid, u)
    if r.owner_id != u.id: raise HTTPException(403, "Only the relay owner can close it")
    if r.status == "closed": raise HTTPException(409, "Already closed")
    r.status = "closed"; db.commit(); return relay_json(db, r, u, True)

@router.delete("/addons/b10/relays/{rid}")
def relay_delete(rid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_RELAY, "Twist Relay"); r = get_relay(db, rid, u)
    if r.owner_id != u.id: raise HTTPException(403, "Only the relay owner can delete it")
    db.delete(r); db.commit(); return {"ok": True}

@router.get("/admin/addons/b10/relays")
def admin_relays(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return [relay_json(db, r, a, True) for r in db.scalars(select(B10Relay).order_by(B10Relay.at.desc()).limit(50))]
@router.delete("/admin/addons/b10/relays/{rid}")
def admin_relay_delete(rid: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if r := db.get(B10Relay, rid): db.delete(r)
    audit(db, a.handle, "addons.b10_relay_remove", rid); db.commit(); return {"ok": True}
@router.delete("/admin/addons/b10/relays/links/{lid}")
def admin_relay_link_delete(lid: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if l := db.get(B10RelayLink, lid):
        l.line = "(removed by VibeLoop staff)"  # keep the position so the chain stays intact
    audit(db, a.handle, "addons.b10_relay_link_remove", lid); db.commit(); return {"ok": True}

# =====================================================================
# Neighbour Nod
# =====================================================================
def my_area(db: Session, uid: str) -> B10NodArea | None:
    return db.scalar(select(B10NodArea).where(B10NodArea.user_id == uid))

def neighbours(db: Session, me: M.User, key: str) -> list[str]:
    """People who set this area here themselves. Writing in Local Pulse doesn't put anybody on this list, and nobody under 18 (or of unknown age) is on it."""
    ids = set(db.scalars(select(B10NodArea.user_id).where(B10NodArea.area_key == key)))
    ids.discard(me.id); ids -= blocked_ids(db, me.id).among(ids)
    out = []
    for uid in ids:
        t = db.get(M.User, uid)
        if not gone_for(me, t) and is_known_adult(t): out.append(uid)
    return sorted(out)

def is_match(db: Session, a: str, b: str) -> bool:
    return bool(db.scalar(select(B10Nod.id).where(B10Nod.from_id == a, B10Nod.to_id == b))) and bool(db.scalar(select(B10Nod.id).where(B10Nod.from_id == b, B10Nod.to_id == a)))

def nod_json(db: Session, u: M.User) -> dict:
    ar = my_area(db, u.id); bl = blocked_ids(db, u.id)
    sent = {n.to_id: n for n in db.scalars(select(B10Nod).where(B10Nod.from_id == u.id))}
    got = {n.from_id: n for n in db.scalars(select(B10Nod).where(B10Nod.to_id == u.id))}
    matches = [{"user": who(db, uid), "at": max(sent[uid].at, got[uid].at)} for uid in sent if uid in got and uid not in bl and may_meet(db, u, db.get(M.User, uid))]
    matched = {m["user"]["id"] for m in matches if m["user"]}
    ppl = neighbours(db, u, ar.area_key) if ar and is_known_adult(u) else []
    day_ago = now_ms() - DAY
    used = sum(1 for n in sent.values() if n.at > day_ago)
    return {"area": ar.area if ar else None,
            "neighbours": [{"user": who(db, uid), "nodded": uid in sent} for uid in ppl if uid not in matched],
            "matches": sorted(matches, key=lambda m: -m["at"]),
            "waiting": sum(1 for uid in got if uid not in sent and uid not in bl and is_known_adult(u) and is_known_adult(db.get(M.User, uid))),  # anonymous count only
            "nodsLeft": max(0, on(db, u, "addons.glow.neighbourNodsPerDay") - used)}

class AreaIn(BaseModel): area: str = Field(min_length=2, max_length=60)
@router.put("/addons/b10/nod/area")
def nod_area(b: AreaIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_NOD, "Neighbour Nod")
    area = " ".join(b.area.split())
    if len(area) < 2: raise HTTPException(400, "Type your area, like the one you use in Local Pulse")
    need_adult(u, "Neighbour Nod is for adults")
    ar = my_area(db, u.id)
    if not ar or ar.area_key != norm(area):      # somebody who tries one area after the other is looking for a person
        from ..ratelimit import limiter
        if limiter.hit(f"nodarea:{u.id}", 3, 7 * 86_400): raise HTTPException(429, "You can change your area 3 times a week")
    if ar: ar.area, ar.area_key, ar.at = area, norm(area), now_ms()
    else: db.add(B10NodArea(user_id=u.id, area=area, area_key=norm(area)))
    db.commit(); return nod_json(db, u)

@router.delete("/addons/b10/nod/area")
def nod_area_clear(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_NOD, "Neighbour Nod")
    if ar := my_area(db, u.id): db.delete(ar)
    for n in db.scalars(select(B10Nod).where(B10Nod.from_id == u.id)):  # leaving the area withdraws unanswered nods
        if not db.scalar(select(B10Nod.id).where(B10Nod.from_id == n.to_id, B10Nod.to_id == u.id)): db.delete(n)
    db.commit(); return nod_json(db, u)

@router.get("/addons/b10/nod")
def nod_get(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_NOD, "Neighbour Nod"); return nod_json(db, u)

@router.post("/addons/b10/nod/{uid}")
def nod_send(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_NOD, "Neighbour Nod"); not_restricted(u); need_adult(u, "Neighbour Nod is for adults")
    if uid == u.id: raise HTTPException(400, "You can't nod at yourself")
    ar = my_area(db, u.id)
    if not ar: raise HTTPException(409, "Set your area first")
    if uid not in neighbours(db, u, ar.area_key): raise HTTPException(404, "That person isn't in your area")
    if db.scalar(select(B10Nod.id).where(B10Nod.from_id == u.id, B10Nod.to_id == uid)): raise HTTPException(409, "You've already nodded at them")
    used = db.scalar(select(func.count()).select_from(B10Nod).where(B10Nod.from_id == u.id, B10Nod.at > now_ms() - DAY)) or 0
    if used >= (cap := on(db, u, "addons.glow.neighbourNodsPerDay")): raise HTTPException(429, f"You can nod {cap} times a day")
    db.add(B10Nod(from_id=u.id, to_id=uid, area_key=ar.area_key))
    try: db.commit()
    except IntegrityError: db.rollback(); raise HTTPException(409, "You've already nodded at them")
    if is_match(db, u.id, uid):
        t = db.get(M.User, uid)
        push(uid, "It's a mutual nod", f"You and {u.name} nodded at each other in {ar.area}", "NeighbourNod")
        push(u.id, "It's a mutual nod", f"You and {t.name if t else 'a neighbour'} nodded at each other", "NeighbourNod")
    else: push(uid, "Someone nearby nodded at you", "Nod back at a neighbour — if it's them, you'll both see it", "NeighbourNod")
    return nod_json(db, u)

@router.delete("/addons/b10/nod/{uid}")
def nod_withdraw(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_NOD, "Neighbour Nod")
    n = db.scalar(select(B10Nod).where(B10Nod.from_id == u.id, B10Nod.to_id == uid))
    if not n: raise HTTPException(404, "No nod to take back")
    db.delete(n); db.commit(); return nod_json(db, u)

# =====================================================================
# Creator Polls Board
# =====================================================================
def poll_json(db: Session, q: B10PollQuestion, me: M.User) -> dict:
    votes = q.votes or {}; tally = [0] * len(q.options or [])
    for v in votes.values():
        if isinstance(v, int) and 0 <= v < len(tally): tally[v] += 1
    return {"id": q.id, "creator": who(db, q.creator_id), "mine": q.creator_id == me.id, "question": q.question, "options": q.options or [],
            "tally": tally, "total": sum(tally), "myVote": votes.get(me.id), "status": q.status, "outcome": q.outcome or None,
            "closedAt": q.closed_at, "at": q.at}

def get_poll(db: Session, qid: str, u: M.User) -> B10PollQuestion:
    q = db.get(B10PollQuestion, qid)
    if not q: raise HTTPException(404, "Question not found")
    try: profile_owner(db, q.creator_id, u)
    except HTTPException: raise HTTPException(404, "Question not found")
    return q

def board(db: Session, uid: str, me: M.User) -> dict:
    rows = db.scalars(select(B10PollQuestion).where(B10PollQuestion.creator_id == uid).order_by(B10PollQuestion.at.desc()).limit(30)).all()
    return {"creator": who(db, uid), "pinned": [poll_json(db, q, me) for q in rows if q.status == "open"],
            "answered": [poll_json(db, q, me) for q in rows if q.status == "closed"][:10]}

class PollIn(BaseModel):
    question: str = Field(min_length=5, max_length=200); options: list[str] = Field(min_length=2, max_length=4)
    @field_validator("options")
    @classmethod
    def _opts(cls, v: list[str]):
        v = [" ".join(o.split()) for o in v]
        if any(not 1 <= len(o) <= 40 for o in v): raise ValueError("Each option needs 1–40 characters")
        if len({o.lower() for o in v}) != len(v): raise ValueError("Options must be different")
        return v

@router.post("/addons/b10/polls")
def poll_create(b: PollIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_POLLS, "Creator Polls Board"); not_restricted(u)
    pinned = db.scalar(select(func.count()).select_from(B10PollQuestion).where(B10PollQuestion.creator_id == u.id, B10PollQuestion.status == "open")) or 0
    if pinned >= (cap := on(db, u, "addons.glow.creatorPollsMaxPinned")): raise HTTPException(409, f"You can pin {cap} open questions — post an outcome on one first")
    q = B10PollQuestion(creator_id=u.id, question=" ".join(b.question.split()), options=b.options, votes={}, status="open", outcome="")
    db.add(q); db.commit(); return poll_json(db, q, u)

@router.get("/addons/b10/polls")
def poll_home(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Your own board + open questions from creators you follow."""
    need(db, u, F_POLLS, "Creator Polls Board"); bl = blocked_ids(db, u.id); fl = (lambda f: f - bl.among(f))(following(db, u.id))
    feed = []
    if fl:
        rows = db.scalars(select(B10PollQuestion).where(B10PollQuestion.creator_id.in_(fl), B10PollQuestion.status == "open").order_by(B10PollQuestion.at.desc()).limit(40)).all()
        rows = __import__("app.leaving", fromlist=["pre"]).pre(bl, rows, "creator_id"); feed = [poll_json(db, q, u) for q in rows if can_view(db, q.creator_id, u, bl, fl)]
    return {"mine": board(db, u.id, u), "following": feed, "maxPinned": on(db, u, "addons.glow.creatorPollsMaxPinned")}

@router.get("/addons/b10/polls/u/{uid}")
def poll_board(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_POLLS, "Creator Polls Board"); t = profile_owner(db, uid, u); return board(db, t.id, u)

class VoteIn(BaseModel): option: int = Field(ge=0, le=3)
@router.post("/addons/b10/polls/{qid}/vote")
def poll_vote(qid: str, b: VoteIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_POLLS, "Creator Polls Board"); q = get_poll(db, qid, u)
    if q.creator_id == u.id: raise HTTPException(400, "You can't vote on your own question")
    if q.status != "open": raise HTTPException(409, "Voting has closed on this question")
    if b.option >= len(q.options or []): raise HTTPException(400, "Pick one of the options")
    v = dict(q.votes or {}); v[u.id] = b.option; q.votes = v; db.commit(); return poll_json(db, q, u)

@router.delete("/addons/b10/polls/{qid}/vote")
def poll_unvote(qid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_POLLS, "Creator Polls Board"); q = get_poll(db, qid, u)
    if q.status != "open": raise HTTPException(409, "Voting has closed on this question")
    v = dict(q.votes or {}); v.pop(u.id, None); q.votes = v; db.commit(); return poll_json(db, q, u)

class OutcomeIn(BaseModel): note: str = Field(min_length=3, max_length=300)
@router.post("/addons/b10/polls/{qid}/outcome")
def poll_outcome(qid: str, b: OutcomeIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_POLLS, "Creator Polls Board"); q = get_poll(db, qid, u)
    if q.creator_id != u.id: raise HTTPException(403, "Only the creator can post the outcome")
    if q.status != "open": raise HTTPException(409, "The outcome is already posted")
    q.status, q.outcome, q.closed_at = "closed", b.note.strip(), now_ms(); db.commit()
    for voter in (q.votes or {}):
        if blocked_between(db, voter, u.id): continue
        push(voter, f"{u.name} answered a question you voted on", q.outcome[:120], "CreatorPollsOf", {"id": u.id})
    return poll_json(db, q, u)

@router.delete("/addons/b10/polls/{qid}")
def poll_delete(qid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_POLLS, "Creator Polls Board"); q = get_poll(db, qid, u)
    if q.creator_id != u.id: raise HTTPException(403, "Only the creator can remove this question")
    db.delete(q); db.commit(); return {"ok": True}

@router.get("/admin/addons/b10/polls")
def admin_polls(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return [poll_json(db, q, a) for q in db.scalars(select(B10PollQuestion).order_by(B10PollQuestion.at.desc()).limit(50))]
@router.delete("/admin/addons/b10/polls/{qid}")
def admin_poll_delete(qid: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if q := db.get(B10PollQuestion, qid): db.delete(q)
    audit(db, a.handle, "addons.b10_poll_remove", qid); db.commit(); return {"ok": True}

# =====================================================================
# Compliment Cards
# =====================================================================
TEMPLATES = {"sunbeam": "Sunbeam — you brighten the room", "northstar": "North Star — you keep me on course",
             "wildflower": "Wildflower — beautifully yourself", "anchor": "Anchor — steady when it counts",
             "firefly": "Firefly — small sparks, big glow", "compass": "Compass — always the right advice"}

def card_json(db: Session, c: B10Card, me: M.User) -> dict:
    return {"id": c.id, "template": c.template, "templateLabel": TEMPLATES.get(c.template, c.template), "message": c.message,
            "status": c.status, "at": c.at, "from": who(db, c.from_id), "to": who(db, c.to_id),
            "incoming": c.to_id == me.id, "outgoing": c.from_id == me.id}

class CardIn(BaseModel):
    to: str = Field(min_length=1, max_length=60); template: str = Field(min_length=1, max_length=20); message: str = Field(min_length=2, max_length=200)

@router.get("/addons/b10/cards")
def cards_home(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_CARDS, "Compliment Cards"); bl = blocked_ids(db, u.id)
    inbox = db.scalars(select(B10Card).where(B10Card.to_id == u.id).order_by(B10Card.at.desc()).limit(60)).all()
    sent = db.scalars(select(B10Card).where(B10Card.from_id == u.id).order_by(B10Card.at.desc()).limit(30)).all()
    used = db.scalar(select(func.count()).select_from(B10Card).where(B10Card.from_id == u.id, B10Card.at > now_ms() - DAY)) or 0
    return {"templates": [{"key": k, "label": v} for k, v in TEMPLATES.items()],
            "inbox": [card_json(db, c, u) for c in inbox if c.from_id not in bl], "sent": [card_json(db, c, u) for c in sent if c.to_id not in bl],
            "sendsLeft": max(0, on(db, u, "addons.glow.complimentCardsPerDay") - used)}

@router.get("/addons/b10/cards/friends")
def cards_friends(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_CARDS, "Compliment Cards"); bl = blocked_ids(db, u.id)
    ids = [f for f in db.scalars(select(M.Friend.friend_id).where(M.Friend.user_id == u.id)) if f not in bl]
    from ..v2common import people
    _people = people(db, ids)
    return [w for f in ids if not gone_for(u, db.get(M.User, f)) and (w := who(db, f))]

@router.post("/addons/b10/cards")
def card_send(b: CardIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_CARDS, "Compliment Cards"); not_restricted(u)
    if b.template not in TEMPLATES: raise HTTPException(400, "Pick one of the card designs")
    t = db.get(M.User, b.to) or find_by_handle(db, b.to)
    if gone_for(u, t): raise HTTPException(404, "No one with that @ID")
    if t.id == u.id: raise HTTPException(400, "Send it to a friend, not yourself")
    if blocked_between(db, u.id, t.id) or not are_friends(db, u.id, t.id): raise HTTPException(403, "You can only send cards to friends")
    used = db.scalar(select(func.count()).select_from(B10Card).where(B10Card.from_id == u.id, B10Card.at > now_ms() - DAY)) or 0
    if used >= (cap := on(db, u, "addons.glow.complimentCardsPerDay")): raise HTTPException(429, f"You can send {cap} cards a day")
    c = B10Card(from_id=u.id, to_id=t.id, template=b.template, message=b.message.strip(), status="pending"); db.add(c); db.commit()
    push(t.id, f"{u.name} sent you a Compliment Card", TEMPLATES[b.template].split(" — ")[0], "ComplimentCards")
    return card_json(db, c, u)

class ShelfIn(BaseModel): show: bool
@router.post("/addons/b10/cards/{cid}/shelf")
def card_shelf(cid: str, b: ShelfIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_CARDS, "Compliment Cards")
    c = db.get(B10Card, cid)
    if not c or c.to_id != u.id: raise HTTPException(404, "Card not found")
    if b.show and blocked_between(db, u.id, c.from_id): raise HTTPException(403, "You can't show cards from someone you blocked")
    if b.show and c.status != "shown":
        n = db.scalar(select(func.count()).select_from(B10Card).where(B10Card.to_id == u.id, B10Card.status == "shown")) or 0
        if n >= (cap := on(db, u, "addons.glow.complimentShelfMax")): raise HTTPException(409, f"Your shelf holds {cap} cards — take one down first")
    first_show = b.show and c.status == "pending"
    c.status, c.decided_at = ("shown" if b.show else "hidden"), now_ms(); db.commit()
    if first_show: push(c.from_id, f"{u.name} put your card on their shelf", c.message[:120], "ComplimentShelf", {"id": u.id})
    return card_json(db, c, u)

@router.get("/addons/b10/cards/shelf/{uid}")
def card_shelf_view(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_CARDS, "Compliment Cards"); t = profile_owner(db, uid, u); bl = blocked_ids(db, u.id)
    rows = db.scalars(select(B10Card).where(B10Card.to_id == t.id, B10Card.status == "shown").order_by(B10Card.decided_at.desc())).all()
    return {"user": who(db, t.id), "cards": [card_json(db, c, u) for c in rows if c.from_id not in bl]}

@router.delete("/addons/b10/cards/{cid}")
def card_delete(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_CARDS, "Compliment Cards")
    c = db.get(B10Card, cid)
    if not c or u.id not in (c.from_id, c.to_id): raise HTTPException(404, "Card not found")
    db.delete(c); db.commit(); return {"ok": True}

@router.delete("/admin/addons/b10/cards/{cid}")
def admin_card_delete(cid: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if c := db.get(B10Card, cid): db.delete(c)
    audit(db, a.handle, "addons.b10_card_remove", cid); db.commit(); return {"ok": True}

# =====================================================================
# Event Countdowns
# =====================================================================
def cd_json(db: Session, c: B10Countdown, me: M.User) -> dict:
    subs = c.subscribers or []
    return {"id": c.id, "title": c.title, "eventAt": c.event_at, "owner": who(db, c.owner_id), "mine": c.owner_id == me.id,
            "subscribers": len(subs), "subscribed": me.id in subs, "past": c.event_at <= now_ms(), "reminded": c.reminded, "at": c.at}

@by_itself
def remind_due(db: Session) -> int:
    """Push "tomorrow" to every subscriber once, when an event is within a day. Called on reads + by staff."""
    t = now_ms(); n = 0
    for c in db.scalars(select(B10Countdown).where(B10Countdown.reminded == False, B10Countdown.event_at > t, B10Countdown.event_at <= t + DAY)
                        .order_by(B10Countdown.event_at).limit(20).with_for_update(skip_locked=True)):  # noqa: E712   two readers at once never remind twice; the rest at the next read
        o = db.get(M.User, c.owner_id); subs = list(dict.fromkeys(c.subscribers or []))
        people = {u.id: u for i in range(0, len(subs), 500) for u in db.scalars(select(M.User).where(M.User.id.in_(subs[i:i + 500])))}      # kept here, so nobody is read one by one
        for s in subs:
            if s in people and on(db, people[s], F_COUNT) and not blocked_between(db, s, c.owner_id):
                push(s, f"Tomorrow: {c.title}", f"{o.name if o else 'A creator you follow'}'s event is less than a day away", "EventCountdowns"); n += 1
        c.reminded = True
    db.commit(); return n

def get_cd(db: Session, cid: str, u: M.User) -> B10Countdown:
    c = db.get(B10Countdown, cid)
    if not c: raise HTTPException(404, "Countdown not found")
    try: profile_owner(db, c.owner_id, u)
    except HTTPException: raise HTTPException(404, "Countdown not found")
    return c

class CdIn(BaseModel): title: str = Field(min_length=2, max_length=80); eventAt: int

@router.post("/addons/b10/countdowns")
def cd_create(b: CdIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_COUNT, "Event Countdowns"); not_restricted(u)
    t = now_ms()
    if not t + HOUR <= b.eventAt <= t + 366 * DAY: raise HTTPException(400, "The event must be between 1 hour and 1 year away")
    active = db.scalar(select(func.count()).select_from(B10Countdown).where(B10Countdown.owner_id == u.id, B10Countdown.event_at > t)) or 0
    if active >= (cap := on(db, u, "addons.glow.eventCountdownsMax")): raise HTTPException(409, f"You can run {cap} countdowns at once")
    title = " ".join(b.title.split())
    if len(title) < 2: raise HTTPException(400, "Give your event a name")
    c = B10Countdown(owner_id=u.id, title=title, event_at=b.eventAt, subscribers=[], reminded=b.eventAt <= t + DAY); db.add(c); db.commit()
    bl = blocked_ids(db, u.id)
    for f in db.scalars(select(M.Edge.user_id).where(M.Edge.kind == "follow", M.Edge.target == u.id).limit(500)):
        if f in bl: continue
        push(f, f"{u.name} started a countdown", title, "EventCountdowns")
    return cd_json(db, c, u)

@router.get("/addons/b10/countdowns")
def cd_home(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_COUNT, "Event Countdowns"); remind_due(db)
    t = now_ms(); bl = blocked_ids(db, u.id); fl = (lambda f: f - bl.among(f))(following(db, u.id))
    mine = db.scalars(select(B10Countdown).where(B10Countdown.owner_id == u.id, B10Countdown.event_at > t - DAY).order_by(B10Countdown.event_at)).all()
    up = db.scalars(select(B10Countdown).where(B10Countdown.owner_id.in_(fl or {"-"}), B10Countdown.event_at > t).order_by(B10Countdown.event_at).limit(80)).all()
    up = [c for c in __import__("app.leaving", fromlist=["pre"]).pre(bl, up, "owner_id") if can_view(db, c.owner_id, u, bl, fl)]
    return {"mine": [cd_json(db, c, u) for c in mine], "subscribed": [cd_json(db, c, u) for c in up if u.id in (c.subscribers or [])],
            "discover": [cd_json(db, c, u) for c in up if u.id not in (c.subscribers or [])],
            "max": on(db, u, "addons.glow.eventCountdownsMax")}

@router.get("/addons/b10/countdowns/u/{uid}")
def cd_profile(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_COUNT, "Event Countdowns"); o = profile_owner(db, uid, u); remind_due(db)
    rows = db.scalars(select(B10Countdown).where(B10Countdown.owner_id == o.id, B10Countdown.event_at > now_ms()).order_by(B10Countdown.event_at)).all()
    return {"user": who(db, o.id), "countdowns": [cd_json(db, c, u) for c in rows]}

@router.post("/addons/b10/countdowns/{cid}/subscribe")
def cd_subscribe(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Toggle your subscription."""
    need(db, u, F_COUNT, "Event Countdowns"); c = get_cd(db, cid, u)
    if c.owner_id == u.id: raise HTTPException(400, "It's your own event — you'll be there")
    if c.event_at <= now_ms(): raise HTTPException(409, "This event has already started")
    s = list(c.subscribers or [])
    if u.id in s: s.remove(u.id)
    else:
        if len(s) >= 10_000: raise HTTPException(409, "This countdown is full")
        s.append(u.id)
    c.subscribers = s; db.commit(); return cd_json(db, c, u)

@router.delete("/addons/b10/countdowns/{cid}")
def cd_delete(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_COUNT, "Event Countdowns")
    c = db.get(B10Countdown, cid)
    if not c or c.owner_id != u.id: raise HTTPException(404, "Countdown not found")
    db.delete(c); db.commit(); return {"ok": True}

@router.post("/admin/addons/b10/countdowns/remind")
def admin_cd_remind(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    n = remind_due(db); audit(db, a.handle, "addons.b10_countdown_remind", str(n)); db.commit(); return {"sent": n}
@router.delete("/admin/addons/b10/countdowns/{cid}")
def admin_cd_delete(cid: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if c := db.get(B10Countdown, cid): db.delete(c)
    audit(db, a.handle, "addons.b10_countdown_remove", cid); db.commit(); return {"ok": True}

# =====================================================================
# Admin overview
# =====================================================================
@router.get("/admin/addons/b10")
def admin_b10(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    wk = now_ms() - 7 * DAY
    c = lambda model: db.scalar(select(func.count()).select_from(model).where(model.at > wk)) or 0  # noqa: E731
    items = [("Sunrise Notes", "sunriseNotes", c(B10SunriseNote)), ("Twist Relay", "remixRelay", c(B10Relay) + c(B10RelayLink)),
             ("Neighbour Nod", "neighbourNod", c(B10Nod)), ("Creator Polls Board", "creatorPollsBoard", c(B10PollQuestion)),
             ("Compliment Cards", "complimentCards", c(B10Card)), ("Event Countdowns", "eventCountdowns", c(B10Countdown))]
    return {"title": "Glow Extras · Batch 10", "module": "glow",
            "items": [{"name": n, "flag": f"addons.glow.{k}", "on": bool(on(db, None, f"addons.glow.{k}")), "week": w} for n, k, w in items]}
