"""Group calls in Hush groups: mesh WebRTC (every participant connects to every other), signalled over /ws.

Why mesh and not an SFU: with up to 4 people (limits.groupCallMax, max 6) each phone sends one stream per peer. That
works on staging today with the existing STUN/TURN setup. An SFU (LiveKit) is the upgrade path for bigger calls; it
needs its own server ports opened (BLOCKED_EXTERNAL).

Frames (client → server), all need features.calls + features.groupCalls:
  call.group.start  {convId, media}          → creates the call, rings the other members (push if offline)
  call.group.join   {callId}                 → join (room for limits.groupCallMax); reply call.group.state {participants}
                                               the JOINER sends an offer to each existing participant (no glare)
  call.group.signal {callId, to, kind: offer|answer|ice, sdp?|candidate?}   relayed only between active participants
  call.group.status {callId, state: {muted, camOff}}                        relayed to the others
  call.group.leave  {callId}                 → the call ends when the last person leaves
Server → client: call.group.ring, call.group.state, call.group.joined, call.group.left, call.group.signal,
call.group.status, call.group.ended.
Only members of the group can see, join or signal. Blocked pairs are not prevented from being in the same group call
(as in the group chat itself), but nothing is relayed between them directly: they simply don't connect to each other.
A participant who drops off realtime for more than 45 s is treated as having left.
REST: GET /calls/group/active?convId=  (join banner) · GET /admin/calls/group (ops.read, totals only).
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, text as sql
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .v2common import publish_as
from .models import now_ms
from .models_group_calls import GroupCall
from .security import current_user
from .perms import perm
from .v2common import user_json, blocked_between, blocked_with

router = APIRouter()
GRACE_MS = 45_000
MAX_DEFAULT = 4


def _max(db: Session, u: M.User) -> int:
    from .config_resolver import resolve
    try: mesh = max(2, min(6, int((resolve(db, u).get("limits") or {}).get("groupCallMax", MAX_DEFAULT))))
    except (TypeError, ValueError): mesh = MAX_DEFAULT
    from .group_call_rooms import max_for  # #298: above 6 only with groupCallRooms on and the SFU set up
    return max_for(db, u, mesh)


def _live(c: GroupCall) -> list[dict]:
    """Participants still in the call: not left, and (after the grace period) still connected to realtime."""
    from .realtime import hub
    t = now_ms()
    return [p for p in (c.participants or []) if not p.get("leftAt") and (t - p["joinedAt"] < GRACE_MS or hub.online(p["id"]))]


def _left_over(db: Session, c: GroupCall, conv: M.Conv, u: M.User) -> bool:
    """The only one still counted as in this call is the person who starts a new one, and not from a moment ago (a double press)."""
    from .group_stage import standing
    live = _live(c); return not standing(db, conv) and [p["id"] for p in live] == [u.id] and now_ms() - live[0]["joinedAt"] > GRACE_MS


def _state(db: Session, c: GroupCall, viewer: str | None = None) -> dict:
    live = _live(c); no = blocked_with(db, viewer, [p["id"] for p in live]) if viewer else set(); live = [p for p in live if p["id"] not in no]; users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_([p["id"] for p in live] or [""])))}
    feel = next((p["feel"] for p in reversed(c.participants or []) if p.get("feel")), None)
    from .group_call_rooms import is_host
    from .group_stage import standing
    return {"callId": c.id, "convId": c.conv_id, "media": c.media, "startedAt": c.started_at, **({"feel": feel} if feel else {}), **({"room": True} if standing(db, db.get(M.Conv, c.conv_id)) else {}),
            "participants": [{**user_json(users[p["id"]]), "joinedAt": p["joinedAt"], "host": is_host(db, c, p["id"])} for p in live if p["id"] in users]}


def _seen_by(db: Session, uid: str, ids: list[str]) -> list[str]:
    """Blocked pairs in one group call (vibeloop5 row, 1 Dec): neither hears, sees, reads or is told about the other.
    The block does not remove anyone from the call or the group; it only keeps the two apart inside it.
    LIMIT: above 6 people with call rooms on, media goes through the SFU room, where the media server shows every participant to everyone;
    there a blocked pair can see and hear each other (group_call_rooms.after_join). Signalling and everything this server sends stay filtered."""
    no = blocked_with(db, uid, ids); return [i for i in ids if i != uid and i not in no]   # one query for the whole list


def _set(c: GroupCall, uid: str, **kw):
    ps = [dict(p) for p in (c.participants or [])]
    for p in ps:
        if p["id"] == uid and not p.get("leftAt"): p.update(kw)
    c.participants = ps


def _end_if_empty(db: Session, c: GroupCall) -> bool:
    if c.ended_at is None and not _live(c):
        from .group_stage import standing
        if standing(db, db.get(M.Conv, c.conv_id)): return False      # R164 voice room: stays open when empty
        c.ended_at = now_ms(); return True
    return False


def active_for(db: Session, conv_id: str) -> GroupCall | None:
    for c in db.scalars(select(GroupCall).where(GroupCall.conv_id == conv_id, GroupCall.ended_at.is_(None)).order_by(GroupCall.started_at.desc())):
        if _end_if_empty(db, c): continue
        return c
    return None


def left_group(db: Session, conv_id: str, uid: str) -> None:
    """Somebody left the group or was removed from it (routes_groups._drop): they leave its live call too, in the same commit. The call's row is
    locked as in a join, so a join at the same moment is either seen here or finds them gone from the group."""
    from .session_end import after_commit
    for c in db.scalars(select(GroupCall).where(GroupCall.conv_id == conv_id, GroupCall.ended_at.is_(None)).with_for_update().execution_options(populate_existing=True)):
        ids = [p["id"] for p in (c.participants or []) if not p.get("leftAt")]
        if uid not in ids: continue
        _set(c, uid, leftAt=now_ms()); _end_if_empty(db, c)
        after_commit(db, _tell_left, c.id, conv_id, uid, [i for i in ids if i != uid])


def _tell_left(call_id: str, conv_id: str, uid: str, others: list[str]) -> None:
    """After the commit: their app closes the call, the others close their connection to them, and the media server (bigger calls) drops them."""
    from .db import SessionLocal
    from .realtime import publish
    from .group_call_rooms import sfu_ready, _room
    with SessionLocal() as db:
        c = db.get(GroupCall, call_id)
        publish([uid], {"type": "call.group.removed", "callId": call_id})
        publish(_seen_by(db, uid, others), {"type": "call.group.left", "callId": call_id, "userId": uid})
        if c and c.ended_at is not None and (conv := db.get(M.Conv, conv_id)): publish(list(conv.members), {"type": "call.group.ended", "callId": call_id, "convId": conv_id})
        if c and sfu_ready(db):
            from .routes_live import drop_person
            drop_person(db, _room(c), uid)


def ring(db: Session, c: GroupCall, conv: M.Conv, u: M.User, others: list[str]) -> None:
    """The ring on their screen, and a push to whoever is offline. The caller of this has left out the blocked."""
    from . import push
    from .realtime import hub, publish
    publish_as(publish, others, {"type": "call.group.ring", "callId": c.id, "convId": conv.id, "title": conv.title or "Group", "from": user_json(u), "media": c.media}, "from", u)
    for m in others:
        if not hub.online(m):
            push.queue(m, "group_call", f"{u.name} started a group call", conv.title or "Group call", {"kind": "group_call", "route": "GroupCall", "params": {"callId": c.id, "convId": conv.id, "media": c.media, "title": conv.title or "Group call", "ring": True, "from": {"name": u.name}}})


def handle(db: Session, u: M.User, t: str, msg: dict) -> dict | None:
    from .realtime import feature, publish, err
    from .calls import ENDS, may_start
    if t not in ENDS and not (may_start(db, u, msg, "calls", "groupCalls") if t == "call.group.start" else feature(db, u, "groupCalls")):
        return err("disabled", "Group calls are switched off", t)
    if t == "call.group.start":
        conv = db.get(M.Conv, str(msg.get("convId", ""))[:40]); media = msg.get("media")
        if media not in ("audio", "video"): return err("bad_request", "media must be audio or video", t)
        if not conv or not conv.group or u.id not in (conv.members or []): return err("not_found", "Group not found", t)
        from .routes_groups import closed
        if closed(conv): return err("closed", "This chat is closed", t)      # a temporary group, or the chat of a finished lift
        db.execute(sql("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"), {"k": f"gcall:{conv.id}"})      # two people start at once: one call
        c = active_for(db, conv.id)
        if c and _left_over(db, c, conv, u):      # their app closed in the middle and is open again: nobody is in that call, so this one rings
            c.ended_at = now_ms(); old = c.id; c = None; db.commit(); publish(list(conv.members), {"type": "call.group.ended", "callId": old, "convId": conv.id})
            db.execute(sql("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"), {"k": f"gcall:{conv.id}"}); c = active_for(db, conv.id)
        if c:
            db.commit(); return {"type": "call.group.exists", **_state(db, c, u.id)}
        c = GroupCall(conv_id=conv.id, started_by=u.id, media=media, participants=[{"id": u.id, "joinedAt": now_ms(), "leftAt": None}])
        db.add(c); db.commit()
        from .group_stage import standing
        if standing(db, conv): return {"type": "call.group.state", **_state(db, c, u.id)}      # R164 voice room: nobody is rung
        others = _seen_by(db, u.id, list(conv.members))   # nobody is rung (or pushed) by someone they blocked, or who blocked them
        ring(db, c, conv, u, others)
        return {"type": "call.group.state", **_state(db, c, u.id)}
    c = db.get(GroupCall, str(msg.get("callId", ""))[:40], with_for_update=True)
    conv = db.get(M.Conv, c.conv_id) if c else None
    if not c or not conv or u.id not in (conv.members or []): return err("not_found", "Call not found", t)
    if c.ended_at is not None: return err("bad_state", "This call has ended", t)
    live = _live(c); ids = [p["id"] for p in live]
    if t == "call.group.join":
        from .group_call_rooms import gate_join  # #298 lobby / removed people (only with groupCallRooms on)
        if (held := gate_join(db, c, u)): db.commit(); return held
        if u.id not in ids:
            if len(live) >= _max(db, u): return err("call_full", f"This call is full ({len(live)} people)", t)
            ps = [dict(p) for p in (c.participants or []) if p["id"] != u.id or p.get("leftAt")]
            ps.append({"id": u.id, "joinedAt": now_ms(), "leftAt": None}); c.participants = ps
        db.commit()
        from .group_call_rooms import after_join, is_host  # #298: past 6 people → everyone moves to the SFU
        publish_as(publish, _seen_by(db, u.id, ids), {"type": "call.group.joined", "callId": c.id, "user": user_json(u), "host": is_host(db, c, u.id)}, "user", u)
        after_join(db, c, u, sorted(set(ids) | {u.id}))
        return {"type": "call.group.state", **_state(db, c, u.id)}
    if u.id not in ids: return err("bad_state", "Join the call first", t)
    if t == "call.group.signal":
        to = str(msg.get("to", ""))[:40]; kind = msg.get("kind")
        if to not in ids or to == u.id: return err("not_found", "That person isn't in the call", t)
        if kind not in ("offer", "answer", "ice"): return err("bad_request", "kind must be offer, answer or ice", t)
        if blocked_between(db, u.id, to): return None                 # silently don't connect blocked pairs
        out = {"type": "call.group.signal", "callId": c.id, "from": u.id, "kind": kind}
        if kind == "ice": out["candidate"] = msg.get("candidate")
        else:
            if not isinstance(msg.get("sdp"), (str, dict)): return err("bad_request", "sdp required", t)
            out["sdp"] = msg.get("sdp")
        db.commit(); publish([to], out); return None
    if t == "call.group.status":
        st = msg.get("state") if isinstance(msg.get("state"), dict) else {}
        out, at = {k: bool(st[k]) for k in ("muted", "camOff", "hand") if k in st}, st.get("at")      # at: where I stand on the Hangout floor (OFF): two numbers, never kept
        if isinstance(at, list) and len(at) == 2 and all(type(n) in (int, float) and 0 <= n <= 100 for n in at) and feature(db, u, "hangout") is True: out["at"] = [round(n) for n in at]
        db.commit(); publish(_seen_by(db, u.id, ids), {"type": "call.group.status", "callId": c.id, "by": u.id, "state": out}); return None
    if t == "call.group.chat":  # HGV2-18 in-call chat: relayed to the people in the call only, never stored
        text = str(msg.get("text", "")).strip()[:300]
        if not text: return err("bad_request", "text required", t)
        if u.id not in ids: return err("bad_state", "Join the call first", t)
        if msg.get("to"):      # to one person (call_extras.py, OFF)
            from .call_extras import frame
            db.commit(); return frame(db, u, t, msg, c.id, _seen_by(db, u.id, ids), False, "")
        db.commit(); publish_as(publish, _seen_by(db, u.id, ids), {"type": "call.group.chat", "callId": c.id, "from": user_json(u), "text": text, "at": now_ms()}, "from", u)
        return {"type": "call.group.chat.sent", "callId": c.id, "text": text}
    if t in ("call.group.react", "call.group.feel"):      # emoji that fit the call (call_extras.py, OFF)
        from .call_extras import frame
        feel = next((p["feel"] for p in reversed(c.participants or []) if p.get("feel")), "friends")
        if t == "call.group.react": db.commit(); return frame(db, u, t, msg, c.id, _seen_by(db, u.id, ids), False, feel)
        from .group_call_rooms import is_host
        out = frame(db, u, t, msg, c.id, _seen_by(db, u.id, ids), is_host(db, c, u.id), feel)
        if out and out.get("feel"):
            c.participants = [{k: v for k, v in p.items() if k != "feel"} for p in c.participants or []]; _set(c, u.id, feel=out["feel"])
        db.commit(); return out
    if t == "call.group.leave":
        _set(c, u.id, leftAt=now_ms()); ended = _end_if_empty(db, c); db.commit()
        publish(_seen_by(db, u.id, ids), {"type": "call.group.left", "callId": c.id, "userId": u.id})
        if ended: publish(list(conv.members), {"type": "call.group.ended", "callId": c.id, "convId": conv.id})
        return {"type": "call.group.left", "callId": c.id, "userId": u.id}
    return err("unknown", f"Unknown frame type {t}", t)


@router.get("/calls/group/active")
def group_active(convId: str = Query(..., max_length=40), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "groupCalls"): raise HTTPException(403, "Group calls are switched off")
    conv = db.get(M.Conv, convId)
    if not conv or u.id not in (conv.members or []): raise HTTPException(404, "Group not found")
    c = active_for(db, conv.id); db.commit()
    return {"call": _state(db, c, u.id) if c else None, "max": _max(db, u)}


@router.get("/calls/group/open")
def group_open(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Hangout (features.hangout, OFF): voice calls that are on now in my own groups with somebody else in them, newest first. The app leaves hidden chats out."""
    from .conv_members import mine
    from .realtime import feature
    if feature(db, u, "groupCalls") is not True or feature(db, u, "hangout") is not True: raise HTTPException(404, "Not available")
    rows = db.execute(select(GroupCall, M.Conv.title).join(M.Conv, M.Conv.id == GroupCall.conv_id).where(GroupCall.ended_at.is_(None), GroupCall.media == "audio", GroupCall.started_at >= now_ms() - 86_400_000,
                      M.Conv.group.is_(True), mine(db, u)).order_by(GroupCall.started_at.desc()).limit(10)).all()
    out = [{**st, "title": title or "Group"} for c, title in rows if (st := _state(db, c, u.id))["participants"] and u.id not in {p["id"] for p in st["participants"]}]
    return {"calls": out[:3]}


