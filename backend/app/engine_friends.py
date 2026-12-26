"""Friends engines of the social engines page (owner 26 Dec 2026, social_engines.py), each behind its own switch, all OFF:
  friendOrbit   GET  /me/friend-orbit          my friends and how close we are (0 to 1), from how much we write to each other
  dailyMoment   GET  /moment                   today's surprise minute, my photo and my friends' photos (after I posted, unless the admin says any time)
                POST /moment {mediaUrl}        DELETE /moment
  weekRecap     GET  /me/week-recap            four cards about my own week
  vibeDeck      GET  /deck                     people who joined the deck too and like the same things (adults only, both ways)
                POST /deck/in {on}             join or leave: only people who joined are ever shown
                POST /deck/{uid} {hi}          say hi or pass. The other one learns of it only when both said hi
friendMapAreas is in routes_orbit.py, loopCode is drawn and read on the phone (friend_codes.py), avatarMoods is in avatar_maker.py, audioRoomPlus in group_stage.py.
Nothing here counts or names a chat that is locked with a PIN. A moment's photo stays a private file: friends get a link that ends."""
import datetime as dt, math
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .ratelimit import write_limit
from .security import current_user

router = APIRouter(tags=["friends"])
DAY, HOUR, IST = 86_400_000, 3_600_000, 330 * 60_000


def need(db: Session, u: M.User, key: str):
    from .realtime import feature
    if not feature(db, u, key): raise HTTPException(404, "Not available")


def number(db: Session, u: M.User, name: str, otherwise: int) -> int:
    from .user_app import setting
    v = setting(db, "defaults.social." + name, u); return v if isinstance(v, int) and not isinstance(v, bool) else otherwise


def choice(db: Session, u: M.User, name: str) -> str:
    from .user_app import setting
    return str(setting(db, "defaults.social." + name, u) or "")


# ---------- how close: orbit and recap ----------
def open_chats(db: Session, uid: str) -> dict[str, str]:
    """{chat: the other one}: my chats of two, the newest 300, without those I locked."""
    rows = db.execute(select(M.Conv.id, M.Conv.members, M.Conv.state).where(M.has_member(M.Conv.members, uid),
                                                                          M.Conv.group == False).order_by(M.Conv.id.desc()).limit(300)).all()  # noqa: E712
    out = {}
    for cid, members, state in rows:
        two = [x for x in dict.fromkeys(members or []) if x != uid]
        if len(two) == 1 and not str(cid).startswith("cvs_") and not ((state or {}).get(uid) or {}).get("locked"): out[cid] = two[0]
    return out


def talked(db: Session, uid: str, chats: dict[str, str], since: int, now: int) -> dict[str, tuple[int, int, int]]:
    """{friend: (mine, theirs, last)} since then. Only counts and times: no words are read."""
    if not chats: return {}
    C = M.ChatMsg; out: dict[str, list[int]] = {}
    for cid, me, n, last in db.execute(select(C.conv_id, (C.sender == uid).label("is_mine"), func.count(), func.max(C.at)).where(C.conv_id.in_(chats), C.at >= since, C.at <= now, C.kind != "system", C.deleted == False,  # noqa: E712
                                                                                                         or_(C.send_at.is_(None), C.send_at <= now)).group_by(C.conv_id, "is_mine")):
        x = out.setdefault(chats[cid], [0, 0, 0]); x[0 if me else 1] += n; x[2] = max(x[2], last or 0)
    return {k: tuple(v) for k, v in out.items()}


def closeness(mine: int, theirs: int, last: int, now: int, drift: int) -> float:
    """0 to 1. Both have to write; every quiet week takes `drift` per cent away."""
    if not mine or not theirs: return 0.04
    near = 1 - math.exp(-(2 * min(mine, theirs) + 0.25 * abs(mine - theirs)) / 60)
    return round(max(0.04, near * (1 - min(100, max(0, drift)) / 100) ** (max(0, now - last) / (7 * DAY))), 3)


