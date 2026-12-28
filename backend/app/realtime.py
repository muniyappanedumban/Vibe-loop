"""v6 realtime gateway: WebSocket /ws, in-process connection registry, optional Redis pub/sub fan-out.

publish(user_ids, event) is safe from sync request handlers (threadpool) and from async code: each socket remembers
the event loop it lives on and sends are scheduled there without waiting. With REDIS_URL set, events go through the
Redis channel "vl:rt" and every process delivers to its own sockets (one subscriber thread per process).

No event goes to a socket, and no frame from one is handled, without asking the database whether its sign-in still counts (ended(), the rules of security.signed_in):
 - a delivery: deliver_local() only puts it into this process's queue and never asks the database or waits for anything slow (with Redis, publish() itself waits for Redis, at most
   REDIS_SEC a call). It is often called inside a commit, where a query would need a second connection, and nothing in it may fail a request whose data is saved.
   ONE thread per process takes what is waiting (up to BATCH), asks ONE query for all the sockets it concerns (one more per 1000 people) and puts each event into the sockets' own
   queues. A process without a socket of these people asks nothing. With Redis every process does this for its own sockets.
 - a socket's own queue keeps the order and is limited (OUT_MAX, OUT_CHARS); one task sends from it. An event that was checked more than MAX_AGE seconds ago is asked about again
   first (one query per socket), and a send may take SEND_SEC. Over a limit: 1013.
 - a frame (a ping too): one query; one more before an answer that isn't a pong, because handling it takes time. Answers go through the same queue.
 - a new socket: once more after it is listed, before hello (and the replay, ONE LIST 138) and "online".
 - a socket that says and gets nothing: the re-check, every RECHECK_SEC plus its query, plus up to RECHECK_SPREAD_SEC and 10 seconds for the close itself. Nothing is sent once it is
   marked dead. Today's app pings every 25 seconds.
Online and offline: ONE thread per process makes what was said about a person equal to what is true now (Hub.settle), one after the other, never two for a person at once.
If the database can't answer, or a limit is reached, the sockets are closed with 1013 (try again later), so the app connects again instead of missing events without knowing. That
closes healthy sockets too.
What is left:
 - an event that was checked less than MAX_AGE ago can still go out, and what the server or the network already has can't be taken back. A frame whose sign-in ends while it is handled
   still has its effect; only its answer is held back;
 - without a check: "too many frames" (a fixed text), and a pong's second one;
 - the token itself isn't verified again: a changed key ends open sockets only at their expiry;
 - with Redis, OTHER processes can take a dead socket's person for online until "offline" is written or the mark ages out (PRESENCE_TTL). In between a call there may go without a push;
 - whoever connects again after 1013 may have missed notices and calls: the replay (?since=) gives back the lasting frames still in its buffer, nothing else;
 - calls that are already connected, and LiveKit rooms, don't go through here.
An open socket says 4403 whenever the account is suspended, so for an erased one too (an erasure suspends). At connecting the token version is asked first: an erased account, and any
suspension that raised it, gets 4401 there.
R114 port (8f33124e3 52fc81b38 992a88243 ae0ec65da 29e9cbf8a d1e9e29b0 e245263a1) onto the newer hub: seq/replay, decoy-session hiding and the block filters are kept; a socket's
replay and its live events share its own queue, and an event whose seq the replay already gave is dropped (Conn.floor)."""
import asyncio, json, logging, queue, threading, time, uuid
from .perms import perm
from collections import deque, Counter
import jwt
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends
from starlette.concurrency import run_in_threadpool
from sqlalchemy import event, select
from sqlalchemy.orm import Session
from .config import REDIS_URL, JWT_LEEWAY_SEC
from .server_bridge import bridge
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

WAITING_MAX, WAITING_CHARS, BATCH = 10_000, 32_000_000, 500      # what may wait in this process (events, characters); how many are checked together
OUT_MAX, OUT_CHARS, SEND_SEC, MAX_AGE = 1_000, 4_000_000, 10, 3      # per socket: events and characters that may wait; seconds a send may take; seconds a check counts
STATE_RETRY = 5      # seconds until an online/offline that failed is tried again
TRY_LATER = 1013

def _text(evt: dict) -> str: return json.dumps(evt, separators=(",", ":"), ensure_ascii=False)      # as Starlette's send_json
def pack(uids, evt: dict, seqs: dict | None = None) -> tuple[list, str, float, dict, dict]:
    """(people, the text without seq, when it was put, the event, each person's seq). The text is written here, so what isn't JSON is found at once."""
    return list(set(uids)), _text(evt), time.monotonic(), evt, dict(seqs or {})

class Conn:
    __slots__ = ("ws", "loop", "user_id", "tv", "sid", "exp", "dead", "ghost", "code", "lock", "out", "chars", "busy", "asked", "hide", "floor", "slot")
    def __init__(self, ws, loop, user_id, claims: dict | str | None = None):
        if isinstance(claims, str): claims = {"sid": claims}      # the older form: Conn(ws, loop, uid, sid)
        c = claims or {}; self.ws, self.loop, self.user_id = ws, loop, user_id
        self.tv, self.sid, self.exp, self.dead = c.get("tv", 0), c.get("sid"), c.get("exp"), False; self.ghost = False; self.slot = c.get("ghostSlot"); self.code = 4401      # code: what it is closed with once it is dead
        self.lock = threading.Lock(); self.out = deque(); self.chars = 0; self.busy = False; self.asked = 0.0      # its queue of (text, when it was checked, seq); busy: a task sends from it
        self.hide = frozenset(); self.floor = 0      # hide: chats a decoy session never hears about; floor: seqs up to this one were given by the replay already

