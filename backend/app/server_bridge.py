"""Several servers, each with its own Redis (or none), one database: what one of them must know of another goes through Postgres.

OFF unless SERVER_BRIDGE=1. A server is everybody who shares one Redis (its run id), or one process when there is no REDIS_URL. So with one shared
Redis all of them are the same server, nothing is sent, and that way keeps working as it always did.

What goes across (send): events for open apps, who is online, "this kept setting is old", the slow limits (codes, sign-ins, rare writes), the counts of
wrong passwords, the use of outside services, the heartbeats of the jobs. NOT: typing-speed limits (windows under 10 minutes), counts of pages for staff.
How: a thread of the sending process writes what waits as ONE row (kv ns "srvbus", encrypted with MASTER_KEY, removed after KEEP_SEC) and says its key
with NOTIFY. Every process listens on a connection of its own (DATABASE_DIRECT_URL: PgBouncer can't hold a LISTEN); one per server, the holder of an
advisory lock, reads the row and hands it to its own Redis. publish() only puts something in a list: it never waits for the database.
One server alone: one small row every BEAT_SEC and nothing per event.
Lost connection: rows of the last CATCH_SEC are read again; if it took longer, the open apps connect again and reload."""
import hashlib, json, logging, os, threading, time, uuid, zlib
from collections import deque
from .config import DATABASE_URL, REDIS_URL

log = logging.getLogger("vibeloop")
ON = os.environ.get("SERVER_BRIDGE", "").strip().lower() in ("1", "true", "on")
NS, CHANNEL = "srvbus", "vl_servers"
BEAT_SEC, ALIVE_SEC, KEEP_SEC, CATCH_SEC = 20, 70, 180, 50
MOMENT_SEC = 10                      # typing, calls and online states older than this are not told any more
SHARED_WINDOW = 600                  # a limit counted over this many seconds or more is counted for all servers together
OPS_MAX, CHARS_MAX, WAIT_CHARS = 500, 1_000_000, 50_000_000
COPY_MAX, COPY_EACH = 20_000, 2_000      # what a new server is given: so many limits, so many hits of each
_NOW = "CAST(extract(epoch FROM clock_timestamp()) * 1000000 AS bigint)"      # the database's clock, the same for every server
# The three statements, built here from constants only (Semgrep: no text() with a string made at the call): values are always bound.
_INSERT_SQL = "INSERT INTO kv (ns, key, value) VALUES (:ns, lpad(CAST(" + _NOW + " AS text), 17, '0') || :who, json_build_object('v', CAST(:v AS text))) RETURNING key"
_SWEEP_SQL = "DELETE FROM kv WHERE ns = :ns AND key < lpad(CAST(" + _NOW + " - :old AS text), 17, '0')"


