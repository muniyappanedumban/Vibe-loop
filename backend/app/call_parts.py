"""Parts of a 1:1 call the owner approved on 15 Dec (preview screens 1-8, 28-30, 35-36). Every part has its own switch, OFF, needs `calls`; each person can turn a
part off for themselves (Hush settings, hush.callParts; on unless they say no). Calls themselves stay in calls.py.

  ws  call.waiting {callId}                 from the phone that is being rung while it is in another call: the caller hears "speaking to someone else", never who
  POST /calls/{id}/tell-free                the caller asks to be told when the person is free (one notice, within a day)
  DELETE /calls/{id}/tell-free              and takes it back
  POST /calls/{id}/add {id}                 a third person: the two go on in a group call with them (a Hush group of the three, by the rules of any new group)
  POST /calls/group/{id}/ring {id}          ring a member of the group who is not in the call
  POST /calls/{id}/remind {min: 10|30|60}   the person who was rung is reminded to call back

The phone itself says it is in another call: the server does not guess it from the call log, where a call whose phone died looks like one that goes on.
Being told that somebody is free is being told that they are online, so it follows the same rules: friends, not hidden, not blocked."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock, kv_put
from .ratelimit import write_limit
from .security import current_user

PARTS = ("callRinging", "callQuickReply", "callWaiting", "callMini", "callAddPeople", "callNoAnswer")
for _k in PARTS: BASE["features"].setdefault(_k, False); META[_k] = ("hush", "vibeloop2", "normal", ["calls", "groupCalls"] if _k == "callAddPeople" else ["calls"])
router = APIRouter(tags=["calls"])
NS, MIN, HOUR, DAY, MOST = "callpart", 60_000, 3_600_000, 86_400_000, 50


def on(db: Session, u: M.User, part: str) -> bool:
    """The admin's switch for this person, and their own."""
    from .realtime import feature
    mine = ((u.settings or {}).get("hush") or {}).get("callParts")
    return feature(db, u, "calls") is not False and feature(db, u, part) is True and not (isinstance(mine, dict) and mine.get(part) is False)

def _call(db: Session, u: M.User, cid: str, part: str, field: str) -> M.Call:
    c = db.get(M.Call, cid[:40])
    if not on(db, u, part) or not c or getattr(c, field) != u.id: raise HTTPException(404, "Not found")
    return c

def may_be_told(db: Session, who: M.User, other: M.User) -> bool:
    """May `other` hear that `who` is free? The rules of the online sign, and who's own switch."""
    from . import privacy_rules as PR
    from .v2common import are_friends, blocked_between, ghost_now
    return not who.suspended and not other.suspended and are_friends(db, who.id, other.id) and not blocked_between(db, who.id, other.id) and not ghost_now(who) \
        and other.id not in PR.hidden_presence(db, who)[0] and on(db, who, "callNoAnswer") and on(db, other, "callNoAnswer")

def waiting(db: Session, u: M.User, t: str, msg: dict, c: M.Call, peer: str) -> dict | None:
    from .realtime import err, publish
    if u.id != c.callee_id or c.status != "ringing": return err("bad_state", f"Call is {c.status}", t)
    if not on(db, u, "callWaiting"): return err("disabled", "Not enabled", t)
    publish([peer], {"type": t, "callId": c.id}); db.commit(); return None


@router.post("/calls/{cid}/tell-free")
def tell_free(cid: str, u: M.User = Depends(write_limit("trust_write")), db: Session = Depends(get_db)):
    c = _call(db, u, cid, "callNoAnswer", "caller_id"); now = M.now_ms(); to = db.get(M.User, c.callee_id)
    if c.answered_at or now - c.started_at > HOUR: raise HTTPException(409, "You can ask this within an hour of a call nobody answered")
    if not to or not may_be_told(db, to, u): raise HTTPException(409, "This person keeps it private when they are free")
    r = kv_lock(db, NS, f"free:{to.id}", {}); v = {k: x for k, x in (r.value or {}).items() if now - x < DAY}
    if u.id not in v and len(v) >= MOST: db.rollback(); raise HTTPException(409, "Too many people are waiting for this person. Try later.")
    v[u.id] = now; r.value = v; kv_put(db, NS, f"due:{now + DAY + MIN:013d}:free:{to.id}", {}); db.commit(); return {"ok": True, "until": now + DAY}

