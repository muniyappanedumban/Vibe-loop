"""v6 1:1 voice/video calls: WebRTC signaling relayed over /ws, call log, ICE servers (STUN + TURN REST credentials)."""
import base64, hashlib, hmac, re, time
from typing import Literal
from .perms import perm
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, or_, and_, text, update
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .v2common import publish_as
from .security import current_user, require
from .v2common import are_friends, blocked_between, prof, user_json

router = APIRouter()
RING_TIMEOUT_MS = 60_000; NEWS_MS = 10 * 60_000
CALL_ID = re.compile(r"^[\w-]{3,40}$")

# Modules that add to a call register here when they load (no import back into them, so no import cycle).
PLUGINS: dict = {}


def silenced(db: Session, a: M.User, b: M.User) -> bool:
    """b asked for unknown callers to be silenced and a isn't b's friend (a call link or an open chat lets a ring, but quietly)."""
    return bool(((b.settings or {}).get("hush") or {}).get("silenceUnknown")) and not are_friends(db, a.id, b.id)

def can_call(db: Session, a: M.User, b: M.User) -> bool:
    if a.id == b.id or b.suspended or blocked_between(db, a.id, b.id): return False
    from .settings_registry import held
    who = held(b, "settings.hush.whoCanCall", (((b.settings or {}).get("hush") or {}).get("whoCanCall")) or "friends")  # Hush Control Room; VibeControl rule wins
    if who == "nobody": return False
    if are_friends(db, a.id, b.id): return True
    from .call_links import link_allows  # EM-12-043: a redeemed call link lets this caller ring b for 10 minutes
    if link_allows(db, a, b): return True
    if who != "everyone": return False
    if prof(b)["who_can_message"] != "everyone": return False
    for c in db.scalars(select(M.Conv).where(M.Conv.group == False, M.has_member(M.Conv.members, a.id), M.has_member(M.Conv.members, b.id))):  # noqa: E712
        if sorted(c.members) == sorted([a.id, b.id]) and not any((s or {}).get("request") for s in (c.state or {}).values()): return True
    return False

def settle(db: Session, c: M.Call) -> M.Call:
    if c.status == "ringing" and M.now_ms() - c.started_at > RING_TIMEOUT_MS: missed(db, c)
    return c

def move(db: Session, c: M.Call, frm: str, to: str) -> bool:
    """One UPDATE on the status it had: an answer, a decline, a hang-up and the end of the ringing can come at the same moment, and only one of them counts."""
    n = db.execute(update(M.Call).where(M.Call.id == c.id, M.Call.status == frm).values(status=to, ended_at=M.now_ms()).execution_options(synchronize_session=False)).rowcount
    db.refresh(c)
    if n == 1 and frm == "ringing": _quiet(db, c.id)
    return n == 1

def _quiet(db: Session, cid: str) -> None:
    """The ringing is over: the phones that ring for it stop, after the commit (ring.py; nothing to do while callRinging is off)."""
    from . import ring
    ring.stop(db, cid)

def missed(db: Session, c: M.Call):
    from .v2common import chat_notice
    if not move(db, c, "ringing", "missed"): return
    if M.now_ms() - c.started_at > NEWS_MS: return      # an old row nobody closed: put right, but no news any more
    from .vault_privacy import hides
    caller = db.get(M.User, c.caller_id); who = "" if hides(db, c.callee_id, c.caller_id) else f" from {caller.name if caller else 'someone'}"
    chat_notice(db, c.callee_id, "call", f"Missed {'video' if c.media == 'video' else 'voice'} call{who}", "", "Calls", {"callId": c.id})
    db.commit()
    from .rji_phone import on_missed; on_missed(db, c)      # RAJI auto-answer in chat (rjiPhone + the person's calls switch); never raises

def sweep(db: Session) -> int:
    """Nobody answered and neither phone said so (no battery, no network): the person still hears about the missed call. Runs every few seconds (chat_due.due_loop)."""
    rows = db.scalars(select(M.Call).where(M.Call.status == "ringing", M.Call.started_at < M.now_ms() - RING_TIMEOUT_MS).order_by(M.Call.started_at).limit(200)).all()
    for c in rows: missed(db, c); db.commit()
    return len(rows)

