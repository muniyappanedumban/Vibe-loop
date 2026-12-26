"""Live location in a chat (owner 16 Dec 2026, "OK all"). features.liveLocation, OFF, and each person's own off switch (feature_center USER_OFF).
A person shares where they are with ONE chat they pick, for a time they pick; it ends by itself, or when they stop it. There is no way to find a person by number or name:
only the people who were in that chat when it started, and still are, can open the share from its message.

  GET  /me/live-location                        may I, how long at most, and what I am sharing now
  POST /me/live-location/stop                   stop all of mine (works with the switch OFF too)
  POST /conv/{cid}/live-location                {minutes, lat, lng}: starts; the message in the chat is the visible sign
  PUT  /live-location/{sid}                     {lat, lng}: the sharer's phone, while LoopVib is open
  GET  /live-location/{sid}                     the card
  POST /live-location/{sid}/stop

Places pass the one gate (location_gate.allowed), asked for the person whose place it is on every start, update and read: until the owner opens places, only its test accounts.
Known adults only, on both sides. Only the newest point is kept, never a trail, never logged; it is deleted when the share ends (read or sweep(), every 10 seconds from chat_due).
Staff see no place: the admin has the switch, the longest time and groups on or off. KV ns "liveloc", key "{uid}:{random}"; rows go a day after the end, and with the account."""
import secrets
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .ratelimit import write_limit
from .security import current_user
from . import models as M

NAME, NS, MOST, DAY = "liveLocation", "liveloc", 5, 86_400_000
BASE["features"].setdefault(NAME, False); META[NAME] = ("hush", "vibeloop5", "safety", [])
WAY, THERE_M = "onMyWay", 120      # "I'm on my way" with the same share: where to, about how long, and it ends on arrival (owner 16 Dec; OFF)
BASE["features"].setdefault(WAY, False); META[WAY] = ("hush", "vibeloop6", "safety", [NAME])
SEEN = "liveSeen"      # who opened it, said to the person who shares; the others are told so on the card (owner's VibeMap list, 27 Dec; OFF)
BASE["features"].setdefault(SEEN, False); META[SEEN] = ("hush", "vibeloop2", "safety", [NAME])
router = APIRouter(tags=["live-location"])


SHORT, LONG = 15, 480      # minutes: the shortest and longest choice in Settings (user_app.py)

def _why_not(db: Session, u: M.User) -> str | None:
    from .adult import is_known_adult
    from .feature_center import may
    from .location_gate import allowed
    from .realtime import feature
    if feature(db, u, NAME) is not True: return "off"
    if not may(db, u, NAME): return "mine"
    if not is_known_adult(u): return "age"
    return None if allowed(db, u) else "places"

def _need(db: Session, u: M.User):
    w = _why_not(db, u)
    if w == "age": raise HTTPException(403, "Live location is for people aged 18 or over")
    if w: raise HTTPException(404, "Not available")

def way_on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return feature(db, u, WAY) is True
def _left(v: dict) -> int | None:
    from .shop_drivers import metres
    g = v.get("goal"); return metres(v.get("lat"), v.get("lng"), g["lat"], g["lng"]) if g else None

def longest(db: Session, u: M.User) -> int:
    from .user_app import limit
    return limit(db, "limits.liveLocationMaxMin", 480, SHORT, LONG, user=u)

def _mine(db: Session, uid: str) -> list[M.KV]:
    return [r for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(f"{uid}:", autoescape=True))) if r.value.get("until", 0) > M.now_ms() and not r.value.get("end")]

def _chat_name(db: Session, u: M.User, cid: str) -> str:
    """Whom this share goes to, for the list on the map page. A locked chat keeps its name to itself: empty."""
    c = db.get(M.Conv, cid)
    if not c or (c.state or {}).get(u.id, {}).get("locked"): return ""
    if c.group: return c.title or ""
    o = next((x for x in c.members or [] if x != u.id), None); p = db.get(M.User, o) if o else None
    return p.name if p else ""

def _over(v: dict, at: int | None = None) -> dict:
    """Ended: the place and the list of people go. The times, and who opened it, stay for a day."""
    return {"conv": v.get("conv"), "from": v.get("from"), "until": v.get("until"), "end": at or M.now_ms(), **({"seen": v["seen"]} if v.get("seen") else {})}

