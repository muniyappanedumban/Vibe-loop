"""v6 push: device tokens + Expo Push API sends in a background worker (never on the request path).
FCM tokens are stored but not sent to yet (logged as "skipped"). Every attempt is recorded in push_sends."""
import logging, queue as _q, threading, time
from typing import Annotated
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from .resilience import http as httpx  # EM-21-032 circuit breaker per provider host
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, func, delete, or_, text
from sqlalchemy.orm import Session
from .db import get_db, SessionLocal
from . import models as M
from . import session_end  # noqa: F401  at import, never first inside a worker (see main.py)
from .security import current_user, current_sid, require, audit

log = logging.getLogger("vibeloop")
router = APIRouter()
from .config_resolver import BASE as _BASE  # noqa: E402
from .feature_registry import META as _META  # noqa: E402
_BASE["features"].setdefault("pushMoreKinds", False); _META.setdefault("pushMoreKinds", ("core", "vibeloop4", "normal", ["push"]))
from . import campaigns as _CMP  # noqa: E402  ADMIN-7
router.include_router(_CMP.router)
EXPO_URL = "https://exp.host/--/api/v2/push/send"
POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="vl-push")
SYNC = False  # tests: run sends inline
# kind → category. The category is the Android channel and the user's per-category switch (settings.push.<category>).
CATEGORY = {"message": "messages", "mention": "social", "friend": "social", "ping": "messages", "town": "messages", "status": "messages",
            "call": "calls", "call_invite": "calls", "group_call": "calls",
            "reaction": "social", "comment": "social", "like": "social", "follow": "social", "follow_request": "social", "follow_accepted": "social",
            "blink": "social", "post": "social", "festival": "social", "live": "social",  # live: a scheduled live you asked to be reminded of has started
            "gift": "money", "earning": "money", "payment": "money", "subscription": "money", "business": "money", "tip": "money",
            "orbit": "location",
            "campaign": "social",  # ADMIN-7 marketing campaigns: off with the Social push switch
            "copyright": "account", "approval": "account", "test": "account",
            "screenshot": "messages", "collection": "social",
            "reminder": "account", "digest": "social",
            "biz_update": "social", "biz_reply": "social", "biz_order": "social", "onetap_request": "social", "store_order": "account", "driver_job": "account",
            "orders": "account", "meeting": "account", "hiring": "account", "rji": "account"}  # R169 s11 (business_notify): business updates you said yes to, replies to your enquiries  # CAT10K planner task reminders + event alerts
CATEGORIES = ("messages", "calls", "social", "money", "location", "account")
MORE = {"meeting", "hiring", "rji"}      # were in the app only: they go to the phone while the admin has features.pushMoreKinds on
PUSH_KINDS = set(CATEGORY)
CAN_WAIT = {"addon", "channel", "hiring", "internship", "jobs", "loop", "meeting", "social"}  # no category of their own, but a pause holds them back; any other unlisted kind (security, account, safety) arrives
ALWAYS = {"security"}  # sent whatever the person or a retry says: quiet hours, focus, category switch, digest
RECEIPT_URL = "https://exp.host/--/api/v2/push/getReceipts"
RECEIPT_DELAY_SEC = 20
RECEIPT_IDS = 300      # asked about in one request (Expo takes 1,000)
RECEIPT_QUEUE: _q.Queue = _q.Queue(maxsize=20_000)
_rthread: threading.Thread | None = None
_rlock = threading.Lock()

def _later(items: list, hdr: dict, uid: str | None = None, data: dict | None = None):
    """Receipts are asked for after RECEIPT_DELAY_SEC on one thread of their own: waiting on POOL, four sends held up every other push for 20 seconds, calls and safety alarms too.
    Full: that send stays "sent" (no receipt)."""
    global _rthread
    with _rlock:
        if _rthread is None or not _rthread.is_alive():      # started on first use, so each worker process has its own
            _rthread = threading.Thread(target=_receipt_loop, daemon=True, name="vl-push-receipts"); _rthread.start()
    try: RECEIPT_QUEUE.put_nowait((time.monotonic() + RECEIPT_DELAY_SEC, items, hdr, uid, data))
    except _q.Full: log.warning("push receipts: queue full, receipt skipped")

def _receipt_loop():
    q = RECEIPT_QUEUE      # its own for good: two threads on one queue could take each other's work
    while True:
        jobs = [q.get()]      # the same delay for all, so first in is first due
        try:
            time.sleep(max(0, jobs[0][0] - time.monotonic())); n = len(jobs[0][1])
            while n < RECEIPT_IDS and q.queue and q.queue[0][0] <= time.monotonic(): jobs.append(q.get_nowait()); n += len(jobs[-1][1])      # this thread is the only one that takes
            got = _ask_receipts([tid for j in jobs for _, tid, _ in j[1]], jobs[-1][2])
        except Exception as e: log.warning("push receipts failed (%s)", type(e).__name__); continue
        for _, items, hdr, uid, data in jobs:
            try: _receipts(items, hdr, uid, data, got)
            except Exception as e: log.warning("push receipts failed (%s)", type(e).__name__)

def _ask_receipts(ids: list[str], hdr: dict) -> dict:
    try:
        r = httpx.request("POST", RECEIPT_URL, json={"ids": ids}, headers=hdr, timeout=10)
        return (r.json() or {}).get("data") or {} if r.status_code == 200 else {}
    except (httpx.HTTPError, ValueError): return {}

def _submit(fn, *a):
    if SYNC: fn(*a)
    else: POOL.submit(fn, *a)

ALARMS = ThreadPoolExecutor(max_workers=3, thread_name_prefix="vl-alarm")
def _submit_alarm(fn, *a):
    """Workers of their own: a full line of ordinary pushes never holds up a call for help."""
    if SYNC: fn(*a)
    else: ALARMS.submit(fn, *a)

def in_quiet_hours(settings: dict, now: datetime | None = None) -> bool:
    """Quiet hours in the person's own time zone. Optional weekend window (curated #039): Friday and Saturday nights
    use `weekend.from/to` instead. An overnight window belongs to the evening it starts on (Fri 23:00 → Sat 09:00 is
    a weekend window; Sun 22:00 → Mon 07:00 is a weekday one)."""
    q = (settings or {}).get("quietHours") or {}
    if not q.get("on"): return False
    try: off = int(q.get("tzOffsetMin", 330))
    except (TypeError, ValueError): return False
    local = (now or datetime.now(timezone.utc)) + timedelta(minutes=off)
    def window(day_index: int) -> tuple[int, int] | None:
        d = q.get("days"); d = d.get(str(day_index)) if isinstance(d, dict) else None   # audit E/039: this night has its own times (0 = Monday)
        if isinstance(d, dict):
            if d.get("off") is True: return None
            try: return int(d.get("from", 22)) % 24, int(d.get("to", 7)) % 24
            except (TypeError, ValueError): return None
        w = q.get("weekend") or {}
        src = w if day_index in (4, 5) and w.get("on") else q  # Fri, Sat evenings
        try: return int(src.get("from", 22)) % 24, int(src.get("to", 7)) % 24
        except (TypeError, ValueError): return None
    h = local.hour; today = window(local.weekday()); yday = window((local.weekday() - 1) % 7)
    if today:
        s0, e0 = today
        if (s0 < e0 and s0 <= h < e0) or (s0 > e0 and h >= s0): return True
    if yday:
        s1, e1 = yday
        if s1 > e1 and h < e1: return True  # tail of last night's window
    return False

