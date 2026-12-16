"""R155 shared sessions: publish or invite → ask → accept → live → done → feedback. One flow for the modules in SESSION_MODULES; each has its own switch
with a Hush and a Glow side (features.<module>, OFF); who may use it and its functions come from feature_center, two numbers from addons.glow.<module>Session*.

  Hush: only who is invited. Glow: listed for everybody who may use the module, people ask to join, staff may approve first.
  When it starts, the accepted people get one ordinary Hush group chat: calls, files, polls and the canvas are the ones that are there already.
  Adults only, on every side. The place of a meeting in person is shown to accepted people only. No payments.

  POST /loop-sessions · GET /loop-sessions?module=&side=&view=open|mine · GET /loop-sessions/{id}
  POST /loop-sessions/{id}/ask {note} · /answer {accept} (invited) · /people/{uid} {action: accept|decline|remove} (host) · /leave
  POST /loop-sessions/{id}/swap {on} (a worker wants somebody else to take the shift; they keep it until the host accepts another person)
  POST /loop-sessions/{id}/start · /finish · /cancel (host) · /feedback {rating, text}
  POST /loop-sessions/{id}/update {text} (host) · /people/{uid}/attended {attended} (host) · /items {text, who?} (host) · /items/{item} {done} · DELETE /items/{item} (host)
  Staff: GET /admin/loop-sessions?status= · POST /admin/loop-sessions/{id} {action: approve|refuse|stop, reason}
A switched-off module answers 404; leaving and cancelling keep working, so nobody is stuck in something that was switched off."""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import BigInteger, Boolean, ForeignKey, Index, Integer, String, func, or_, select, text
from sqlalchemy.orm import Mapped, Session, mapped_column
from . import models as M
from .db import Base, get_db
from .loop_modules import GLOW_ONLY, KINDS, MODULES, ORG_HOSTS, SESSION_MODULES
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user
from .teacher_check import TEACH, mark

router = APIRouter(tags=["loop-sessions"])
from .feature_center import PLATFORM_OK  # noqa: E402
PLATFORM_OK.update(SESSION_MODULES)
STAFF = perm("moderation")
MIN, DAY = 60_000, 86_400_000
ACTIVE = ("review", "open", "live")
HOSTED_MAX = 5      # sessions at a time, unless the admin set a limit for the person's plan
HOW = {"video": "video", "audio": "audio", "in_person": "inPerson"}
START_EARLY = 15 * MIN


class LoopSession(Base):
    __tablename__ = "loop_sessions"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("ls"))
    module: Mapped[str] = mapped_column(String(20)); side: Mapped[str] = mapped_column(String(5))
    host_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(80)); about: Mapped[str] = mapped_column(String(600), default="")
    kind: Mapped[str] = mapped_column(String(20), default=""); how: Mapped[str] = mapped_column(String(10)); area: Mapped[str] = mapped_column(String(60), default=""); place: Mapped[str] = mapped_column(String(200), default="")
    starts_at: Mapped[int] = mapped_column(BigInteger); minutes: Mapped[int] = mapped_column(Integer); seats: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(10))      # review | open | live | done | cancelled
    conv_id: Mapped[str | None] = mapped_column(String(40), nullable=True); reminded: Mapped[bool] = mapped_column(Boolean, default=False)
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)
    alerted: Mapped[bool] = mapped_column(Boolean, default=False)      # whether people who asked (loop_alerts.py) have heard of it
    __table_args__ = (Index("ix_loop_sessions_new", "at", postgresql_where=text("alerted = false")), Index("ix_loop_sessions_list", "module", "side", "status", "starts_at"), Index("ix_loop_sessions_due", "status", "starts_at"))