def _end(db: Session, key: str) -> dict:
    r = kv_lock(db, NS, key)
    if not r.value.get("end"): r.value = _over(r.value)
    return r.value


@router.get("/me/live-location")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    from .user_app import setting
    rows = _mine(db, u.id)
    return {"available": _why_not(db, u) is None, "longest": longest(db, u), "groups": setting(db, "limits.liveLocationGroups", u) is True, "way": way_on(db, u), "seen": feature(db, u, SEEN) is True,
            "sharing": [{"id": r.key, "convId": r.value["conv"], "until": r.value["until"], "name": _chat_name(db, u, r.value["conv"])} for r in rows]}

@router.post("/me/live-location/stop")
def stop_all(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    rows = [r.key for r in _mine(db, u.id)]
    for k in rows: _end(db, k)
    db.commit(); return {"stopped": len(rows)}


class At(BaseModel):
    lat: float = Field(ge=-90, le=90, allow_inf_nan=False); lng: float = Field(ge=-180, le=180, allow_inf_nan=False)
class Goal(At): name: str = Field(min_length=1, max_length=80)
class Start(At): minutes: int = Field(ge=SHORT, le=LONG); goal: Goal | None = None; tell: bool = False      # goal: "I'm on my way" (onMyWay); tell: one message when I am there

@router.post("/conv/{cid}/live-location")
def start(cid: str, b: Start, u: M.User = Depends(write_limit("live_location")), db: Session = Depends(get_db)):
    from .private_chats import reading
    from .routes_chat import MsgIn, get_conv, send_into
    from .user_app import setting
    _need(db, u); c = get_conv(db, cid, u); reading(db, u, c)
    if u.id not in c.members: raise HTTPException(404, "Conversation not found")
    home = bool(((c.state or {}).get("_g") or {}).get("home"))      # the two people of a visit at home (home_services)
    if c.group and not home and setting(db, "limits.liveLocationGroups", u) is not True: raise HTTPException(403, "Live location isn't available in groups")
    if ((c.state or {}).get("_g") or {}).get("sealedAt"): raise HTTPException(409, "Live location isn't available in Sealed chats")
    if b.goal and not way_on(db, u): raise HTTPException(404, "Not available")
    if b.minutes > (m := longest(db, u)): raise HTTPException(400, f"You can share for up to {m} minutes")
    db.get(M.User, u.id, with_for_update=True)      # two taps at once: one share in a chat
    old = _mine(db, u.id)
    for r in old:
        if r.value["conv"] == c.id: _end(db, r.key)
    if sum(r.value["conv"] != c.id for r in old) >= MOST: raise HTTPException(409, f"You can share with up to {MOST} chats at once")
    now = M.now_ms(); key = f"{u.id}:{secrets.token_hex(8)}"; until = now + b.minutes * 60_000
    db.add(M.KV(ns=NS, key=key, value={"conv": c.id, "from": u.id, "to": [i for i in c.members if i != u.id], "until": until, "lat": round(b.lat, 5), "lng": round(b.lng, 5), "at": now, **({"goal": {"name": b.goal.name.strip(), "lat": round(b.goal.lat, 5), "lng": round(b.goal.lng, 5)}, "tell": b.tell} if b.goal else {})}))
    out = send_into(db, c, MsgIn(text="I'm on my way" if b.goal else "Live location"), u, ref={"liveLocation": {"id": key, "until": until}})      # one commit: no share without its message
    return {"id": key, "until": until, "message": out}


def _seen(db: Session, sid: str, u: M.User) -> tuple[dict, M.User]:
    """The share for someone who may know of it; anything else is "not found", without a reason."""
    from .adult import is_known_adult
    from .leaving import gone_for
    from .private_chats import reading
    from .routes_chat import get_conv
    from .v2common import blocked_between
    r = db.get(M.KV, (NS, sid), populate_existing=True); v = (r.value if r else None) or {}; no = HTTPException(404, "Not found")
    if not v or not (who := db.get(M.User, v["from"])): raise no
    c = get_conv(db, v["conv"], u); reading(db, u, c)
    if who.id == u.id: return v, who
    if who.id not in c.members or blocked_between(db, u.id, who.id) or gone_for(u, who) or who.suspended: raise no
    if not v.get("end") and (u.id not in (v.get("to") or []) or not is_known_adult(u)): raise no
    return v, who

def _openers(db: Session, who: M.User, v: dict) -> list[dict]:
    """For the person who shares, nobody else: who opened it and when first. Not somebody who left, or is blocked either way."""
    from .leaving import Blocked, gone_for
    seen = v.get("seen") or {}; hide = Blocked(db, who.id).among(set(seen)) if seen else set()
    people = {p.id: p for p in db.scalars(select(M.User).where(M.User.id.in_(seen)))} if seen else {}
    return [{"name": people[i].name, "at": at} for i, at in sorted(seen.items(), key=lambda x: -x[1]) if i in people and i not in hide and not people[i].suspended and not gone_for(who, people[i])]

def _note(db: Session, sid: str, uid: str) -> None:
    """The first time this person sees the place. Written once, not at every look."""
    r = kv_lock(db, NS, sid)
    if r.value and not r.value.get("end") and uid not in (r.value.get("seen") or {}): r.value = {**r.value, "seen": {**(r.value.get("seen") or {}), uid: M.now_ms()}}
    db.commit()

@router.get("/live-location/{sid}")
def look(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    v, who = _seen(db, sid, u); mine_ = who.id == u.id; tells = feature(db, who, SEEN) is True
    extra = {} if not tells else {"seen": _openers(db, who, v)} if mine_ else {"tells": True}
    if v.get("end") or v["until"] <= M.now_ms(): return {"id": sid, "live": False, "mine": mine_, "until": v.get("end") or v["until"], **(extra if mine_ else {})}
    if _why_not(db, who) is not None: raise HTTPException(404, "Not found")      # the switch, their own switch or the gate closed since
    from .map_shapes import map_tiles
    if tells and not mine_ and u.id not in (v.get("seen") or {}): _note(db, sid, u.id)
    return {"id": sid, "live": True, **extra, "mine": mine_, "name": who.name, "until": v["until"], "at": v["at"], "lat": v["lat"], "lng": v["lng"], "map": map_tiles(db), **({"goal": v["goal"], "metres": _left(v), "tell": bool(v.get("tell"))} if v.get("goal") else {})}

@router.put("/live-location/{sid}")
def move(sid: str, b: At, u: M.User = Depends(write_limit("live_location_move")), db: Session = Depends(get_db)):
    if not sid.startswith(f"{u.id}:") or not db.get(M.KV, (NS, sid)): raise HTTPException(404, "Not found")
    r = kv_lock(db, NS, sid); v = r.value; closed = _why_not(db, u) is not None
    if v.get("end") or v["until"] <= M.now_ms() or closed:
        if not v.get("end"): r.value = _over(v, None if closed else v["until"])
        db.commit(); return {"live": False}
    r.value = {**v, "lat": round(b.lat, 5), "lng": round(b.lng, 5), "at": M.now_ms()}
    if (n := _left(r.value)) is not None and n <= THERE_M:      # there: the place goes first, then the one message
        say = r.value.get("tell") and r.value["conv"]; r.value = _over(r.value); db.commit()
        if say: _there(db, u, say)
        return {"live": False, "there": True}
    db.commit()
    return {"live": True, "until": v["until"]}

def _there(db: Session, u: M.User, cid: str) -> None:
    from .routes_chat import MsgIn, get_conv, send_into
    try: send_into(db, get_conv(db, cid, u), MsgIn(text="I have arrived"), u)
    except HTTPException: db.rollback()      # they left the chat or were blocked since: nothing is sent

@router.post("/live-location/{sid}/stop")
def stop(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The sharer, always: also with the switch OFF."""
    if not sid.startswith(f"{u.id}:") or not db.get(M.KV, (NS, sid)): raise HTTPException(404, "Not found")
    _end(db, sid); db.commit(); return {"live": False}


def sweep(db: Session) -> int:
    """Over: the place goes. A day later the row does."""
    now = M.now_ms(); n = 0
    for k in [r.key for r in db.scalars(select(M.KV).where(M.KV.ns == NS)) if (r.value.get("end") or r.value.get("until", 0)) <= (now - DAY if r.value.get("end") else now)]:
        r = kv_lock(db, NS, k)
        if not r.value or (r.value.get("end") or now) <= now - DAY: db.delete(r)
        elif not r.value.get("end"): r.value = _over(r.value, r.value["until"]); n += 1
    db.commit(); return n
