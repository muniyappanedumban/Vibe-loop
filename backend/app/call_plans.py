"""Planned calls in a chat or group (owner 13 Dec; features.callSchedule, OFF, needs calls). One call engine: this plans, reminds and shows a card;
joining is the ordinary 1:1 or group call started from the card.

  POST   /conv/{cid}/call-plans {media: audio|video, startsAt, title?, remindMin: 0|5|10|15|30|60, repeat?: none|weekly}  -> the chat message that carries the card
  GET    /conv/{cid}/call-plans                 the calls still to come in this chat
  GET    /me/planned-calls                      the calls still to come in all my chats, soonest first (the Calls page asks when its Planned list is opened)
  DELETE /call-plans/{mid}                       the person who planned it takes it back (the card says "cancelled")
  GET/PUT /me/call-plans {on}                    a person's own switch: off = they get no reminders and can't plan

The plan lives in the chat message itself (ref {type: "callPlan", ...}), so it is read, exported, faded and erased with the chat and needs no table.
Only the timers (reminder, start, end of the join hour) are rows of their own: KV "callplan_due", key "<time>:<message id>", removed when they fire. A plan made in a
chat follows that chat's rules at the time of the call: nothing here lets anybody ring a person who could not be rung otherwise."""
import logging
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .ratelimit import write_limit
from .security import current_user

BASE["features"].setdefault("callSchedule", False); META["callSchedule"] = ("hush", "vibeloop10", "normal", ["calls"])
BASE["features"].setdefault("callSimpleBar", False); META["callSimpleBar"] = ("hush", "vibeloop10", "normal", ["calls"])   # app only: a call shows Mute, Camera, Speaker, More, End; the rest sits under More
router = APIRouter(tags=["calls"]); log = logging.getLogger("vibeloop")
NS, MIN, DAY = "callplan_due", 60_000, 86_400_000
MOST_AHEAD, MOST_PER_CHAT, OPEN_FOR = 90 * DAY, 5, 60 * MIN      # a card's Join works from 5 min before until an hour after


def _on(db: Session, u: M.User):
    from .realtime import feature
    if feature(db, u, "calls") is False or feature(db, u, "callSchedule") is not True: raise HTTPException(404, "Not found")

def wants(u: M.User) -> bool: return ((u.settings or {}).get("hush") or {}).get("callPlans") is not False

def _key(at: int, mid: str) -> str: return f"{at:013d}:{mid}"

def _waiting(db: Session, cid: str, now: int) -> list[M.ChatMsg]:
    ids = {r.key.split(":", 1)[1] for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["conv"].as_string() == cid))}
    rows = db.scalars(select(M.ChatMsg).where(M.ChatMsg.id.in_(ids), M.ChatMsg.deleted == False)).all() if ids else []      # noqa: E712
    return sorted((m for m in rows if (m.ref or {}).get("type") == "callPlan" and m.ref.get("status") == "planned" and m.ref["startsAt"] + OPEN_FOR > now), key=lambda m: m.ref["startsAt"])

def _timers(db: Session, c: M.Conv, m: M.ChatMsg, now: int):
    start, remind = m.ref["startsAt"], m.ref["remindMin"]
    for at, what in ((start - remind * MIN, "remind"), (start, "start")):
        if what == "start" or (remind and at > now): db.add(M.KV(ns=NS, key=_key(at, m.id), value={"conv": c.id, "what": what}))

def _next_week(db: Session, c: M.Conv, by: M.User, m: M.ChatMsg, now: int) -> M.ChatMsg | None:
    """A weekly call whose hour is over: a new card for the same day and time next week, from the person who planned it, while they may still write there.
    Cancelling the card that is waiting ends them all. A server that was down for weeks makes one card, not one for each week."""
    from .routes_chat import announce, check_can_send, fade_at
    if not wants(by): return None
    try: check_can_send(db, c, by)
    except HTTPException: return None
    at = m.ref["startsAt"]
    while at <= now: at += 7 * DAY
    n = M.ChatMsg(conv_id=c.id, sender=by.id, kind="text", text=m.text, at=now, expires_at=fade_at(c, now, None, db, by), ref={**m.ref, "startsAt": at})
    db.add(n); db.flush(); _timers(db, c, n, now); announce(db, c, by, n); return n