def hush_gate(db, u: M.User, kind: str, data: dict):
    """Hush Control Room notification toggles. False = drop; "nopreview" = send with a generic body."""
    n = {"messages": True, "groups": True, "calls": True, "moods": True, "previews": True, "senders": True, **(((u.settings or {}).get("hush") or {}).get("notif") or {})}
    params = (data or {}).get("params") or {}
    if kind in ("message", "mention") or (kind == "addon" and params.get("convId")):
        # chat-scoped add-on pushes (Hush add-ons carry params.convId) follow the same switches as messages
        cid = params.get("convId") if kind == "addon" else params.get("id")
        c = db.get(M.Conv, cid) if cid else None
        if not n["groups" if c is not None and c.group else "messages"]: return False
        if not n["senders"]: return "private"  # curated #035: hide sender + chat name as well as the text
        from . import private_chats as PCx  # CAT10K M028: locked chats push without a preview
        if c is not None and PCx.no_preview(db, u, c): return "nopreview"
        return True if n["previews"] else "nopreview"
    if kind == "screenshot" and not n["messages"]: return False
    if kind in ("call", "call_invite", "group_call") and not n["calls"]: return False
    if kind == "mood" and not n["moods"]: return False
    return "private" if not n["senders"] and kind in HUSH_NAMED else True      # no name on the lock screen, also not who calls or pings

def queue_notice(uid: str, n: dict):
    """Called after commit for every new Notice — decides in the worker whether it becomes a push."""
    if n.get("kind") == "campaign" and not (n.get("params") or {}).get("push"): return      # in-app only
    if n.get("kind") in PUSH_KINDS and not (isinstance(n.get("params"), dict) and n["params"].get("noPush")): _submit(_send_notice, uid, {**n, "by": a} if (a := _actor(uid)) else n)

def _actor(uid: str) -> str | None:
    """Whose request this is, when it tells somebody else: their name may stand in the words, so a stored letter is found when they are erased. What the clock does has nobody."""
    from .v2common import VIEWER
    v = VIEWER.get(); return v["id"] if v and v.get("id") != uid else None
def _send_by(actor: str, uid: str, *a): _send(uid, *a, by=actor)

SAFETY_CHANNEL, CAPS = "safety_alarms", "push_caps"
def _cap(token: str) -> str:
    import hashlib
    return hashlib.sha256(token.encode()).hexdigest()
def _keep_caps(db: Session, token: str, channels: list[str] | None) -> None:
    """What this phone said it can show: names of channels it made, under the token's hash, nothing of a person. Said nothing (an older app, a new install): nothing is kept."""
    from .kvutil import kv_put
    if channels: kv_put(db, CAPS, _cap(token), {"channels": sorted(set(channels))})      # one statement: the sweep may be deleting it just now
    else: _drop_caps(db, [token])
def _drop_caps(db: Session, tokens) -> None: db.execute(delete(M.KV).where(M.KV.ns == CAPS, M.KV.key.in_([_cap(t) for t in tokens])), execution_options={"synchronize_session": False})
def with_safety(db: Session, tokens, channel: str = SAFETY_CHANNEL) -> set[str]:
    """The phones that made the safety channel. A channel a phone doesn't have is never named: what Android does then nobody can promise. Can't be read = not made."""
    by = {_cap(t): t for t in tokens}
    return {by[k.key] for k in db.scalars(select(M.KV).where(M.KV.ns == CAPS, M.KV.key.in_(by))) if isinstance(k.value, dict) and isinstance(k.value.get("channels"), list) and channel in k.value["channels"]}
def sweep_caps(db: Session) -> int:
    """Hourly: what is left of phones that were signed out, replaced or erased (those ways delete tokens in bulk)."""
    from sqlalchemy import exists, literal_column
    gone = ~exists().where(literal_column("encode(sha256(convert_to(push_tokens.token, 'UTF8')), 'hex')") == M.KV.key).select_from(M.PushToken)      # compared in the database: never every phone in memory
    old = list(db.scalars(select(M.KV.key).where(M.KV.ns == CAPS, gone).limit(50_000))); db.commit(); n = 0
    for i in range(0, len(old), 500):      # asked again: a phone may have registered in between
        n += db.execute(delete(M.KV).where(M.KV.ns == CAPS, M.KV.key.in_(old[i:i + 500]), gone), execution_options={"synchronize_session": False}).rowcount; db.commit()
    return n

QUIET_CHANNEL = "quiet"      # without sound or shaking (handy_live.hush): only for phones whose app made it
RING_CHANNEL = "orders_ring"      # orders that ring (ring.py): only phones whose app made this channel ring; the others get one usual notice
CALL_RING = "calls_ring"      # a call that rings on a locked phone (callRinging): the same, on a channel of its own
def ring_stop(uids: list[str], rid: str) -> None:
    """Somebody answered, or the time is over: the phones that can ring stop. Silent, and only the ring's own id goes out. An iPhone's tone ends by itself."""
    db = SessionLocal()
    try:
        from .routes_integrations import get_config
        from .session_end import live
        from .user_app import setting
        import os
        if os.environ.get("NOTIFY_SANDBOX") == "1" or setting(db, "safety.pushSandbox"): return
        toks = [t.token for x in uids if (w := db.get(M.User, x)) for t in live(db, w) if t.provider == "expo" and t.platform == "android"]
        toks = sorted(with_safety(db, toks, RING_CHANNEL) | with_safety(db, toks, CALL_RING)); cfg = get_config(db, "expo") or {}
        hdr = {"Accept": "application/json", "Content-Type": "application/json", **({"Authorization": f"Bearer {cfg['accessToken']}"} if cfg.get("accessToken") else {})}
        for i in range(0, len(toks), 100): _ask_expo(db, [{"to": t, "data": {"ringStop": rid}, "priority": "high", "ttl": 60} for t in toks[i:i + 100]], hdr, None, 1)
    except Exception as e: log.warning("ring not stopped (%s)", type(e).__name__)      # it ends by itself
    finally: db.close()

def _about(db: Session, data: dict | None) -> str | None:
    """Whose Safe Arrival a push tells of: their name stands in its words, so a stored letter goes when they are erased."""
    p = data.get("params") if isinstance(data, dict) and data.get("route") == "SafeArrival" else None; i = p.get("arrivalId") if isinstance(p, dict) else None
    return db.scalar(select(M.SafeArrival.user_id).where(M.SafeArrival.id == str(i))) if i else None

def _keep_letter(db: Session, uid: str, kind: str, title: str, body: str, data: dict, module: str | None, force: bool, why: str, by: str | None, more: dict | None = None) -> bool:
    """A push that wasn't taken, kept for a later try, with whose name stands in it. That person is held while it is written, so an erasure finds it; one who is erased gets no letter written; and
    while somebody holds them (an erasure may be running, or any other lock) nobody waits: an alarm is kept without the name, anything else isn't kept."""
    from .deadletter import dead_letter
    if isinstance(data, dict) and data.get("route") == "SafeArrival" and isinstance(data.get("params"), dict) and data["params"].get("arrivalId"):
        by = _about(db, data)
        if by is None: return False      # the arrival is gone, with the person
    if by and by != uid:
        p = db.scalar(select(M.User).where(M.User.id == by).with_for_update(read=True, key_share=True, skip_locked=True).execution_options(populate_existing=True))
        if p is not None and (p.settings or {}).get("deletedAt"): return False
        if p is None:
            if not is_alarm(data, force) or db.scalar(select(M.User.id).where(M.User.id == by)) is None: return False
            title, body, by = "A friend needs you", "Open LoopVib to see who.", None      # no name, so nobody's
    dead_letter(db, "push", f"{uid}:{kind}", {"uid": uid, "kind": kind, "title": title, "body": body, "data": data, "module": module, "force": force, **(more or {})}, why, by=by); return True