@router.delete("/calls/{cid}/tell-free")
def tell_free_stop(cid: str, u: M.User = Depends(write_limit("trust_write")), db: Session = Depends(get_db)):
    c = db.get(M.Call, cid[:40])
    if not c or c.caller_id != u.id: raise HTTPException(404, "Not found")
    if r := db.get(M.KV, (NS, f"free:{c.callee_id}"), with_for_update=True): _keep(db, r, {k: x for k, x in (r.value or {}).items() if k != u.id})
    db.commit(); return {"ok": True}

def _keep(db: Session, r: M.KV, v: dict):
    if v: r.value = v
    else: db.delete(r)

def free_now(db: Session, uid: str) -> int:
    """This person ended a call or came online: whoever asked hears it once. One read by key when nobody asked."""
    from .realtime import hub
    from .v2common import chat_notice
    if not db.get(M.KV, (NS, f"free:{uid}")) or not hub.online(uid): return 0
    busy = db.scalar(select(M.Call.id).where((M.Call.caller_id == uid) | (M.Call.callee_id == uid), M.Call.status == "answered", M.Call.started_at > M.now_ms() - 4 * HOUR).limit(1))
    if busy: return 0      # still in another call: they are told when that one ends
    r = db.get(M.KV, (NS, f"free:{uid}"), with_for_update=True, populate_existing=True); who = db.get(M.User, uid)
    if not r or not who: return 0
    asked, now, n = dict(r.value or {}), M.now_ms(), 0; db.delete(r)
    for other, at in asked.items():
        o = db.get(M.User, other)
        if not o or now - at > DAY or not may_be_told(db, who, o): continue
        from .vault_privacy import hides
        name = "Someone you called" if hides(db, o.id, uid) else who.name
        chat_notice(db, o.id, "call", f"{name} is free now", "You asked to be told.", "CallLog", {}); n += 1
    db.commit(); return n


class RemindIn(BaseModel): min: Literal[10, 30, 60] = 10

@router.post("/calls/{cid}/remind")
def remind(cid: str, b: RemindIn, u: M.User = Depends(write_limit("trust_write")), db: Session = Depends(get_db)):
    c = _call(db, u, cid, "callQuickReply", "callee_id"); now = M.now_ms()
    if now - c.started_at > HOUR: raise HTTPException(409, "This call was too long ago")
    for k in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like(f"due:%:call:{u.id}:{c.id}"))): db.delete(k)      # asked again: the new time counts
    at = now + b.min * MIN; db.flush(); kv_put(db, NS, f"due:{at:013d}:call:{u.id}:{c.id}", {}); db.commit(); return {"ok": True, "at": at}

class WhoIn(BaseModel): id: str

def _adds(db: Session, u: M.User) -> None:
    from .realtime import feature
    if not on(db, u, "callAddPeople") or feature(db, u, "groupCalls") is not True: raise HTTPException(404, "Not found")

def _in_call(db: Session, conv_id: str) -> bool:
    from .models_group_calls import GroupCall
    return db.scalar(select(GroupCall.id).where(GroupCall.conv_id == conv_id, GroupCall.ended_at.is_(None)).limit(1)) is not None