def plan_json(m: M.ChatMsg, now: int) -> dict:
    r = m.ref; return {"id": m.id, "convId": m.conv_id, "by": m.sender, "media": r["media"], "title": r.get("title", ""), "repeat": r.get("repeat", "none"), "startsAt": r["startsAt"], "remindMin": r.get("remindMin", 0),
                       "status": r["status"], "joinOpen": r["status"] == "planned" and r["startsAt"] - 5 * MIN <= now < r["startsAt"] + OPEN_FOR}


class PlanIn(BaseModel):
    media: Literal["audio", "video"] = "audio"; startsAt: int = Field(gt=0); title: str = Field(default="", max_length=80); remindMin: Literal[0, 5, 10, 15, 30, 60] = 10; repeat: Literal["none", "weekly"] = "none"

@router.post("/conv/{cid}/call-plans")
def make(cid: str, b: PlanIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    from . import group_tools
    from .routes_chat import announce, check_can_send, fade_at, get_conv, msg_json, publish_msg
    from .routes_trust import check_message
    _on(db, u); c = get_conv(db, cid, u); now = M.now_ms()
    if not wants(u): raise HTTPException(403, "Planned calls are off in your settings")
    title = " ".join(b.title.split()); said = "Planned a video call" if b.media == "video" else "Planned a voice call"
    # the card is a chat message, so it passes every gate a chat message passes (routes_chat.send_into): the chat's own rules (closed, admins-only,
    # slow mode, blocks, requests, links), the account's standing and the keyword filters on its words, and a group's mute, restriction and filter
    check_can_send(db, c, u); check_message(db, u, c, f"{said} {title}".strip()); group_tools.check_send(db, c, u, title or said, False)
    if not now + MIN <= b.startsAt <= now + MOST_AHEAD: raise HTTPException(400, "Choose a time from one minute to 90 days from now")
    if len(_waiting(db, c.id, now)) >= MOST_PER_CHAT: raise HTTPException(409, f"This chat already has {MOST_PER_CHAT} planned calls")
    m = M.ChatMsg(conv_id=c.id, sender=u.id, kind="text", text=said, at=now, expires_at=fade_at(c, now, None, db, u),
                  ref={"type": "callPlan", "media": b.media, "startsAt": b.startsAt, "title": title, "remindMin": b.remindMin, "status": "planned", **({"repeat": "weekly"} if b.repeat == "weekly" else {})})
    db.add(m); db.flush()
    _timers(db, c, m, now)
    announce(db, c, u, m); db.commit(); publish_msg(db, c, m)
    return msg_json(db, m, u)

@router.get("/conv/{cid}/call-plans")
def listed(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_chat import get_conv
    _on(db, u); c = get_conv(db, cid, u); now = M.now_ms()
    return {"items": [plan_json(m, now) for m in _waiting(db, c.id, now)], "most": MOST_PER_CHAT, "mine": wants(u)}

@router.get("/me/planned-calls")
def mine_all(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_chat import mine as in_chat, my_convs
    _on(db, u); now = M.now_ms()
    keys = db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == NS, M.KV.value["conv"].as_string().in_(select(M.Conv.id).where(in_chat(db, u)))).order_by(M.KV.key).limit(200)).all()
    open_ = {c.id for c in my_convs(db, u, db.scalars(select(M.Conv).where(M.Conv.id.in_({v["conv"] for _, v in keys}))).all())} if keys else set()      # a decoy session sees no locked chat
    rows = db.scalars(select(M.ChatMsg).where(M.ChatMsg.id.in_({k.split(":", 1)[1] for k, v in keys if v["conv"] in open_}), M.ChatMsg.deleted == False)).all() if open_ else []      # noqa: E712
    return {"items": sorted((plan_json(m, now) for m in rows if (m.ref or {}).get("type") == "callPlan" and m.ref.get("status") == "planned" and m.ref["startsAt"] + OPEN_FOR > now), key=lambda p: p["startsAt"])[:50]}

@router.delete("/call-plans/{mid}")
def cancel(mid: str, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    from .routes_chat import get_conv, publish_msg
    _on(db, u); m = db.get(M.ChatMsg, mid)
    if not m or m.deleted or (m.ref or {}).get("type") != "callPlan": raise HTTPException(404, "Not found")
    c = get_conv(db, m.conv_id, u)
    if m.sender != u.id: raise HTTPException(403, "Only the person who planned the call can cancel it")
    if m.ref["status"] == "planned":
        m.ref = {**m.ref, "status": "cancelled"}; flag_modified(m, "ref")
        for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like(f"%:{m.id}"))): db.delete(r)
        db.commit(); publish_msg(db, c, m, "message.updated")
    return {"ok": True, "status": m.ref["status"]}


