"""v6 push: device tokens + Expo Push API sends in a background worker (never on the request path).
FCM tokens are stored but not sent to yet (logged as "skipped"). Every attempt is recorded in push_sends."""
import logging, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from .resilience import http as httpx  # EM-21-032 circuit breaker per provider host
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, func, delete
from sqlalchemy.orm import Session
from .db import get_db, SessionLocal
from . import models as M
from .security import current_user, require, audit

log = logging.getLogger("vibeloop")
router = APIRouter()
from . import campaigns as _CMP  # noqa: E402  ADMIN-7
router.include_router(_CMP.router)
EXPO_URL = "https://exp.host/--/api/v2/push/send"
POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="vl-push")
SYNC = False  # tests: run sends inline
# kind → category. The category is the Android channel and the user's per-category switch (settings.push.<category>).
CATEGORY = {"message": "messages", "mention": "social", "friend": "social", "ping": "messages", "town": "messages", "status": "messages",
            "call": "calls", "call_invite": "calls", "group_call": "calls",
            "reaction": "social", "comment": "social", "like": "social", "follow": "social", "follow_request": "social", "follow_accepted": "social",
            "blink": "social", "post": "social",
            "gift": "money", "earning": "money", "payment": "money", "subscription": "money", "business": "money", "tip": "money",
            "orbit": "location",
            "campaign": "social",  # ADMIN-7 marketing campaigns: off with the Social push switch
            "copyright": "account", "approval": "account", "test": "account",
            "reminder": "account", "digest": "social"}  # CAT10K planner task reminders + event alerts
CATEGORIES = ("messages", "calls", "social", "money", "location", "account")
PUSH_KINDS = set(CATEGORY)
RECEIPT_URL = "https://exp.host/--/api/v2/push/getReceipts"
RECEIPT_DELAY_SEC = 20

def _submit(fn, *a):
    if SYNC: fn(*a)
    else: POOL.submit(fn, *a)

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
        return True if n["previews"] else "nopreview"
    if kind in ("call", "call_invite") and not n["calls"]: return False
    if kind == "mood" and not n["moods"]: return False
    return True

def queue_notice(uid: str, n: dict):
    """Called after commit for every new Notice — decides in the worker whether it becomes a push."""
    if n.get("kind") in PUSH_KINDS: _submit(_send_notice, uid, n)

def queue(uid: str, kind: str, title: str, body: str, data: dict | None = None, force: bool = False): _submit(_send, uid, kind, title, body, data or {}, force)

PAUSE_MAX_MIN = 7 * 24 * 60

def paused_until(settings: dict | None, now: int) -> int | None:
    """When the pause ends, or None. A stored value that isn't a time within the limit is no pause: people get their notifications."""
    t = (settings or {}).get("pushPausedUntil")
    return t if type(t) is int and now < t <= now + PAUSE_MAX_MIN * 60_000 else None

def push_budget(settings: dict | None) -> int | None:
    """Pushes an hour the person allows, or None for no limit. Anything that isn't 1-60 is no limit."""
    p = (settings or {}).get("push"); n = p.get("budgetPerHour") if isinstance(p, dict) else None
    return n if type(n) is int and 1 <= n <= 60 else None

def _send_notice(uid: str, n: dict):
    _send(uid, n["kind"], n["title"], n.get("body") or "", {"route": n.get("route"), "params": n.get("params"), "kind": n["kind"], "noticeId": n.get("id")}, False, n.get("module"))