@router.post("/calls/{cid}/add")
def add_person(cid: str, b: WhoIn, u: M.User = Depends(write_limit("conv_create")), db: Session = Depends(get_db)):
    """The group call is made here with both of them in it, so neither can end up outside; the 1:1 call ends without a missed call."""
    from .calls import move
    from .group_calls import _seen_by, ring
    from .models_group_calls import GroupCall
    from .realtime import feature, publish
    from .routes_chat import ConvIn, create_conv, mine, my_state
    from .v2common import are_friends
    _adds(db, u); c = db.get(M.Call, cid[:40])
    if not c or u.id not in (c.caller_id, c.callee_id) or c.status != "answered": raise HTTPException(404, "Not found")
    peer = db.get(M.User, c.callee_id if u.id == c.caller_id else c.caller_id); new = db.get(M.User, b.id[:40])
    if not new or new.suspended or new.id in (u.id, peer.id) or not are_friends(db, u.id, new.id): raise HTTPException(400, "You can add your friends")
    if any(feature(db, x, "groupCalls") is not True or feature(db, x, "calls") is False for x in (peer, new)): raise HTTPException(409, "One of you can't use group calls yet")
    three = {u.id, peer.id, new.id}; g = next((x for x in db.scalars(select(M.Conv).where(mine(db, u), M.Conv.group.is_(True), M.Conv.title.like("Call: %")).order_by(M.Conv.at.desc()).limit(50))
                                               if set(x.members or []) == three and not _in_call(db, x.id)), None); made = g is None      # the same three again: the same group, not one more for each call
    if made: g = db.get(M.Conv, create_conv(ConvIn(members=[peer.id, new.id], title=f"Call: {', '.join(x.name.split()[0] for x in (u, peer, new))}"[:80]), u, db)["id"])
    if not move(db, c, "answered", "ended"):
        if made: db.delete(g); db.commit()
        raise HTTPException(409, "This call has ended")
    now = M.now_ms(); gc = GroupCall(conv_id=g.id, started_by=u.id, media=c.media, participants=[{"id": x, "joinedAt": now, "leftAt": None} for x in (u.id, peer.id)]); db.add(gc); db.commit()
    asked = bool(my_state(g, new.id).get("request")); out = {"callId": gc.id, "convId": g.id, "title": g.title, "media": gc.media}
    publish([u.id, peer.id], {"type": "call.grow", "from": c.id, **out, "by": u.id, "added": new.name})
    publish([u.id, peer.id], {"type": "call.end", "callId": c.id, "by": u.id, "status": "ended"})      # an older app closes the 1:1 call and can join from the chat
    if not asked: ring(db, gc, g, u, _seen_by(db, u.id, [new.id]))
    db.commit(); return {**out, "asked": asked}

@router.post("/calls/group/{cid}/ring")
def ring_person(cid: str, b: WhoIn, u: M.User = Depends(write_limit("trust_write")), db: Session = Depends(get_db)):
    from .group_call_rooms import state
    from .group_calls import _live, _seen_by, ring
    from .models_group_calls import GroupCall
    from .ratelimit import limiter
    from .routes_chat import my_state
    _adds(db, u); c = db.get(GroupCall, cid[:40]); conv = db.get(M.Conv, c.conv_id) if c and c.ended_at is None else None
    if not conv or u.id not in (conv.members or []) or u.id not in (ids := [p["id"] for p in _live(c)]): raise HTTPException(404, "Not found")
    if b.id not in conv.members: raise HTTPException(400, "Add them to the group first")
    if b.id in ids: raise HTTPException(409, "They are on the call already")
    if state(db, c.id)["locked"]: raise HTTPException(409, "This call is locked. Unlock it first.")
    if my_state(conv, b.id).get("request"): return {"ok": True, "asked": True}      # they have not said yes to this group yet: nothing rings
    if limiter.hit(f"callring:{c.id}:{b.id}", 3, 600): raise HTTPException(429, "You rang them a few times already. Try again later.")
    ring(db, c, conv, u, _seen_by(db, u.id, [b.id])); db.commit(); return {"ok": True, "asked": False}


def run(db: Session, now: int | None = None, limit: int = 200) -> int:
    """Every few seconds (chat_due.due_loop): reminders whose time has come, and asks nobody can answer any more."""
    from .v2common import blocked_between, chat_notice
    now = now or M.now_ms(); sent = 0
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like("due:%"), M.KV.key <= f"due:{now:013d}:~").order_by(M.KV.key).limit(limit).with_for_update(skip_locked=True)).all():
        _, at, what, uid, *ref = r.key.split(":"); db.delete(r)
        if int(at) > now: continue
        if what == "free":
            f = db.get(M.KV, (NS, f"free:{uid}"), with_for_update=True)
            if f: _keep(db, f, {k: x for k, x in (f.value or {}).items() if now - x < DAY})
            continue
        u, c = db.get(M.User, uid), db.get(M.Call, ref[0] if ref else ""); other = db.get(M.User, c.caller_id) if c else None
        if not u or not other or other.suspended or now - int(at) > HOUR or not on(db, u, "callQuickReply") or blocked_between(db, u.id, other.id): continue
        from .vault_privacy import hides
        chat_notice(db, u.id, "call", "Reminder to call back" if hides(db, u.id, other.id) else f"Call {other.name} back", "You asked to be reminded.", "CallLog", {}); sent += 1
    db.commit(); return sent