class OnIn(BaseModel): on: bool

@router.get("/me/call-plans")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)): _on(db, u); return {"on": wants(u)}

@router.put("/me/call-plans")
def set_mine(b: OnIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .private_account import fresh_settings; _on(db, u); fresh_settings(db, u)
    s = dict(u.settings or {}); s["hush"] = {**(s.get("hush") or {}), "callPlans": b.on}; u.settings = s; flag_modified(u, "settings"); db.commit(); return {"on": b.on}


def run(db: Session, now: int | None = None, limit: int = 200) -> int:
    """The timers whose time has come: a notice for each member who is still in the chat, wants reminders and has not muted it. Nothing is sent while the
    switch is off, after the plan was cancelled or its message deleted or faded; a timer more than an hour late is dropped unsent (the server was down)."""
    from .conv_members import is_member
    from .realtime import feature
    from .routes_chat import is_muted, my_state
    from .v2common import blocked_between, chat_notice
    now = now or M.now_ms(); sent = 0; fresh = []
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key < f"{now + 1:013d}").order_by(M.KV.key).limit(limit).with_for_update(skip_locked=True)).all():
        at, mid = r.key.split(":", 1); m = db.get(M.ChatMsg, mid); what = (r.value or {}).get("what"); db.delete(r)
        if not m or m.deleted or (m.ref or {}).get("status") != "planned" or (m.expires_at and m.expires_at <= now) or (what != "end" and now - int(at) > OPEN_FOR): continue
        c = db.get(M.Conv, m.conv_id); by = db.get(M.User, m.sender)
        if not c or not by or by.suspended or not is_member(db, c, by): continue      # the planner left, was removed or suspended since: nobody is told
        if feature(db, by, "callSchedule") is not True or feature(db, by, "calls") is False: continue
        if not c.group and any(blocked_between(db, by.id, t) for t in c.members if t != by.id): continue      # a block made after the plan: the call can't happen, nobody is reminded
        if what == "end" and m.ref.get("repeat") == "weekly" and (n := _next_week(db, c, by, m, now)): fresh.append((c, n))
        if what == "end": continue                                   # only kept the plan on the chat's list while its Join was open
        if what == "start": db.add(M.KV(ns=NS, key=_key(m.ref["startsAt"] + OPEN_FOR, m.id), value={"conv": c.id, "what": "end"}))
        kind = "Video call" if m.ref["media"] == "video" else "Voice call"; name = m.ref.get("title") or (c.title if c.group else "")
        title = f"{kind} starts now" if what == "start" else f"{kind} in {m.ref.get('remindMin', 0)} minutes"
        for uid in c.members:
            t = db.get(M.User, uid)
            if not t or t.suspended or not wants(t) or not is_member(db, c, t) or is_muted(my_state(c, uid)): continue
            if feature(db, t, "callSchedule") is not True or feature(db, t, "calls") is False: continue      # switched off for this person (admin's per-person OFF holds)
            if uid != by.id and blocked_between(db, by.id, uid): continue                                 # a block made after the plan stops the reminders
            chat_notice(db, uid, "call", title, name, "ChatRoom", {"id": c.id, "callPlan": m.id}); sent += 1
    db.commit()
    from .routes_chat import publish_msg
    for c, n in fresh: publish_msg(db, c, n)
    return sent

def loop(stop, every_sec: int = 20):
    from .db import SessionLocal
    while not stop.wait(every_sec):
        db = SessionLocal()
        try: run(db)
        except Exception: log.exception("planned calls failed"); db.rollback()
        finally: db.close()


