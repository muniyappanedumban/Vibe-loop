"""v6 realtime gateway: WebSocket /ws, in-process connection registry, optional Redis pub/sub fan-out.

publish(user_ids, event) is safe from sync request handlers (threadpool) and from async code: each socket remembers
the event loop it lives on and sends are scheduled there without waiting. With REDIS_URL set, events go through the
Redis channel "vl:rt" and every process delivers to its own sockets (one subscriber thread per process)."""
import asyncio, json, logging, threading, time, uuid
from .perms import perm
from collections import deque, Counter
import jwt
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends
from starlette.concurrency import run_in_threadpool
from sqlalchemy import event, select
from sqlalchemy.orm import Session
from .config import REDIS_URL, JWT_LEEWAY_SEC
from .db import SessionLocal, get_db
from . import models as M
from .security import decode_access, require

log = logging.getLogger("vibeloop")
router = APIRouter()
NODE = uuid.uuid4().hex[:8]
CHANNEL = "vl:rt"
MAX_FRAME = 64 * 1024
FRAMES_PER_SEC = 30
PRESENCE_KEY = "vl:on:"   # hash per user: node id → last heartbeat (unix s); shared across processes when REDIS_URL is set
PRESENCE_TTL = 90

class Conn:
    __slots__ = ("ws", "loop", "user_id", "tv", "sid", "exp", "dead", "ghost")
    def __init__(self, ws, loop, user_id, claims: dict | None = None):
        c = claims or {}; self.ws, self.loop, self.user_id = ws, loop, user_id
        self.tv, self.sid, self.exp, self.dead = c.get("tv", 0), c.get("sid"), c.get("exp"), False; self.ghost = False