# ---- replay after reconnect (ONE LIST 138) ----
# Every lasting frame for a person gets `seq`, that person's increasing number. A socket opened with ?since=<last seq>
# first gets what it missed, in order, then live frames; if the gap is older than the buffer it gets {"type": "resync"}
# and the app reloads. Moment-only frames (typing, presence, calls, watch parties) get no seq and are never replayed.
REPLAY_MAX, REPLAY_MS = 500, 10 * 60_000
SKEW_MS = 250      # how far the clocks of two servers may stand apart: a replay by moment reaches back this much more
# KEYS: each person's counter and buffer, in pairs. ARGV[1]: the frame without its first "{"; it is stored as written (cjson would turn [] into {}).
_STAMP_LUA = """local out = {}
for i = 1, #KEYS, 2 do
  local n = redis.call('INCR', KEYS[i])
  redis.call('RPUSH', KEYS[i+1], '{"seq":' .. string.format('%d', n) .. ',' .. ARGV[1]); redis.call('LTRIM', KEYS[i+1], -tonumber(ARGV[2]), -1)
  redis.call('EXPIRE', KEYS[i+1], tonumber(ARGV[3])); redis.call('EXPIRE', KEYS[i], 2592000)
  out[#out+1] = n
end
return out"""
STAMP_MANY, REDIS_SEC, REDIS_FAILS, REDIS_REST = 500, 1, 3, 5      # people per call; seconds a call may take; after so many failed calls in a row publish() leaves Redis alone for so many seconds
_pub_lock = threading.Lock()   # within one process, numbers are handed out and published (put in the queue) in the same order

def epoch() -> str:
    """Which numbering a seq belongs to (vibeloop3 R2). Without Redis each process counts on its own, so the process id is
    the epoch: a reconnect that lands on another process (or after a restart) gets a resync, never another counter's frames.
    With Redis the numbers are shared; the epoch is stored once there and changes only if Redis loses it."""
    if REDIS_URL:
        try:
            r = hub._redis(); r.set("vl:rt:epoch", uuid.uuid4().hex[:8], nx=True); return (r.get("vl:rt:epoch") or b"").decode() + bridge.host or NODE      # bridge.host: servers with a Redis of their own number on their own
        except Exception: return "x" + NODE   # Redis down: replay would be unreliable, so this never matches a stored epoch
    return NODE

def parse_since(raw: str, ep: str) -> int | None:
    """`<epoch>:<seq>` (the app's form), or a plain number only with Redis (shared numbering). -1: present but unusable → resync.
    None: no since → the old behaviour."""
    if raw == "": return None
    if raw.count(":") == 2: raw = raw.rsplit(":", 1)[0]      # `<epoch>:<seq>:<moment>`: the moment is for parse_moment
    e, _, n = raw.rpartition(":")
    try: v = int(n)
    except ValueError: return -1
    if v < 0: return -1
    if e: return v if e == ep else -1
    return v if REDIS_URL and not bridge.active() else -1

def parse_moment(raw: str, ep: str) -> int | None:
    """`<epoch>:<seq>:<moment>` from a phone that was at ANOTHER server (several servers, 27 Dec): the moment (ms) of the last lasting
    frame it got there. Only while the bridge joins the servers; None otherwise, or when the epoch is our own (the seq serves then)."""
    if raw.count(":") != 2 or not bridge.active(): return None
    e, _, m = raw.split(":")
    if not e or e == ep: return None
    try: v = int(m)
    except ValueError: return None
    return v if v > 0 else None
def ephemeral(evt: dict) -> bool:
    t = str(evt.get("type", "")); return t in ("typing", "touch", "kite", "presence", "hello", "pong", "error", "resync", "hours", "hidden") or t.startswith(("call.", "party.", "board."))