def is_alarm(data: dict | None, force: bool) -> bool:
    """Somebody didn't arrive, or asked for help. These two go past every switch (force; the one who writes them sees to blocks and to how often) and at once, also on a phone that sleeps. And that
    an alarm is over, to those who got it: it is taken back as loudly as it came. Nothing else does: not "started", not "arrived" without an alarm, not a reminder."""
    d = data if isinstance(data, dict) else {}; p = d.get("params"); p = p if isinstance(p, dict) else {}
    return force and (d.get("route") == "SafeArrival" and p.get("as") in ("watcher", "owner", "answer", "correction") or d.get("route") in ("SilentCheck", "HelpNow") and bool(p.get("help")))

def queue(uid: str, kind: str, title: str, body: str, data: dict | None = None, force: bool = False):
    actor = _actor(uid)
    if kind == "addon" and actor: return _submit(_addon, actor, uid, kind, title, body, data or {}, force)   # add-ons tell people about each other from many places: what the one who acts caused never reaches someone blocked
    if actor and kind not in ALWAYS: return _submit(_send_by, actor, uid, kind, title, body, data or {}, force)
    _submit(_security if kind in ALWAYS else _send, uid, kind, title, body, data or {}, force)

def _addon(actor: str, uid: str, *a):
    from .v2common import blocked_between
    db = SessionLocal()
    try: blocked = not (a[3] or {}).get("staff") and blocked_between(db, actor, uid) or not (len(a) > 4 and a[4]) and _muted(db, uid, a[3])
    finally: db.close()
    if not blocked: _send(uid, *a, by=actor)

def _muted(db: Session, uid: str, data: dict) -> bool:
    """What somebody starts in a chat (a poll, a plan, a list) is as quiet as their messages there. What is by itself (push_always) and calls still come."""
    p = (data or {}).get("params"); c = db.get(M.Conv, str(p["convId"])) if isinstance(p, dict) and p.get("convId") else None
    from .routes_chat import is_muted, my_state
    return c is not None and is_muted(my_state(c, uid))

SECURITY_PER_HOUR = 5
def _security(uid: str, kind: str, title: str, body: str, data: dict, force: bool = False):
    """Security pushes can't be switched off, so nobody may use them to flood someone: per account and alert (its title), the first goes out
    at once, at most SECURITY_PER_HOUR in an hour, and the next one says how many were not shown. If this can't be checked, the push goes out."""
    try: held = _security_slot(uid, title)
    except Exception as e: log.warning("security push limit not checked (%s)", type(e).__name__); held = 0
    if held is None: return
    if held: body = f"{body[:130]} ({held} more like this since the last one.)"
    _send(uid, kind, title, body, data, force)

def _security_slot(uid: str, title: str) -> int | None:
    """None = over the limit, only counted. Otherwise how many were held since the last push. One row, locked, shared by all workers."""
    import hashlib
    from sqlalchemy.dialects.postgresql import insert
    key = hashlib.sha256(f"{uid}:{title}".encode()).hexdigest()
    db = SessionLocal()
    try:
        if db.get_bind().dialect.name == "postgresql": db.execute(text("SET LOCAL lock_timeout = '2s'"))   # a push worker never waits long for a row (an erasure may hold it): not checked = it goes out
        db.execute(insert(M.KV).values(ns="sec_push", key=key, value={"at": [], "held": 0}).on_conflict_do_nothing(index_elements=[M.KV.ns, M.KV.key]))
        r = db.scalar(select(M.KV).where(M.KV.ns == "sec_push", M.KV.key == key).with_for_update().execution_options(populate_existing=True))
        now = _db_ms(db)   # once the row is ours, and from the database: one clock for every server
        out, r.value = slot(r.value, now); db.commit(); return out
    finally: db.close()

def _db_ms(db) -> int:
    """The database's clock now. clock_timestamp(), not now(): now() is when the transaction began, before it waited for the row."""
    from sqlalchemy import BigInteger, cast, extract, func
    return int(db.scalar(select(cast(extract("epoch", func.clock_timestamp()) * 1000, BigInteger))))

def slot(v: dict, now: int, per_hour: int | None = None) -> tuple[int | None, dict]:
    """The rule alone: (held before this push, or None to hold it; the new value)."""
    n = per_hour or SECURITY_PER_HOUR
    if not isinstance(v, dict): v = {}      # a damaged row: counted as empty and repaired by the write
    num = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool) and abs(x) < 1e15   # noqa: E731
    # A stamp from the future is counted and becomes "now": never forgotten (that would lift the limit), and it can't hold it longer than an hour.
    at = v.get("at"); at = [int(min(t, now)) for t in (at if isinstance(at, list) else []) if num(t) and t > now - 3_600_000]
    held = int(v["held"]) if num(v.get("held")) and v["held"] > 0 else 0
    if len(at) >= n: return None, {"at": at, "held": held + 1}
    return held, {"at": at + [now], "held": 0}

BYE = ("You were signed out on this phone", "If this wasn't you, secure your account.")
BYES = {"out": BYE, "deleting": ("Your LoopVib account is set to be deleted", "If this wasn't you, sign in to stop it."), "deleted": ("LoopVib", "Your LoopVib account was deleted.")}   # and the kinds of security_push.EVENTS, in their own words
def mark(token: str, uid: str) -> str:
    """Whose push it is, for that phone alone: it knows its token and the ids of its accounts and works out the same (mobile/src/lib/pushOpen.ts, one shared example in both tests).
    The person's id itself isn't given to the push provider."""
    import base64, hashlib
    return base64.urlsafe_b64encode(hashlib.sha256(f"{token}:{uid}".encode()).digest()).decode()[:22]

def farewell(uid: str, tokens: list[str], words: str = "out"): _submit(_farewell, uid, tokens, words)
def _farewell(uid: str, tokens: list[str], words: str = "out"):
    """The last line a phone gets when someone else ended its sign-in (session_end). Fixed words, no data. Limited PER PHONE: one person's made-up tokens
    can't use up the limit of a real one. Like the other security pushes it goes out whatever is switched off. The tokens are gone already: nothing is retried."""
    import hashlib
    from .security_push import EVENTS
    title, body = BYES.get(words) or EVENTS[words]
    def free(t):
        try: return _security_slot(uid, f"{title}:{hashlib.sha256(t.encode()).hexdigest()}") is not None
        except Exception as e: log.warning("security push limit not checked (%s)", type(e).__name__); return True
    db = SessionLocal()
    try:
        rows = set(db.scalars(select(M.PushToken.token).where(M.PushToken.token.in_(tokens)))); db.rollback()
        tokens = [t for t in tokens if t not in rows]   # still there: not deleted after all, or registered again
        if words != "deleted": tokens = [t for t in tokens if free(t)]   # of a deleted person nothing is written: no limit row, no send record
        tokens = tokens[:20]
        if not tokens: return
        from .routes_integrations import get_config
        cfg = get_config(db, "expo") or {}; hdr = {"Accept": "application/json", "Content-Type": "application/json"}
        if cfg.get("accessToken"): hdr["Authorization"] = f"Bearer {cfg['accessToken']}"
        msgs = [{"to": t, "title": title, "body": body, "data": {}, "sound": "default", "channelId": "account", "priority": "high"} for t in tokens]
        try:
            db.commit()      # nothing is held while Expo is asked
            r = httpx.post(EXPO_URL, json=msgs, headers=hdr, timeout=10); tk = (r.json() or {}).get("data") if r.status_code == 200 else None
            if not isinstance(tk, list): tk = [{"message": f"HTTP {r.status_code}"}] * len(msgs)
        except (httpx.HTTPError, ValueError) as e: tk = [{"message": f"Expo unreachable ({type(e).__name__})"}] * len(msgs)
        for x in [] if words == "deleted" else (tk + [{"message": "no ticket"}] * len(msgs))[:len(msgs)]:
            ok = isinstance(x, dict) and x.get("status") == "ok"
            db.add(M.PushSend(user_id=uid, kind="security", provider="expo", status="sent" if ok else "failed", error="" if ok else str((x.get("message") if isinstance(x, dict) else None) or "error")[:300]))
        db.commit()
    except Exception as e:
        log.warning("sign-out push failed (%s)", type(e).__name__); db.rollback()
    finally: db.close()

