"""LoopVib add-ons, batch 17 (Hush) — each switchable in User App Settings (addons.hush.*). Server enforces every rule.

  Silent Check      ask a friend "are you ok?"; they answer ok / not now / need help. "Need help" alerts the helpers *they* picked.
  Shared Notes Pad  one plain-text pad per chat; saves carry the version they were based on (If-Match) so nobody overwrites a newer edit.
  Group Anniversary remembers the day a group chat started; yearly reminder to members with the group's stats.
  Poll of Plans     propose 2–4 time slots for a meetup; members tick the ones they can make; the best slot is highlighted; creator locks one in.
"""
from datetime import datetime, timezone, date
from ..activity import today_date as _today_date  # one India-day helper (DUP-backend-1)
from fastapi import APIRouter, Depends, HTTPException, Header, Response
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, BigInteger, Boolean, Text, JSON, ForeignKey, UniqueConstraint, cast, func, literal_column, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, Mapped, mapped_column
from ..db import get_db
from ..v2common import by_itself
from .. import models as M
from ..models import Base, nid, now_ms
from ..security import current_user, require, audit
from ..kvutil import insert_once
from ..routes_addons import on, need, push, who, conv_for, DAY, push_always
from ..safe_arrival import later_aside, notify


router = APIRouter()
from ..perms import perm
STAFF = perm("moderation")
UID = lambda: ForeignKey("users.id", ondelete="CASCADE")  # noqa: E731

F_SC, F_NP, F_GA, F_PP = "addons.hush.silentCheck", "addons.hush.sharedNotesPad", "addons.hush.groupAnniversary", "addons.hush.pollOfPlans"
ANSWERS = ("ok", "not_now", "need_help")

# =====================================================================
# Models
# =====================================================================
class B17SilentCheck(Base):
    __tablename__ = "b17_silent_checks"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("sc"))
    asker_id: Mapped[str] = mapped_column(UID(), index=True); target_id: Mapped[str] = mapped_column(UID(), index=True)
    answer: Mapped[str | None] = mapped_column(String(10), nullable=True); note: Mapped[str] = mapped_column(String(140), default="")
    alerted: Mapped[list] = mapped_column(JSON, default=list)  # helper ids notified on "need_help"
    answered_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B17HelpContacts(Base):
    __tablename__ = "b17_help_contacts"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("hc"))
    user_id: Mapped[str] = mapped_column(UID(), unique=True, index=True)
    contacts: Mapped[list] = mapped_column(JSON, default=list)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class B17NotePad(Base):
    __tablename__ = "b17_note_pads"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("np"))
    conv_id: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    text: Mapped[str] = mapped_column(Text, default=""); version: Mapped[int] = mapped_column(Integer, default=0)
    edited_by: Mapped[str] = mapped_column(String(40), default="")  # plain id: the pad outlives a deleted editor
    edited_at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B17AnnivReminder(Base):
    __tablename__ = "b17_anniv_reminders"
    __table_args__ = (UniqueConstraint("conv_id", "year", name="uq_b17_anniv_conv_year"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("ar"))
    conv_id: Mapped[str] = mapped_column(String(40), index=True); year: Mapped[int] = mapped_column(Integer)
    sent: Mapped[int] = mapped_column(Integer, default=0)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

class B17AnnivMute(Base):
    __tablename__ = "b17_anniv_mutes"
    __table_args__ = (UniqueConstraint("conv_id", "user_id", name="uq_b17_anniv_mute"),)
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("am"))
    conv_id: Mapped[str] = mapped_column(String(40), index=True); user_id: Mapped[str] = mapped_column(UID(), index=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class B17PlanPoll(Base):
    __tablename__ = "b17_plan_polls"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("pp"))
    conv_id: Mapped[str] = mapped_column(String(40), index=True); created_by: Mapped[str] = mapped_column(UID(), index=True)
    title: Mapped[str] = mapped_column(String(80)); place: Mapped[str] = mapped_column(String(120), default="")
    slots: Mapped[list] = mapped_column(JSON, default=list)   # [epoch ms, ...] 2–4, sorted
    ticks: Mapped[dict] = mapped_column(JSON, default=dict)   # {userId: [slot index, ...]}
    closed: Mapped[bool] = mapped_column(Boolean, default=False); final_slot: Mapped[int | None] = mapped_column(Integer, nullable=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True)