class Hub:
    def __init__(self):
        self.lock = threading.Lock(); self.conns: dict[str, set[Conn]] = {}
        self.events = deque(maxlen=200_000)  # (ts, type) — honest in-process counters for the admin monitor
        self.redis = None; self.sub_started = False; self.rest = 0.0; self.fails = 0      # rest: until when publish() doesn't ask Redis
        self.gap_lock = threading.Lock(); self.gap: set[str] = set(); self.gap_wake = threading.Event(); self.mender: threading.Thread | None = None      # people who may have missed an event on another process
        self.seqs: dict[str, int] = {}; self.bufs: dict[str, deque] = {}   # in-process replay (no REDIS_URL)
        self.waiting = queue.Queue(WAITING_MAX); self.sender: threading.Thread | None = None
        self.size_lock = threading.Lock(); self.chars = 0      # characters in self.waiting
        # online/offline: todo = people to look at; said = who was said to be online (and whether as a ghost); added = who connected since the last "offline"
        self.state_lock = threading.Lock(); self.todo: dict[str, None] = {}; self.wake = threading.Event(); self.stater: threading.Thread | None = None
        self.said: dict[str, bool] = {}; self.added: dict[str, bool] = {}
        self.afar: dict[str, dict[str, float]] = {}      # without REDIS_URL: who is online at another server (server_bridge), person -> process -> when it was said

    def stamp(self, uids, evt: dict) -> dict[str, int]:
        """Give each person the next seq for a lasting frame and keep the frame for replay. With REDIS_URL the numbers and the
        buffer live in Redis, so every process agrees; without it, in this process."""
        if ephemeral(evt): return {}
        now = M.now_ms(); out = {}; evt["seqAt"] = now      # the moment, for a phone that connects again at another server (missed_at)
        if REDIS_URL:
            if time.monotonic() < self.rest: return {}
            try:
                r = self._redis(); row = json.dumps({"at": now, "evt": evt})[1:]; uids = list(uids)
                for i in range(0, len(uids), STAMP_MANY):   # one step for many people (publish() holds a lock); a number and its place in the buffer can't be split (vibeloop3 R1)
                    part = uids[i:i + STAMP_MANY]
                    out.update(zip(part, map(int, r.eval(_STAMP_LUA, 2 * len(part), *(k + u for u in part for k in ("vl:seq:", "vl:buf:")), row, REPLAY_MAX, REPLAY_MS // 1000 + 60))))
                return out
            except Exception as e: self._failed(); log.warning("realtime seq failed (%s); frames go without seq", type(e).__name__); return {}
        with self.lock:
            for u in uids:
                n = self.seqs.get(u, 0) + 1; self.seqs[u] = n; out[u] = n
                b = self.bufs.setdefault(u, deque(maxlen=REPLAY_MAX)); b.append((n, now, evt))
        return out

    def _kept(self, uid: str) -> tuple[list | None, int]:
        """(the replay buffer as (seq, at, evt) rows, current seq); (None, 0) when it can't be read."""
        if REDIS_URL:
            try:
                r = self._redis(); cur = int(r.get("vl:seq:" + uid) or 0)
                rows = [json.loads(x) for x in r.lrange("vl:buf:" + uid, 0, -1)]; return [(x["seq"], x["at"], x["evt"]) for x in rows], cur
            except Exception as e: log.warning("realtime replay read failed (%s)", type(e).__name__); return None, 0
        with self.lock: return list(self.bufs.get(uid, ())), self.seqs.get(uid, 0)

    def missed_at(self, uid: str, at_ms: int) -> tuple[list[dict] | None, int]:
        """A phone that was at another server (several servers, 27 Dec) brings the moment of its last frame, not a seq we gave.
        Everything this server kept for them from that moment on (less the clock skew; the app drops what it has by id).
        None when the buffer doesn't reach back that far, or a number went up without a frame: the app must resync."""
        cut = M.now_ms() - REPLAY_MS; rows, cur = self._kept(uid)
        if rows is None: return None, 0
        if at_ms < cut or cur != (rows[-1][0] if rows else 0): return None, cur
        if rows and cur > len(rows) and rows[0][1] > at_ms - SKEW_MS: return None, cur      # trimmed: older frames may be gone
        return [{**e, "seq": n} for n, at, e in rows if at >= at_ms - SKEW_MS], cur

    def missed(self, uid: str, since: int) -> tuple[list[dict] | None, int]:
        """(frames after `since` in order, current seq). None when the gap can't be filled: the app must resync."""
        cut = M.now_ms() - REPLAY_MS; rows, cur = self._kept(uid)
        if rows is None: return None, 0
        if since > cur: return None, cur                       # a number from another server life: start over
        if since == cur: return [], cur
        keep = [(n, e) for n, at, e in rows if n > since and at >= cut]
        if not keep or keep[0][0] != since + 1 or len(keep) != cur - since: return None, cur   # a hole: too old, or dropped
        return [{**e, "seq": n} for n, e in keep], cur

    def add(self, c: Conn) -> bool:
        with self.lock:
            s = self.conns.setdefault(c.user_id, set()); first = all(x.dead for x in s); s.add(c)
            for x in s: x.ghost = c.ghost      # read just now: one answer for all their sockets
            self.added[c.user_id] = c.ghost; return first      # dead ones aren't online: the new one is the first
    def turn(self, uid: str, ghost: bool):
        with self.lock:
            s = self.conns.get(uid, ()); new = any(x.ghost != ghost for x in s)
            for x in s: x.ghost = ghost; x.slot = _slot()
        if new: self.note(uid)
    def hidden(self, uid: str, ghost: bool):
        """They changed it themselves: every process that holds one of their sockets hears it."""
        self.publish([uid], {"type": "hours", "hidden": ghost})
    def remove(self, c: Conn) -> bool:
        with self.lock:
            s = self.conns.get(c.user_id, set())
            if c not in s: return False        # taken out already: whoever did that has said "offline"
            s.discard(c)
            if not s: self.conns.pop(c.user_id, None); return True
            return False
    def online_local(self, uid: str) -> bool:
        with self.lock: return any(not c.dead for c in self.conns.get(uid, ()))      # a dead one gets nothing: a call must go out as a push
    def online(self, uid: str) -> bool:
        """Connected to this process, or (REDIS_URL) to any process whose heartbeat is fresh. Redis down → local answer."""
        if self.online_local(uid): return True
        if not REDIS_URL: return self._afar(uid)
        try:
            cut = time.time() - PRESENCE_TTL
            return any(float(v) > cut for k, v in self._redis().hgetall(PRESENCE_KEY + uid).items() if (k.decode() if isinstance(k, bytes) else k) != NODE)      # this process was asked above; its own mark may be a dead socket's
        except Exception as e:
            log.warning("realtime presence lookup failed (%s)", type(e).__name__); return False

    def online_many(self, uids) -> list[str]:
        """online() for a whole group, with one call to Redis."""
        uids = list(uids); out = {u for u in uids if self.online_local(u)}; ask = [u for u in uids if u not in out]
        if REDIS_URL and ask and time.monotonic() >= self.rest:
            try:
                p, cut = self._redis().pipeline(transaction=False), time.time() - PRESENCE_TTL
                for u in ask: p.hgetall(PRESENCE_KEY + u)
                out |= {u for u, h in zip(ask, p.execute()) if any(float(v) > cut for k, v in h.items() if (k.decode() if isinstance(k, bytes) else k) != NODE)}
            except Exception as e: self._failed(); log.warning("realtime presence lookup failed (%s)", type(e).__name__)
        elif not REDIS_URL: out |= {u for u in ask if self._afar(u)}
        return [u for u in uids if u in out]

    def _afar(self, uid: str) -> bool:
        if not self.afar: return False
        cut = time.time() - PRESENCE_TTL
        with self.lock: return any(t > cut for t in self.afar.get(uid, {}).values())

    def mark_afar(self, node: str, uids: list[str], on: bool):
        """Another server's process says who is connected to it."""
        now = time.time()
        if REDIS_URL:
            p = self._redis().pipeline(transaction=False)
            for u in uids:
                if on: p.hset(PRESENCE_KEY + u, node, now).expire(PRESENCE_KEY + u, PRESENCE_TTL)
                else: p.hdel(PRESENCE_KEY + u, node)
            p.execute(); return
        with self.lock:
            for u in uids:
                if on: self.afar.setdefault(u, {})[node] = now
                elif u in self.afar: self.afar[u].pop(node, None)
            if on:
                for u in [u for u, h in self.afar.items() if not any(t > now - PRESENCE_TTL for t in h.values())]: self.afar.pop(u)

    def mark(self, uid: str, on: bool):
        """Record this node's presence for uid in Redis (blocking: call from a worker thread). No-op without REDIS_URL."""
        bridge.send("on" if on else "off", NODE, [uid])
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
            with self.lock: uids = [u for u, s in self.conns.items() if any(not c.dead for c in s)]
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
        self._hide(uid, sid, h); self.publish([uid], {"type": "hidden", "sid": sid, "convs": sorted(h)})      # and the sockets it has at another process

    def _hide(self, uid: str, sid: str, h: frozenset):
        with self.lock:
            for c in self.conns.get(uid, ()):
                if c.sid == sid: c.hide = h

    def _to(self, uids) -> list[Conn]:
        with self.lock: return [c for u in set(uids) for c in self.conns.get(u, ()) if not c.dead]

    def deliver_local(self, uids, evt: dict, seqs: dict | None = None):
        """Asks no database, waits for nothing slow and never raises: it runs inside commits and in the Redis subscriber."""
        if evt.get("type") == "hours":      # between the server's processes only: no socket gets it
            for x in uids: self.turn(x, evt.get("hidden") is True)
            return
        if evt.get("type") == "hidden":      # the same
            for x in uids: self._hide(x, str(evt.get("sid")), frozenset(evt.get("convs") or ()))
            return
        to = []
        try:
            self.events.append((time.time(), evt.get("type", "?")))
            if not (to := self._to(uids)): return
            try: item = pack(uids, evt, seqs)
            except (TypeError, ValueError): log.exception("ALARM realtime: an event can't be written as JSON and is dropped"); return
            if not self._put_waiting(item):
                log.error("ALARM realtime: too much waits to be delivered (%s); sockets are closed to connect again", self.waiting.qsize())
                for c in to: _close(c, TRY_LATER)
            if not self._start_sender(): self._give_up()
        except Exception:
            log.exception("ALARM realtime: a delivery failed; its sockets are closed to connect again")
            for c in to: _close(c, TRY_LATER)

    def _put_waiting(self, item) -> bool:
        n = len(item[1])
        with self.size_lock:
            if self.chars + n > WAITING_CHARS: return False
            try: self.waiting.put_nowait(item)
            except queue.Full: return False
            self.chars += n; return True

    def _took(self, item):
        with self.size_lock: self.chars -= len(item[1])
        return item

    def _give_up(self):
        """Nobody can send what waits: these sockets connect again, instead of waiting without knowing."""
        uids = set()
        try:
            while True: uids.update(self._took(self.waiting.get_nowait())[0])
        except queue.Empty: pass
        for c in self._to(uids): _close(c, TRY_LATER)

    def _thread(self, name: str, run, label: str) -> bool:
        """Is this thread running? One that has died, or couldn't be started before, is started (again). False: it can't be. Never raises.
        It takes hub.lock: nobody may call it, nor _close or note(), while holding that lock."""
        with self.lock:
            t = getattr(self, name)
            if t is not None and t.is_alive(): return True
            if t is not None: log.error("ALARM the realtime %s thread had died; starting a new one", label)
            try: t = threading.Thread(target=run, daemon=True, name="vl-rt-" + label); t.start(); setattr(self, name, t); return True
            except Exception as e: setattr(self, name, None); log.error("ALARM the realtime %s thread can't be started (%s)", label, type(e).__name__); return False

    def _start_sender(self) -> bool: return self._thread("sender", self._send_all, "send")

    def _send_all(self):
        while True:
            batch = [self._took(self.waiting.get())]
            try:
                while len(batch) < BATCH: batch.append(self._took(self.waiting.get_nowait()))
            except queue.Empty: pass
            try: self.deliver(batch)
            except Exception:
                log.exception("ALARM realtime: a batch of deliveries failed; its sockets are closed to connect again")
                for c in {c for uids, *_ in batch for c in self._to(uids)}: _close(c, TRY_LATER)      # some may have got part of it
            start_recheck()      # one that has died is replaced here too, not only at a new socket

    def deliver(self, batch: list[tuple]):
        """Asks after the batch was taken, so an end that was committed before one of its events was published is seen. Then hands them on, in order.
        A decoy session's socket gets nothing about its hidden chats; a lasting frame carries the person's seq."""
        from .duress import conv_of
        to = []
        for uids, text, _, evt, seqs in batch:
            cid = conv_of(evt)
            to.append((text, evt, seqs, [c for c in self._to(uids) if not (cid and cid in c.hide)]))
        conns = list({c for *_, cs in to for c in cs})
        if not conns: return
        bad = None; asked = 0.0
        for wait in (0.2, 0):
            asked = time.monotonic()      # before the query: what it doesn't see yet must not count as seen
            try:
                with SessionLocal() as db: bad = ended(db, conns)
                break
            except Exception as e:
                log.warning("realtime: sign-ins could not be checked before sending (%s)", type(e).__name__); time.sleep(wait)
        if bad is None:      # not checked: not sent
            for c in conns: _take_out(c, TRY_LATER)
            return
        for c, code in bad: c.code = code; c.dead = True
        for text, evt, seqs, cs in to:
            own: dict[str, str] = {}
            for c in cs:
                n = seqs.get(c.user_id)
                if n is None: put(c, text, asked)
                else:
                    if c.user_id not in own: own[c.user_id] = _text({**evt, "seq": n})
                    put(c, own[c.user_id], asked, n)
        for c, code in bad: _take_out(c, code)

    # ---- online and offline
    def note(self, uid: str):
        """Something about this person's sockets changed. Once per person, however often it is said; it only wakes the thread."""
        with self.state_lock: self.todo[uid] = None
        self._thread("stater", self._settle_all, "state"); self.wake.set()      # if it can't be started: the next note or re-check tries again, and nobody is forgotten

    def _settle_all(self):
        again: set[str] = set()
        while True:
            self.wake.wait(STATE_RETRY if again else None)      # or until what failed is tried again
            self.wake.clear()
            with self.state_lock: todo = list({**self.todo, **dict.fromkeys(again)}); self.todo.clear()
            again = set()
            for uid in todo:
                try:
                    if not self.settle(uid): again.add(uid)
                except Exception as e: log.warning("realtime: online/offline failed, tried again in %s s (%s)", STATE_RETRY, type(e).__name__); again.add(uid)

    def settle(self, uid: str) -> bool:
        """Says what is true, and looks again afterwards: whoever came or went meanwhile. No lock is held while Redis or the database is asked. False: it keeps changing, later again."""
        for _ in range(5):
            with self.lock:
                live = next((c for c in self.conns.get(uid, ()) if not c.dead), None)
                if live is None: was = self.said.get(uid, self.added.get(uid))      # also when "online" was never said: harmless, and a mark from before is cleared
                elif self.said.get(uid) == live.ghost: self.added.pop(uid, None); return True
                hidden = live is not None and live.ghost; gone = hidden and self.said.get(uid) is False
            if live is not None:
                if gone: _presence(uid, False)      # hidden from now on: shown as offline
                else: _came_online(uid, hidden)
                with self.lock: self.said[uid] = hidden; self.added.pop(uid, None)
            elif was is None: return True
            else:
                with self.lock: self.added.pop(uid, None)      # whoever connects from here on is put there again
                try: _went_offline(uid, was)
                except Exception:
                    with self.lock: self.added.setdefault(uid, was)
                    raise
                with self.lock: self.said.pop(uid, None)
        return False

    def publish(self, uids, evt: dict):
        uids = [u for u in set(uids or []) if u]
        if not uids: return
        self._publish(uids, evt, True)

    def from_afar(self, uids: list[str], evt: dict):
        """An event of another server, for the phones of this one. It gets this server's own numbers."""
        if evt.get("type") != "resync": self._publish(uids, evt, False); return
        for c in self._reload(uids): _close(c, TRY_LATER)
        if REDIS_URL: self._gap(uids)      # our other processes

    def _reload(self, uids: list[str]) -> list[Conn]:
        """Their sockets here. Without Redis the number goes up without a frame, so that ?since= is told to reload."""
        if not REDIS_URL:
            with self.lock:
                for u in uids: self.seqs[u] = self.seqs.get(u, 0) + 1
        return self._to(uids)

    def again(self):
        """This process may have missed something from other servers: its phones connect again and reload."""
        with self.lock: uids = list(self.conns)
        if not uids: return
        if REDIS_URL:
            try:
                p = self._redis().pipeline(transaction=False)
                for u in uids: p.incr("vl:seq:" + u)
                p.execute()
            except Exception as e: log.warning("realtime: numbers not raised (%s)", type(e).__name__)
        for c in self._reload(uids): _close(c, TRY_LATER)

    def _publish(self, uids: list[str], evt: dict, on: bool):
        with _pub_lock:
            if on: bridge.send("e", uids, evt)      # to servers with a Redis of their own; only put in a list
            seqs = self.stamp(uids, evt)
            if REDIS_URL and time.monotonic() >= self.rest:
                try:
                    self._redis().publish(CHANNEL, json.dumps({"to": uids, "evt": evt, "seqs": seqs, "node": NODE})); self.fails = 0; return
                except Exception as e: self._failed(); log.warning("realtime redis publish failed (%s) — delivering locally", type(e).__name__)
            if REDIS_URL and not ephemeral(evt): self._gap(uids)
            self.deliver_local(uids, evt, seqs)

    def _failed(self):
        self.fails += 1
        if self.fails >= REDIS_FAILS: self.rest = time.monotonic() + REDIS_REST

    def _gap(self, uids):
        """This event reached this process's phones only. The app reloads when it connects again, so the others are asked to, once Redis answers."""
        with self.gap_lock: self.gap.update(uids)
        self._thread("mender", self._mend_all, "mend"); self.gap_wake.set()

    def _mend_all(self):
        while True:
            self.gap_wake.wait(); self.gap_wake.clear(); time.sleep(REDIS_REST)
            if not self.mend(): self.gap_wake.set()

    def mend(self) -> bool:
        with self.gap_lock: uids = list(self.gap); self.gap.clear()
        try:
            for i in range(0, len(uids), STAMP_MANY):
                part = uids[i:i + STAMP_MANY]; p = self._redis().pipeline(transaction=False)
                for u in part: p.incr("vl:seq:" + u)      # a number without a frame: whoever asks for what it missed (?since=) is told to reload
                p.publish(CHANNEL, json.dumps({"to": part, "evt": {"type": "resync"}, "node": NODE})); p.execute()
            return True
        except Exception as e:
            log.warning("realtime: people who may have missed an event can't be told yet (%s)", type(e).__name__)
            with self.gap_lock: self.gap.update(uids)
            return False

    def heard(self, d: dict):
        """One message from the Redis channel."""
        if d["evt"].get("type") != "resync": return self.deliver_local(d["to"], d["evt"], d.get("seqs"))
        if d.get("node") != NODE:      # its own phones got the events
            for c in self._to(d["to"]): _close(c, TRY_LATER)

    def follow(self, messages, again: bool):
        """again: this process heard nothing for a while. Once it hears again, its phones connect again and get what they missed, instead of never knowing."""
        for m in messages:
            if m.get("type") == "subscribe" and again:
                with self.lock: uids = list(self.conns)
                for c in self._to(uids): _close(c, TRY_LATER)
            if m.get("type") == "message":
                try: self.heard(json.loads(m["data"]))
                except Exception: log.exception("ALARM realtime: one event from Redis couldn't be handed on")      # never the whole subscription

    def _redis(self):
        if self.redis is None:
            import redis; self.redis = redis.Redis.from_url(REDIS_URL, socket_timeout=REDIS_SEC, socket_connect_timeout=REDIS_SEC, retry=redis.retry.Retry(redis.backoff.NoBackoff(), 0))      # never repeated: a slow Redis would number an event twice
        return self.redis

    def start_subscriber(self):
        if not REDIS_URL or self.sub_started: return
        self.sub_started = True
        def run():
            again = False
            while True:
                try:
                    import redis; ps = redis.Redis.from_url(REDIS_URL, socket_timeout=None, socket_keepalive=True).pubsub(); ps.subscribe(CHANNEL)      # it waits for events as long as it takes
                    self.follow(ps.listen(), again)
                except Exception as e:
                    again = True; log.warning("realtime redis subscriber error (%s), retrying", type(e).__name__); time.sleep(2)
        threading.Thread(target=run, daemon=True, name="vl-rt-sub").start()
        threading.Thread(target=self._heartbeat, daemon=True, name="vl-rt-presence").start()

    def stats(self) -> dict:
        now = time.time(); conns, users = self.count()
        recent = [(t, k) for t, k in list(self.events) if t > now - 3600]
        per = Counter(int((now - t) // 60) for t, _ in recent)
        with self.waiting.mutex: n, oldest = len(self.waiting.queue), self.waiting.queue[0][2] if self.waiting.queue else None
        return {"connections": conns, "users": users, "waiting": n, "waitingChars": self.chars, "waitingOldestSec": round(time.monotonic() - oldest, 1) if oldest else 0, "eventsLastMinute": per.get(0, 0),
                "eventsPerMinute": [{"minute": -i, "count": per.get(i, 0)} for i in range(59, -1, -1)],
                "byType": dict(Counter(k for _, k in recent)), "servers": bridge.view(), "redis": bool(REDIS_URL), "node": NODE,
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
            elif not u or (u[1] or 0) != c.tv or not isinstance(u[3] or {}, dict) or (u[3] or {}).get("deletedAt") or (c.sid and (c.user_id, str(c.sid)) not in live) or not c.exp or c.exp + JWT_LEEWAY_SEC <= now: out.append((c, 4401))
    return out

def over(c: Conn) -> int | None:
    """Before a frame is handled or answered (in a worker thread): the close code if this socket may not go on. Not checked: not handled."""
    if c.dead: return c.code
    try:
        with SessionLocal() as db: bad = ended(db, [c])
    except Exception as e: log.warning("realtime: a sign-in could not be checked before a frame (%s)", type(e).__name__); return TRY_LATER
    return bad[0][1] if bad else None

def put(c: Conn, text: str, asked: float, seq: int | None = None):
    """Into the socket's own queue; its task sends them in order. From any thread, never waits. A seq the replay already gave is dropped."""
    with c.lock:
        if c.dead or (seq is not None and seq <= c.floor): return
        full = len(c.out) >= OUT_MAX or c.chars + len(text) > OUT_CHARS
        if not full: c.out.append((text, asked, seq)); c.chars += len(text)
        start = not full and not c.busy
        if start: c.busy = True
    if full: log.warning("realtime: a socket doesn't take its events fast enough; closed"); _close(c, TRY_LATER)
    elif start: _start_out(c)

def _start_out(c: Conn):
    coro = _out(c)
    try: asyncio.run_coroutine_threadsafe(coro, c.loop)
    except Exception:      # a loop that is gone: its socket is too
        coro.close()
        with c.lock: c.busy = False
        _close(c, TRY_LATER)

async def _out(c: Conn):
    """The only one that sends events and answers to this socket. c.busy is ours until the queue is empty or the socket is dead."""
    try:
        while True:
            with c.lock:
                if c.dead: c.out.clear(); c.chars = 0
                if not c.out: c.busy = False; return
                text, asked, _ = c.out.popleft(); c.chars -= len(text)
            if time.monotonic() - max(asked, c.asked) > MAX_AGE:
                now = time.monotonic(); code = await run_in_threadpool(over, c)
                if code: _take_out(c, code); continue
                c.asked = now
            if c.dead:
                with c.lock: c.out.clear(); c.chars = 0
                continue
            await asyncio.wait_for(c.ws.send_text(text), SEND_SEC)
    except asyncio.CancelledError:      # what still waits stays until the next put() starts a task, or the socket is closed
        with c.lock: c.busy = False
        raise
    except Exception:      # too slow, or going away
        with c.lock: c.busy = False; c.out.clear(); c.chars = 0
        _close(c, TRY_LATER)

def _close(c: Conn, code: int):
    """Says so, schedules the close and has "offline" said (no database here). Not online from here on, so a call goes out as a push."""
    c.code = code; c.dead = True; coro = _close_later(c, code)
    try: asyncio.run_coroutine_threadsafe(coro, c.loop)
    except Exception: coro.close()      # the re-check takes it out of the list
    hub.note(c.user_id)

def _take_out(c: Conn, code: int):
    _close(c, code); hub.remove(c)

def recheck_once() -> int:
    """A check that fails closes nobody: it is logged, tried again in a minute, and an alarm line is written from the third in a row on."""
    global recheck_failed
    if not hub.waiting.empty() and not hub._start_sender(): hub._give_up()
    with hub.state_lock: left = next(iter(hub.todo), None)
    if left: hub.note(left)      # its thread couldn't be started before, or has died
    with hub.lock: every = [c for s in hub.conns.values() for c in s]
    for c in every:
        if c.dead: _take_out(c, c.code)       # left over from a round that broke off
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
    for c, code in bad: c.code = code; c.dead = True
    for c, code in bad: _take_out(c, code)      # from here on nothing is sent to it and nothing it sends is handled
    return len(bad)

async def _close_later(c: Conn, code: int):
    import random
    await asyncio.sleep(random.uniform(0, RECHECK_SPREAD_SEC))
    try: await asyncio.wait_for(c.ws.close(code=code), 10)
    except Exception: pass

def start_recheck() -> bool:
    """Asked at every new socket and after every batch of deliveries: a thread that has died is replaced. False: it can't be started. Never raises."""
    global _recheck
    def run():
        while True:
            time.sleep(RECHECK_SEC)
            try: recheck_once()
            except Exception: log.exception("ALARM socket re-check stopped for a round")
    with hub.lock:
        if _recheck is not None and _recheck.is_alive(): return True
        if _recheck is not None: log.error("ALARM the socket re-check thread had died; starting a new one")
        try: t = threading.Thread(target=run, daemon=True, name="vl-rt-recheck"); t.start(); _recheck = t; return True
        except Exception as e: _recheck = None; log.error("ALARM the socket re-check thread can't be started (%s)", type(e).__name__); return False

# ---------- socket ----------
def feature(db: Session, u: M.User | None, flag: str, side: str | None = None) -> bool:
    """side: "glow" or "hush" for a switch that has one per section (feature_registry.PAIRED). Resolved per user; cached on the session (one request / one frame) so loops don't re-resolve the config."""
    from . import config_resolver as R
    ck = ("vl_features", u.id if u else None)
    from .feature_registry import CLIENT, asked
    if ck not in db.info: db.info[ck] = R.features_of(db, u, client=CLIENT.get())      # the phone asking: device and app version layers hold here too, as in /app-config
    ok = asked(db.info[ck], flag, side)
    if not ok:
        from .turn_on import note_off; note_off(flag)      # an admin page that meets a closed part shows its switch
    if ok and u is not None:
        from .pulse import note_use; note_use(db, u.id, flag)
    return ok

def _auth(token: str):
    """→ (user_id, ghost, close_code|None)"""
    return _auth_claims(token)[:3]

def _auth_claims(token: str):
    """→ (user_id, ghost, close_code|None, the claims that were checked)"""
    try: data = decode_access(token or "")
    except jwt.PyJWTError: return None, False, 4401, {}
    db = SessionLocal()
    try:
        u = db.get(M.User, str(data["sub"]))
        if not u or data.get("tv", 0) != (u.token_version or 0): return None, False, 4401, {}
        if u.suspended: return None, False, 4403, {}
        from .join_fee import closed as _unpaid
        if _unpaid(db, u): return None, False, 4402, {}      # the joining fee is not paid yet
        from .security import signed_in
        if signed_in(db, f"Bearer {token}") is None: return None, False, 4401, {}   # this device was signed out, or the account is deleted
        if not feature(db, u, "realtime"): return None, False, 4403, {}
        from .v2common import ghost_now
        if (u.profile or {}).get("ghost_at"): data = {**data, "ghostSlot": _slot()}
        return u.id, ghost_now(u), None, data
    finally: db.close()

def _slot() -> int: return M.now_ms() // 900_000      # a quarter of an hour: every time zone's hours begin at one

def _own_hours(c: "Conn"):
    """Their own hidden hours may begin or end while they are connected: looked at with a ping, at most once a quarter of an hour, and only for people who chose hours."""
    now = _slot()
    if c.slot is None or c.slot == now: return
    from .v2common import ghost_now
    db = SessionLocal()
    try: u = db.get(M.User, c.user_id); g = bool(u and ghost_now(u))
    except Exception as e: log.warning("realtime: hidden hours not read, tried again (%s)", type(e).__name__); return
    finally: db.close()
    c.slot = now; hub.turn(c.user_id, g)

def _sid_of(token: str) -> str | None:
    try: return decode_access(token or "").get("sid")
    except jwt.PyJWTError: return None

def presence_targets(uid: str) -> list[str]:
    db = SessionLocal()
    from .v2common import friends_of
    try: return friends_of(db, uid)   # never to someone blocked: online and last seen
    finally: db.close()

def _presence(uid: str, online: bool):
    """One session at a time, and none while it publishes: two at once could use up the pool."""
    db = SessionLocal()
    try:
        u = db.get(M.User, uid)
        if not u: return
        from .v2common import ghost_now
        ghost = ghost_now(u)
        if online and ghost: return
        if not online and not ghost: u.last_seen_at = M.now_ms(); db.commit()
        from . import privacy_rules as PR  # CAT10K M026: per-contact exceptions for online / last seen
        no_online, no_seen = PR.hidden_presence(db, u)
        seen = u.last_seen_at if u.last_seen_visible is not False else None
        from .v2common import blocked_ids
        if online:
            from .call_parts import free_now
            try: free_now(db, uid)      # whoever asked "tell me when free" after a call (callNoAnswer)
            except Exception: db.rollback(); log.exception("tell when free failed")
        blocked = blocked_ids(db, uid)   # R114 port (722cb000d): blocks from before end_ties kept their friendship rows; presence stops across them both ways
    finally: db.close()
    for t in presence_targets(uid):
        if t in no_online or t in blocked: continue
        hub.publish([t], {"type": "presence", "userId": uid, "online": online, "lastSeen": None if t in no_seen else seen})

def presence_shown(db, uid: str, other: str) -> bool:
    """Was `other` being shown uid's online state just now? (friends, uid online, not a ghost, not hidden from them). Asked BEFORE a block ends the friendship."""
    u = db.get(M.User, uid)
    if not u or not db.get(M.Friend, (uid, other)) or not hub.online(uid): return False
    from .v2common import ghost_now
    from . import privacy_rules as PR
    return not (ghost_now(u) or other in PR.hidden_presence(db, u)[0])


def hide_presence_from(uid: str, other: str):
    """After a block (R114 port of 722cb000d): the other side's open sockets get an ordinary "offline", the same event as anyone going offline with last
    seen hidden, so it says nothing about a block. The caller asks presence_shown first."""
    hub.publish([other], {"type": "presence", "userId": uid, "online": False, "lastSeen": None})


def _came_online(uid: str, ghost: bool):
    hub.mark(uid, True)
    if not ghost: _presence(uid, True)

AFAR_WAIT_SEC = 2      # another server's "online" comes through the database a moment later than a socket here closes

def _went_offline(uid: str, ghost: bool):
    hub.mark(uid, False)
    # Only announce "offline" when no other process still holds a socket for this user (shared presence via Redis).
    if ghost or hub.online(uid): return
    if bridge.active():      # they may have just connected at another server: its word is on its way. Once more after a moment, in this state thread only
        time.sleep(AFAR_WAIT_SEC)
        if hub.online_local(uid) or hub.online(uid): return
    _presence(uid, False)

def _hidden_for(uid: str, sid: str) -> frozenset:
    from .duress import hidden_convs
    db = SessionLocal()
    try: return frozenset(hidden_convs(db, uid, sid))
    finally: db.close()

def _first_frames(c: Conn, uid: str, ep: str, since: int | None, moment: int | None = None) -> tuple[list[tuple[str, int | None]], int]:
    """(hello, and with ?since= the replay or a resync, as (text, seq)), the highest seq they cover. In a worker thread.
    moment: the phone comes from another server; what it missed is found by time (missed_at)."""
    if since is None: return [(_text({"type": "hello", "userId": uid, "serverTime": M.now_ms(), "epoch": ep}), None)], 0
    if since < 0 and moment: frames, cur = hub.missed_at(uid, moment)
    else: frames, cur = (None, hub.missed(uid, 0)[1]) if since < 0 else hub.missed(uid, since)
    out = [(_text({"type": "hello", "userId": uid, "serverTime": M.now_ms(), "epoch": ep, "seq": cur, "replay": frames is not None}), None)]
    if frames is None: out.append((_text({"type": "resync", "seq": cur}), None))
    else:
        from .duress import conv_of
        out += [(_text(f), f["seq"]) for f in frames if not (c.hide and conv_of(f) in c.hide)]      # a replay to a decoy session skips the hidden chats too
    return out, (cur if frames is None else (frames[-1]["seq"] if frames else since))

@router.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    token = ws.query_params.get("token", "")
    uid, ghost, code, claims = await run_in_threadpool(_auth_claims, token)
    await ws.accept()
    if code: await ws.close(code=code); return
    if not start_recheck(): await ws.close(code=TRY_LATER); return      # silent sockets couldn't be found
    hub.start_subscriber()
    c = Conn(ws, asyncio.get_running_loop(), uid, claims); c.ghost = ghost; c.busy = True      # busy: events wait in its queue until hello (and the replay) is out
    if c.sid: c.hide = await run_in_threadpool(_hidden_for, uid, c.sid)   # set before the socket joins the hub: no frame about a hidden chat can slip in first
    ep = await run_in_threadpool(epoch)
    since = parse_since(ws.query_params.get("since", ""), ep); moment = parse_moment(ws.query_params.get("since", ""), ep)
    window, n, strikes = int(time.time()), 0, 0
    hub.add(c)
    try:
        asked = time.monotonic(); code = await run_in_threadpool(over, c)      # it may have ended between the first check and add()
        if code or c.dead:
            c.code = code or c.code; c.dead = True; await ws.close(code=c.code); return
        first, last = await run_in_threadpool(_first_frames, c, uid, ep, since, moment)
        with c.lock:      # what came in meanwhile stays behind them, less what the replay already gave
            if since is not None: c.floor = last; live = [x for x in c.out if x[2] is None or x[2] > last]
            else: live = list(c.out)
            c.out = deque([(t, asked, s) for t, s in first] + live); c.chars = sum(len(x[0]) for x in c.out)
        _start_out(c); hub.note(uid)
        while True:
            raw = await ws.receive_text()
            if len(raw) > MAX_FRAME: await ws.close(code=1009); break
            sec = int(time.time())
            if sec != window: window, n = sec, 0
            n += 1
            if n > FRAMES_PER_SEC:
                strikes += 1
                if strikes > 5: await ws.close(code=4408); break
                put(c, _text({"type": "error", "code": "slow_down", "message": "Too many frames"}), time.monotonic()); continue
            code, reply, asked = await run_in_threadpool(frame, c, raw)
            if not code and c.dead: code = c.code      # ended meanwhile
            if code: c.code = code; c.dead = True; await ws.close(code=code); break
            if reply: put(c, _text(reply), asked)
    except WebSocketDisconnect: pass
    except Exception as e:      # closed from another side already, or something broke: never left open without a word
        if not c.dead: log.warning("realtime: a socket ended unexpectedly (%s)", type(e).__name__)
        try: await ws.close(code=c.code if c.dead else TRY_LATER)
        except Exception: pass
    finally:
        c.dead = True; hub.remove(c); hub.note(uid)      # never awaited: this task may be being cancelled. The state thread says "offline", if it is true

def err(code: str, message: str, ref: str | None = None) -> dict: return {"type": "error", "code": code, "message": message, "ref": ref}

def frame(c: Conn, raw: str) -> tuple[int | None, dict | None, float]:
    """→ (close code, answer, when it was checked). Asked before anything of the frame is looked at, and again before an answer that isn't a pong."""
    asked = time.monotonic()
    if code := over(c): return code, None, asked
    try: msg = json.loads(raw); assert isinstance(msg, dict) and isinstance(msg.get("type"), str)
    except Exception: return None, {"type": "error", "code": "bad_frame", "message": "Send JSON objects with a type"}, asked
    reply = handle(c.user_id, msg)
    if msg["type"] == "ping": _own_hours(c)
    if reply and reply.get("type") != "pong":
        asked = time.monotonic()
        if code := over(c): return code, None, asked
    return None, reply, asked

def handle(uid: str, msg: dict) -> dict | None:
    """One client frame (runs in a worker thread with its own DB session)."""
    t = msg["type"]
    if t == "ping": return {"type": "pong", "at": M.now_ms()}
    if t == "kite":
        from .live_home import kite_room
        if not kite_room(uid): return None
    db = SessionLocal()
    try:
        u = db.get(M.User, uid)
        if not u or u.suspended: return err("auth", "Session ended", t)
        from .review_account import frame_ok
        if not frame_ok(db, uid, msg): return err("not_allowed", "This test account can't do that", t)
        if t in ("typing", "touch", "kite", "read", "delivered") or t.startswith("call."):
            from .calls import ENDS
            from .v2common import side_off
            if t not in ENDS and side_off(db, u, "chat"): return err("disabled", "Hush is switched off right now", t)      # main switch; a call that is on can always be hung up
        if t == "typing":
            from .v2common import ghost_now
            if not feature(db, u, "typing"): return err("disabled", "Not enabled", t)
            c = db.get(M.Conv, str(msg.get("convId", ""))[:40])
            if not c or uid not in c.members: return err("not_found", "Conversation not found", t)
            if ghost_now(u): return None  # ghosts don't broadcast typing
            if (((u.settings or {}).get("hush") or {}).get("typingVisible")) is False: return None  # Hush: typing hidden
            from . import privacy_rules as PR
            if PR.typing_off(db, u, c.id): return None  # CAT10K M026: typing hidden in this chat
            from .v2common import blocked_ids
            blocked = blocked_ids(db, uid)   # R114 port (57e88ad39): typing never reaches someone blocked either way
            hub.publish([m for m in c.members if m != uid and m not in blocked], {"type": "typing", "convId": c.id, "userId": uid, "on": bool(msg.get("on"))}); return None
        if t in ("touch", "kite"):      # live engines touchSync and kiteDuel (OFF): where a finger is on the glass, or a kite in the sky, to the one other person of the chat; never stored. Whoever hides their typing here hides this too
            from . import privacy_rules as PR
            from .v2common import blocked_ids, ghost_now
            if not (feature(db, u, "touchSync") if t == "touch" else feature(db, u, "kiteDuel")): return err("disabled", "Not enabled", t)
            if t == "kite":
                from .live_home import kite_day
                if not kite_day(db, u): return err("disabled", "Kites fly on a kite festival", t)
            c = db.get(M.Conv, str(msg.get("convId", ""))[:40]); at = [msg.get("x"), msg.get("y"), *([msg.get("w")] if t == "kite" else [])]
            if not c or uid not in c.members or c.group or len(c.members) != 2: return err("not_found", "Conversation not found", t)
            if any(isinstance(q, bool) or not isinstance(q, (int, float)) or not 0 <= q <= 1 for q in at): return err("rejected", "Not a place on the glass", t)
            more = {k: msg.get(k) for k in ("n", "c")} if t == "kite" else {}      # how often their own string was cut, and which colour they fly
            if any(isinstance(q, bool) or not isinstance(q, int) or not 0 <= q <= 99 for q in more.values()): return err("rejected", "Not a kite", t)
            if ghost_now(u) or (((u.settings or {}).get("hush") or {}).get("typingVisible")) is False or PR.typing_off(db, u, c.id): return err("hidden", "You hide when you write here, so your kite is not seen", t) if t == "kite" else None      # only the sender is told, about their own choice
            other = next(m for m in c.members if m != uid)
            if other not in blocked_ids(db, uid): hub.publish([other], {"type": t, "convId": c.id, "userId": uid, "x": round(at[0], 3), "y": round(at[1], 3), **({"w": round(at[2], 2), **more} if t == "kite" else {"on": msg.get("on") is True})})
            return None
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