class Bridge:
    def __init__(self):
        self.proc = uuid.uuid4().hex[:8]; self.host = ""; self.started = False
        self.ready = False; self.many = False                        # ready: we listen; many: another server is there
        self.others: dict[str, float] = {}                           # server -> when it was heard last (monotonic)
        self.lock = threading.Lock(); self.wake = threading.Event(); self.stop = threading.Event()
        self.ops: deque = deque(); self.chars = 0; self.lost: set[str] = set()      # lost: people whose events didn't fit; told to reload
        self.n = 0; self.lead = False; self.last = 0.0; self.beat_at = self.asked_at = 0.0; self.got: dict[str, float] = {}
        self.sent = self.taken = self.errors = 0

    # ---- giving
    def active(self) -> bool:
        """Is there somebody to tell? While we don't know yet: yes."""
        return self.started and (self.many or not self.ready)

    def send(self, kind: str, *rest):
        """Never waits, never raises. The database is asked by a thread of our own."""
        if not self.active(): return
        self._put(kind, *rest)

    def _put(self, kind: str, *rest):
        try: row = json.dumps([kind, *rest], separators=(",", ":"), ensure_ascii=False)
        except (TypeError, ValueError): log.exception("server bridge: something can't be written as JSON and stays here"); return
        with self.lock:
            if self.chars + len(row) > WAIT_CHARS:
                if kind == "e": self.lost.update(rest[0])
                full = True
            else: self.ops.append(row); self.chars += len(row); full = False
        if full and self.errors % 1000 == 0: log.error("ALARM server bridge: too much waits for the database")
        if full: self.errors += 1
        self.wake.set()

    def _batch(self) -> list[str]:
        out, n = [], 0
        with self.lock:
            while self.ops and len(out) < OPS_MAX and (not out or n + len(self.ops[0]) <= CHARS_MAX): out.append(self.ops.popleft()); n += len(out[-1])
            self.chars -= n
            if not self.ops and self.lost: out.append(json.dumps(["e", list(self.lost), {"type": "resync"}])); self.lost = set()
        return out

    def _write(self, rows: list[str]):
        from sqlalchemy import text
        from .crypto_store import fernet
        from .db import engine
        body = fernet().encrypt(zlib.compress(("[" + ",".join(rows) + "]").encode(), 1)).decode(); self.n += 1
        with engine.begin() as c:      # not a Session: its commits raise the settings' write count
            key = c.execute(text(_INSERT_SQL),
                            {"ns": NS, "who": f"-{self.host}-{self.proc}{self.n}", "v": body}).scalar()
            c.execute(text("SELECT pg_notify(:c, :k)"), {"c": CHANNEL, "k": key})
        self.sent += len(rows)

    def _send_all(self):
        while not self.stop.is_set():
            self.wake.wait(5); self.wake.clear(); rows = []
            if not self.host: continue      # nobody to sign it yet
            try:
                while rows := self._batch(): self._write(rows)
            except Exception as e:      # tried again; this thread never ends
                self.errors += 1; self._warn("not written, tried again", e)
                with self.lock: self.ops.extendleft(reversed(rows)); self.chars += sum(map(len, rows))
                self.stop.wait(1); self.wake.set()

    def _warn(self, what: str, e: Exception | None = None, level=logging.WARNING):
        """The first, and then one in a hundred: a database or Redis that is away must not fill the log."""
        if self.errors % 100 == 1: log.log(level, "server bridge: %s (%s); %s so far", what, type(e).__name__ if e else "-", self.errors)

    # ---- listening
    def start(self) -> bool:
        """At the start of every process (API and worker). Off, or not Postgres: nothing happens."""
        if not ON or self.started: return self.started
        if not DATABASE_URL.startswith("postgresql"): log.error("SERVER_BRIDGE needs Postgres"); return False
        self.started = True
        threading.Thread(target=self._send_all, daemon=True, name="vl-bridge-out").start()
        threading.Thread(target=self._run, daemon=True, name="vl-bridge-in").start()
        return True

    def _who(self) -> str:
        """Everybody at one Redis is one server. The id is Redis's own and new at each of its starts, so a copied disk doesn't make two servers one."""
        if not REDIS_URL: return self.proc
        from .cache import cache
        v = cache._redis().info("server")["run_id"]; return hashlib.sha256(str(v).encode()).hexdigest()[:10]

    def _name(self) -> str:
        """At the start. A Redis that doesn't answer: this process alone, until it does (_turn asks again)."""
        try: return self._who()
        except Exception as e: self.errors += 1; self._warn("our Redis doesn't answer, this process is on its own", e); return "p" + self.proc

    def _run(self):
        from .jobs import _engine
        while not self.stop.is_set():
            raw = None
            try:
                self.host = self._name(); raw = _engine().raw_connection(); c = raw.driver_connection; c.rollback(); c.autocommit = True
                c.execute(f"LISTEN {CHANNEL}"); self._joined(c)
                while not self.stop.is_set():
                    keys = [x.payload for x in c.notifies(timeout=1, stop_after=1)]
                    self._hear(c, keys); self._turn(c)
            except Exception as e:
                self.errors += 1; self._warn("not listening, tried again", e)
            finally:
                self.ready = self.lead = False
                if raw is not None:
                    try: raw.invalidate(); raw.close()
                    except Exception: pass
            self.stop.wait(2)

    def _joined(self, c):
        """We listen from here on. Who is there, what did we miss, and are the open apps still right?"""
        first, gap = not self.last, time.monotonic() - self.last
        self.lead = False; self._lead(c)
        for (k,) in c.execute(f"SELECT key FROM kv WHERE ns = %s AND key > lpad(({_NOW} - %s)::text, 17, '0')", (NS, ALIVE_SEC * 1_000_000)).fetchall(): self._seen(k)
        self.last = time.monotonic(); self.beat_at = 0.0; self._turn(c)
        if (first and self.many) or (not first and gap > CATCH_SEC):
            from .cache import cache
            from .realtime import hub
            if first: time.sleep(1)      # until the others have heard of us
            cache.forget_settings(); hub.again()
        self.ready = True      # until here everything is put in the list, whoever is there

    def _lead(self, c) -> bool:
        """One process of this server reads the rows. The lock ends with this connection, so another one takes over at once, with what was not read yet."""
        if self.lead: return True
        k = int.from_bytes(hashlib.sha256(f"vl-bridge:{self.host}".encode()).digest()[:4], "big") & 0x7FFFFFFF
        self.lead = bool(c.execute("SELECT pg_try_advisory_lock(%s)", (k,)).fetchone()[0])
        if self.lead: self._catch_up(c)
        return self.lead

    def _seen(self, key: str) -> str | None:
        """The server a key is from; None: ourselves. A new one is told who is online here, and gets our limits."""
        try: host = key.split("-")[1]
        except IndexError: return None
        if host == self.host: return None
        now = time.monotonic(); new = now - self.others.get(host, -1e9) > ALIVE_SEC; self.others[host] = now
        if new:
            self.many = True; log.warning("server bridge: another server is there (%s)", host)
            self._say_online()
            if self.lead: self._copy(); self._matches()
        return host

    def _hear(self, c, keys: list[str]):
        ours = [k for k in keys if self._seen(k)]
        if ours and self.lead: self._read(c, ours)

    def _catch_up(self, c):
        rows = c.execute(f"SELECT key FROM kv WHERE ns = %s AND key > lpad(({_NOW} - %s)::text, 17, '0') ORDER BY key", (NS, CATCH_SEC * 1_000_000 + 10_000_000)).fetchall()
        self._read(c, [k for (k,) in rows if k.split("-")[1] != self.host])

    def _claim(self, key: str) -> bool:
        """Each row once for this server, also when another process of it takes over."""
        if key in self.got: return False
        self.got[key] = time.monotonic()
        if not REDIS_URL: return True
        from .cache import cache
        try: return bool(cache._redis().set("vl:bridge:got:" + key, 1, nx=True, ex=2 * KEEP_SEC))
        except Exception: return True

    def _read(self, c, keys: list[str]):
        from .crypto_store import fernet
        for i in range(0, len(keys), 50):
            part = [k for k in keys[i:i + 50] if self._claim(k)]
            if not part: continue
            found = {k: (v, age) for k, v, age in c.execute(f"SELECT key, value->>'v', ({_NOW} - left(key, 17)::bigint) / 1000000.0 FROM kv WHERE ns = %s AND key = ANY(%s)", (NS, part)).fetchall()}
            for k in part:
                if k not in found: continue
                try: ops = json.loads(zlib.decompress(fernet().decrypt(found[k][0].encode())))
                except Exception as e: self.errors += 1; self._warn("ALARM a row can't be read; is MASTER_KEY the same on every server?", e, logging.ERROR); continue
                for op in ops:
                    try: take(self, op, float(found[k][1])); self.taken += 1
                    except Exception as e: self.errors += 1; self._warn("one thing from another server couldn't be used", e)

    def _turn(self, c):
        now = time.monotonic(); self.last = now
        self.many = any(t > now - ALIVE_SEC for t in self.others.values())
        if now - self.asked_at > 3: self.asked_at = now; self._lead(c)
        if now - self.beat_at < BEAT_SEC: return
        self.beat_at = now
        try: who = self._who()
        except Exception: who = self.host      # Redis doesn't answer: we stay who we are
        if who != self.host: raise RuntimeError("our Redis is a new one")      # connect again under its name
        for h in [h for h, t in self.others.items() if t < now - ALIVE_SEC]: self.others.pop(h); log.warning("server bridge: a server has gone (%s)", h)
        for k in [k for k, t in self.got.items() if t < now - 2 * KEEP_SEC]: self.got.pop(k)
        if self.many: self._say_online()
        if self.lead:
            self._put("here"); self._catch_up(c)
            c.execute(f"DELETE FROM kv WHERE ns = %s AND key < lpad(({_NOW} - %s)::text, 17, '0')", (NS, KEEP_SEC * 1_000_000))

    def _say_online(self):
        from .realtime import NODE, hub
        with hub.lock: uids = [u for u, s in hub.conns.items() if any(not c.dead for c in s)]
        for i in range(0, len(uids), 5000): self._put("on", NODE, uids[i:i + 5000])

    def _copy(self):
        """A server that has just begun counts from nothing: whoever has used up their codes would get new ones there."""
        from . import ato, connect, ratelimit
        for what in (ratelimit.limiter, ato, connect):
            try:
                for op in what.copy(COPY_MAX, COPY_EACH): self._put(*op)
            except Exception as e: self.errors += 1; log.warning("server bridge: the limits couldn't be copied (%s)", type(e).__name__)

    def _matches(self):
        """Matches that run in our Redis are written down, so that the other server goes on from the same moment."""
        try:
            from .game_play import to_database
            to_database()
        except Exception as e: self.errors += 1; self._warn("running matches weren't written down", e)

    def servers(self) -> int:
        """How many servers there are right now, this one included (for the limits counted per server: ratelimit.share)."""
        if not self.many: return 1
        now = time.monotonic(); return 1 + sum(1 for t in self.others.values() if t > now - ALIVE_SEC)

    def view(self) -> dict:
        """For the staff page: this process's own picture."""
        return {"on": self.started, "listening": self.ready, "server": self.host, "others": len(self.others) if self.many else 0, "reads": self.lead, "waiting": len(self.ops),
                "sent": self.sent, "taken": self.taken, "errors": self.errors}