def gone(x, name: str):
    if not x: raise HTTPException(404, f"{name} not found")
    return x
def restricted_check(u: M.User):
    from ..routes_trust import assert_not_restricted
    assert_not_restricted(u)

# =====================================================================
# Silent Check
# =====================================================================
def friend_ids(db: Session, uid: str) -> list[str]:
    from ..v2common import blocked_between
    return [f for f in db.scalars(select(M.Friend.friend_id).where(M.Friend.user_id == uid)) if not blocked_between(db, uid, f)]

def helpers_of(db: Session, uid: str) -> list[str]:
    """Saved helpers that are *still* friends and not blocked — re-checked every time, never trusted from storage."""
    row = db.scalar(select(B17HelpContacts).where(B17HelpContacts.user_id == uid))
    ok = set(friend_ids(db, uid))
    return [c for c in (row.contacts if row else []) if c in ok]

ANSWER_PAUSE_MS, HELP_HOUR_MS, LOUD_PER_HOUR = 600_000, 3_600_000, 5
def call_for_help(db: Session, u: M.User, c, words: tuple[str, str] | None = None) -> tuple[list[int], list]:
    """The duty to tell, written down with the answer: one letter and one notice each. Nothing is dropped: the first five in an hour from this person to this one go past every switch, later ones are
    ordinary pushes. The note stays off the push: it may name a place, and this stands on a locked screen."""
    from ..deadletter import duty
    before = [x for a in db.scalars(select(B17SilentCheck.alerted).where(B17SilentCheck.target_id == u.id, or_(B17SilentCheck.answer == "need_help", B17SilentCheck.asker_id == u.id), B17SilentCheck.answered_at >= now_ms() - HELP_HOUR_MS, B17SilentCheck.id != c.id)) for x in a or []]
    title, body = words or (f"{u.name[:60]} needs help", "They asked for help in Silent Check. Open it for their words, and reach out now.")
    ids = duty(db, u.id, c.id, "SilentCheck", c.alerted, title, body, lambda h: before.count(h) < LOUD_PER_HOUR)
    return ids, notify(db, [(h, title, body) for h in c.alerted], route="SilentCheck", by=u.id)

def told(db: Session, c) -> set[str] | None:
    """For whom the push service has taken it: SENT, never "reached" (a taken push says nothing about the phone). None: not a call for help, or an old one."""
    if c.answer != "need_help" or (c.answered_at or 0) < now_ms() - DAY: return None
    from ..deadletter import DeadLetter
    refs = {f"help:{c.id}:{h}"[:80]: h for h in c.alerted or []}
    return {refs[r] for r in db.scalars(select(DeadLetter.ref).where(DeadLetter.ref.in_(list(refs)), DeadLetter.status == "done"))}

def sent(db: Session, c) -> int | None: t = told(db, c); return None if t is None else len(t)

SENDING_MS = 20_000
def nobody_told(db: Session, c) -> bool:
    """The app then says so and shows 112: no helper has a phone an alert could reach (known at once), or 20 s passed and it went out to nobody."""
    from ..safe_arrival import with_phone
    return sent(db, c) == 0 and ((c.answered_at or 0) < now_ms() - SENDING_MS or not with_phone(db, c.alerted or []))

def check_json(db: Session, c: B17SilentCheck, u: M.User) -> dict:
    return {"id": c.id, "asker": who(db, c.asker_id), "target": who(db, c.target_id), "answer": c.answer, "note": c.note,
            "answeredAt": c.answered_at, "at": c.at, "mine": c.asker_id == u.id, "forMe": c.target_id == u.id, "alerted": len(c.alerted or []), **dict.fromkeys(("sent", "reached"), sent(db, c) if c.target_id == u.id else None), "nobodyTold": c.target_id == u.id and nobody_told(db, c)}      # "reached": the old name, for older apps