class LoopSessionPerson(Base):
    __tablename__ = "loop_session_people"
    session_id: Mapped[str] = mapped_column(ForeignKey("loop_sessions.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True)
    status: Mapped[str] = mapped_column(String(10))      # invited | asked | accepted | declined | left | removed
    note: Mapped[str] = mapped_column(String(200), default="")
    rating: Mapped[int | None] = mapped_column(Integer, nullable=True); feedback: Mapped[str] = mapped_column(String(400), default="")
    swap: Mapped[bool] = mapped_column(Boolean, default=False); attended: Mapped[bool | None] = mapped_column(Boolean, nullable=True); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


class LoopSessionItem(Base):
    """A task (with somebody who does it) or a note the host shares with the people inside."""
    __tablename__ = "loop_session_items"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("li"))
    session_id: Mapped[str] = mapped_column(ForeignKey("loop_sessions.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    text: Mapped[str] = mapped_column(String(300)); done: Mapped[bool] = mapped_column(Boolean, default=False); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


# ---------------------------------------------------------------- rules
def allowed(db: Session, u: M.User, module: str, side: str) -> bool:
    from .realtime import feature
    return module in SESSION_MODULES and not (side == "hush" and module in GLOW_ONLY) and feature(db, u, module, side)

def need(db: Session, u: M.User, module: str, side: str):
    if not allowed(db, u, module, side): raise HTTPException(404, "Not available")

def fn(db: Session, u: M.User, module: str, side: str, name: str) -> bool:
    from .feature_center import may
    return may(db, u, module, side, name)

def opt(db: Session, u, module: str, name: str):
    from .user_app import setting
    return setting(db, f"addons.glow.{module}Session{name}", u)

def adult(u: M.User):
    from .adult import is_known_adult
    from .routes_trust import assert_not_restricted
    if not is_known_adult(u): raise HTTPException(403, "Sessions are for people aged 18 and over. Add your date of birth first.")
    assert_not_restricted(u)

def hidden_from(db: Session, me: M.User, ids) -> set[str]:
    from .routes_meetings import _hidden
    return _hidden(db, me, ids)

def people(db: Session, sid: str, *status: str) -> list[LoopSessionPerson]:
    q = select(LoopSessionPerson).where(LoopSessionPerson.session_id == sid)
    return list(db.scalars((q.where(LoopSessionPerson.status.in_(status)) if status else q).order_by(LoopSessionPerson.at)))

def get(db: Session, u: M.User, sid: str, lock: bool = False, gate: bool = True) -> tuple[LoopSession, LoopSessionPerson | None]:
    """The session as this person may see it. Not theirs to see, blocked, switched off: the same 404."""
    s = db.get(LoopSession, sid, with_for_update=lock or None, populate_existing=lock)
    p = db.get(LoopSessionPerson, (sid, u.id), populate_existing=lock) if s else None
    mine = s is not None and (s.host_id == u.id or (p is not None and p.status != "removed"))
    if not s or not (mine or (s.side == "glow" and s.status in ("open", "live") and not p)): raise HTTPException(404, "Session not found")
    if gate:
        need(db, u, s.module, s.side)
        if hidden_from(db, u, [s.host_id]): raise HTTPException(404, "Session not found")
    return s, p

def hosted(db: Session, u: M.User, sid: str, gate: bool = True) -> LoopSession:
    s, _ = get(db, u, sid, lock=True, gate=gate)
    if s.host_id != u.id: raise HTTPException(403, "Only the host can do this")
    return s

def blocked_here(db: Session, uid: str, ps: list) -> bool:
    """Whether somebody this person blocked comes too. Only who blocked hears it."""
    return bool(db.scalar(select(M.Edge.target).where(M.Edge.kind == "block", M.Edge.user_id == uid, M.Edge.target.in_([p.user_id for p in ps if p.status == "accepted"])).limit(1)))

def goods(db: Session, host: str, me: M.User) -> list[dict]:
    """What the seller really has in the store now, with the stock of that record (None: not counted). Buying is the product page's."""
    from .realtime import feature
    if not feature(db, me, "store"): return []
    return [{"id": p.id, "title": p.title, "price": p.price, "stock": p.stock} for p in
            db.scalars(select(M.Product).where(M.Product.creator_id == host, M.Product.active == True, M.Product.demo == False).order_by(M.Product.at.desc()).limit(50))]  # noqa: E712

def _shown_to_all(db: Session, s: "LoopSession", me: M.User, ps: list, full: bool, host: bool, mine) -> dict:
    from .v2common import user_json
    taken = sum(p.status == "accepted" for p in ps)
    out = {"id": s.id, "module": s.module, "side": s.side, "title": s.title, "about": s.about, "kind": KINDS.get(s.module, {}).get(s.kind), "how": s.how, "area": s.area, "startsAt": s.starts_at,
           "minutes": s.minutes, "seats": s.seats, "taken": taken, "status": s.status, "isHost": host, "my": mine.status if mine else None,
           "mySwap": bool(mine and mine.swap), "swapOpen": any(p.swap and p.status == "accepted" for p in ps),      # that a place can be taken over, never whose
           "quizzes": full and s.module == "learnLive" and fn(db, me, s.module, s.side, "quizzes"),
           "swaps": full and s.module == "shiftConnect" and fn(db, me, s.module, s.side, "swaps"),
           "myRating": mine.rating if mine else None, "host": user_json(db.get(M.User, s.host_id))}
    return out


def _shown_inside(db: Session, s: "LoopSession", me: M.User, ps: list, full: bool, host: bool) -> dict:
    """What only the host and accepted people see: the place, the chat, the people, the items."""
    from .v2common import user_json
    out: dict = {}
    listed = [p for p in ps if p.status == "accepted" or (host and p.status in ("asked", "invited"))]
    gone = hidden_from(db, me, [p.user_id for p in listed])
    if s.how == "in_person" and s.status in ("open", "live") and blocked_here(db, me.id, ps): out["blockedComing"] = True
    out |= {"place": s.place, "convId": s.conv_id,
            "people": [{"user": user_json(db.get(M.User, p.user_id)), "status": p.status, "attended": p.attended, **({"note": p.note} if host else {})} for p in listed if p.user_id not in gone]}
    if full: out["items"] = [{"id": i.id, "text": i.text, "done": i.done, "who": i.user_id if i.user_id not in gone else None, "mine": i.user_id == me.id}
                             for i in db.scalars(select(LoopSessionItem).where(LoopSessionItem.session_id == s.id).order_by(LoopSessionItem.at, LoopSessionItem.id))]
    return out


def _host_feedback(db: Session, me: M.User, ps: list, host: bool) -> dict | None:
    if host and (rated := [p for p in ps if p.rating]):
        gone = hidden_from(db, me, [p.user_id for p in rated])
        return {"average": round(sum(p.rating for p in rated) / len(rated), 1), "count": len(rated), "texts": [p.feedback for p in rated if p.feedback and p.user_id not in gone]}
    return None


def show(db: Session, s: LoopSession, me: M.User, ps: list | None = None) -> dict:      # ps: from a list, without the items
    """One session for this person (complexity backlog split, no change in behaviour): what all see, then what insiders see, then
    the products of a live cart, then the host's feedback, in that order as before."""
    full = ps is None; ps = people(db, s.id) if full else ps; host = s.host_id == me.id; mine = next((p for p in ps if p.user_id == me.id), None)
    inside = host or (mine is not None and mine.status == "accepted")
    out = _shown_to_all(db, s, me, ps, full, host, mine)
    if inside: out |= _shown_inside(db, s, me, ps, full, host)
    if full and s.module == "liveCart": out["products"] = goods(db, s.host_id, me)
    if (fb := _host_feedback(db, me, ps, host)) is not None: out["feedback"] = fb
    if full and s.module in TEACH: mark(db, me, [out["host"]], s.side)
    return out

def tell(db: Session, s: LoopSession, uid: str, title: str, body: str = "", by: str | None = None):
    """In the app, live, and as a push (without the words: a locked screen shows those). Never across a block, also not to the host (by: who this is about)."""
    u = db.get(M.User, uid)
    if not u or hidden_from(db, u, [i for i in (s.host_id, by) if i]): return
    p = {"id": s.id}
    db.add(M.Notice(user_id=uid, kind="addon", title=title[:200], body=(body or s.title)[:500], route="LoopSession", params=p))
    db.info.setdefault("ls_out", []).append((uid, title, "", p, s.status, "LoopSession", s.module))

def commit_then_tell(db: Session):
    """Commit first, then what others hear: nobody is told about something that was rolled back."""
    out = db.info.pop("ls_out", []); db.commit()
    from .push import queue
    from .realtime import publish
    for uid, title, body, p, status, route, module in out:      # also loop_posts.py
        publish([uid], {"type": "loop.session" if route == "LoopSession" else "loop.post", "id": p["id"], "status": status})
        queue(uid, "addon", title, "Open to see it", {"route": route, "params": p, "feature": module})

def chat_members(db: Session, s: LoopSession):
    """The group chat holds the host and whoever is accepted now. Who left the chat itself is not put back; who left the session and is accepted again is."""
    if not s.conv_id: return
    c = db.get(M.Conv, s.conv_id, with_for_update=True, populate_existing=True)
    if not c: return
    ps = {p.user_id: p.status for p in people(db, s.id)}
    members = [m for m in c.members or [] if ps.get(m, "accepted") == "accepted"]; out = {i for i, x in ps.items() if x != "accepted"}
    st = {k: v for k, v in (c.state or {}).items() if k not in out}
    h = db.get(M.User, s.host_id); gone = hidden_from(db, h, ps) if h else set(ps)      # blocked since, leaving or suspended: not put in
    for uid, status in ps.items():
        if status == "accepted" and uid not in gone and uid not in members and uid not in st: members.append(uid); st[uid] = {}
    if members != c.members or st != c.state: c.members, c.state = members, st

def close(db: Session, s: LoopSession, status: str, title: str, who: tuple = ("invited", "asked", "accepted")):
    from .leaving import Leaving
    s.status = status; away = Leaving(db)      # nobody leaving is written to; asked about these people only (never the whole list)
    for p in people(db, s.id, *who):
        if p.user_id not in away: tell(db, s, p.user_id, title)


# ---------------------------------------------------------------- people
class SessionIn(BaseModel):
    kind: str = Field(default="", max_length=20); module: str = Field(max_length=20); side: str = Field(pattern="^(hush|glow)$"); title: str = Field(min_length=3, max_length=80); about: str = Field(default="", max_length=600)
    how: str = Field(pattern="^(video|audio|in_person)$"); area: str = Field(default="", max_length=60); place: str = Field(default="", max_length=200)
    startsAt: int; minutes: int = Field(ge=15, le=480); seats: int = Field(ge=1, le=200); invite: list[str] = Field(default_factory=list, max_length=50)

@router.post("/loop-sessions")
def create(b: SessionIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .adult import is_known_adult
    from .routes_meetings import check_words
    from .v2common import can_message, find_by_handle
    need(db, u, b.module, b.side); adult(u)
    o = lambda n: opt(db, u, b.module, n)      # noqa: E731
    if not fn(db, u, b.module, b.side, HOW[b.how]): raise HTTPException(403, "This kind of session is turned off")
    if b.minutes > o("Minutes"): raise HTTPException(400, f"Sessions can last up to {o('Minutes')} minutes")
    from .user_app import setting
    if b.seats > (mx := min(o("People"), setting(db, "limits.maxGroupSize", u) - 1)): raise HTTPException(400, f"Up to {mx} people can join a session")
    if KINDS.get(b.module) and (b.kind not in KINDS[b.module] or not fn(db, u, b.module, b.side, f"kind_{b.kind}")): raise HTTPException(400, "Choose one of the kinds that are open")
    if b.side == "glow" and b.module in ORG_HOSTS:
        from .routes_hiring import poster_org
        if not poster_org(db, u): raise HTTPException(403, "Only verified organisations can publish here")
    elif b.side == "glow" and not u.verified and not fn(db, u, b.module, b.side, "anyHost"): raise HTTPException(403, "Only verified people can publish sessions")
    now = M.now_ms()
    if not now + 5 * MIN <= b.startsAt <= now + 90 * DAY: raise HTTPException(400, "Pick a time between 5 minutes and 90 days from now")
    if b.how == "in_person" and (len(b.area.strip()) < 2 or len(b.place.strip()) < 5): raise HTTPException(400, "Add the area and the meeting place")
    title, about, area, place = (" ".join(b.title.split()), b.about.strip(), " ".join(b.area.split()), b.place.strip()) if b.how == "in_person" else (" ".join(b.title.split()), b.about.strip(), "", "")
    if len(title) < 3: raise HTTPException(400, "Add a title")
    check_words(title, about, area, place)
    from .feature_center import limit
    most = HOSTED_MAX if (n := limit(db, u, b.module)) is None else n
    db.get(M.User, u.id, with_for_update=True)      # two at once: the second one counts the first
    if (db.scalar(select(func.count()).select_from(LoopSession).where(LoopSession.host_id == u.id, LoopSession.status.in_(ACTIVE))) or 0) >= most:
        raise HTTPException(429, f"Your plan allows {most} sessions at a time")
    guests = {}
    for h in dict.fromkeys(x.strip() for x in b.invite if x.strip()):
        t = find_by_handle(db, h)
        ok = t and t.id != u.id and is_known_adult(t) and allowed(db, t, b.module, b.side)
        if ok:
            try: can_message(db, u, t)
            except HTTPException: ok = False
        if not ok: raise HTTPException(400, f"Can't invite {h}")
        guests[t.id] = t
    if len(guests) > b.seats: raise HTTPException(400, "There are more invitations than places")
    if b.side == "hush" and not guests: raise HTTPException(400, "Invite at least one person")
    s = LoopSession(module=b.module, side=b.side, alerted=b.side != "glow", host_id=u.id, title=title, about=about, kind=b.kind if KINDS.get(b.module) else "", how=b.how, area=area, place=place, starts_at=b.startsAt, minutes=b.minutes, seats=b.seats,
                    status="review" if b.side == "glow" and not fn(db, u, b.module, b.side, "noReview") else "open")
    db.add(s); db.flush()
    for i in guests:
        db.add(LoopSessionPerson(session_id=s.id, user_id=i, status="invited"))
        if s.status == "open": tell(db, s, i, f"{u.name} invited you to a session")
    audit(db, u.handle, "loop_session.create", f"{s.id} {s.module}.{s.side}"); commit_then_tell(db)
    return show(db, s, u)

@router.get("/loop-sessions")
def listing(module: str = Query(max_length=20), side: str = Query(pattern="^(hush|glow)$"), view: str = Query("open", pattern="^(open|mine)$"), after: str | None = Query(None, max_length=80), kind: str | None = Query(None, max_length=20),
            u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, module, side)
    q = select(LoopSession).where(LoopSession.module == module, LoopSession.side == side)
    if kind: q = q.where(LoopSession.kind == kind)
    if view == "mine":
        own = select(LoopSessionPerson.session_id).where(LoopSessionPerson.user_id == u.id, LoopSessionPerson.status.in_(("invited", "asked", "accepted")))
        rows = list(db.scalars(q.where(or_(LoopSession.host_id == u.id, LoopSession.id.in_(own))).order_by(LoopSession.starts_at.desc()).limit(50)))
        rows = [s for s in rows if s.host_id == u.id or s.status != "review"]; nxt = None
    else:
        if side == "hush": return {"items": [], "next": None}      # private: only by invitation
        from .leaving import away_sql
        from .paging import oldest
        rows, nxt = oldest(db, q.where(LoopSession.status == "open", LoopSession.starts_at > M.now_ms(), away_sql(LoopSession.host_id, u.id)), LoopSession.starts_at, LoopSession.id, 30, after)
    gone = hidden_from(db, u, {s.host_id for s in rows}); ps: dict = {}      # hidden_from() also loads the hosts, the next query everybody in the sessions
    for p in db.scalars(select(LoopSessionPerson).where(LoopSessionPerson.session_id.in_([s.id for s in rows])).order_by(LoopSessionPerson.at)) if rows else (): ps.setdefault(p.session_id, []).append(p)
    items = [show(db, s, u, ps.get(s.id, [])) for s in rows if s.host_id not in gone]
    if module in TEACH: mark(db, u, [i["host"] for i in items], side)
    return {"items": items, "next": nxt}

@router.get("/loop-sessions/options")
def options(module: str = Query(max_length=20), side: str | None = Query(None, pattern="^(hush|glow)$"), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    sides = [x for x in ("hush", "glow") if allowed(db, u, module, x)]
    if not sides: raise HTTPException(404, "Not available")
    from .adult import is_known_adult
    at = side if side in sides else sides[-1]; how = [k for k, n in HOW.items() if fn(db, u, module, at, n)]
    return {"name": MODULES[module][0], "sides": sides, "how": how, "maxMinutes": opt(db, u, module, "Minutes"), "maxPeople": opt(db, u, module, "People"),
            "adult": is_known_adult(u), "reviewed": not fn(db, u, module, "glow", "noReview"), "mayPublish": _org(db, u) if module in ORG_HOSTS else bool(u.verified or fn(db, u, module, "glow", "anyHost")),
            "orgOnly": module in ORG_HOSTS, "tasks": fn(db, u, module, at, "tasks"), "kinds": {k: n for k, n in KINDS.get(module, {}).items() if fn(db, u, module, at, f"kind_{k}")}, "hasKinds": module in KINDS, **_alert(db, u, module)}

def _alert(db: Session, u: M.User, module: str) -> dict:
    from .loop_alerts import mine
    return mine(db, u, module)

def _org(db: Session, u: M.User) -> bool:
    from .routes_hiring import poster_org
    return bool(poster_org(db, u))

@router.get("/loop-sessions/{sid}")
def one(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s, _ = get(db, u, sid)
    if s.status == "review" and s.host_id != u.id: raise HTTPException(404, "Session not found")
    return show(db, s, u)

def seat(db: Session, s: LoopSession, uid: str):
    """One more accepted person: a place is left, and nobody inside is in a block with them (asked of the locked session)."""
    ps = people(db, s.id, "accepted")
    if len(ps) >= s.seats:
        out = next((p for p in ps if p.swap and fn(db, db.get(M.User, p.user_id), s.module, s.side, "swaps")), None) if s.status == "open" and s.starts_at > M.now_ms() else None
        if not out: raise HTTPException(409, "This session is full")
        out.status, out.swap = "left", False; ps.remove(out); tell(db, s, out.user_id, "Somebody else took your shift")
    inside = [p.user_id for p in ps]
    from .v2common import blocked_with
    if blocked_with(db, uid, inside): raise HTTPException(409, "This person can't join this session")

class AskIn(BaseModel): note: str = Field(default="", max_length=200)

@router.post("/loop-sessions/{sid}/ask")
def ask(sid: str, b: AskIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .routes_meetings import check_words
    s, p = get(db, u, sid, lock=True); adult(u); check_words(b.note)
    if s.host_id == u.id: raise HTTPException(400, "You're the host")
    if s.side != "glow" or s.status != "open" or s.starts_at <= M.now_ms(): raise HTTPException(409, "This session isn't taking requests")
    if p and p.status != "left": raise HTTPException(409, "You already asked" if p.status == "asked" else "You can't ask again")
    if p: p.status, p.note, p.at = "asked", b.note.strip(), M.now_ms()
    else: db.add(LoopSessionPerson(session_id=sid, user_id=u.id, status="asked", note=b.note.strip()))
    db.flush(); tell(db, s, s.host_id, f"{u.name} wants to join your session", by=u.id); commit_then_tell(db)
    return show(db, s, u)

class AnswerIn(BaseModel): accept: bool

@router.post("/loop-sessions/{sid}/answer")
def answer(sid: str, b: AnswerIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s, p = get(db, u, sid, lock=True, gate=b.accept)      # saying no always works
    if not p or p.status != "invited" or s.status not in ("open", "live"): raise HTTPException(409, "There is no open invitation")
    if b.accept: adult(u); seat(db, s, u.id)
    p.status = "accepted" if b.accept else "declined"; db.flush()
    if b.accept: chat_members(db, s)
    tell(db, s, s.host_id, f"{u.name} {'is coming' if b.accept else 'can not come'}", by=u.id); commit_then_tell(db)
    return show(db, s, u) if b.accept else {"id": sid, "my": "declined"}

class ActIn(BaseModel): action: str = Field(pattern="^(accept|decline|remove)$")

@router.post("/loop-sessions/{sid}/people/{uid}")
def decide(sid: str, uid: str, b: ActIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = hosted(db, u, sid, gate=b.action == "accept"); p = db.get(LoopSessionPerson, (sid, uid), populate_existing=True)
    if s.status not in ACTIVE: raise HTTPException(409, "This session is over")
    if not p or (b.action == "accept" and hidden_from(db, u, [uid])): raise HTTPException(404, "This person isn't here")
    if p.status not in (("accepted", "invited") if b.action == "remove" else ("asked",)): raise HTTPException(409, "Already answered")
    if b.action == "accept":
        t = db.get(M.User, uid); adult(u)
        if not t or not allowed(db, t, s.module, s.side): raise HTTPException(409, "This person can't join this session")
        seat(db, s, uid)
    p.status, p.swap = {"accept": "accepted", "decline": "declined", "remove": "removed"}[b.action], False; db.flush(); chat_members(db, s)
    tell(db, s, uid, {"accept": "You're in", "decline": "Your request was declined", "remove": "You were removed from a session"}[b.action]); commit_then_tell(db)
    return show(db, s, u)

@router.post("/loop-sessions/{sid}/leave")
def leave(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s, p = get(db, u, sid, lock=True, gate=False)      # also across a block, and with the module switched off
    if not p or p.status not in ("asked", "accepted"): raise HTTPException(409, "You aren't in this session")
    was = p.status; p.status, p.swap = "left", False; db.flush(); chat_members(db, s)
    if was == "accepted" and s.status in ACTIVE: tell(db, s, s.host_id, f"{u.name} left your session", by=u.id)
    commit_then_tell(db); return {"id": sid, "my": "left"}

class SwapIn(BaseModel): on: bool

@router.post("/loop-sessions/{sid}/swap")
def swap(sid: str, b: SwapIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    s, p = get(db, u, sid, lock=True, gate=b.on)      # taking it back always works
    if b.on and not (s.module == "shiftConnect" and fn(db, u, s.module, s.side, "swaps")): raise HTTPException(404, "Not available")
    if not p or p.status != "accepted" or s.status != "open" or s.starts_at <= M.now_ms(): raise HTTPException(409, "This shift can't be swapped")
    new = p.swap != b.on; p.swap = b.on; db.flush()
    if new: tell(db, s, s.host_id, f"{u.name} {'wants somebody else to take the shift' if b.on else 'keeps the shift'}", by=u.id)
    commit_then_tell(db); return show(db, s, u)

@router.post("/loop-sessions/{sid}/start")
def start(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = hosted(db, u, sid); adult(u); now = M.now_ms()
    if s.status != "open": raise HTTPException(409, "This session can't be started")
    if now < s.starts_at - START_EARLY: raise HTTPException(409, "You can start up to 15 minutes early")
    ids = [p.user_id for p in people(db, sid, "accepted")]; gone = hidden_from(db, u, ids); ids = [i for i in ids if i not in gone]      # asked again: a lot can happen after a yes
    if not ids: raise HTTPException(409, "Nobody has joined yet")
    c = M.Conv(title=s.title, group=True, members=[u.id, *ids], created_by=u.id, state={i: {} for i in (u.id, *ids)}, module=s.side); db.add(c); db.flush()
    s.conv_id, s.status = c.id, "live"
    for i in ids: tell(db, s, i, "Your session has started")
    audit(db, u.handle, "loop_session.start", s.id); commit_then_tell(db)
    return show(db, s, u)

@router.post("/loop-sessions/{sid}/finish")
def finish(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = hosted(db, u, sid, gate=False)
    if s.status != "live": raise HTTPException(409, "This session isn't live")
    close(db, s, "done", "Session finished. How was it?", ("accepted",)); audit(db, u.handle, "loop_session.finish", s.id); commit_then_tell(db)
    return show(db, s, u)

@router.post("/loop-sessions/{sid}/cancel")
def cancel(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = hosted(db, u, sid, gate=False)
    if s.status not in ("review", "open"): raise HTTPException(409, "This session can't be cancelled")
    if s.status == "review": s.status = "cancelled"      # nobody was told about it yet
    else: close(db, s, "cancelled", "A session was cancelled")
    audit(db, u.handle, "loop_session.cancel", s.id); commit_then_tell(db)
    return show(db, s, u)

class RateIn(BaseModel): rating: int = Field(ge=1, le=5); text: str = Field(default="", max_length=400)

@router.post("/loop-sessions/{sid}/feedback")
def rate(sid: str, b: RateIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .routes_meetings import check_words
    s, p = get(db, u, sid, lock=True)
    if s.status != "done" or not p or p.status != "accepted": raise HTTPException(409, "Feedback is for people who took part, after the session")
    check_words(b.text); p.rating, p.feedback = b.rating, b.text.strip(); commit_then_tell(db)
    return show(db, s, u)


class UpdateIn(BaseModel): text: str = Field(min_length=2, max_length=300)

@router.post("/loop-sessions/{sid}/update")
def update(sid: str, b: UpdateIn, u: M.User = Depends(write_limit("comment")), db: Session = Depends(get_db)):
    """The host tells everybody who was accepted something."""
    from .routes_meetings import check_words
    s = hosted(db, u, sid); adult(u); check_words(b.text)
    if s.status not in ("open", "live"): raise HTTPException(409, "This session is over")
    for p in people(db, sid, "accepted"): tell(db, s, p.user_id, "News about your session", b.text.strip())
    commit_then_tell(db); return {"ok": True}

class AttendedIn(BaseModel): attended: bool

@router.post("/loop-sessions/{sid}/people/{uid}/attended")
def attended(sid: str, uid: str, b: AttendedIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = hosted(db, u, sid); p = db.get(LoopSessionPerson, (sid, uid), populate_existing=True)
    if s.status not in ("live", "done"): raise HTTPException(409, "Attendance starts with the session")
    if not p or p.status != "accepted": raise HTTPException(404, "This person isn't here")
    p.attended = b.attended; commit_then_tell(db); return show(db, s, u)

ITEMS_MAX = 50
class ItemIn(BaseModel): text: str = Field(min_length=2, max_length=300); who: str | None = Field(default=None, max_length=40)

@router.post("/loop-sessions/{sid}/items")
def item_add(sid: str, b: ItemIn, u: M.User = Depends(write_limit("comment")), db: Session = Depends(get_db)):
    from .routes_meetings import check_words
    s = hosted(db, u, sid); adult(u); check_words(b.text)
    if not fn(db, u, s.module, s.side, "tasks"): raise HTTPException(403, "Tasks are turned off")
    if s.status not in ("open", "live"): raise HTTPException(409, "This session is over")
    if (db.scalar(select(func.count()).select_from(LoopSessionItem).where(LoopSessionItem.session_id == sid)) or 0) >= ITEMS_MAX: raise HTTPException(409, f"Up to {ITEMS_MAX} tasks")
    if b.who and b.who != u.id:
        p = db.get(LoopSessionPerson, (sid, b.who))
        if not p or p.status != "accepted" or hidden_from(db, u, [b.who]): raise HTTPException(404, "This person isn't here")
        tell(db, s, b.who, "A task for you", b.text.strip())
    db.add(LoopSessionItem(session_id=sid, user_id=b.who, text=b.text.strip())); commit_then_tell(db); return show(db, s, u)

def _item(db: Session, sid: str, iid: str) -> LoopSessionItem:
    i = db.get(LoopSessionItem, iid, with_for_update=True)
    if not i or i.session_id != sid: raise HTTPException(404, "Task not found")
    return i

class DoneIn(BaseModel): done: bool

@router.post("/loop-sessions/{sid}/items/{iid}")
def item_done(sid: str, iid: str, b: DoneIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s, p = get(db, u, sid); i = _item(db, sid, iid)
    if u.id not in (s.host_id, i.user_id) or (u.id != s.host_id and (not p or p.status != "accepted")): raise HTTPException(403, "This task is somebody else's")
    i.done = b.done; commit_then_tell(db); return show(db, s, u)

@router.delete("/loop-sessions/{sid}/items/{iid}")
def item_delete(sid: str, iid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = hosted(db, u, sid, gate=False); db.delete(_item(db, sid, iid)); commit_then_tell(db); return show(db, s, u)


# ---------------------------------------------------------------- staff
@router.get("/admin/loop-sessions")
def staff_list(status: str = Query("review", pattern="^(review|open|live|done|cancelled)$"), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Public sessions only: private ones are opened by staff only through a report."""
    rows = list(db.scalars(select(LoopSession).where(LoopSession.status == status, LoopSession.side == "glow").order_by(LoopSession.at).limit(100)))
    hs = {x.id: x.handle for x in db.scalars(select(M.User).where(M.User.id.in_({s.host_id for s in rows})))} if rows else {}
    return {"items": [{"id": s.id, "module": s.module, "name": MODULES[s.module][0], "title": s.title, "about": s.about, "how": s.how, "area": s.area, "startsAt": s.starts_at,
                       "minutes": s.minutes, "seats": s.seats, "status": s.status, "host": hs.get(s.host_id), "at": s.at} for s in rows]}

class StaffIn(BaseModel): action: str = Field(pattern="^(approve|refuse|stop)$"); reason: str = Field(min_length=5, max_length=300)

def stop(db: Session, s: LoopSession):
    was, s.status = s.status, "cancelled"
    tell(db, s, s.host_id, "Your session was removed by LoopVib staff")
    if was != "review": close(db, s, "cancelled", "A session was removed by LoopVib staff")

@router.post("/admin/loop-sessions/{sid}")
def staff_act(sid: str, b: StaffIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    s = db.get(LoopSession, sid, with_for_update=True)
    if not s or s.side != "glow": raise HTTPException(404, "Session not found")
    if s.host_id == a.id: raise HTTPException(403, "Somebody else has to decide about your own session")
    if s.status not in (ACTIVE if b.action == "stop" else ("review",)): raise HTTPException(409, "Already decided")
    before = s.status
    if b.action == "approve":
        if s.starts_at <= M.now_ms(): raise HTTPException(409, "Its time has passed")
        s.status = "open"; tell(db, s, s.host_id, "Your session is published")
        host = db.get(M.User, s.host_id)
        for p in people(db, sid, "invited"): tell(db, s, p.user_id, f"{host.name} invited you to a session")
    elif b.action == "refuse": s.status = "cancelled"; tell(db, s, s.host_id, "Your session wasn't approved", b.reason)
    else: stop(db, s)
    audit(db, a.handle, f"loop_session.{b.action}", f"{sid} {before} → {s.status} ({b.reason})"[:300]); commit_then_tell(db)
    return {"id": sid, "status": s.status}


# ---------------------------------------------------------------- clock (hiring_loop, every 10 minutes) and reports
def host_left(db: Session, uid: str):
    """The host's account is being erased and the session with it. Only a notice: this runs inside the erasure, which may still be undone."""
    for s in db.scalars(select(LoopSession).where(LoopSession.host_id == uid, LoopSession.status.in_(ACTIVE))):
        for p in people(db, s.id, "asked", "accepted"): db.add(M.Notice(user_id=p.user_id, kind="addon", title="A session was cancelled", body=s.title))

def tidy(db: Session) -> int:
    """A reminder in the hour before (or word that it was cancelled, when the host is gone); what nobody started or finished closes by itself a day later."""
    from .leaving import gone_for
    now, n = M.now_ms(), 0
    for s in db.scalars(select(LoopSession).where(LoopSession.status == "open", LoopSession.reminded == False, LoopSession.starts_at.between(now, now + 60 * MIN)).limit(500).with_for_update(skip_locked=True)):  # noqa: E712
        s.reminded = True; n += 1
        ps = people(db, s.id, "accepted")
        if gone_for(None, db.get(M.User, s.host_id)):      # suspended or leaving: nobody would be there
            s.status = "cancelled"
            for p in people(db, s.id, "asked", "accepted"):
                db.add(M.Notice(user_id=p.user_id, kind="addon", title="A session was cancelled", body=s.title)); db.info.setdefault("ls_out", []).append((p.user_id, "A session was cancelled", "", {"id": s.id}, s.status, "LoopSession", s.module))
            continue
        for i in (s.host_id, *(p.user_id for p in ps)):
            t = db.get(M.User, i)
            if t and allowed(db, t, s.module, s.side): tell(db, s, i, "Your session starts within an hour", "Somebody you blocked is also coming." if s.how == "in_person" and blocked_here(db, i, ps) else "")
    for s in db.scalars(select(LoopSession).where(LoopSession.status.in_(ACTIVE), LoopSession.starts_at < now - DAY).limit(500).with_for_update(skip_locked=True)):
        s.status = "done" if s.status == "live" else "cancelled"; n += 1
    commit_then_tell(db); return n

def _report_target():
    from .routes_speakup import register_target
    def info(db, i): s = db.get(LoopSession, i); return s and {"label": s.title, "userId": s.host_id, "status": s.status}
    def visible(db, u, i):
        s, p = db.get(LoopSession, i), db.get(LoopSessionPerson, (i, u.id))
        return bool(s and (s.host_id == u.id or p or (s.side == "glow" and s.status != "review")))      # also who was removed, and with the module off
    def remove(db, i):
        s = db.get(LoopSession, i, with_for_update=True)
        if s and s.status in ACTIVE: stop(db, s); commit_then_tell(db)
        return f"removed session:{i}" if s else None
    register_target("session", others_only=True, info=info, visible=visible, remove=remove)

_report_target()