def end_between(db: Session, a: str, b: str) -> int:
    """A block ends any live 1:1 call between the two, for both. One UPDATE on status, so it can't lose to an answer arriving at the
    same moment. No missed-call notice: nobody should be told about a call from someone they blocked. Media is peer to peer, so the
    server can only tell the apps to hang up."""
    from .realtime import publish
    rows = db.execute(update(M.Call).where(M.Call.status.in_(("ringing", "answered")),
                                           or_(and_(M.Call.caller_id == a, M.Call.callee_id == b), and_(M.Call.caller_id == b, M.Call.callee_id == a)))
                      .values(status="ended", ended_at=M.now_ms()).returning(M.Call.id).execution_options(synchronize_session=False)).all()
    for (cid,) in rows: _quiet(db, cid)
    db.commit()
    for (cid,) in rows: publish([a, b], {"type": "call.end", "callId": cid, "status": "ended"})   # no "by": the app shows an ordinary hang-up
    return len(rows)

ENDS = {"call.end", "call.reject", "call.group.leave"}      # never switched off: a call that is on can always be hung up

def may_start(db: Session, u: M.User, msg: dict, *flags: str) -> bool:
    """R132 screen 54: the admin switches calls per app, account type and plan with ordinary config layers (mode:, acct:, plan:). The app
    says where the call starts (frame "app": hush | glow; older apps only call from Hush). That is a product choice, not a safety rule."""
    from .config_resolver import resolve
    f = resolve(db, u, client={"mode": "glow" if msg.get("app") == "glow" else "hush"})["features"]
    return all(f.get(k) is True for k in flags)