# ---- next phase 30 (owner yes 21 Dec, vibeloop6): callBoard, OFF. A shared drawing board while a two-person call is answered.
# Lines only (chat_markup.StrokeIn, the same pen as photo markup); kept while the call lasts and for 10 minutes after, then gone. Both sides poll ?after=.
BOARD, BOARD_MOST, BOARD_KEEP = "call_board", 400, 10 * 60_000

def _board_call(db: Session, u: M.User, cid: str) -> M.Call:
    c = db.get(M.Call, cid[:40])
    if not c or u.id not in (c.caller_id, c.callee_id) or not on(db, u, "callBoard"): raise HTTPException(404, "Not found")
    return c

from .chat_markup import StrokeIn as _Stroke

class BoardIn(BaseModel):
    strokes: list[_Stroke] = Field(default_factory=list, max_length=40); clear: bool = False

@router.post("/calls/{cid}/board")
def board_draw(cid: str, b: BoardIn, u: M.User = Depends(write_limit("trust_write")), db: Session = Depends(get_db)):
    c = _board_call(db, u, cid)
    if c.status != "answered": raise HTTPException(409, "The board works during an answered call")
    row = kv_lock(db, BOARD, c.id, {"lines": []}); now = M.now_ms()
    lines = [] if b.clear else list((row.value or {}).get("lines") or [])
    lines += [{"at": now, "by": u.id, **s.model_dump()} for s in b.strokes]
    row.value = {"lines": lines[-BOARD_MOST:], "cleared": now if b.clear else (row.value or {}).get("cleared", 0)}; db.commit()
    return {"count": len(row.value["lines"]), "at": now}

@router.get("/calls/{cid}/board")
def board_read(cid: str, after: int = 0, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = _board_call(db, u, cid)
    if c.status != "answered" and M.now_ms() - int(c.ended_at or 0) > BOARD_KEEP: raise HTTPException(404, "Not found")
    v = (db.get(M.KV, (BOARD, c.id)) or M.KV(value={})).value or {}
    return {"lines": [x for x in v.get("lines") or [] if x["at"] > after], "cleared": v.get("cleared", 0)}


# ---- vl6 preview idea 11 (owner yes 21 Dec via vibeloop1): callAgenda, OFF. Up to three points the caller writes; both people see them
# while the call lasts and for 10 minutes after. Plain words only, kept in KV, gone with the board's time limit.
AGENDA = "call_agenda"

class AgendaIn(BaseModel):
    points: list[str] = Field(default_factory=list, max_length=3)

@router.put("/calls/{cid}/agenda")
def agenda_put(cid: str, b: AgendaIn, u: M.User = Depends(write_limit("trust_write")), db: Session = Depends(get_db)):
    c = db.get(M.Call, cid[:40])
    if not c or u.id != c.caller_id or not on(db, u, "callAgenda"): raise HTTPException(404, "Not found")
    if c.ended_at: raise HTTPException(409, "The call has ended")
    pts = [" ".join(x.split())[:80] for x in b.points if x and x.strip()]
    kv_put(db, AGENDA, c.id, {"points": pts}); db.commit()
    return {"points": pts}

@router.get("/calls/{cid}/agenda")
def agenda_get(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = db.get(M.Call, cid[:40])
    if not c or u.id not in (c.caller_id, c.callee_id) or not on(db, u, "callAgenda"): raise HTTPException(404, "Not found")
    if c.ended_at and M.now_ms() - int(c.ended_at) > BOARD_KEEP: raise HTTPException(404, "Not found")
    v = (db.get(M.KV, (AGENDA, c.id)) or M.KV(value={})).value or {}
    return {"points": v.get("points") or [], "mine": u.id == c.caller_id}
