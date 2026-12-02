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
from .config import REDIS_URL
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
    __slots__ = ("ws", "loop", "user_id", "pending", "sid", "hide")
    def __init__(self, ws, loop, user_id, sid=None): self.ws, self.loop, self.user_id, self.pending, self.sid, self.hide = ws, loop, user_id, None, sid, frozenset()

# ---- replay after reconnect (ONE LIST 138) ----
# Every lasting frame for a person gets `seq`, that person's increasing number. A socket opened with ?since=<last seq>
# first gets what it missed, in order, then live frames; if the gap is older than the buffer it gets {"type": "resync"}
# and the app reloads. Moment-only frames (typing, presence, calls, watch parties) get no seq and are never replayed.
REPLAY_MAX, REPLAY_MS = 500, 10 * 60_000
_STAMP_LUA = """local n = redis.call('INCR', KEYS[1])
local f = cjson.decode(ARGV[1]); f['seq'] = n
redis.call('RPUSH', KEYS[2], cjson.encode(f)); redis.call('LTRIM', KEYS[2], -tonumber(ARGV[2]), -1)
redis.call('EXPIRE', KEYS[2], tonumber(ARGV[3])); redis.call('EXPIRE', KEYS[1], 2592000)
return n"""
_pub_lock = threading.Lock()   # within one process, numbers are handed out and published in the same order

def epoch() -> str:
    """Which numbering a seq belongs to (vibeloop3 R2). Without Redis each process counts on its own, so the process id is
    the epoch: a reconnect that lands on another process (or after a restart) gets a resync, never another counter's frames.
    With Redis the numbers are shared; the epoch is stored once there and changes only if Redis loses it."""
    if REDIS_URL:
        try:
            r = hub._redis(); r.set("vl:rt:epoch", uuid.uuid4().hex[:8], nx=True); return (r.get("vl:rt:epoch") or b"").decode() or NODE
        except Exception: return "x" + NODE   # Redis down: replay would be unreliable, so this never matches a stored epoch
    return NODE

def parse_since(raw: str, ep: str) -> int | None:
    """`<epoch>:<seq>` (the app's form), or a plain number only with Redis (shared numbering). -1: present but unusable → resync.
    None: no since → the old behaviour."""
    if raw == "": return None
    e, _, n = raw.rpartition(":")
    try: v = int(n)
    except ValueError: return -1
    if v < 0: return -1
    if e: return v if e == ep else -1
    return v if REDIS_URL else -1
def ephemeral(evt: dict) -> bool:
    t = str(evt.get("type", "")); return t in ("typing", "presence", "hello", "pong", "error", "resync") or t.startswith(("call.", "party."))