def _invite(db: Session, u: M.User, t: str, msg: dict) -> dict | None:
    from .realtime import feature, publish, err, hub
    to = db.get(M.User, str(msg.get("to", ""))[:40]); media = msg.get("media")
    if media not in ("audio", "video"): return err("bad_request", "media must be audio or video", t)
    from .user_app import setting as ua_setting
    if media not in ua_setting(db, "defaults.hush.callTypes", u): return err("disabled", f"{media.capitalize()} calls are turned off", t)
    if not to or not can_call(db, u, to) or not feature(db, to, "calls"): return err("call_not_allowed", "You can't call this person", t)   # nor is anybody rung who couldn't answer
    cid = str(msg.get("callId") or M.nid("call"))
    if not CALL_ID.match(cid) or db.get(M.Call, cid): return err("bad_request", "callId invalid or in use", t)
    sdp = msg.get("sdp")
    if not isinstance(sdp, (str, dict)): return err("bad_request", "sdp required", t)
    db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"), {"k": "call:" + ":".join(sorted((u.id, to.id)))})
    theirs = db.scalar(select(M.Call.id).where(M.Call.caller_id == to.id, M.Call.callee_id == u.id, M.Call.status == "ringing", M.Call.started_at > M.now_ms() - RING_TIMEOUT_MS).limit(1))
    if theirs and hub.online(to.id): db.rollback(); return {**err("calling_you", "They are calling you right now", t), "callId": theirs}      # both called at once: the app opens their call
    c = M.Call(id=cid, caller_id=u.id, callee_id=to.id, media=media); db.add(c); db.commit()
    if blocked_between(db, u.id, to.id):   # blocked between the check above and this call being saved (end_between commits: it ends this transaction)
        end_between(db, u.id, to.id); return err("call_not_allowed", "You can't call this person", t)
    silent = silenced(db, u, to)   # ONE LIST 1475: a caller who isn't a friend rings silently (shown, no sound, no push) when the person asks for it
    try:
        from .rji_shield import caller_summary; shield = caller_summary(db, u, to)      # R192 RAJI Shield: what the callee sees before accept (OFF unless rjiShield and their switch)
    except Exception: shield = None
    publish_as(publish, [to.id], {"type": "call.invite", "callId": cid, "from": user_json(u), "media": media, "sdp": sdp, "silent": silent, **({"shield": shield} if shield else {})}, "from", u)
    if not hub.online(to.id) and not silent:
        from . import push
        from .vault_privacy import hides
        from . import ring
        words = ("LoopVib" if hides(db, to.id, u.id) else f"{u.name} is calling", "Incoming video call" if media == "video" else "Incoming voice call")
        if ring.start(db, cid, [to.id], "call", "Call", {"callId": cid}, RING_TIMEOUT_MS // 1000, words): db.commit()      # callRinging (OFF): it rings until it is answered or over
        else: push.queue(to.id, "call_invite", *words, {"kind": "call_invite", "route": "Call", "params": {"callId": cid}})
    return {"type": "call.ringing", "callId": cid}


def _ice(db: Session, u: M.User, t: str, msg: dict, c: M.Call, peer: str) -> dict | None:
    from .realtime import publish
    if c.status not in ("ringing", "answered"): return None   # late candidates after a hang-up are normal; just don't relay them
    publish([peer], {"type": "call.ice", "callId": c.id, "candidate": msg.get("candidate")}); db.commit(); return None


def _wake_again(db: Session, u: M.User, t: str, msg: dict, c: M.Call, peer: str) -> dict | None:
    from .realtime import publish, err
    # Opened from the notification, so this phone never got the ring: it asks, and the caller's phone sends the same offer once more. Nothing of it is kept here.
    if c.status != "ringing" or u.id != (c.callee_id if t == "call.wake" else c.caller_id): return err("bad_state", f"Call is {c.status}", t)
    if t == "call.wake": publish([peer], {"type": t, "callId": c.id}); db.commit(); return None
    sdp = msg.get("sdp")
    if not isinstance(sdp, (str, dict)): return err("bad_request", "sdp required", t)
    publish_as(publish, [peer], {"type": "call.invite", "callId": c.id, "from": user_json(u), "media": c.media, "sdp": sdp, "silent": silenced(db, u, db.get(M.User, peer))}, "from", u); db.commit(); return None


def _answer(db: Session, u: M.User, t: str, msg: dict, c: M.Call, peer: str) -> dict | None:
    from .realtime import publish, err
    if u.id != c.callee_id or c.status != "ringing": return err("bad_state", f"Call is {c.status}", t)
    n = db.execute(update(M.Call).where(M.Call.id == c.id, M.Call.status == "ringing").values(status="answered", answered_at=M.now_ms())
                   .execution_options(synchronize_session=False)).rowcount
    if n: _quiet(db, c.id)
    db.commit(); db.refresh(c)
    if not n: return err("bad_state", f"Call is {c.status}", t)   # ended (hang-up or block) while this answer was on its way
    publish([peer, u.id], {"type": "call.answer", "callId": c.id, "sdp": msg.get("sdp"), "by": u.id}); return None


def _reject(db: Session, u: M.User, t: str, msg: dict, c: M.Call, peer: str) -> dict | None:
    from .realtime import publish, err
    if u.id != c.callee_id or c.status != "ringing": return err("bad_state", f"Call is {c.status}", t)
    ok = move(db, c, "ringing", "rejected"); db.commit()
    if not ok: return err("bad_state", f"Call is {c.status}", t)
    publish([peer, u.id], {"type": "call.reject", "callId": c.id, "by": u.id, "status": c.status}); return None


def _renegotiate(db: Session, u: M.User, t: str, msg: dict, c: M.Call, peer: str) -> dict | None:
    from .realtime import feature, publish, err
    # Calls v2 (features.callsV2): ICE-restart renegotiation after a network drop, plus in-call status
    # (muted / camera off / reconnecting) — relayed to the peer only while the call is live.
    if c.status != "answered": return err("bad_state", f"Call is {c.status}", t)
    if t != "call.state" and not feature(db, u, "callsV2"): return err("disabled", "Not enabled", t)
    if t == "call.state":
        st = msg.get("state") if isinstance(msg.get("state"), dict) else {}
        out = {k: bool(st[k]) for k in ("muted", "camOff", "reconnecting", "sharing", "held", "ask") if k in st}
        if "here" in st or "mins" in st:      # Handy answers (OFF): "still here" after a long silence, and how many minutes this person has (0: no end)
            from .handy import having
            h = having(db, u, "call-both-on-mute", "call-polite-ending")
            if st.get("here") is True and "call-both-on-mute" in h: out["here"] = True
            if type(st.get("mins")) is int and 0 <= st["mins"] <= 240 and "call-polite-ending" in h: out["mins"] = st["mins"]
        if out.get("held") and not (feature(db, u, "callHold") or feature(db, u, "callWaiting")): return err("disabled", "Not enabled", t)      # letting go of a hold always works
        if st.get("video") is True:   # L673 (features.callVideoUpgrade, OFF): a voice call turns into a video call, for both
            from .user_app import setting as ua_setting
            if not feature(db, u, "callVideoUpgrade"): return err("disabled", "Not enabled", t)
            other = db.get(M.User, peer)
            if any("video" not in (ua_setting(db, "defaults.hush.callTypes", x) or []) for x in (u, other) if x) or not feature(db, other, "callVideoUpgrade"):
                return err("disabled", "Video calls are turned off", t)      # both people in the call must have video calls (vibeloop8 LOW)
            if c.media != "video": c.media = "video"; db.commit()      # the call log shows it as a video call from now on
            out["video"] = True
        publish([peer], {"type": "call.state", "callId": c.id, "by": u.id, "state": out}); return None
    sdp = msg.get("sdp")
    if not isinstance(sdp, (str, dict)): return err("bad_request", "sdp required", t)
    publish([peer], {"type": t, "callId": c.id, "sdp": sdp, "by": u.id}); return None


def _extra(db: Session, u: M.User, t: str, msg: dict, c: M.Call, peer: str) -> dict | None:
    """Messages and emoji while two people talk (call_extras.py, OFF). Either may choose how the call feels; their app keeps it."""
    from .realtime import err
    if "extra" not in PLUGINS: return err("disabled", "Call messages are turned off", t)
    FEELS, frame = PLUGINS["extra"]
    if c.status != "answered": return err("bad_state", f"Call is {c.status}", t)
    return frame(db, u, t, msg, c.id, [peer], True, msg.get("feel") if msg.get("feel") in FEELS else "friends")


def _glass(db: Session, u: M.User, t: str, msg: dict, c: M.Call, peer: str) -> dict | None:
    """Lines on the shared window (city_live.py, callWindow OFF): passed on, never stored."""
    from .city_live import glass
    return glass(db, u, t, msg, c, peer)


def _end(db: Session, u: M.User, t: str, msg: dict, c: M.Call, peer: str) -> dict | None:
    from .realtime import publish
    if c.status == "ringing": missed(db, c)
    if c.status == "answered": move(db, c, "answered", "ended")      # also when it was answered at this very moment
    for hook in PLUGINS.get("ended", ()): hook(db, c.id)      # e.g. RAJI leaves and the call's words are wiped (rji_call registers itself)
    db.commit()
    publish([peer, u.id], {"type": "call.end", "callId": c.id, "by": u.id, "status": c.status})
    if c.answered_at:
        from .call_parts import free_now
        for x in (u.id, peer): free_now(db, x)      # whoever asked to be told (callNoAnswer)
    return None


def _second(db: Session, u: M.User, t: str, msg: dict, c: M.Call, peer: str) -> dict | None:
    from .call_parts import waiting
    return waiting(db, u, t, msg, c, peer)


def handle(db: Session, u: M.User, t: str, msg: dict) -> dict | None:
    """One frame of a 1:1 call. Split per frame type (complexity backlog, no change in behaviour): the checks every frame passes stay here;
    each frame type is its own helper below, with its code unchanged."""
    from .realtime import feature, publish, err
    if t not in ENDS and not (may_start(db, u, msg, "calls") if t == "call.invite" else feature(db, u, "calls")): return err("disabled", "Not enabled", t)
    if t.startswith("call.group."):
        from . import group_calls
        return group_calls.handle(db, u, t, msg)   # mesh group calls in Hush groups (features.groupCalls)
    if t == "call.invite": return _invite(db, u, t, msg)
    c = db.get(M.Call, str(msg.get("callId", ""))[:40])
    if not c or u.id not in (c.caller_id, c.callee_id): return err("not_found", "Call not found", t)
    peer = c.callee_id if u.id == c.caller_id else c.caller_id
    if blocked_between(db, u.id, peer):   # nothing more reaches the other person; hanging up still works
        end_between(db, u.id, peer)
        if t in ("call.end", "call.reject"):
            db.refresh(c); publish([u.id], {"type": t, "callId": c.id, "by": u.id, "status": c.status}); return None
        return err("bad_state", "Call is ended", t)
    settle(db, c)
    step = {"call.ice": _ice, "call.wake": _wake_again, "call.again": _wake_again, "call.answer": _answer, "call.reject": _reject,
            "call.reoffer": _renegotiate, "call.reanswer": _renegotiate, "call.state": _renegotiate, "call.end": _end, "call.waiting": _second, "call.chat": _extra, "call.react": _extra, "call.feel": _extra, "call.glass": _glass}.get(t)
    if step: return step(db, u, t, msg, c, peer)
    return err("unknown", f"Unknown frame type {t}", t)

def call_json(c: M.Call, me: M.User, users: dict) -> dict:
    out = c.caller_id == me.id; p = users.get(c.callee_id if out else c.caller_id)
    return {"id": c.id, "peer": user_json(p) if p else None, "direction": "out" if out else "in", "media": c.media, "status": c.status,
            "startedAt": c.started_at, "answeredAt": c.answered_at, "endedAt": c.ended_at}

@router.get("/calls")
def my_calls(limit: int = Query(50, ge=1, le=100), kind: Literal["all", "missed", "in", "out"] = "all", before: str | None = Query(None, max_length=40), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "calls"): raise HTTPException(403, "Not enabled")
    q = select(M.Call).where(or_(M.Call.caller_id == u.id, M.Call.callee_id == u.id))
    if kind != "all": q = q.where((M.Call.caller_id if kind == "out" else M.Call.callee_id) == u.id)
    if kind == "missed": q = q.where(or_(M.Call.status == "missed", and_(M.Call.status == "ringing", M.Call.started_at < M.now_ms() - RING_TIMEOUT_MS)))      # the second kind is settled below
    if before:      # the id of the last call shown; only one of my own
        b = db.get(M.Call, before)
        if not b or u.id not in (b.caller_id, b.callee_id): return []
        q = q.where(or_(M.Call.started_at < b.started_at, and_(M.Call.started_at == b.started_at, M.Call.id < b.id)))
    rows = db.scalars(q.order_by(M.Call.started_at.desc(), M.Call.id.desc()).limit(limit)).all()
    for c in rows: settle(db, c)
    db.commit()
    users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_({c.caller_id for c in rows} | {c.callee_id for c in rows})))} if rows else {}
    return [call_json(c, u, users) for c in rows]