PAUSE_MAX_MIN = 7 * 24 * 60

def paused_until(settings: dict | None, now: int) -> int | None:
    """When the pause ends, or None. A stored value that isn't a time within the limit is no pause: people get their notifications."""
    t = (settings or {}).get("pushPausedUntil")
    return t if type(t) is int and now < t <= now + PAUSE_MAX_MIN * 60_000 else None

def push_budget(settings: dict | None) -> int | None:
    """Pushes an hour the person allows, or None for no limit. Anything that isn't 1-60 is no limit."""
    p = (settings or {}).get("push"); n = p.get("budgetPerHour") if isinstance(p, dict) else None
    return n if type(n) is int and 1 <= n <= 60 else None

def _drop(db: Session, token: str):
    """A phone that isn't registered any more. Held by an erasure or a sign-out: it goes with that, and no push worker waits for it."""
    if t := db.scalar(select(M.PushToken).where(M.PushToken.token == token).with_for_update(skip_locked=True)): db.execute(delete(M.PushToken).where(M.PushToken.token == t.token)); _drop_caps(db, [token])

def _send_notice(uid: str, n: dict):
    camp = n["kind"] == "campaign"      # no section, and the id its delivery report counts by
    data = {"route": n.get("route"), "params": n.get("params"), "kind": n["kind"], "noticeId": n.get("id"), **({"campaign": (n.get("params") or {}).get("campaign")} if camp else {})}
    _send(uid, n["kind"], n["title"], n.get("body") or "", data, False, None if camp else n.get("module"), **({"by": n["by"]} if n.get("by") else {}))

# ---------------- R125 data minimisation (Expo's servers are abroad) ----------------
import re as _re
_EMAIL = _re.compile(r"[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63}){1,8}")      # the longest an address may be: no text can make this slow
_PHONE = _re.compile(r"(\+?\d[\d\s-]{8,}\d)")
_ID = _re.compile(r"^[A-Za-z0-9_.:-]{1,60}$")
DATA_KEEP = {"ringId", "ringSecs", "kind", "route", "params", "sound", "vibration", "noticeId", "category"}
PARAMS_KEEP = {"id", "convId", "postId", "userId", "loopId", "sparkId", "townId", "ticketId", "callId", "commentId", "orderId", "formId", "tab", "urgent", "media", "ring", "meetingId", "open", "walk"}   # walk: a walk home opens its own page, not a call for help (walk_home.py). media, ring: a group call rings first, and as the voice or video call it is


def _scrub(t: str) -> str:
    return _PHONE.sub("•••", _EMAIL.sub("•••", (t or "")[:2000]))      # at most 180 letters of it are ever shown


SYSTEM_WORDS = {"security", "reminder"}   # written by the server, not by another person (a digest's body is other people's notices: never)
# Hush: kinds whose title is who it is from (or the chat's name); of any other kind the title may be the person's own words (a planner event, an add-on), so it stays here
SIDELESS = ALWAYS | {"safety", "payment", "approval", "copyright"}      # safety, money and account words that come from a chat: never held with Hush off
GLOW_ONLY = {"reaction", "comment", "like", "blink", "post", "live", "collection", "learn"}
HUSH_NAMED = {"message", "mention", "friend", "ping", "town", "status", "call", "call_invite", "group_call", "orbit"}
GLOW_WORDS = {"like": "New like", "reaction": "New reaction", "comment": "New comment", "mention": "You were mentioned", "follow": "New follower",
              "follow_request": "New follow request", "follow_accepted": "Follow request accepted", "friend": "New friend request", "blink": "New Blink",
              "post": "New post", "live": "A live has started", "store_order": "New order. Open LoopVib to answer.", "driver_job": "New delivery. Open LoopVib to answer.",
              "orders": "News about an order, a ride or a booking", "meeting": "News about a meeting or a booking", "hiring": "News about a job", "rji": "RAJI has something for you"}
# Titles of kind "orders" that our own code writes word for word (no name, place or amount in them): these may stand on a locked screen, because the person has to act on them now
PLAIN_ORDERS = {"Order accepted", "Packed", "On the way", "Delivered", "The store can't take this order", "Order cancelled", "Your order went back to the store", "New order", "A buyer asks to cancel", "The store can't cancel it", "Sorry, your order is late", "Running late",
                "Your order goes back to the store", "Your driver is at the door", "Leave it with a neighbour?", "The buyer said yes", "The buyer said no", "New delivery", "A delivery for you", "The order was cancelled", "An order came back", "New parcel on your way", "Your parcel was cancelled",
                "Lift confirmed", "Your driver is here", "You have arrived", "Order done", "Lift cancelled", "Nobody could take it", "The way changed", "A stop was added", "New booking", "Your booking ended", "New request", "Your request ended", "Nobody is free yet"}


# Walk me home, for who gets an ordinary push: what it is about, never who (the name only where previews are on)
WALK_WORDS = {"please": "A friend asks you to stay with them on their way", "letgo": "A friend let go of the button and did not answer. Open LoopVib", "lost": "We lost touch with a friend's phone. Open LoopVib", "help": "A friend needs help. Open LoopVib",
              "time": "A friend's walk: the time is over. Open LoopVib", "closed": "A friend's walk has ended. Open LoopVib", "home": "A friend's walk has ended", "stop": "A friend's walk has ended", "fine": "News about a friend's walk", "back": "News about a friend's walk", "answer": "A friend answered you"}

def minimise(module: str | None, kind: str, title: str, body: str, data: dict | None, preview: bool = False) -> tuple[str, str, dict]:
    """R125: the one place a push is shaped before it goes to Expo. Hush (every module but social): body 'New message' (or 'Incoming call'), never the
    words; the title only as the person's own settings show it (sender, or 'LoopVib' when they hide senders); the app fetches the rest by id after it opens. Glow: the line shown, with any email or phone number taken out. data: only ids and app hints."""
    d = data if isinstance(data, dict) else {}
    out = {k: v for k, v in d.items() if k in DATA_KEEP and k != "params" and (isinstance(v, (bool, int)) or (isinstance(v, str) and _ID.match(v)))}
    p = d.get("params") if isinstance(d.get("params"), dict) else {}
    keep = {k: v for k, v in p.items() if k in PARAMS_KEEP and (isinstance(v, (bool, int)) or (isinstance(v, str) and _ID.match(v)))}
    if keep: out["params"] = keep
    if (module not in (None, "social") or CATEGORY.get(kind) == "calls") and kind not in ALWAYS:      # the title is what the person chose to show (hush_gate: sender or 'LoopVib'), never the words
        return (_scrub(title)[:100] if kind in HUSH_NAMED else "LoopVib") or "Hush", ("You have a reminder" if kind == "reminder" else "Missed call" if kind == "call" else "Incoming call" if CATEGORY.get(kind) == "calls" else "New message"), out
    if kind == "digest" and not preview: return _scrub(title)[:100], "Open LoopVib to see them", out      # the title is a count
    if kind in ALWAYS or preview: return _scrub(title)[:100], _scrub(body)[:180], out
    if p.get("walk") is True and p.get("kind") in WALK_WORDS: return "LoopVib", WALK_WORDS[p["kind"]], out
    return "LoopVib", title if kind == "orders" and title in PLAIN_ORDERS else GLOW_WORDS.get(kind) or "Something new for you", out      # R125 (vibeloop5 MED): no name, no user-written text leaves India unless the owner turns previews on