# ---------------- call smoothness numbers (features.callStats, OFF) ----------------
# The app counts, on the phone, how long a 1:1 call took to connect after it was answered and how many received video frames were dropped, and sends
# that once when the call ends. Kept: daily totals per platform and kind of call (KV "callstats", key "day:<yyyymmdd>:<platform>:<media>").
# Not kept: who, which call, or with whom. Only a person who was in that call, within ten minutes of its end, can add to the totals.
BASE["features"].setdefault("callStats", False); META["callStats"] = ("hush", "vibeloop10", "normal", ["calls"])
SNS = "callstats"; JOIN_STEPS = (1000, 2000, 4000, 8000)      # buckets: under 1 s, 2 s, 4 s, 8 s, and slower

class StatsIn(BaseModel):
    joinMs: int = Field(ge=0, le=120_000); framesDecoded: int = Field(default=0, ge=0, le=10_000_000); framesDropped: int = Field(default=0, ge=0, le=10_000_000)
    rttMs: int | None = Field(default=None, ge=0, le=10_000); media: Literal["audio", "video"]; platform: Literal["ios", "android", "web"]

def _day(ms: int) -> str:
    import time
    return time.strftime("%Y%m%d", time.gmtime(ms / 1000 + 19_800))      # the day in India

@router.post("/calls/{call_id}/stats")
def add_stats(call_id: str, b: StatsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    from .ratelimit import limiter
    from .realtime import feature
    if feature(db, u, "calls") is False or feature(db, u, "callStats") is not True: raise HTTPException(404, "Not found")
    c = db.get(M.Call, call_id); now = M.now_ms()
    if not c or u.id not in (c.caller_id, c.callee_id) or not c.answered_at or (c.ended_at and now - c.ended_at > 10 * MIN): raise HTTPException(404, "Not found")
    if limiter.hit(f"callstats:{u.id}:{call_id}", 1, 3600): return {"ok": True}      # once a call for each person; a repeat changes nothing
    row = kv_lock(db, SNS, f"day:{_day(now)}:{b.platform}:{b.media}", {}); v = dict(row.value or {})
    step = next((i for i, s in enumerate(JOIN_STEPS) if b.joinMs < s), len(JOIN_STEPS)); steps = list(v.get("join") or [0] * (len(JOIN_STEPS) + 1)); steps[step] += 1
    v.update(n=v.get("n", 0) + 1, joinSum=v.get("joinSum", 0) + b.joinMs, join=steps, decoded=v.get("decoded", 0) + b.framesDecoded, dropped=v.get("dropped", 0) + min(b.framesDropped, b.framesDecoded + b.framesDropped),
             rttSum=v.get("rttSum", 0) + (b.rttMs or 0), rttN=v.get("rttN", 0) + (b.rttMs is not None))
    row.value = v; db.commit(); return {"ok": True}

@router.get("/admin/calls/stats")
def admin_stats(days: int = 7, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    """Daily totals, newest first. avgJoinMs and droppedPct are worked out from the totals; a day with no calls is not listed."""
    days = max(1, min(90, days)); first = _day(M.now_ms() - (days - 1) * DAY); out = []
    for r in db.scalars(select(M.KV).where(M.KV.ns == SNS, M.KV.key >= f"day:{first}", M.KV.key.like("day:%")).order_by(M.KV.key.desc())):
        _, day, platform, media = r.key.split(":"); v = r.value or {}; n = v.get("n", 0); frames = v.get("decoded", 0) + v.get("dropped", 0)
        out.append({"day": day, "platform": platform, "media": media, "calls": n, "avgJoinMs": round(v.get("joinSum", 0) / n) if n else None, "join": dict(zip(("under1s", "under2s", "under4s", "under8s", "slower"), v.get("join") or [])),
                    "droppedPct": round(100 * v.get("dropped", 0) / frames, 2) if frames else None, "avgRttMs": round(v["rttSum"] / v["rttN"]) if v.get("rttN") else None})
    from .config_resolver import resolve
    return {"on": resolve(db, None)["features"].get("callStats") is True, "days": days, "items": out}