@router.get("/calls/group/mine")
def group_log(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """groupCallLog (OFF): the group calls of the last 30 days in the call list, in the shape of GET /calls. One I wasn't on counts as missed only
    if I was already in the group when it rang and its starter and I haven't blocked each other. The app leaves hidden chats out."""
    from .conv_members import mine
    from .models_conv_members import ConvMember
    from .realtime import feature
    if feature(db, u, "groupCalls") is not True or feature(db, u, "groupCallLog") is not True: raise HTTPException(404, "Not available")
    rows = db.execute(select(GroupCall, M.Conv.title, ConvMember.joined_at).join(M.Conv, M.Conv.id == GroupCall.conv_id)
                      .outerjoin(ConvMember, (ConvMember.conv_id == M.Conv.id) & (ConvMember.user_id == u.id))
                      .where(GroupCall.started_at >= now_ms() - 30 * 86_400_000, M.Conv.group.is_(True), mine(db, u)).order_by(GroupCall.started_at.desc()).limit(50)).all()
    no = blocked_with(db, u.id, list({c.started_by for c, _, _ in rows})) if rows else set(); out = []
    for c, title, since in rows:
        own = [p for p in c.participants or [] if p["id"] == u.id]; out_ = c.started_by == u.id
        if not own and (c.started_by in no or since is None or since > c.started_at): continue
        met = own and len({p["id"] for p in c.participants}) > 1
        out.append({"id": c.id, "group": True, "convId": c.conv_id, "title": title or "Group", "direction": "out" if out_ else "in", "media": c.media,
                    "status": "ended" if met else "ringing" if c.ended_at is None else "missed", "startedAt": c.started_at,
                    "answeredAt": own[0]["joinedAt"] if met else None, "endedAt": (own[-1].get("leftAt") or c.ended_at) if own else c.ended_at})
    return {"calls": out}


@router.get("/admin/calls/group")
def admin_group_calls(staff: M.User = Depends(perm("ops.read")), db: Session = Depends(get_db)):
    """Totals only: no participants, no groups."""
    day = now_ms() - 86_400_000
    rows = db.scalars(select(GroupCall).where(GroupCall.started_at >= day)).all()
    done = [c for c in rows if c.ended_at]
    return {"started24h": len(rows), "activeNow": db.scalar(select(func.count()).select_from(GroupCall).where(GroupCall.ended_at.is_(None))) or 0,
            "avgMinutes24h": round(sum((c.ended_at - c.started_at) for c in done) / len(done) / 60000, 1) if done else 0,
            "maxPeople24h": max((len(c.participants or []) for c in rows), default=0),
            "video24h": sum(1 for c in rows if c.media == "video")}