def ice_servers(db: Session, u: M.User) -> dict:
    from . import config_resolver as R
    from .routes_integrations import get_config
    out = list(R.resolve(db, u).get("rtc", {}).get("iceServers", []))
    cfg = get_config(db, "turn"); ttl = None
    if cfg:
        urls = [x.strip() for x in (cfg.get("urls") or "").split(",") if x.strip()]
        if cfg.get("sharedSecret"):
            ttl = 3600; name = f"{int(time.time()) + ttl}:{u.id}"
            cred = base64.b64encode(hmac.new(cfg["sharedSecret"].encode(), name.encode(), hashlib.sha1).digest()).decode()
            out.append({"urls": urls, "username": name, "credential": cred})
        elif cfg.get("credential"): out.append({"urls": urls, "username": cfg.get("username") or "", "credential": cfg["credential"]})
    from .realtime import feature
    if feature(db, u, "callRelay") is True and ((u.settings or {}).get("hush") or {}).get("hideCallAddress") is True:
        # only the relay: no direct connection, and no public STUN server sees the address either. Never quietly without it.
        relay = []
        for s in out:
            ur = s.get("urls"); ur = [x for x in ([ur] if isinstance(ur, str) else ur or []) if str(x).startswith(("turn:", "turns:"))]
            if ur: relay.append({**s, "urls": ur})
        if not relay: raise HTTPException(409, "Your network address can't be hidden in calls right now. To call anyway, switch that off in Hush settings, Calls.")
        return {"iceServers": relay, "ttl": ttl, "policy": "relay"}
    return {"iceServers": out, "ttl": ttl}