def waiting_words(db, u: M.User, data: dict) -> str | None:
    """"3 new messages": how many wait for this person in that chat (features.pushCounts, OFF). A number only, never words. None = say "New message":
    one message, previews or sender names switched off, a locked chat that shows no preview, or a chat that isn't named here any more (Hidden Vault).
    A muted chat sends no push at all (routes_chat)."""
    from .realtime import feature
    cid = ((data or {}).get("params") or {}).get("id")
    if not cid or not feature(db, u, "pushCounts"): return None
    n = ((u.settings or {}).get("hush") or {}).get("notif") or {}
    if n.get("previews") is False or n.get("senders") is False: return None
    c = db.get(M.Conv, cid)
    if c is None or u.id not in (c.members or []): return None
    from . import private_chats as PCx
    if PCx.no_preview(db, u, c): return None
    from .routes_chat import live_filter, my_state
    # the rows of routes_chat.unread_count, but never more than 100 of them: this runs for each push, and above 99 the words are the same
    rows = (select(M.ChatMsg.id).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.sender != u.id, M.ChatMsg.at > my_state(c, u.id).get("lastRead", 0),
                                       M.ChatMsg.deleted == False, live_filter(M.now_ms())).limit(100).subquery())  # noqa: E712
    n = db.scalar(select(func.count()).select_from(rows)) or 0
    return None if n < 2 else "99+ new messages" if n > 99 else f"{n} new messages"


WENT_OUT = ("sent", "delivered")      # a push that went out is "sent" for about 20 seconds, then "delivered" (_receipts): every count of sent ones takes both
UNLIMITED = ("calls", "account")      # never held back by budgetPerHour
UNCAPPED = {"messages", "calls", "money", "account", "location"}

def notify_hold(db, u: M.User, kind: str, force: bool = False) -> str | None:
    """'sandboxed' when the notification sandbox is on (nothing is sent), 'capped' when this person already got today's
    allowance of social/marketing pushes, else None. Essential categories are never capped."""
    import os
    from .user_app import setting
    if os.environ.get("NOTIFY_SANDBOX") == "1" or setting(db, "safety.pushSandbox"): return "sandboxed"
    cap = int(setting(db, "limits.pushDailyCapSocial") or 0)
    if cap and not force and CATEGORY.get(kind, "account") not in UNCAPPED:
        day0 = (M.now_ms() + 19_800_000) // 86_400_000 * 86_400_000 - 19_800_000      # midnight in India
        social = [k for k, c in CATEGORY.items() if c not in UNCAPPED]
        n = db.scalar(select(func.count()).select_from(M.PushSend).where(M.PushSend.user_id == u.id, M.PushSend.status.in_(WENT_OUT),
                                                                         or_(M.PushSend.kind.in_(social), M.PushSend.kind.startswith("c:")), M.PushSend.at >= day0)) or 0
        if n >= cap: return "capped"
    return None

def campaign_kind(cid: str) -> str: return f"c:{cid}"[:20]      # push_sends.kind of one campaign's pushes


def _gate(db, u: M.User, uid: str, kind: str, title: str, body: str, data: dict, module: str | None, by: str | None, toks: list) -> tuple[str | None, str, str]:
    """The person's own rules for a push that isn't forced, in order. (why it stops, or None; the title and body to show)."""
    from .realtime import feature
    from .v2common import prof
    hush = kind not in SIDELESS and (module == "chat" or kind in HUSH_NAMED - {"orbit"} | {"screenshot", "mood"}); glow = kind in GLOW_ONLY and module in (None, "social")
    if hush or glow:      # a side the admin switched off sends nothing to a phone
        from .config_resolver import resolve
        mods = resolve(db, u)["modules"]
        if hush and mods.get("chat") is not True or glow and mods.get("social") is not True: return "module_off", title, body
    if by and kind in GLOW_WORDS and module in (None, "social"):      # somebody this person muted in Glow (the notice in the app stays; Hush has its own mutes)
        from .content_prefs import active, muted_author
        if muted_author(active(db, u), by, "notifications"): return "off", title, body
    if not feature(db, u, "push"): return "push_off", title, body
    if kind in MORE and feature(db, u, "pushMoreKinds") is not True: return "type_off", title, body
    if module == "social" and prof(u)["focus_social_muted"]: return "focus", title, body  # Focus Switch
    from . import notif_rules as NR  # CAT10K M024: priority contacts, mention-only groups, sounds, Glow digest
    vip = NR.is_priority(db, u, module, data)  # priority contacts break through quiet hours and focus modes
    urgent = bool(((data or {}).get("params") or {}).get("urgent")) and (((u.settings or {}).get("hush") or {}).get("allowUrgent") == "friends")  # P05
    if not vip and not urgent and in_quiet_hours(u.settings or {}):
        NR.hold_for_quiet(db, u, kind, title); return "quiet_hours", title, body        # R72: delivered after the window (features.quietHoldDeliver), else as before
    if paused_until(u.settings, M.now_ms()) and not urgent and (kind in CAN_WAIT or CATEGORY.get(kind, "account") != "account"): return "paused", title, body  # curated #038: one-tap pause; account and security notices still arrive
    budget = push_budget(u.settings)  # proposal P10: you set the ceiling; calls + account alerts are exempt
    if budget and not urgent and CATEGORY.get(kind, "account") not in UNLIMITED:
        limited = [k for k, c in CATEGORY.items() if c not in UNLIMITED]      # a call or an account alert doesn't use up the hour either
        ntok = max(1, sum(1 for t in toks if t.provider == "expo"))
        sent = db.scalar(select(func.count()).select_from(M.PushSend).where(M.PushSend.user_id == uid, M.PushSend.status.in_(WENT_OUT), or_(M.PushSend.kind.in_(limited), M.PushSend.kind.startswith("c:")), M.PushSend.at > M.now_ms() - 3_600_000)) or 0
        if sent >= budget * ntok: return "hourly_limit", title, body  # still in the in-app notifications list
    return _gate_more(db, u, kind, title, body, data, module, vip)


def _gate_more(db, u: M.User, kind: str, title: str, body: str, data: dict, module: str | None, vip: bool) -> tuple[str | None, str, str]:
    """_gate, from focus modes on: the person's switches, notification rules, digest, quiet time and the Hush preview rule."""
    from . import notif_rules as NR
    from . import focus_modes as FM  # CAT10K M025: active focus mode holds back pushes except allowed people/chats
    if not vip and not FM.gate(db, u, module, data): db.commit(); return "focus", title, body
    if (((u.settings or {}).get("push") or {}).get(CATEGORY.get(kind, "account"))) is False: return "category_off", title, body   # per-category switch
    if (((u.settings or {}).get("activity") or {}).get(kind)) is False and kind not in ESSENTIAL: return "type_off", title, body   # per-type switch (§22)
    if not NR.allow(db, u, kind, module, data): return "rules", title, body
    if kind == "addon":
        from .feature_center import silent
        if silent(db, u, data): return "feature_off", title, body      # R152: this add-on's notifications, by the admin or by the person
    if not vip and NR.hold_for_digest(db, u, kind, module, title): return "digest", title, body
    if not vip and __import__("app.handy_live", fromlist=["evening"]).evening(db, u, kind, module): return "evening", title, body      # the buzz budget (OFF)
    from .routes_wellbeing import quiet_now   # after the digest: what comes in the quiet time stands in it
    if not vip and quiet_now(db, u, data): return "quiet_hours", title, body
    if module != "social":
        gate = hush_gate(db, u, kind, data)
        if gate is False: return "hush_off", title, body
        if gate in ("nopreview", "private"):
            body = "New message"
            if kind == "addon" or gate == "private": title = "LoopVib"  # add-on titles carry chat content; "private" hides the sender/chat too
    return None, title, body