def _send(uid: str, kind: str, title: str, body: str, data: dict, force: bool = False, module: str | None = None, _retrying: bool = False):
    db = SessionLocal()
    try:
        toks = db.scalars(select(M.PushToken).where(M.PushToken.user_id == uid)).all()
        if not toks: return
        u = db.get(M.User, uid)
        if not u or u.suspended: return
        if not force:
            from .realtime import feature
            from .v2common import prof
            if not feature(db, u, "push"): return
            if module == "social" and prof(u)["focus_social_muted"]: return  # Focus Switch
            urgent = bool(((data or {}).get("params") or {}).get("urgent")) and (((u.settings or {}).get("hush") or {}).get("allowUrgent") == "friends")  # P05
            from . import notif_rules as NR  # CAT10K M024: priority contacts, mention-only groups, sounds, Glow digest
            vip = NR.is_priority(db, u, module, data)  # priority contacts break through quiet hours and focus modes
            if not vip and in_quiet_hours(u.settings or {}) and not urgent: return
            if paused_until(u.settings, M.now_ms()) and not urgent and CATEGORY.get(kind, "account") != "account": return  # curated #038: one-tap pause; account/security alerts still arrive
            budget = push_budget(u.settings)  # proposal P10: you set the ceiling; calls + account alerts are exempt
            if budget and not urgent and CATEGORY.get(kind, "account") not in ("calls", "account"):
                ntok = max(1, sum(1 for t in toks if t.provider == "expo"))
                sent = db.scalar(select(func.count()).select_from(M.PushSend).where(M.PushSend.user_id == uid, M.PushSend.status == "sent", M.PushSend.at > M.now_ms() - 3_600_000)) or 0
                if sent >= budget * ntok: return  # still in the in-app notifications list
            from . import focus_modes as FM  # CAT10K M025: active focus mode holds back pushes except allowed people/chats
            if not vip and not FM.gate(db, u, module, data): db.commit(); return
            if (((u.settings or {}).get("push") or {}).get(CATEGORY.get(kind, "account"))) is False: return   # per-category switch
            if not NR.allow(db, u, kind, module, data): return
            if not vip and NR.hold_for_digest(db, u, kind, module, title): return
            if module != "social":
                gate = hush_gate(db, u, kind, data)
                if gate is False: return
                if gate in ("nopreview", "private"):
                    body = "New message"
                    if kind == "addon" or gate == "private": title = "VibeLoop"  # add-on titles carry chat content; "private" hides the sender/chat too
        expo = [t for t in toks if t.provider == "expo"]
        for t in toks:
            if t.provider != "expo": db.add(M.PushSend(user_id=uid, kind=kind, provider=t.provider, status="skipped", error="FCM sending not configured — use Expo tokens"))
        if expo:
            from .routes_integrations import get_config
            cfg = get_config(db, "expo") or {}
            hdr = {"Accept": "application/json", "Content-Type": "application/json"}
            if cfg.get("accessToken"): hdr["Authorization"] = f"Bearer {cfg['accessToken']}"
            cat = CATEGORY.get(kind, "account")
            from . import notif_rules as NR
            snd, vib = NR.style(db, u, data) if not force else ("default", "default")
            data = {**data, **({"vibration": vib} if vib != "default" else {}), **({"sound": snd} if snd not in ("default", "none") else {})}  # app plays its bundled tone
            msgs = [{"to": t.token, "title": title[:100], "body": body[:180], "data": data, "sound": None if snd == "none" else "default", "channelId": cat,
                     "priority": "high" if cat in ("messages", "calls") else "default"} for t in expo]
            try:
                r = httpx.post(EXPO_URL, json=msgs, headers=hdr, timeout=10)
                tickets = (r.json() or {}).get("data") if r.status_code == 200 else None
                if not isinstance(tickets, list): tickets = [{"status": "error", "message": f"HTTP {r.status_code}"}] * len(expo)
            except (httpx.HTTPError, ValueError) as e: tickets = [{"status": "error", "message": f"Expo unreachable ({type(e).__name__})"}] * len(expo)
            pending = []
            for t, tk in zip(expo, tickets):
                ok = isinstance(tk, dict) and tk.get("status") == "ok"
                errc = "" if ok else str((tk.get("details") or {}).get("error") or tk.get("message") or "error")[:300]
                row = M.PushSend(user_id=uid, kind=kind, provider="expo", status="sent" if ok else "failed", error=errc); db.add(row)
                if errc == "DeviceNotRegistered": db.execute(delete(M.PushToken).where(M.PushToken.token == t.token))
                elif not ok and not _retrying:   # EM-21-031: temporary failure -> dead-letter queue, retried with backoff
                    from .deadletter import dead_letter
                    dead_letter(db, "push", f"{uid}:{kind}", {"uid": uid, "kind": kind, "title": title, "body": body, "data": data, "module": module}, errc)
                if ok and tk.get("id"): pending.append((row, tk["id"], t.token))
            db.flush()
            if pending and not SYNC: POOL.submit(_receipts, [(r.id, tid, tok) for r, tid, tok in pending], hdr)   # tests call _receipts directly
        db.commit()
    except Exception as e:
        log.warning("push send failed (%s)", type(e).__name__); db.rollback()
    finally: db.close()