class Hub:
    def __init__(self):
        self.lock = threading.Lock(); self.conns: dict[str, set[Conn]] = {}
        self.events = deque(maxlen=200_000)  # (ts, type) — honest in-process counters for the admin monitor
        self.redis = None; self.sub_started = False

    def add(self, c: Conn) -> bool:
        with self.lock:
            s = self.conns.setdefault(c.user_id, set()); first = not s; s.add(c); return first
    def remove(self, c: Conn) -> bool:
        with self.lock:
            s = self.conns.get(c.user_id, set())
            if c not in s: return False        # taken out already: whoever did that has said "offline"
            s.discard(c)
            if not s: self.conns.pop(c.user_id, None); return True
            return False
    def online_local(self, uid: str) -> bool:
        with self.lock: return bool(self.conns.get(uid))
    def online(self, uid: str) -> bool:
        """Connected to this process, or (REDIS_URL) to any process whose heartbeat is fresh. Redis down → local answer."""
        if self.online_local(uid): return True
        if not REDIS_URL: return False
        try:
            cut = time.time() - PRESENCE_TTL
            return any(float(v) > cut for v in self._redis().hvals(PRESENCE_KEY + uid))
        except Exception as e:
            log.warning("realtime presence lookup failed (%s)", type(e).__name__); return False

    def mark(self, uid: str, on: bool):
        """Record this node's presence for uid in Redis (blocking: call from a worker thread). No-op without REDIS_URL."""
        if not REDIS_URL: return
        try:
            r, k = self._redis(), PRESENCE_KEY + uid
            if on: r.pipeline().hset(k, NODE, time.time()).expire(k, PRESENCE_TTL).execute()
            else: r.hdel(k, NODE)
        except Exception as e: log.warning("realtime presence mark failed (%s)", type(e).__name__)

    def _heartbeat(self):
        """Refresh this node's presence fields so a crashed node's users age out within PRESENCE_TTL seconds."""
        while True:
            time.sleep(PRESENCE_TTL / 3)
            with self.lock: uids = list(self.conns)
            try:
                p, now = self._redis().pipeline(transaction=False), time.time()
                for i, u in enumerate(uids, 1):
                    p.hset(PRESENCE_KEY + u, NODE, now).expire(PRESENCE_KEY + u, PRESENCE_TTL)
                    if i % 1000 == 0: p.execute()
                p.execute()
            except Exception as e: log.warning("realtime presence heartbeat failed (%s)", type(e).__name__)
    def count(self) -> tuple[int, int]:
        with self.lock: return sum(len(s) for s in self.conns.values()), len(self.conns)

    def deliver_local(self, uids, evt: dict):
        with self.lock: targets = [c for u in set(uids) for c in self.conns.get(u, ()) if not c.dead]
        self.events.append((time.time(), evt.get("type", "?")))
        for c in targets:
            try:
                coro = c.ws.send_json(evt)
                try: running = asyncio.get_running_loop()
                except RuntimeError: running = None
                if running is c.loop: c.loop.create_task(coro)
                else: asyncio.run_coroutine_threadsafe(coro, c.loop)
            except Exception: pass  # socket going away — its reader loop cleans up

    def publish(self, uids, evt: dict):
        uids = [u for u in set(uids or []) if u]
        if not uids: return
        if REDIS_URL:
            try:
                self._redis().publish(CHANNEL, json.dumps({"to": uids, "evt": evt, "node": NODE})); return
            except Exception as e: log.warning("realtime redis publish failed (%s) — delivering locally", type(e).__name__)
        self.deliver_local(uids, evt)

    def _redis(self):
        if self.redis is None:
            import redis; self.redis = redis.Redis.from_url(REDIS_URL)
        return self.redis

    def start_subscriber(self):
        if not REDIS_URL or self.sub_started: return
        self.sub_started = True
        def run():
            while True:
                try:
                    ps = self._redis().pubsub(); ps.subscribe(CHANNEL)
                    for m in ps.listen():
                        if m.get("type") == "message":
                            d = json.loads(m["data"]); self.deliver_local(d["to"], d["evt"])
                except Exception as e:
                    log.warning("realtime redis subscriber error (%s), retrying", type(e).__name__); time.sleep(2)
        threading.Thread(target=run, daemon=True, name="vl-rt-sub").start()
        threading.Thread(target=self._heartbeat, daemon=True, name="vl-rt-presence").start()

    def stats(self) -> dict:
        now = time.time(); conns, users = self.count()
        recent = [(t, k) for t, k in list(self.events) if t > now - 3600]
        per = Counter(int((now - t) // 60) for t, _ in recent)
        return {"connections": conns, "users": users, "eventsLastMinute": per.get(0, 0),
                "eventsPerMinute": [{"minute": -i, "count": per.get(i, 0)} for i in range(59, -1, -1)],
                "byType": dict(Counter(k for _, k in recent)), "redis": bool(REDIS_URL), "node": NODE,
                "note": "Counts are for this API process only" + (" (events fan out via Redis; presence is shared)." if REDIS_URL else "; with several processes set REDIS_URL.")}

hub = Hub()
def publish(uids, evt: dict): hub.publish(uids, evt)

# ---------- notices → notice.new (+ push) after commit, for every code path that adds a Notice ----------
@event.listens_for(Session, "pending_to_persistent")
def _track(session, obj):
    if isinstance(obj, M.Notice):
        session.info.setdefault("vl_notices", []).append({"id": obj.id, "user_id": obj.user_id, "module": obj.module or "social", "kind": obj.kind, "title": obj.title,
                                                         "body": obj.body, "at": obj.at, "read": obj.read, "route": obj.route, "params": obj.params})
@event.listens_for(Session, "after_commit")
def _flush_notices(session):
    items = session.info.pop("vl_notices", None)
    if not items: return
    from . import push
    for n in items:
        uid = n.pop("user_id")
        hub.publish([uid], {"type": "notice.new", "notice": n})
        push.queue_notice(uid, n)
@event.listens_for(Session, "after_rollback")
def _drop(session): session.info.pop("vl_notices", None)

# ---------- open sockets are asked again ----------
RECHECK_SEC, RECHECK_SPREAD_SEC, RECHECK_ALARM = 60, 10, 3
recheck_failed = 0      # checks that failed in a row
_recheck: threading.Thread | None = None

def ended(db: Session, conns: list[Conn], now: float | None = None) -> list[tuple[Conn, int]]:
    """Which of these sockets may not stay open, and the close code. One query for up to 1000 people; the same rules as security.signed_in."""
    now = now or time.time(); out = []
    uids = list({c.user_id for c in conns})
    for i in range(0, len(uids), 1000):
        part = set(uids[i:i + 1000]); mine = [c for c in conns if c.user_id in part]
        sids = {str(c.sid) for c in mine if c.sid}
        rows = db.execute(select(M.User.id, M.User.token_version, M.User.suspended, M.User.settings, M.AuthSession.id, M.AuthSession.revoked_at)
                          .outerjoin(M.AuthSession, (M.AuthSession.user_id == M.User.id) & M.AuthSession.id.in_(sids or {""})).where(M.User.id.in_(part))).all()
        users = {r[0]: r for r in rows}; live = {(r[0], r[4]) for r in rows if r[4] and not r[5]}
        for c in mine:
            u = users.get(c.user_id)
            if u and u[2]: out.append((c, 4403))
            elif not u or (u[1] or 0) != c.tv or (u[3] or {}).get("deletedAt") or (c.sid and (c.user_id, str(c.sid)) not in live) or not c.exp or c.exp + JWT_LEEWAY_SEC <= now: out.append((c, 4401))
    return out

def _take_out(c: Conn, code: int):
    """Not online any more, so a call reaches the person's other phone by push; then closed, spread over a few seconds."""
    try:
        if hub.remove(c): _went_offline(c.user_id, c.ghost)
    except Exception as e: log.warning("realtime offline note failed (%s)", type(e).__name__)
    coro = _close_later(c, code)
    try: asyncio.run_coroutine_threadsafe(coro, c.loop)
    except Exception as e: coro.close(); log.warning("realtime close failed (%s)", type(e).__name__)    # a loop that is gone has no socket left

def recheck_once() -> int:
    """A check that fails closes nobody: it is logged, tried again in a minute, and an alarm line is written from the third in a row on."""
    global recheck_failed
    with hub.lock: every = [c for s in hub.conns.values() for c in s]
    for c in every:
        if c.dead: _take_out(c, 4401)       # left over from a round that broke off
    conns = [c for c in every if not c.dead]
    if not conns: return 0
    try:
        with SessionLocal() as db: bad = ended(db, conns)
    except Exception as e:
        recheck_failed += 1
        log.log(logging.ERROR if recheck_failed >= RECHECK_ALARM else logging.WARNING, "%sopen sockets could not be re-checked, %s time(s) in a row (%s)",
                "ALARM " if recheck_failed >= RECHECK_ALARM else "", recheck_failed, type(e).__name__)
        return -1
    recheck_failed = 0
    for c, _ in bad: c.dead = True
    for c, code in bad: _take_out(c, code)      # from here on nothing is sent to it and nothing it sends is handled
    return len(bad)

async def _close_later(c: Conn, code: int):
    import random
    await asyncio.sleep(random.uniform(0, RECHECK_SPREAD_SEC))
    try: await asyncio.wait_for(c.ws.close(code=code), 10)
    except Exception: pass

def start_recheck():
    """Asked at every new socket: a thread that has died is replaced."""
    global _recheck
    def run():
        while True:
            time.sleep(RECHECK_SEC)
            try: recheck_once()
            except Exception: log.exception("ALARM socket re-check stopped for a round")
    with hub.lock:
        if _recheck is not None and _recheck.is_alive(): return
        if _recheck is not None: log.error("ALARM the socket re-check thread had died; starting a new one")
        _recheck = threading.Thread(target=run, daemon=True, name="vl-rt-recheck"); _recheck.start()

# ---------- socket ----------
def feature(db: Session, u: M.User | None, flag: str) -> bool:
    """Resolved per user; cached on the session (one request / one frame) so loops don't re-resolve the config."""
    from . import config_resolver as R
    ck = ("vl_features", u.id if u else None)
    if ck not in db.info: db.info[ck] = R.resolve(db, u)["features"]
    return bool(db.info[ck].get(flag, True))

def _auth(token: str): return _auth_claims(token)[:3]

def _auth_claims(token: str):
    """→ (user_id, ghost, close_code|None, the claims that were checked)"""
    try: data = decode_access(token or "")
    except jwt.PyJWTError: return None, False, 4401, {}
    db = SessionLocal()
    try:
        u = db.get(M.User, str(data["sub"]))
        if not u or data.get("tv", 0) != (u.token_version or 0): return None, False, 4401, {}
        if u.suspended: return None, False, 4403, {}
        from .security import signed_in
        if signed_in(db, f"Bearer {token}") is None: return None, False, 4401, {}   # this device was signed out, or the account is deleted
        if not feature(db, u, "realtime"): return None, False, 4403, {}
        from .v2common import prof
        return u.id, bool(prof(u)["ghost_hours"]), None, data
    finally: db.close()

def presence_targets(uid: str) -> list[str]:
    db = SessionLocal()
    try: return list(db.scalars(select(M.Friend.friend_id).where(M.Friend.user_id == uid)))
    finally: db.close()

def _presence(uid: str, online: bool):
    db = SessionLocal()
    try:
        u = db.get(M.User, uid)
        if not u: return
        if not online: u.last_seen_at = M.now_ms(); db.commit()
        from . import privacy_rules as PR  # CAT10K M026: per-contact exceptions for online / last seen
        no_online, no_seen = PR.hidden_presence(db, u)
        seen = u.last_seen_at if u.last_seen_visible is not False else None
        for t in presence_targets(uid):
            if t in no_online: continue
            hub.publish([t], {"type": "presence", "userId": uid, "online": online, "lastSeen": None if t in no_seen else seen})
    finally: db.close()

def _went_offline(uid: str, ghost: bool):
    hub.mark(uid, False)
    # Only announce "offline" when no other process still holds a socket for this user (shared presence via Redis).
    if not ghost and not hub.online(uid): _presence(uid, False)

@router.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    uid, ghost, code, claims = await run_in_threadpool(_auth_claims, ws.query_params.get("token", ""))
    await ws.accept()
    if code: await ws.close(code=code); return
    hub.start_subscriber(); start_recheck()
    c = Conn(ws, asyncio.get_running_loop(), uid, claims); c.ghost = ghost
    first = hub.add(c)
    if first and REDIS_URL: await run_in_threadpool(hub.mark, uid, True)
    await ws.send_json({"type": "hello", "userId": uid, "serverTime": M.now_ms()})
    if first and not ghost: await run_in_threadpool(_presence, uid, True)
    window, n, strikes = int(time.time()), 0, 0
    try:
        while True:
            raw = await ws.receive_text()
            if len(raw) > MAX_FRAME: await ws.close(code=1009); break
            sec = int(time.time())
            if sec != window: window, n = sec, 0
            n += 1
            if n > FRAMES_PER_SEC:
                strikes += 1
                if strikes > 5: await ws.close(code=4408); break
                await ws.send_json({"type": "error", "code": "slow_down", "message": "Too many frames"}); continue
            try: msg = json.loads(raw); assert isinstance(msg, dict) and isinstance(msg.get("type"), str)
            except Exception: await ws.send_json({"type": "error", "code": "bad_frame", "message": "Send JSON objects with a type"}); continue
            if c.dead: break
            reply = await run_in_threadpool(handle, uid, msg)
            if c.dead: break
            if reply: await ws.send_json(reply)
    except WebSocketDisconnect: pass
    except RuntimeError: pass
    finally:
        last = hub.remove(c) if not c.dead else False     # the re-check has already taken it out and said so
        # Fire-and-forget on a worker thread, NOT awaited: if this task is being cancelled (client vanished, server
        # shutting down) an await here could be cancelled before "offline" is published, leaving the user stuck online.
        if last: asyncio.get_running_loop().run_in_executor(None, _went_offline, uid, ghost)

def err(code: str, message: str, ref: str | None = None) -> dict: return {"type": "error", "code": code, "message": message, "ref": ref}

def handle(uid: str, msg: dict) -> dict | None:
    """One client frame (runs in a worker thread with its own DB session)."""
    t = msg["type"]
    if t == "ping": return {"type": "pong", "at": M.now_ms()}
    db = SessionLocal()
    try:
        u = db.get(M.User, uid)
        if not u or u.suspended: return err("auth", "Session ended", t)
        if t == "typing":
            from .v2common import prof
            if not feature(db, u, "typing"): return err("disabled", "Not enabled", t)
            c = db.get(M.Conv, str(msg.get("convId", ""))[:40])
            if not c or uid not in c.members: return err("not_found", "Conversation not found", t)
            if prof(u)["ghost_hours"]: return None  # ghosts don't broadcast typing
            if (((u.settings or {}).get("hush") or {}).get("typingVisible")) is False: return None  # Hush: typing hidden
            from . import privacy_rules as PR
            if PR.typing_off(db, u, c.id): return None  # CAT10K M026: typing hidden in this chat
            hub.publish([m for m in c.members if m != uid], {"type": "typing", "convId": c.id, "userId": uid, "on": bool(msg.get("on"))}); return None
        if t in ("read", "delivered"):
            from . import receipts
            from fastapi import HTTPException
            try: receipts.mark(db, u, str(msg.get("convId", ""))[:40], str(msg.get("upTo", ""))[:40], t)
            except HTTPException as e: return err("rejected", str(e.detail), t)
            return None
        if t.startswith("call."):
            from . import calls
            return calls.handle(db, u, t, msg)
        if t.startswith("party."):
            from .routes_signature import handle_party
            return handle_party(db, u, t, msg)
        return err("unknown", f"Unknown frame type {t}", t)
    finally: db.close()

@router.get("/admin/realtime")
def admin_realtime(a: M.User = Depends(perm("ops"))): return hub.stats()