def _ask_expo(db, msgs: list, hdr: dict, line: dict | None, n: int) -> list:
    """Expo's answer, one ticket per phone; an error ticket for each when Expo can't be reached or said no."""
    try:
        if line is not None and line.get("down"): raise ValueError("no answer a moment ago")
        db.commit()      # nothing is held while Expo is asked
        r = httpx.post(EXPO_URL, json=msgs, headers=hdr, timeout=10)
        tickets = (r.json() or {}).get("data") if r.status_code == 200 else None
        if not isinstance(tickets, list): tickets = [{"status": "error", "message": f"HTTP {r.status_code}"}] * n
    except (httpx.HTTPError, ValueError) as e:
        if line is not None and isinstance(e, httpx.HTTPError): line["down"] = True
        tickets = [{"status": "error", "message": f"Expo unreachable ({type(e).__name__})"}] * n
    return tickets


def _rows(db, uid: str, kind: str, as_kind: str, camp, title: str, body: str, full: dict, module: str | None, force: bool, _retrying: bool,
          by: str | None, only_row: int | None, expo: list, tickets: list, said: str) -> tuple[str, list]:
    """One push_sends row per phone from its ticket; a dead phone is dropped, a passing failure kept as a dead letter. (said, receipts to fetch)."""
    pending = []
    for t, tk in zip(expo, tickets):
        ok = isinstance(tk, dict) and tk.get("status") == "ok"
        errc = "" if ok else str((tk.get("details") or {}).get("error") or tk.get("message") or "error")[:300]
        row = db.get(M.PushSend, only_row, with_for_update=True) if camp and _retrying and only_row else None      # the row this device's failure wrote: counted once
        if row and (row.user_id, row.kind) == (uid, as_kind): row.status, row.error = "sent" if ok else "failed", errc
        else: row = M.PushSend(user_id=uid, kind=as_kind, provider="expo", status="sent" if ok else "failed", error=errc); db.add(row)
        if ok: said = "sent"
        if errc == "DeviceNotRegistered": _drop(db, t.token)
        elif not ok and not _retrying:   # EM-21-031: temporary failure -> dead-letter queue, retried with backoff
            if camp: db.flush()
            if _keep_letter(db, uid, kind, title, body, {**full, "campaign": camp} if camp else full, module, force, errc, by, {"tokenKey": _cap(t.token), "row": row.id} if camp else None) and said == "none": said = "stored"
        if ok and tk.get("id"): pending.append((row, tk["id"], t.token))
    return said, pending


def _deliver(db, u: M.User, uid: str, kind: str, as_kind: str, camp, title: str, body: str, data: dict, full: dict, module: str | None, force: bool,
             _retrying: bool, line: dict | None, by: str | None, only_row: int | None, toks: list) -> str:
    """Hands the push to Expo for each Expo phone and writes one push_sends row per phone. "sent", "stored" (dead letter) or "none"."""
    said = "none"
    expo = [t for t in toks if t.provider == "expo"]
    for t in toks:
        if t.provider != "expo" and not _retrying: db.add(M.PushSend(user_id=uid, kind=as_kind, provider=t.provider, status="skipped", error="FCM sending not configured — use Expo tokens"))
    if expo:
        from .routes_integrations import get_config
        cfg = get_config(db, "expo") or {}
        hdr = {"Accept": "application/json", "Content-Type": "application/json"}
        if cfg.get("accessToken"): hdr["Authorization"] = f"Bearer {cfg['accessToken']}"
        cat = CATEGORY.get(kind, "account")
        from . import notify_look as NL      # owner GO 15 Dec (features.notifyLook, OFF): logo tile, source label, reply/read, grouping, badge, lock-screen privacy
        nl = NL.shape(db, u, kind, module, title, body, data, force); extra: dict = {}
        if nl and nl[0] == "drop": return "none"
        if nl: title, body, data, extra = nl
        from . import notif_rules as NR
        snd, vib = NR.style(db, u, data) if not force else ("default", "default")
        still = set()
        if not force and __import__("app.handy_live", fromlist=["hush"]).hush(db, u, kind, data): snd, vib, still = "none", "off", with_safety(db, [t.token for t in expo], QUIET_CHANNEL)      # one buzz for a burst, kinds made quiet (OFF)
        data = {**data, **({"vibration": vib} if vib != "default" else {}), **({"sound": snd} if snd not in ("default", "none") else {})}  # app plays its bundled tone
        alarm = is_alarm(full, force); loud = with_safety(db, [t.token for t in expo]) if alarm else set()
        rid, rings, tone = data.get("ringId"), set(), CALL_RING if kind == "call_invite" else RING_CHANNEL
        if rid:      # orders that ring: loud, short-lived, and the same line on an iPhone is replaced, not added
            rings = with_safety(db, [t.token for t in expo], tone); extra = {**extra, "ttl": max(5, int(data.get("ringSecs") or 30)), "collapseId": f"ring-{rid}"[:64]}
            if full.get("ringAgain"): expo = [t for t in expo if t.platform == "ios" and t.token in rings]
            if not expo: return "none"
        plain = {k: v for k, v in data.items() if k not in ("ringId", "ringSecs")} if tone == CALL_RING else data      # an older app would ring a call as "New order": it gets the usual notice
        msgs = [{"to": t.token, "title": title[:100], "body": body[:180], "data": {**(data if t.token in rings else plain), "for": mark(t.token, uid)}, "sound": None if snd == "none" else "default", "channelId": SAFETY_CHANNEL if t.token in loud else tone if t.token in rings else QUIET_CHANNEL if t.token in still else cat,
                 "priority": "high" if cat in ("messages", "calls") or alarm or rid else "default", **extra, **({"sound": "ring.wav"} if t.token in rings and snd != "none" else {})} for t in expo]
        tickets = _ask_expo(db, msgs, hdr, line, len(expo))
        said, pending = _rows(db, uid, kind, as_kind, camp, title, body, full, module, force, _retrying, by, only_row, expo, tickets, said)
        db.flush()
        if pending and not SYNC: _later([(r.id, tid, tok) for r, tid, tok in pending], hdr, uid, full)   # tests call _receipts directly
    return said