def _receipts(items: list, hdr: dict):
    """Expo receipts ~20 s later: "sent" (accepted by Expo) becomes "delivered" (handed to FCM/APNs) or "failed" with the
    reason (e.g. InvalidCredentials = Firebase key missing in Expo, DeviceNotRegistered = token removed)."""
    if not SYNC: time.sleep(RECEIPT_DELAY_SEC)   # Expo asks to wait before fetching receipts
    db = SessionLocal()
    try:
        try:
            r = httpx.request("POST", RECEIPT_URL, json={"ids": [tid for _, tid, _ in items]}, headers=hdr, timeout=10)
            got = (r.json() or {}).get("data") or {} if r.status_code == 200 else {}
        except (httpx.HTTPError, ValueError): got = {}
        for rid, tid, tok in items:
            rc = got.get(tid); row = db.get(M.PushSend, rid)
            if not rc or not row: continue
            if rc.get("status") == "ok": row.status = "delivered"
            else:
                row.status = "failed"; row.error = str((rc.get("details") or {}).get("error") or rc.get("message") or "error")[:300]
                if row.error == "DeviceNotRegistered": db.execute(delete(M.PushToken).where(M.PushToken.token == tok))
        db.commit()
    except Exception as e:
        log.warning("push receipts failed (%s)", type(e).__name__); db.rollback()
    finally: db.close()

class PushPrefs(BaseModel):
    messages: bool | None = None; calls: bool | None = None; social: bool | None = None
    money: bool | None = None; location: bool | None = None; account: bool | None = None
    budgetPerHour: int | None = Field(default=None, ge=0, le=60)  # P10: 0 = no limit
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
    s = dict(u.settings or {}); s["pushPausedUntil"] = M.now_ms() + b.minutes * 60_000 if b.minutes else None
    u.settings = s; db.commit(); return {"pausedUntil": s["pushPausedUntil"]}

@router.put("/me/push-prefs")
def put_push_prefs(b: PushPrefs, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = dict(u.settings or {}); p = dict(s.get("push") or {})
    for c, v in b.model_dump(exclude_none=True).items(): p[c] = (int(v) or None) if c == "budgetPerHour" else bool(v)
    s["push"] = p; u.settings = s; db.commit(); return get_push_prefs(u, db)

class TokenIn(BaseModel):
    token: str = Field(min_length=8, max_length=300); platform: str = Field(pattern=r"^(ios|android|web)$"); provider: str = Field(default="expo", pattern=r"^(expo|fcm)$")
@router.post("/push/token")
def add_token(b: TokenIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "push"): raise HTTPException(403, "Not enabled")
    if b.provider == "expo" and not (b.token.startswith("ExponentPushToken[") or b.token.startswith("ExpoPushToken[")): raise HTTPException(400, "Expo tokens look like ExponentPushToken[…]")
    t = db.get(M.PushToken, b.token)
    if t: t.user_id, t.platform, t.provider, t.at = u.id, b.platform, b.provider, M.now_ms()  # a device moves to the account signed in now
    else:
        if db.scalar(select(func.count()).select_from(M.PushToken).where(M.PushToken.user_id == u.id)) >= 10: raise HTTPException(409, "Too many devices (10)")
        db.add(M.PushToken(token=b.token, user_id=u.id, platform=b.platform, provider=b.provider))
    db.commit(); return {"ok": True}

class TokenDel(BaseModel): token: str = Field(min_length=1, max_length=300)
@router.delete("/push/token")
def del_token(b: TokenDel, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    db.execute(delete(M.PushToken).where(M.PushToken.token == b.token, M.PushToken.user_id == u.id)); db.commit(); return {"ok": True}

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
            "last24h": {"sent": last.get("sent", 0), "failed": last.get("failed", 0), "skipped": last.get("skipped", 0)},
            "recent": [{"id": r.id, "userId": r.user_id, "handle": users[r.user_id].handle if r.user_id in users else None, "kind": r.kind, "ok": r.status == "sent",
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
    if n: queue(u.id, "test", "VibeLoop test", "Push works on this device", {"kind": "test"}, force=True)
    return {"queued": bool(n), "tokens": n, "message": f"Queued to {n} device(s) — check Push Center for the result" if n else "That user has no push tokens yet"}


def send_now(uid: str, kind: str, title: str, body: str, data: dict, module: str | None = None) -> bool:
    """EM-21-031 retry path: send synchronously; True if Expo accepted at least one device (no new dead letter on failure)."""
    from .db import SessionLocal
    with SessionLocal() as db:
        before = db.scalar(select(func.count()).select_from(M.PushSend).where(M.PushSend.user_id == uid, M.PushSend.status == "sent")) or 0
    _send(uid, kind, title, body, data, module=module, _retrying=True)
    with SessionLocal() as db:
        return (db.scalar(select(func.count()).select_from(M.PushSend).where(M.PushSend.user_id == uid, M.PushSend.status == "sent")) or 0) > before