@router.get("/addons/b17/silent")
def silent_home(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    called = db.scalar(select(B17SilentCheck.id).where(B17SilentCheck.answer == "need_help", B17SilentCheck.answered_at >= now_ms() - DAY, cast(B17SilentCheck.alerted, String).contains(u.id)).limit(1))
    mine = db.scalar(select(B17SilentCheck.id).where(B17SilentCheck.target_id == u.id, or_(B17SilentCheck.answer.is_(None) & (B17SilentCheck.at >= now_ms() - DAY), (B17SilentCheck.answer == "need_help") & (B17SilentCheck.answered_at >= now_ms() - DAY))).limit(1))
    if not called and not mine: need(db, u, F_SC, "Silent Check")      # whoever was called for help finds the call, whoever was asked can answer, and whoever asked for help sees how it stands: also with the module off
    since = now_ms() - 30 * DAY
    incoming = db.scalars(select(B17SilentCheck).where(B17SilentCheck.target_id == u.id, B17SilentCheck.asker_id != u.id, B17SilentCheck.at >= since).order_by(B17SilentCheck.at.desc()).limit(20)).all()
    sent = db.scalars(select(B17SilentCheck).where(B17SilentCheck.asker_id == u.id, B17SilentCheck.target_id != u.id, B17SilentCheck.at >= since).order_by(B17SilentCheck.at.desc()).limit(20)).all()
    # help alerts: checks where *I* was one of the helpers alerted (JSON list membership checked in Python — small, recent set)
    recent_help = db.scalars(select(B17SilentCheck).where(B17SilentCheck.answer == "need_help", B17SilentCheck.answered_at >= now_ms() - 7 * DAY, cast(B17SilentCheck.alerted, String).contains(u.id))
                             .order_by(B17SilentCheck.answered_at.desc()).limit(500)).all()
    from ..v2common import blocked_between
    cut = {c.id for c in incoming if blocked_between(db, u.id, c.asker_id)}
    incoming = [c for c in incoming if c.id not in cut or (c.answer == "need_help" and (c.answered_at or 0) >= now_ms() - DAY)]      # one's own call for help stays, whoever was blocked since
    sent = [c for c in sent if not blocked_between(db, u.id, c.target_id)]
    alerts = [check_json(db, c, u) for c in recent_help if u.id in (c.alerted or []) and not blocked_between(db, u.id, c.target_id)]
    sent_today = db.scalar(select(func.count()).select_from(B17SilentCheck).where(B17SilentCheck.asker_id == u.id, B17SilentCheck.at >= now_ms() - DAY)) or 0
    return {"friends": [w for f in friend_ids(db, u.id) if (w := who(db, f))], "helpers": [w for h in helpers_of(db, u.id) if (w := who(db, h))],
            "incoming": [{**check_json(db, c, u), **({"asker": {"id": "", "handle": "", "name": "Someone"}} if c.id in cut else {})} for c in incoming], "sent": [check_json(db, c, u) for c in sent], "alerts": alerts,
            "leftToday": max(0, on(db, u, "addons.hush.silentCheckPerDay") - sent_today), "maxHelpers": on(db, u, "addons.hush.silentCheckMaxHelpers")}

class AskIn(BaseModel): to: str = Field(min_length=1, max_length=40)
@router.post("/addons/b17/silent")
def silent_ask(b: AskIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_SC, "Silent Check"); restricted_check(u)
    from ..v2common import are_friends, blocked_between
    if b.to == u.id: raise HTTPException(400, "You can't check on yourself")
    t = db.get(M.User, b.to)
    if not t or t.suspended or blocked_between(db, u.id, t.id) or not are_friends(db, u.id, t.id): raise HTTPException(403, "You can only check on friends")
    if db.scalar(select(B17SilentCheck).where(B17SilentCheck.asker_id == u.id, B17SilentCheck.target_id == t.id, B17SilentCheck.answer.is_(None),
                                              B17SilentCheck.at >= now_ms() - DAY)):
        raise HTTPException(409, f"You already asked {t.name} — give them a moment")
    n = db.scalar(select(func.count()).select_from(B17SilentCheck).where(B17SilentCheck.asker_id == u.id, B17SilentCheck.at >= now_ms() - DAY)) or 0
    if n >= (cap := on(db, u, "addons.hush.silentCheckPerDay")): raise HTTPException(429, f"You can send {cap} checks a day")
    c = B17SilentCheck(asker_id=u.id, target_id=t.id, alerted=[]); db.add(c); db.commit()
    push(t.id, "Are you ok?", f"{u.name} is checking in on you — one tap to answer", "SilentCheck")
    return check_json(db, c, u)

class ReplyIn(BaseModel): answer: str = Field(pattern=r"^(ok|not_now|need_help)$"); note: str = Field(default="", max_length=140)
@router.post("/addons/b17/silent/{chk}/reply")
def silent_reply(chk: str, b: ReplyIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if db.scalar(select(B17SilentCheck.target_id).where(B17SilentCheck.id == chk)) != u.id: need(db, u, F_SC, "Silent Check")      # who was asked can still say "I need help" when the part was switched off since
    db.scalar(select(M.User.id).where(M.User.id == u.id).with_for_update(key_share=True))      # first the person (as an erasure does), then the check: two calls of theirs are counted one after the other
    c = db.get(B17SilentCheck, chk, with_for_update=True, populate_existing=True)      # two taps at once ask for help once
    if not c or c.target_id != u.id: raise HTTPException(404, "Check not found")
    if c.answer == "need_help": raise HTTPException(409, "You already asked for help")
    if c.answer == b.answer: raise HTTPException(409, "You already sent that answer")
    first = c.answered_at is None or c.answered_at < now_ms() - ANSWER_PAUSE_MS      # changing one's mind again and again isn't a push each time
    c.answer = b.answer; c.note = b.note.strip(); c.answered_at = now_ms()
    label = {"ok": "is ok", "not_now": "can't talk right now", "need_help": "needs help"}[b.answer]
    from ..v2common import blocked_between
    asker_ok = not blocked_between(db, u.id, c.asker_id); letters, held = [], []
    if b.answer == "need_help":
        hs = [h for h in helpers_of(db, u.id) if h != c.asker_id]
        c.alerted = hs + ([c.asker_id] if asker_ok else []); letters, held = call_for_help(db, u, c)
    asker, title, body = c.asker_id, f"{u.name[:60]} {label}", c.note or "Tap to see their answer"
    db.commit()
    if letters:
        from .. import deadletter, push as P
        P._submit(deadletter.now, letters)      # at once; whatever happens to this process, the loop finishes it
        later_aside(db, held)
    if asker_ok and b.answer != "need_help" and first: push(asker, title, body, "SilentCheck")      # after the commit: whoever opens it finds it
    return check_json(db, c, u)

@router.post("/addons/b17/silent/{chk}/end")
def silent_end(chk: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """"I'm fine now", also after a wrong tap. Always possible; what is still on its way to a helper isn't sent any more (safe_arrival.still_true). As SafeCircle's end."""
    from ..loop_sessions import hidden_from
    from ..push import queue
    db.scalar(select(M.User.id).where(M.User.id == u.id).with_for_update(key_share=True))      # as the reply: first the person, then the check
    c = db.get(B17SilentCheck, chk, with_for_update=True, populate_existing=True)
    if not c or c.target_id != u.id or c.asker_id == u.id: raise HTTPException(404, "Check not found")
    first = c.answer == "need_help"; gone = hidden_from(db, u, c.alerted or []); to = [i for i in c.alerted or [] if i not in gone]
    if first: c.answer = "ok"; c.note = ""
    db.commit()
    if first:
        for i in to: queue(i, "addon", f"{u.name[:60]} ended their call for help", "Call them if you're unsure", {"route": "SilentCheck", "params": {}, "must": True})
    return check_json(db, c, u)

@router.delete("/addons/b17/silent/{chk}")
def silent_cancel(chk: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_SC, "Silent Check")
    c = db.get(B17SilentCheck, chk, with_for_update=True, populate_existing=True)      # an answer that is on its way is waited for: what asks for help isn't taken away from under it
    if not c or c.asker_id != u.id: raise HTTPException(404, "Check not found")
    if c.answer: raise HTTPException(409, "They already answered")
    db.delete(c); db.commit(); return {"ok": True}

class HelpersIn(BaseModel): ids: list[str] = Field(default_factory=list, max_length=20)
@router.put("/addons/b17/silent/helpers")
def silent_helpers(b: HelpersIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_SC, "Silent Check")
    ids = list(dict.fromkeys(b.ids))
    if len(ids) > (cap := on(db, u, "addons.hush.silentCheckMaxHelpers")): raise HTTPException(400, f"Pick up to {cap} helpers")
    ok = set(friend_ids(db, u.id))
    if any(i not in ok for i in ids): raise HTTPException(403, "Helpers must be your friends")
    row = db.scalar(select(B17HelpContacts).where(B17HelpContacts.user_id == u.id))
    if row: row.contacts = ids; row.at = now_ms()
    else: db.add(B17HelpContacts(user_id=u.id, contacts=ids))
    db.commit(); return {"helpers": [w for h in ids if (w := who(db, h))]}

# =====================================================================
# Shared Notes Pad
# =====================================================================
def pad_json(db: Session, cid: str, p: B17NotePad | None, u: M.User) -> dict:
    return {"convId": cid, "text": p.text if p else "", "version": p.version if p else 0, "editedBy": who(db, p.edited_by) if p and p.edited_by else None,
            "editedAt": p.edited_at if p and p.version else None, "maxChars": on(db, u, "addons.hush.notesPadMaxChars")}

@router.get("/addons/b17/convs/{cid}/pad")
def pad_get(cid: str, response: Response, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_NP, "Shared Notes Pad"); c = conv_for(db, cid, u)
    out = pad_json(db, c.id, db.scalar(select(B17NotePad).where(B17NotePad.conv_id == c.id)), u)
    response.headers["ETag"] = f'"{out["version"]}"'; return out

class PadIn(BaseModel): text: str = Field(max_length=50_000); baseVersion: int | None = Field(default=None, ge=0)
def parse_if_match(h: str | None) -> int | None:
    if h is None: return None
    v = h.strip().removeprefix("W/").strip('"')
    if not v.isdigit(): raise HTTPException(400, "If-Match must be the pad version")
    return int(v)

@router.put("/addons/b17/convs/{cid}/pad")
def pad_put(cid: str, b: PadIn, response: Response, if_match: str | None = Header(default=None), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_NP, "Shared Notes Pad"); c = conv_for(db, cid, u); restricted_check(u)
    base = parse_if_match(if_match)
    if base is None: base = b.baseVersion
    if base is None: raise HTTPException(428, "Send the version you edited (If-Match)")
    if len(b.text) > (cap := on(db, u, "addons.hush.notesPadMaxChars")): raise HTTPException(400, f"The pad holds up to {cap} characters")
    p = db.scalar(select(B17NotePad).where(B17NotePad.conv_id == c.id).with_for_update())
    cur = p.version if p else 0
    if base != cur:
        raise HTTPException(409, f"{(who(db, p.edited_by) or {}).get('name', 'Someone') if p else 'Someone'} saved a newer version — reload, then re-apply your edit")
    if p is None: p = B17NotePad(conv_id=c.id, text="", version=0); db.add(p)
    p.text = b.text; p.version = cur + 1; p.edited_by = u.id; p.edited_at = now_ms()
    try: db.commit()
    except IntegrityError: db.rollback(); raise HTTPException(409, "Someone saved the pad at the same moment — reload, then re-apply your edit")
    out = pad_json(db, c.id, p, u); response.headers["ETag"] = f'"{out["version"]}"'; return out

# =====================================================================
# Group Anniversary
# =====================================================================
def anniv_on(created: date, year: int) -> date:
    try: return created.replace(year=year)
    except ValueError: return date(year, 2, 28)  # born on 29 Feb → 28 Feb in common years

def anniv_info(db: Session, c: M.Conv) -> dict:
    created = _today_date(c.at); today_ = _today_date()
    nxt = anniv_on(created, today_.year)
    if nxt < today_ or (nxt == today_ and today_.year == created.year): nxt = anniv_on(created, today_.year + 1)
    years = today_.year - created.year - (1 if anniv_on(created, today_.year) > today_ else 0)
    q = select(func.count()).select_from(M.ChatMsg).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.deleted == False, M.ChatMsg.at <= now_ms())  # noqa: E712
    total = db.scalar(q) or 0
    last_year = db.scalar(q.where(M.ChatMsg.at >= now_ms() - 365 * DAY)) or 0
    top = db.execute(select(M.ChatMsg.sender, func.count()).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.deleted == False, M.ChatMsg.at <= now_ms())  # noqa: E712
                     .group_by(M.ChatMsg.sender).order_by(func.count().desc()).limit(3)).all()
    return {"createdAt": c.at, "createdOn": created.isoformat(), "years": max(0, years), "days": (today_ - created).days,
            "isToday": anniv_on(created, today_.year) == today_ and today_.year > created.year,
            "next": nxt.isoformat(), "nextYears": nxt.year - created.year, "inDays": (nxt - today_).days,
            "stats": {"messages": total, "messagesLastYear": last_year, "members": len(c.members or []),
                      "topSenders": [{"user": who(db, s), "messages": n} for s, n in top if s in (c.members or [])]}}

@by_itself
def remind_one(db: Session, c: M.Conv) -> int:
    """Send this year's anniversary push once (idempotent via the (conv, year) unique row)."""
    info = anniv_info(db, c)
    if not info["isToday"]: return 0
    yr = _today_date().year      # India's year, like the day above: early on 1 January the UTC year would send it twice
    if db.scalar(select(B17AnnivReminder).where(B17AnnivReminder.conv_id == c.id, B17AnnivReminder.year == yr)): return 0
    muted = set(db.scalars(select(B17AnnivMute.user_id).where(B17AnnivMute.conv_id == c.id)))
    to = [m for m in (c.members or []) if m not in muted]
    if not insert_once(db, B17AnnivReminder, conv_id=c.id, year=yr, sent=len(to)): return 0      # somebody else opened it at the same moment
    y = info["years"]; name = c.title or "Your group"
    for m in to: push(m, f"{name} turns {y}!", f"{y} year{'s' if y != 1 else ''} together · {info['stats']['messages']} messages", "GroupAnniversary", {"convId": c.id})
    return len(to)

def remind_due(db: Session) -> int:
    if not on(db, None, F_GA): return 0
    sent = 0
    day = literal_column("to_char(to_timestamp(convs.at / 1000) AT TIME ZONE 'Asia/Kolkata', 'MM-DD')")      # only groups made on this day of a year, never every group
    for c in db.scalars(select(M.Conv).where(M.Conv.group == True, day.in_((_today_date().strftime("%m-%d"), "02-29")))).all():  # noqa: E712
        sent += remind_one(db, c)
    return sent

def group_for(db: Session, cid: str, u: M.User) -> M.Conv:
    c = conv_for(db, cid, u)
    if not c.group: raise HTTPException(400, "Group Anniversary is for group chats")
    return c

@router.get("/addons/b17/convs/{cid}/anniversary")
def anniv_get(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_GA, "Group Anniversary"); c = group_for(db, cid, u)
    if remind_one(db, c): db.commit()  # first member to open on the day triggers the yearly reminder
    muted = db.scalar(select(B17AnnivMute).where(B17AnnivMute.conv_id == c.id, B17AnnivMute.user_id == u.id)) is not None
    return {"convId": c.id, "title": c.title or "Group", "muted": muted, **anniv_info(db, c)}

class MuteIn(BaseModel): muted: bool
@router.put("/addons/b17/convs/{cid}/anniversary/mute")
def anniv_mute(cid: str, b: MuteIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_GA, "Group Anniversary"); c = group_for(db, cid, u)
    row = db.scalar(select(B17AnnivMute).where(B17AnnivMute.conv_id == c.id, B17AnnivMute.user_id == u.id))
    if b.muted and not row: db.add(B17AnnivMute(conv_id=c.id, user_id=u.id))
    if not b.muted and row: db.delete(row)
    db.commit(); return {"muted": b.muted}

@router.get("/addons/b17/anniversaries")
def anniv_upcoming(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_GA, "Group Anniversary")
    rows = [c for c in db.scalars(select(M.Conv).where(M.Conv.group == True, M.has_member(M.Conv.members, u.id))) if u.id in (c.members or [])]  # noqa: E712
    out = []
    for c in rows:
        created = _today_date(c.at); today_ = _today_date()
        nxt = anniv_on(created, today_.year)
        if nxt < today_ or today_.year == created.year and nxt <= today_: nxt = anniv_on(created, today_.year + 1)
        out.append({"convId": c.id, "title": c.title or "Group", "createdAt": c.at, "next": nxt.isoformat(), "inDays": (nxt - today_).days,
                    "turns": nxt.year - created.year, "isToday": nxt == today_})
    return sorted(out, key=lambda x: x["inDays"])

# =====================================================================
# Poll of Plans
# =====================================================================
def live_ticks(db: Session, p: B17PlanPoll) -> dict:
    """Ticks from people still in the chat — someone who left no longer counts or shows up."""
    c = db.get(M.Conv, p.conv_id); members = set(c.members or []) if c else set()
    return {k: v for k, v in (p.ticks or {}).items() if k in members}

def best_slot(p: B17PlanPoll, ticks: dict | None = None) -> tuple[int | None, list[int]]:
    counts = [0] * len(p.slots or [])
    for picks in (p.ticks if ticks is None else ticks or {}).values():
        for i in picks:
            if 0 <= i < len(counts): counts[i] += 1
    if not any(counts): return None, counts
    return max(range(len(counts)), key=lambda i: (counts[i], -i)), counts  # tie → earliest slot

def poll_json(db: Session, p: B17PlanPoll, u: M.User) -> dict:
    t = live_ticks(db, p); best, counts = best_slot(p, t)
    return {"id": p.id, "convId": p.conv_id, "title": p.title, "place": p.place, "createdBy": who(db, p.created_by), "mine": p.created_by == u.id,
            "closed": p.closed, "finalSlot": p.final_slot, "best": best, "responded": len(t), "at": p.at, "myTicks": t.get(u.id, []),
            "slots": [{"i": i, "startsAt": s, "count": counts[i], "who": [w for k, v in t.items() if i in v and (w := who(db, k))]} for i, s in enumerate(p.slots or [])]}

class PollIn(BaseModel):
    title: str = Field(min_length=1, max_length=80); place: str = Field(default="", max_length=120)
    slots: list[int] = Field(min_length=2, max_length=4)
@router.post("/addons/b17/convs/{cid}/plan-polls")
def poll_create(cid: str, b: PollIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_PP, "Poll of Plans"); c = conv_for(db, cid, u); restricted_check(u)
    n = now_ms()
    if len(set(b.slots)) != len(b.slots): raise HTTPException(400, "Each time slot must be different")
    if any(not (n + 5 * 60_000 <= s <= n + 365 * DAY) for s in b.slots): raise HTTPException(400, "Slots must be in the future (within a year)")
    open_n = db.scalar(select(func.count()).select_from(B17PlanPoll).where(B17PlanPoll.conv_id == c.id, B17PlanPoll.closed == False)) or 0  # noqa: E712
    if open_n >= (cap := on(db, u, "addons.hush.pollOfPlansMaxOpen")): raise HTTPException(429, f"This chat already has {cap} open polls — close one first")
    p = B17PlanPoll(conv_id=c.id, created_by=u.id, title=b.title.strip(), place=b.place.strip(), slots=sorted(b.slots), ticks={u.id: []})
    db.add(p); db.commit()
    for m in c.members:
        if m != u.id: push(m, "When works for you?", f"{u.name}: {p.title} — tick the times you can make", "PollOfPlans", {"convId": c.id})
    return poll_json(db, p, u)

@router.get("/addons/b17/convs/{cid}/plan-polls")
def poll_list(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_PP, "Poll of Plans"); c = conv_for(db, cid, u)
    rows = db.scalars(select(B17PlanPoll).where(B17PlanPoll.conv_id == c.id).order_by(B17PlanPoll.closed, B17PlanPoll.at.desc()).limit(30)).all()
    return [poll_json(db, p, u) for p in rows]

def poll_for(db: Session, pid: str, u: M.User) -> B17PlanPoll:
    p = gone(db.get(B17PlanPoll, pid), "Poll"); conv_for(db, p.conv_id, u); return p

class TicksIn(BaseModel): slots: list[int] = Field(default_factory=list, max_length=4)
@router.put("/addons/b17/plan-polls/{pid}/ticks")
def poll_tick(pid: str, b: TicksIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_PP, "Poll of Plans"); p = poll_for(db, pid, u)
    if p.closed: raise HTTPException(409, "This poll is closed")
    if any(not 0 <= i < len(p.slots or []) for i in b.slots): raise HTTPException(400, "No such time slot")
    t = dict(p.ticks or {}); t[u.id] = sorted(set(b.slots)); p.ticks = t
    db.commit(); return poll_json(db, p, u)

class CloseIn(BaseModel): slot: int | None = Field(default=None, ge=0, le=3)
@router.post("/addons/b17/plan-polls/{pid}/close")
def poll_close(pid: str, b: CloseIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_PP, "Poll of Plans"); p = poll_for(db, pid, u)
    if p.created_by != u.id: raise HTTPException(403, "Only the person who started the poll can lock a time")
    if p.closed: raise HTTPException(409, "This poll is already closed")
    slot = b.slot if b.slot is not None else best_slot(p, live_ticks(db, p))[0]
    if slot is None: raise HTTPException(400, "No one has ticked a slot yet — pick one to lock in")
    if not 0 <= slot < len(p.slots or []): raise HTTPException(400, "No such time slot")
    p.closed = True; p.final_slot = slot; db.commit()
    when = datetime.fromtimestamp(p.slots[slot] / 1000, timezone.utc).strftime("%a %d %b, %H:%M UTC")
    c = db.get(M.Conv, p.conv_id)
    for m in (c.members if c else []):
        if m != u.id: push_always(m, f"{p.title}: it's set", when + (f" · {p.place}" if p.place else ""), "PollOfPlans", {"convId": p.conv_id})
    return poll_json(db, p, u)

@router.delete("/addons/b17/plan-polls/{pid}")
def poll_delete(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, F_PP, "Poll of Plans"); p = poll_for(db, pid, u)
    if p.created_by != u.id: raise HTTPException(403, "Only the person who started the poll can delete it")
    db.delete(p); db.commit(); return {"ok": True}

# =====================================================================
# Admin
# =====================================================================
ITEMS = [("Silent Check", "silentCheck", B17SilentCheck), ("Shared Notes Pad", "sharedNotesPad", B17NotePad),
         ("Group Anniversary", "groupAnniversary", B17AnnivReminder), ("Poll of Plans", "pollOfPlans", B17PlanPoll)]

@router.get("/admin/addons/b17")
def admin_b17(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    since = now_ms() - 7 * DAY
    return {"title": "Hush · Care & coordination", "module": "hush",
            "items": [{"name": n, "flag": f"addons.hush.{k}", "on": bool(on(db, None, f"addons.hush.{k}")),
                       "week": db.scalar(select(func.count()).select_from(T).where(T.at > since)) or 0} for n, k, T in ITEMS]}

@router.get("/admin/addons/b17/silent/stats")
def admin_b17_silent(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Aggregate counts only — staff never see who asked whom."""
    since = now_ms() - 7 * DAY
    q = lambda *w: db.scalar(select(func.count()).select_from(B17SilentCheck).where(B17SilentCheck.at > since, *w)) or 0  # noqa: E731
    return {"asked": q(), "unanswered": q(B17SilentCheck.answer.is_(None)), **{k: q(B17SilentCheck.answer == k) for k in ANSWERS}}

@router.post("/admin/addons/b17/anniversaries/remind")
def admin_b17_remind(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    n = remind_due(db); audit(db, a.handle, "addons.b17_anniv_remind", str(n)); db.commit(); return {"sent": n}


reached = sent      # the old name, for older callers; the answer keeps "reached" for older apps, unshown