def people(db: Session, u: M.User, ids) -> dict[str, dict]:
    from .leaving import gone_for
    from .v2common import user_json
    return {p.id: {k: v for k, v in user_json(p).items() if k in ("id", "name", "handle", "hue", "avatar")} for p in db.scalars(select(M.User).where(M.User.id.in_(list(ids) or [""]))) if not gone_for(u, p)}


@router.get("/me/friend-orbit")
def orbit(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .v2common import friends_of
    need(db, u, "friendOrbit"); now = M.now_ms(); drift = number(db, u, "ringDrift", 30); fr = friends_of(db, u.id)
    said = talked(db, u.id, {c: x for c, x in open_chats(db, u.id).items() if x in set(fr)}, now - 30 * DAY, now)
    near = {i: closeness(*said.get(i, (0, 0, 0)), now, drift) for i in fr}
    top = sorted(fr, key=lambda i: (-near[i], i))[:24]; named = people(db, u, top)
    return {"friends": [{**named[i], "near": near[i], "quiet": int((now - said[i][2]) // DAY) if i in said else None} for i in top if i in named][:12], "all": len(fr)}


VIBES = (("early", 4, 9), ("day", 9, 17), ("evening", 17, 22))


@router.get("/me/week-recap")
def recap(tz: int = Query(330, ge=-720, le=840), days_too: bool = Query(False, alias="days"), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """My last seven days, for my eyes only: what I made, whom I wrote with most, the minutes of our calls, and when I am here most."""
    from .v2common import friends_of
    from .vibe_pulse import making
    need(db, u, "weekRecap"); now = M.now_ms(); since = now - 7 * DAY; made = making(db, u.id, since, now); fr = set(friends_of(db, u.id))
    chats = {c: x for c, x in open_chats(db, u.id).items() if x in fr}; said = talked(db, u.id, chats, since, now)
    order = sorted((i for i in said if said[i][0] and said[i][1]), key=lambda i: (-min(said[i][:2]), i))[:6]; named = people(db, u, order); top = [i for i in order if i in named][:3]
    first = min(said[top[0]][:2]) if top else 1
    K = M.Call; ms = db.scalar(select(func.sum(K.ended_at - K.answered_at)).where(K.answered_at.is_not(None), K.ended_at > K.answered_at, K.started_at >= since, or_((K.caller_id == u.id) & K.callee_id.in_(fr or {""}), (K.callee_id == u.id) & K.caller_id.in_(fr or {""})))) or 0
    C = M.ChatMsg; slot = func.floor((C.at + tz * 60_000) / HOUR).label("hour_slot")      # grouped by its name: Postgres takes a repeated value for another expression
    hours: dict[int, int] = {int(h): n for h, n in db.execute(select(slot, func.count()).where(C.sender == u.id, C.conv_id.in_(chats or {""}), C.at >= since, C.at <= now, C.deleted == False).group_by("hour_slot"))}  # noqa: E712
    P = M.Post; slot = func.floor((P.at + tz * 60_000) / HOUR).label("hour_slot")
    for h, n in db.execute(select(slot, func.count()).where(P.author_id == u.id, P.at >= since, P.at <= now).group_by("hour_slot")): hours[int(h)] = hours.get(int(h), 0) + 3 * n
    parts, days = {}, {}; last = (now + tz * 60_000) // DAY
    for h, n in hours.items():
        k = next((v for v, a, b in VIBES if a <= h % 24 < b), "night"); parts[k] = parts.get(k, 0) + n; d = (h // 24 + 3) % 7; days[d] = days.get(d, 0) + n      # 1 Jan 1970 was a Thursday; 0 = Monday
    return {"made": made["drops"] + made["blinks"], "people": [{**named[i], "part": round(min(said[i][:2]) / first, 2)} for i in top], "minutes": int(round(ms / 60_000)),
            "messages": sum(x[0] for x in said.values()), "vibe": max(parts, key=lambda k: (parts[k], k)) if parts else None, "peak": max(days, key=lambda k: (days[k], -k)) if days else None,
            **({"week": [{"d": int((x + 3) % 7), "n": sum(hours.get(int(x * 24 + h), 0) for h in range(24))} for x in range(last - 6, last + 1)]} if days_too else {})}      # weekAura: each day, today last


# ---------- daily moment ----------
MOMENT = "moment"      # a row for each: "<who>:<day>"


def moment_at(db: Session, day: str) -> int:
    """The surprise minute of a day, the same for everybody, between the admin's two hours (Indian time). Nobody can work it out before it comes."""
    from .hmac_keys import mac
    a, b = number(db, None, "momentFrom", 9), number(db, None, "momentTo", 21); b = max(a + 1, b)
    start = int(dt.datetime.fromisoformat(day).replace(tzinfo=dt.timezone.utc).timestamp() * 1000) - IST
    return start + a * HOUR + int(mac("dailymoment", day.encode(), 12), 16) % ((b - a) * 60) * 60_000


def day_of(ms: int, more: int = 0) -> str: return (dt.datetime.fromtimestamp((ms + IST) / 1000, dt.timezone.utc) + dt.timedelta(days=more)).date().isoformat()


def running(db: Session, now: int) -> tuple[str, int]:
    """(day, when) of the last moment that has come: today's, or yesterday's until then."""
    d = day_of(now); at = moment_at(db, d)
    return (d, at) if at <= now else (day_of(now, -1), moment_at(db, day_of(now, -1)))


def _photo(db: Session, url: str | None) -> M.MediaFile | None: return db.get(M.MediaFile, (url or "").split("/")[-1].split(".")[0])


def _drop(db: Session, row: M.KV) -> list[str]:
    """The row and, unless it is used somewhere else, its photo. Returns the files to erase after the commit."""
    url = (row.value or {}).get("url") or ""; f = _photo(db, url); db.delete(row)
    if f is None or f.public or db.scalar(select(M.MediaGrant.media_id).where(M.MediaGrant.media_id == f.id).limit(1)): return []
    db.delete(f); return [url.split("/")[-1]]


def _erase(db: Session, names: list[str]):
    if names:
        from . import storage; storage.erase(names, db)


@router.get("/moment")
def moment(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_media import signed_attachment
    from .v2common import friends_of
    need(db, u, "dailyMoment"); now = M.now_ms(); day, at = running(db, now); fr = friends_of(db, u.id)
    mine = db.get(M.KV, (MOMENT, f"{u.id}:{day}")); see = choice(db, u, "momentSee") or "After you post"; open_ = mine is not None or see == "Any time"
    rows = {r.key.rsplit(":", 1)[0]: r.value or {} for r in db.scalars(select(M.KV).where(M.KV.ns == MOMENT, M.KV.key.in_([f"{i}:{day}" for i in fr] or [""])))}
    order = sorted(rows, key=lambda i: -int(rows[i].get("at") or 0))[:60]; named = people(db, u, order)
    ok = set(db.scalars(select(M.MediaFile.id).where(M.MediaFile.id.in_([rows[i].get("url", "").split("/")[-1].split(".")[0] for i in order] or [""]), M.MediaFile.scan_status == "clean")))
    link = lambda v: (signed_attachment({"url": v["url"]}) or {}).get("url")
    out = [{"person": named[i], "id": f"{i}:{day}", "at": rows[i].get("at"), "late": bool(rows[i].get("late")), "url": link(rows[i]) if open_ else None} for i in order if i in named and rows[i].get("url", "").split("/")[-1].split(".")[0] in ok]
    return {"day": day, "at": at, "sec": number(db, u, "momentSec", 120), "now": now, "open": open_, "mine": {"url": link(mine.value), "at": mine.value.get("at"), "late": bool(mine.value.get("late"))} if mine else None, "friends": out,
            "next": [t for t in (moment_at(db, day_of(now, k)) for k in range(0, 4)) if t > now][:3]}      # the phone rings by itself: nothing is sent to anybody


class MomentIn(BaseModel): mediaUrl: str = Field(max_length=120, pattern=r"^/media/[\w.-]+$")


@router.post("/moment")
def post_moment(b: MomentIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .kvutil import insert_once
    from .v2common import publishing_open
    need(db, u, "dailyMoment"); publishing_open(db); now = M.now_ms(); day, at = running(db, now); f = _photo(db, b.mediaUrl)
    if f is None or f.owner_id != u.id or f.kind != "image" or f.scan_status == "blocked": raise HTTPException(400, "Take a photo for the moment")
    late = now > at + number(db, u, "momentSec", 120) * 1000 + 5000      # five seconds for the upload
    if not insert_once(db, M.KV, ns=MOMENT, key=f"{u.id}:{day}", value={"url": b.mediaUrl, "at": now, "late": late}): raise HTTPException(409, "You posted already. Delete it to take another one.")
    db.commit(); return moment(u, db)


@router.delete("/moment")
def drop_moment(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always allowed, also when it is switched off."""
    day, _ = running(db, M.now_ms()); row = db.get(M.KV, (MOMENT, f"{u.id}:{day}"), with_for_update=True); names = _drop(db, row) if row else []
    db.commit(); _erase(db, names); return {"ok": True}


def sweep(db: Session) -> int:
    """Hourly: moments of the day before yesterday go, with their photos."""
    old = day_of(M.now_ms(), -1); n = 0
    while rows := db.scalars(select(M.KV).where(M.KV.ns == MOMENT, func.right(M.KV.key, 10) < old).limit(500).with_for_update(skip_locked=True)).all():
        names = [x for r in rows for x in _drop(db, r)]; db.commit(); _erase(db, names); n += len(rows)
    db.commit(); return n


def _report_target():
    from .routes_speakup import register_target
    row = lambda db, i: db.get(M.KV, (MOMENT, i))
    def info(db, i): r = row(db, i); return r and {"label": "Daily moment photo", "userId": i.rsplit(":", 1)[0], "mediaUrl": (r.value or {}).get("url")}
    def visible(db, u, i):
        from .v2common import are_friends
        who = i.rsplit(":", 1)[0]; return bool(row(db, i) and who != u.id and are_friends(db, u.id, who))
    def remove(db, i):
        r = row(db, i)
        if r is None: return None
        names = _drop(db, r); db.commit(); _erase(db, names); return f"removed moment:{i}"
    register_target("moment", others_only=True, info=info, visible=visible, remove=remove, keep=True)


_report_target()

# ---------- vibe deck ----------
IN, SAID, AGAIN = "deckin", "deck", 90 * DAY      # "<who>" · "<who>:<whom>" {hi, at}
ADULTS = "The deck is for people of 18 and over"


def _adults(u: M.User):
    from .adult import need_adult
    need_adult(u, ADULTS)


def _likes(db: Session, ids, only=None):
    from .interests import UserInterest as I
    q = select(I.user_id, I.interest_id).where(I.module == "glow", I.user_id.in_(list(ids) or [""]), or_(I.until.is_(None), I.until > M.now_ms()))
    return db.execute(q if only is None else q.where(I.interest_id.in_(list(only) or [""]))).all()


def match(same: int, a: int, b: int) -> int: return min(100, round(100 * same / max(3, min(a, b))))


@router.get("/deck")
def deck(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .adult import is_known_adult
    from .interests import UserInterest as I, mine, name
    from .ratelimit import _deny, limiter
    from .v2common import friends_of
    from .vibe_constellation import visible_people
    need(db, u, "vibeDeck"); _adults(u); low = number(db, u, "deckMin", 60)
    if db.get(M.KV, (IN, u.id)) is None: return {"in": False, "cards": [], "low": low}
    if retry := limiter.hit(f"deck-see:{u.id}", 60, 600): _deny(retry)
    likes = {i.id: name(i) for _x, i in mine(db, u, "glow")}; now = M.now_ms()
    if not likes: return {"in": True, "cards": [], "low": low, "pick": True}      # the interests come first
    seen = {k.split(":", 1)[1] for k, v in db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == SAID, M.KV.key.like(f"{u.id}:%"))) if now - int((v or {}).get("at") or 0) < AGAIN}
    n = func.count(); ids = [i for i, _n in db.execute(select(I.user_id, n).where(I.module == "glow", I.interest_id.in_(likes), I.user_id != u.id, or_(I.until.is_(None), I.until > now), I.user_id.in_(select(M.KV.key).where(M.KV.ns == IN)),
                                                                                     I.user_id.not_in((seen | set(friends_of(db, u.id))) or {""})).group_by(I.user_id).order_by(n.desc(), I.user_id).limit(200))]
    named = visible_people(db, u, ids, "vibeDeck"); rows = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_(list(named) or [""])))}
    has: dict[str, list[str]] = {}
    for i, k in _likes(db, named): has.setdefault(i, []).append(k)
    cards = []
    for i in named:
        if not is_known_adult(rows.get(i)): continue
        same = [k for k in has.get(i, []) if k in likes]; m = match(len(same), len(likes), len(has.get(i, [])))
        if m >= low: cards.append({"person": named[i], "match": m, "same": [likes[k] for k in same][:3], "line": (rows[i].bio or "").strip().split("\n")[0][:80]})
    return {"in": True, "cards": sorted(cards, key=lambda c: (-c["match"], c["person"]["id"]))[:20], "low": low}


class InIn(BaseModel): on: bool


@router.post("/deck/in")
def deck_in(b: InIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Leaving is always allowed and takes every "hi" back that wasn't answered."""
    from .kvutil import kv_put
    if b.on: need(db, u, "vibeDeck"); _adults(u); kv_put(db, IN, u.id, {"at": M.now_ms()})
    else:
        db.execute(delete(M.KV).where(M.KV.ns == IN, M.KV.key == u.id)); db.execute(delete(M.KV).where(M.KV.ns == SAID, M.KV.key.like(f"{u.id}:%")))
    db.commit(); return {"in": b.on}


class HiIn(BaseModel): hi: bool


@router.post("/deck/{uid}")
def say(uid: str, b: HiIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .adult import is_known_adult
    from .kvutil import kv_put
    from .ratelimit import _deny, limiter
    from .v2common import chat_notice
    from .vibe_constellation import visible_people
    need(db, u, "vibeDeck"); _adults(u)
    if retry := limiter.hit(f"deck:{u.id}", max(1, number(db, u, "deckDaily", 50)), 86_400): _deny(retry)
    for i in sorted((u.id, uid)): db.get(M.User, i, with_for_update=True)      # both at once: exactly one of the two clicks
    them = db.get(M.User, uid)
    if uid == u.id or {u.id, uid} - set(db.scalars(select(M.KV.key).where(M.KV.ns == IN, M.KV.key.in_([u.id, uid])))) or uid not in visible_people(db, u, [uid], "vibeDeck") or not is_known_adult(them): raise HTTPException(404, "This card is gone")
    was, back = db.get(M.KV, (SAID, f"{u.id}:{uid}")), db.get(M.KV, (SAID, f"{uid}:{u.id}")); now = M.now_ms()
    clicked = b.hi and bool((back.value or {}).get("hi") if back else False) and now - int(back.value.get("at") or 0) < AGAIN; new = clicked and not (was and (was.value or {}).get("hi"))
    kv_put(db, SAID, f"{u.id}:{uid}", {"hi": b.hi, "at": now})
    if new:
        for a, c in ((u, them), (them, u)): chat_notice(db, a.id, "friend", f"You and {c.name} both said hi", "It clicked on the Vibe deck. Say something!", "CreatorProfile", {"id": c.id})
    db.commit(); return {"ok": True, "clicked": clicked}