def take(b: Bridge, op: list, age: float):
    """One thing another server said, into our own Redis or memory. Nothing here says it on again."""
    kind, *x = op
    if kind == "e":
        from .realtime import ephemeral, hub
        if age <= MOMENT_SEC or not ephemeral(x[1]) or x[1].get("type") in ("resync", "hours", "hidden"): hub.from_afar(x[0], x[1])
    elif kind in ("on", "off"):
        from .realtime import hub
        if kind == "off" or age <= ALIVE_SEC: hub.mark_afar(x[0], x[1], kind == "on")
    elif kind == "del":
        from .cache import cache
        cache.drop_here(x[0])
    elif kind == "inc":
        from .cache import cache
        cache.incr_here(x[0])
    elif kind in ("hit", "hits"):
        from .ratelimit import limiter
        limiter.note(*x)
    elif kind.startswith("ato."):
        from . import ato
        ato.take(kind, *x)
    elif kind.startswith("plug."):
        from . import connect
        connect.take(kind, *x)
    elif kind == "job":
        from . import jobs
        jobs.take(*x)
    elif kind == "err":
        from . import observability
        observability.keep(x[0])


def sweep() -> int:
    """At the start of a process and every hour, also when the bridge is off: nothing stays from a time when it was on."""
    if not DATABASE_URL.startswith("postgresql"): return 0
    from sqlalchemy import text
    from .db import engine
    try:
        with engine.begin() as c: return c.execute(text(_SWEEP_SQL), {"ns": NS, "old": KEEP_SEC * 1_000_000}).rowcount
    except Exception as e: log.warning("server bridge: old rows weren't removed (%s)", type(e).__name__); return 0


bridge = Bridge()