def _send(uid: str, kind: str, title: str, body: str, data: dict, force: bool = False, module: str | None = None, _retrying: bool = False, strict: bool = False, line: dict | None = None, by: str | None = None, only: str | None = None, only_row: int | None = None) -> str:
    """"sent": Expo took it for at least one phone. "stored": a dead letter will try again. "none": nothing went out (no phone, switched off ...).
    strict: a database error is raised, not only logged (Safe Arrival must know). line: shared by several sends; once Expo didn't answer, the next ones are stored at once."""
    db = SessionLocal(); said = "none"
    camp = (data or {}).get("campaign") if kind == "campaign" else None; as_kind = campaign_kind(camp) if camp else kind
    def no(why: str) -> str:
        """Nothing goes out. A campaign writes down why (GET /admin/campaigns/{id}/delivery); other kinds stay out of push_sends. A retry doesn't count the person again."""
        if camp and not _retrying: db.add(M.PushSend(user_id=uid, kind=as_kind, provider="-", status="skipped", error=why)); db.commit()
        return said
    try:
        u = db.get(M.User, uid)
        if not u: return no("account_unavailable")
        from .session_end import live
        toks = live(db, u)   # only phones that are still signed in; suspended and deleted people have none
        from .duress import push_tokens; toks = push_tokens(db, uid, toks, data)   # never a hidden chat's push to a decoy session's phone
        if camp and _retrying:      # a campaign is one push per device: only the device that failed, and only while the person still agrees
            from .consents import marketing_ok
            toks = [t for t in toks if only and _cap(t.token) == only] if uid in marketing_ok(db, {uid}) else []
        if not toks: return no("account_unavailable" if u.suspended or (u.settings or {}).get("deletedAt") else "no_device")
        force = force or kind in ALWAYS   # a retry from the dead-letter queue arrives without force
        if not force:
            why, title, body = _gate(db, u, uid, kind, title, body, data, module, by, toks)
            if why: return no(why)
        # India pricing/payments §9: money pushes never show amounts or names on the lock screen — the in-app notice keeps the detail.
        if CATEGORY.get(kind, "account") == "money": title, body = "LoopVib", "You have a payment update — open the app to see it."
        # India-only admin spec §11: sandbox never sends; social/marketing pushes respect a daily cap.
        try: held = notify_hold(db, u, kind, force)
        except Exception as e: log.warning("push sandbox/cap not checked (%s)", type(e).__name__); held = None   # as before this rule: it goes out
        if held:
            for t in toks: db.add(M.PushSend(user_id=uid, kind=as_kind, provider=t.provider, status=held, error=f"{CATEGORY.get(kind, 'account')}: {title[:60]}"))
            db.commit(); return said
        from .vault_privacy import push_text   # R114 port: a chat in someone's Hidden Vault is never named in a push
        title, body, data = push_text(db, uid, title, body, data)
        from .push_lang import localise; title, body = localise(db, u, title, body, kind)      # L305 (OFF): the person's reviewed language
        from .user_app import setting as _setting
        system = (force and kind != "digest") or kind in SYSTEM_WORDS      # the server's own words (alarms, digests, reminders, security): kept, scrubbed of contact details
        full = data      # what it is about (an alarm, whose arrival) is read from this one, here and at a retry; Expo gets only the minimised copy
        title, body, data = minimise(module, kind, title, body, data, system or bool(_setting(db, "privacy.pushPreview")))   # R125: what leaves for Expo's servers abroad: no message text, nothing beyond the shown line
        if kind == "message" and body == "New message":
            try:
                with db.begin_nested(): body = waiting_words(db, u, data) or body
            except Exception as e: log.warning("waiting messages not counted (%s)", type(e).__name__)      # the push still goes out
        said = _deliver(db, u, uid, kind, as_kind, camp, title, body, data, full, module, force, _retrying, line, by, only_row, toks)
        db.commit(); return said
    except Exception as e:
        if strict: db.rollback(); raise
        log.warning("push send failed (%s)", type(e).__name__); db.rollback(); return "none"
    finally: db.close()

def _receipts(items: list, hdr: dict, uid: str | None = None, data: dict | None = None, got: dict | None = None):
    """Expo receipts ~20 s later: "sent" (accepted by Expo) becomes "delivered" (handed to FCM/APNs) or "failed" with the
    reason (e.g. InvalidCredentials = Firebase key missing in Expo, DeviceNotRegistered = token removed)."""
    if got is None: got = _ask_receipts([tid for _, tid, _ in items], hdr)
    db = SessionLocal()
    try:
        for rid, tid, tok in items:
            rc = got.get(tid); row = db.get(M.PushSend, rid)
            if not rc or not row: continue
            if rc.get("status") == "ok": row.status = "delivered"
            else:
                row.status = "failed"; row.error = str((rc.get("details") or {}).get("error") or rc.get("message") or "error")[:300]
                if row.error == "DeviceNotRegistered": _drop(db, tok)
        db.commit()
        if uid and items and all((x := db.get(M.PushSend, rid)) is not None and x.status == "failed" for rid, _, _ in items):
            from .safe_arrival import not_delivered
            not_delivered(db, uid, data or {})   # the ticket was good, the phone never got it
    except Exception as e:
        log.warning("push receipts failed (%s)", type(e).__name__); db.rollback()
    finally: db.close()

class PushPrefs(BaseModel):
    messages: bool | None = None; calls: bool | None = None; social: bool | None = None
    money: bool | None = None; location: bool | None = None; account: bool | None = None
    budgetPerHour: int | None = Field(default=None, ge=0, le=60)  # P10: 0 = no limit
# ---------- HUSH & GLOW social spec §22 (vibeloop4): notification types + preferences ----------
LABELS = {"comment": "Comments on your posts", "reaction": "Reactions", "mention": "Mentions", "follow": "New followers", "follow_request": "Follow requests",
          "follow_accepted": "Accepted follow requests", "blink": "Blink replies", "post": "Posts from people you follow", "friend": "Friend requests",
          "message": "Messages", "ping": "Pings", "town": "Hood activity", "status": "Moods", "call": "Calls", "group_call": "Group calls",
          "gift": "Gifts", "tip": "Tips", "payment": "Payments", "subscription": "Subscriptions", "earning": "Earnings", "orbit": "Live location shares",
          "reminder": "Reminders", "campaign": "News from LoopVib",
          "biz_update": "Updates from businesses you follow", "biz_reply": "Replies to your business enquiries", "biz_order": "Shop orders", "onetap_request": "One Tap requests", "store_order": "New orders of my store", "driver_job": "New delivery jobs",
          "orders": "Orders, deliveries, lifts and bookings", "meeting": "Meetings", "hiring": "Jobs and applicants", "rji": "RAJI: reminders and questions", "festival": "Festival greetings"}
ESSENTIAL = {"copyright", "approval", "test", "call", "payment"}   # security, legal and money confirmations can't be turned off

BIZ_SWITCH = {"biz_update": "bizNotifyUpdates", "biz_reply": "bizNotifyReply", "biz_order": "bizNotifyOrders", "onetap_request": "oneTap", "store_order": "shopRing", "driver_job": "shopRing", "festival": "festivalNotice", **dict.fromkeys(MORE, "pushMoreKinds"), "orders": ("shop", "lift")}