@router.get("/rtc/ice")
def rtc_ice(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "calls"): raise HTTPException(403, "Not enabled")
    return ice_servers(db, u)

@router.get("/admin/calls")
def admin_calls(status: str | None = Query(None, max_length=10), media: str | None = Query(None, max_length=8), q: str | None = Query(None, max_length=60),
                limit: int = Query(100, ge=1, le=200), a: M.User = Depends(perm("ops")), db: Session = Depends(get_db)):
    s = select(M.Call)
    if status: s = s.where(M.Call.status == status)
    if media: s = s.where(M.Call.media == media)
    if q:
        ids = list(db.scalars(select(M.User.id).where(or_(M.User.handle.ilike(f"%{q.strip().lstrip('@')}%"), M.User.name.ilike(f"%{q.strip()}%"))).limit(50)))
        s = s.where(or_(M.Call.caller_id.in_(ids), M.Call.callee_id.in_(ids)))
    rows = db.scalars(s.order_by(M.Call.started_at.desc()).limit(limit)).all()
    users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_({c.caller_id for c in rows} | {c.callee_id for c in rows})))} if rows else {}
    mini = lambda i: {"id": i, "handle": users[i].handle, "name": users[i].name} if i in users else {"id": i}
    return [{"id": c.id, "caller": mini(c.caller_id), "callee": mini(c.callee_id), "media": c.media, "status": c.status,
             "startedAt": c.started_at, "answeredAt": c.answered_at, "endedAt": c.ended_at} for c in rows]

from .call_parts import router as _parts_router  # noqa: E402  tell me when free, remind me (callNoAnswer, callQuickReply)
router.include_router(_parts_router)
from .group_calls import router as _group_router  # noqa: E402  group-call REST (active call banner, admin totals)
router.include_router(_group_router)