class Hub:
    def __init__(self):
        self.lock = threading.Lock(); self.conns: dict[str, set[Conn]] = {}
        self.events = deque(maxlen=200_000)  # (ts, type) — honest in-process counters for the admin monitor
        self.redis = None; self.sub_started = False
        self.seqs: dict[str, int] = {}; self.bufs: dict[str, deque] = {}   # in-process replay (no REDIS_URL)

    def stamp(self, uids, evt: dict) -> dict[str, int]:
        """Give each person the next seq for a lasting frame and keep the frame for replay. With REDIS_URL the numbers and the
        buffer live in Redis, so every process agrees; without it, in this process."""
        if ephemeral(evt): return {}
        now = M.now_ms(); out = {}
        if REDIS_URL:
            try:
                r = self._redis()
                for u in uids:   # one atomic step per person: the number and its place in the buffer can't be split (vibeloop3 R1)
                    out[u] = int(r.eval(_STAMP_LUA, 2, "vl:seq:" + u, "vl:buf:" + u, json.dumps({"at": now, "evt": evt}), REPLAY_MAX, REPLAY_MS // 1000 + 60))
                return out
            except Exception as e: log.warning("realtime seq failed (%s); frames go without seq", type(e).__name__); return {}
        with self.lock:
            for u in uids:
                n = self.seqs.get(u, 0) + 1; self.seqs[u] = n; out[u] = n
                b = self.bufs.setdefault(u, deque(maxlen=REPLAY_MAX)); b.append((n, now, evt))
        return out

    def missed(self, uid: str, since: int) -> tuple[list[dict] | None, int]:
        """(frames after `since` in order, current seq). None when the gap can't be filled: the app must resync."""
        cut = M.now_ms() - REPLAY_MS
        if REDIS_URL:
            try:
                r = self._redis(); cur = int(r.get("vl:seq:" + uid) or 0)
                rows = [json.loads(x) for x in r.lrange("vl:buf:" + uid, 0, -1)]; rows = [(x["seq"], x["at"], x["evt"]) for x in rows]
            except Exception as e: log.warning("realtime replay read failed (%s)", type(e).__name__); return None, 0
        else:
            with self.lock: cur = self.seqs.get(uid, 0); rows = list(self.bufs.get(uid, ()))
        if since > cur: return None, cur                       # a number from another server life: start over
        if since == cur: return [], cur
        keep = [(n, e) for n, at, e in rows if n > since and at >= cut]
        if not keep or keep[0][0] != since + 1 or len(keep) != cur - since: return None, cur   # a hole: too old, or dropped
        return [{**e, "seq": n} for n, e in keep], cur

    def add(self, c: Conn) -> bool:
        with self.lock:
            s = self.conns.setdefault(c.user_id, set()); first = not s; s.add(c); return first
    def remove(self, c: Conn) -> bool:
        with self.lock:
            s = self.conns.get(c.user_id, set()); s.discard(c)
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

    def rehide(self, uid: str, sid: str):
        """A session just became a decoy one: its open sockets stop getting frames about the hidden chats."""
        from .duress import hidden_convs
        db = SessionLocal()
        try: h = frozenset(hidden_convs(db, uid, sid))
        finally: db.close()
        with self.lock:
            for c in self.conns.get(uid, ()):
                if c.sid == sid: c.hide = h

    def deliver_local(self, uids, evt: dict, seqs: dict | None = None):
        seqs = seqs or {}
        from .duress import conv_of
        cid = conv_of(evt)
        with self.lock:
            targets = []
            for u in set(uids):
                for c in self.conns.get(u, ()):
                    if cid and cid in c.hide: continue      # a decoy session never hears about the hidden chats
                    e = {**evt, "seq": seqs[u]} if u in seqs else evt
                    if c.pending is not None: c.pending.append(e)      # this socket is still being replayed to: keep order
                    else: targets.append((c, e))
        self.events.append((time.time(), evt.get("type", "?")))
        for c, e in targets:
            try:
                coro = c.ws.send_json(e)
                try: running = asyncio.get_running_loop()
                except RuntimeError: running = None
                if running is c.loop: c.loop.create_task(coro)
                else: asyncio.run_coroutine_threadsafe(coro, c.loop)
            except Exception: pass  # socket going away — its reader loop cleans up

    def publish(self, uids, evt: dict):
        uids = [u for u in set(uids or []) if u]
        if not uids: return
        with _pub_lock:
            seqs = self.stamp(uids, evt)
            if REDIS_URL:
                try:
                    self._redis().publish(CHANNEL, json.dumps({"to": uids, "evt": evt, "seqs": seqs, "node": NODE})); return
                except Exception as e: log.warning("realtime redis publish failed (%s) — delivering locally", type(e).__name__)
            self.deliver_local(uids, evt, seqs)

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
                            d = json.loads(m["data"]); self.deliver_local(d["to"], d["evt"], d.get("seqs"))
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
from .v2common import shown_params  # noqa: E402
@event.listens_for(Session, "pending_to_persistent")
def _track(session, obj):
    if isinstance(obj, M.Notice):
        session.info.setdefault("vl_notices", []).append({"id": obj.id, "user_id": obj.user_id, "module": obj.module or "social", "kind": obj.kind, "title": obj.title,
                                                         "body": obj.body, "at": obj.at, "read": obj.read, "route": obj.route, "params": shown_params(obj)})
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

# ---------- socket ----------
def feature(db: Session, u: M.User | None, flag: str, side: str | None = None) -> bool:
    """side: "glow" or "hush" for a switch that has one per section (feature_registry.PAIRED). Resolved per user; cached on the session (one request / one frame) so loops don't re-resolve the config."""
    from . import config_resolver as R
    ck = ("vl_features", u.id if u else None)
    if ck not in db.info: db.info[ck] = R.resolve(db, u)["features"]
    from .feature_registry import asked
    return asked(db.info[ck], flag, side)

def _auth(token: str):
    """→ (user_id, ghost, close_code|None)"""
    try: data = decode_access(token or "")
    except jwt.PyJWTError: return None, False, 4401
    db = SessionLocal()
    try:
        u = db.get(M.User, str(data["sub"]))
        if not u or data.get("tv", 0) != (u.token_version or 0): return None, False, 4401
        if u.suspended: return None, False, 4403
        from .security import signed_in
        if signed_in(db, f"Bearer {token}") is None: return None, False, 4401   # this device was signed out, or the account is deleted
        if not feature(db, u, "realtime"): return None, False, 4403
        from .v2common import prof
        return u.id, bool(prof(u)["ghost_hours"]), None
    finally: db.close()

def _sid_of(token: str) -> str | None:
    try: return decode_access(token or "").get("sid")
    except jwt.PyJWTError: return None

def presence_targets(uid: str) -> list[str]:
    db = SessionLocal()
    from .v2common import friends_of
    try: return friends_of(db, uid)   # never to someone blocked: online and last seen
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
        from .v2common import blocked_ids
        blocked = blocked_ids(db, uid)   # R114 port (722cb000d): blocks from before end_ties kept their friendship rows; presence stops across them both ways
        for t in presence_targets(uid):
            if t in no_online or t in blocked: continue
            hub.publish([t], {"type": "presence", "userId": uid, "online": online, "lastSeen": None if t in no_seen else seen})
    finally: db.close()

def presence_shown(db, uid: str, other: str) -> bool:
    """Was `other` being shown uid's online state just now? (friends, uid online, not a ghost, not hidden from them). Asked BEFORE a block ends the friendship."""
    u = db.get(M.User, uid)
    if not u or not db.get(M.Friend, (uid, other)) or not hub.online(uid): return False
    from .v2common import prof
    from . import privacy_rules as PR
    return not (prof(u)["ghost_hours"] or other in PR.hidden_presence(db, u)[0])


def hide_presence_from(uid: str, other: str):
    """After a block (R114 port of 722cb000d): the other side's open sockets get an ordinary "offline", the same event as anyone going offline with last
    seen hidden, so it says nothing about a block. The caller asks presence_shown first."""
    hub.publish([other], {"type": "presence", "userId": uid, "online": False, "lastSeen": None})


def _went_offline(uid: str, ghost: bool):
    hub.mark(uid, False)
    # Only announce "offline" when no other process still holds a socket for this user (shared presence via Redis).
    if not ghost and not hub.online(uid): _presence(uid, False)

def _hidden_for(uid: str, sid: str) -> frozenset:
    from .duress import hidden_convs
    db = SessionLocal()
    try: return frozenset(hidden_convs(db, uid, sid))
    finally: db.close()

@router.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    uid, ghost, code = await run_in_threadpool(_auth, ws.query_params.get("token", ""))
    await ws.accept()
    if code: await ws.close(code=code); return
    hub.start_subscriber()
    sid = await run_in_threadpool(_sid_of, ws.query_params.get("token", ""))
    c = Conn(ws, asyncio.get_running_loop(), uid, sid)
    if sid: c.hide = await run_in_threadpool(_hidden_for, uid, sid)   # set before the socket joins the hub: no frame about a hidden chat can slip in first
    ep = await run_in_threadpool(epoch)
    since = parse_since(ws.query_params.get("since", ""), ep)
    if since is not None: c.pending = []     # live frames wait until the missed ones are out, so the order holds
    first = hub.add(c)
    if first and REDIS_URL: await run_in_threadpool(hub.mark, uid, True)
    if c.pending is None:
        await ws.send_json({"type": "hello", "userId": uid, "serverTime": M.now_ms(), "epoch": ep})
    else:
        frames, cur = (None, (await run_in_threadpool(hub.missed, uid, 0))[1]) if since < 0 else await run_in_threadpool(hub.missed, uid, since)
        await ws.send_json({"type": "hello", "userId": uid, "serverTime": M.now_ms(), "epoch": ep, "seq": cur, "replay": frames is not None})
        if frames is None: await ws.send_json({"type": "resync", "seq": cur})
        else:
            from .duress import conv_of
            for f in frames:
                if not (c.hide and conv_of(f) in c.hide): await ws.send_json(f)      # a replay to a decoy session skips the hidden chats too
        last = cur if frames is None else (frames[-1]["seq"] if frames else since)
        while True:                                          # drain what came in meanwhile, then go live
            with hub.lock: queued, c.pending = c.pending, ([] if c.pending else None)
            if not queued: break
            for f in queued:
                if "seq" not in f or f["seq"] > last:
                    await ws.send_json(f); last = f.get("seq", last)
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
            reply = await run_in_threadpool(handle, uid, msg)
            if reply: await ws.send_json(reply)
    except WebSocketDisconnect: pass
    except RuntimeError: pass
    finally:
        last = hub.remove(c)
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
        from .review_account import frame_ok
        if not frame_ok(db, uid, msg): return err("not_allowed", "This test account can't do that", t)
        if t == "typing":
            from .v2common import prof
            if not feature(db, u, "typing"): return err("disabled", "Not enabled", t)
            c = db.get(M.Conv, str(msg.get("convId", ""))[:40])
            if not c or uid not in c.members: return err("not_found", "Conversation not found", t)
            if prof(u)["ghost_hours"]: return None  # ghosts don't broadcast typing
            if (((u.settings or {}).get("hush") or {}).get("typingVisible")) is False: return None  # Hush: typing hidden
            from . import privacy_rules as PR
            if PR.typing_off(db, u, c.id): return None  # CAT10K M026: typing hidden in this chat
            from .v2common import blocked_ids
            blocked = blocked_ids(db, uid)   # R114 port (57e88ad39): typing never reaches someone blocked either way
            hub.publish([m for m in c.members if m != uid and m not in blocked], {"type": "typing", "convId": c.id, "userId": uid, "on": bool(msg.get("on"))}); return None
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


def section_on(db, u, flag: str) -> None:
    """A section the admin can switch off (owner, 30 Nov). Off: 404, as if it weren't there; what a person needs to undo or clear stays open (the caller decides)."""
    from fastapi import HTTPException
    if not feature(db, u, flag): raise HTTPException(404, "This section is switched off")