@router.get("/me/notification-types")
def notification_types(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .business_notify import CONSENT
    from .adult import is_minor
    from .realtime import feature
    act = (u.settings or {}).get("activity") or {}; cats = ((u.settings or {}).get("push") or {})
    out = {}
    for kind, cat in CATEGORY.items():
        if kind in ("test", "copyright", "approval", "like", "call_invite", "business"): continue
        need = BIZ_SWITCH.get(kind)
        if need and not any(feature(db, u, f) is True for f in ((need,) if isinstance(need, str) else need)): continue      # R169 s11: listed only while the admin switch is on
        if kind in CONSENT and is_minor(u): continue      # under-18s never get business marketing
        out.setdefault(cat, []).append({"kind": kind, "label": LABELS.get(kind, kind.replace("_", " ").title()), "on": act.get(kind) is True if kind in CONSENT else act.get(kind) is not False,
                                        "locked": kind in ESSENTIAL, "categoryOn": cats.get(cat) is not False})
    return {"categories": out}

class TypesIn(BaseModel): types: dict[str, bool]

@router.put("/me/notification-types")
def set_notification_types(b: TypesIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    bad = [k for k in b.types if k not in CATEGORY]
    if bad: raise HTTPException(400, f"Unknown notification type: {bad[0]}")
    locked = [k for k, v in b.types.items() if v is False and k in ESSENTIAL]
    if locked: raise HTTPException(400, f"{LABELS.get(locked[0], locked[0])} can't be turned off")
    from .business_notify import CONSENT
    from .adult import is_minor
    if is_minor(u) and any(v and k in CONSENT for k, v in b.types.items()): raise HTTPException(403, "Business updates are for adult accounts")
    from .private_account import fresh_settings; fresh_settings(db, u)   # the settings row, locked and read again, before it is changed
    act = dict((u.settings or {}).get("activity") or {}); act.update({k: bool(v) for k, v in b.types.items()})
    u.settings = {**(u.settings or {}), "activity": act}; db.commit()
    return notification_types(u, db)

@router.get("/me/push-prefs")
def get_push_prefs(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = ((u.settings or {}).get("push") or {})
    return {"categories": {c: p.get(c) is not False for c in CATEGORIES}, "budgetPerHour": p.get("budgetPerHour"),
            "devices": db.scalar(select(func.count()).select_from(M.PushToken).where(M.PushToken.user_id == u.id)) or 0,
            "quietHours": (u.settings or {}).get("quietHours") or {"on": False},
            "pausedUntil": paused_until(u.settings, M.now_ms())}
class PauseIn(BaseModel): minutes: int | None = Field(default=None, ge=1, le=PAUSE_MAX_MIN)  # None = resume now

@router.put("/me/push-pause")
def pause_push(b: PauseIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Curated #038: pause every non-urgent notification until a clear end time (security alerts still arrive)."""
    from .private_account import fresh_settings; fresh_settings(db, u)
    s = dict(u.settings or {}); s["pushPausedUntil"] = M.now_ms() + b.minutes * 60_000 if b.minutes else None
    u.settings = s; db.commit(); return {"pausedUntil": s["pushPausedUntil"]}

@router.put("/me/push-prefs")
def put_push_prefs(b: PushPrefs, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .private_account import fresh_settings; fresh_settings(db, u)
    s = dict(u.settings or {}); p = dict(s.get("push") or {})
    for c, v in b.model_dump(exclude_none=True).items(): p[c] = (int(v) or None) if c == "budgetPerHour" else bool(v)
    s["push"] = p; u.settings = s; db.commit(); return get_push_prefs(u, db)

class TokenIn(BaseModel):
    token: str = Field(min_length=8, max_length=300); platform: str = Field(pattern=r"^(ios|android|web)$"); provider: str = Field(default="expo", pattern=r"^(expo|fcm)$")
    channels: list[Annotated[str, Field(pattern=r"^[a-z_]{1,30}$")]] | None = Field(default=None, max_length=16)
@router.post("/push/token")
def add_token(b: TokenIn, u: M.User = Depends(current_user), sid: str | None = Depends(current_sid), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "push"): raise HTTPException(403, "Not enabled")
    if b.provider == "expo" and not (b.token.startswith("ExponentPushToken[") or b.token.startswith("ExpoPushToken[")): raise HTTPException(400, "Expo tokens look like ExponentPushToken[…]")
    if sid:   # waits for whatever is ending this sign-in right now, and doesn't register for one that has ended
        s = db.scalar(select(M.AuthSession).where(M.AuthSession.id == sid).with_for_update(read=True).execution_options(populate_existing=True))
        if not s or s.revoked_at: raise HTTPException(401, "Session ended — sign in again")
    t = db.get(M.PushToken, b.token, with_for_update=True, populate_existing=True)      # two registrations of one phone: one after the other
    if t: t.user_id, t.platform, t.provider, t.at, t.session_id = u.id, b.platform, b.provider, M.now_ms(), sid  # a device moves to the account signed in now
    else:
        if db.scalar(select(func.count()).select_from(M.PushToken).where(M.PushToken.user_id == u.id)) >= 10:
            from .session_end import live
            ok = {t.token for t in live(db, u)}   # phones that were signed out long ago don't use up the places
            db.execute(delete(M.PushToken).where(M.PushToken.user_id == u.id, M.PushToken.token.not_in(ok)), execution_options={"synchronize_session": False})
        if db.scalar(select(func.count()).select_from(M.PushToken).where(M.PushToken.user_id == u.id)) >= 10: raise HTTPException(409, "Too many devices (10)")
        db.add(M.PushToken(token=b.token, user_id=u.id, platform=b.platform, provider=b.provider, session_id=sid)); db.flush()
    _keep_caps(db, b.token, b.channels); db.commit(); return {"ok": True}

class TokenDel(BaseModel): token: str = Field(min_length=1, max_length=300)
@router.delete("/push/token")
def del_token(b: TokenDel, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    db.execute(delete(M.PushToken).where(M.PushToken.token == b.token, M.PushToken.user_id == u.id))
    if not db.get(M.PushToken, b.token, populate_existing=True): _drop_caps(db, [b.token])
    db.commit(); return {"ok": True}

from .perms import perm
STAFF = perm("ops")
@router.get("/admin/push/stats")
def push_stats(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    g = lambda col: dict(db.execute(select(col, func.count()).group_by(col)).all())
    since = M.now_ms() - 86_400_000
    last = dict(db.execute(select(M.PushSend.status, func.count()).where(M.PushSend.at > since).group_by(M.PushSend.status)).all())
    recent = db.scalars(select(M.PushSend).order_by(M.PushSend.id.desc()).limit(30)).all()
    users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_({r.user_id for r in recent})))} if recent else {}
    return {"tokens": {"total": db.scalar(select(func.count()).select_from(M.PushToken)) or 0, "byPlatform": g(M.PushToken.platform), "byProvider": g(M.PushToken.provider)},
            "last24h": {"sent": sum(last.get(s, 0) for s in WENT_OUT), "delivered": last.get("delivered", 0), "failed": last.get("failed", 0), "skipped": last.get("skipped", 0),
                        "heldBack": last.get("capped", 0) + last.get("sandboxed", 0)},
            "recent": [{"id": r.id, "userId": r.user_id, "handle": users[r.user_id].handle if r.user_id in users else None, "kind": r.kind, "ok": r.status in WENT_OUT,
                        "status": r.status, "error": r.error, "at": r.at} for r in recent]}

class TestIn(BaseModel): userId: str = Field(min_length=1, max_length=60)
@router.post("/admin/push/test")
def push_test(b: TestIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    u = db.get(M.User, b.userId)
    if not u:
        from .v2common import find_by_handle
        u = find_by_handle(db, b.userId)
    if not u: raise HTTPException(404, "Unknown user")
    n = db.scalar(select(func.count()).select_from(M.PushToken).where(M.PushToken.user_id == u.id)) or 0
    audit(db, a.handle, "push.test", u.id); db.commit()
    if n: queue(u.id, "test", "LoopVib test", "Push works on this device", {"kind": "test"}, force=True)
    return {"queued": bool(n), "tokens": n, "message": f"Queued to {n} device(s) — check Push Center for the result" if n else "That user has no push tokens yet"}


def send_now(uid: str, kind: str, title: str, body: str, data: dict, module: str | None = None, force: bool = False, only: str | None = None, row: int | None = None) -> bool:
    """EM-21-031 retry path: send synchronously; True if Expo accepted at least one device (no new dead letter on failure). Only its own outcome counts: another push to the same
    person in between must not make a failed retry look delivered."""
    return _send(uid, kind, title, body, data, force, module=module, _retrying=True, only=only, only_row=row) == "sent"
