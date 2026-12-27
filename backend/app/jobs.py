"""ENT-05 background jobs: one leader per loop, heartbeats, and an optional dedicated worker.

Every background loop (purge, addons, render, schedule, risk, subs, recon, alerts) runs through `start(name, fn, stop)`:
  * leader: the thread first takes a Postgres session advisory lock for that loop name (one connection per process holds them all); only the
    holder runs the loop, so with 3 API replicas (or API + worker) each loop runs exactly once. Others retry every 30 s and
    take over if the leader dies (its connection — and lock — go away).
  * heartbeat: the loop gets a wrapped stop Event; each `stop.wait(interval)` records "ran at T, next within interval" in
    Redis (shared) or memory. A loop whose heartbeat is older than 3 × its interval + 60 s is reported stale on
    /admin/observability, /metrics and the alert sink.
  * DATABASE_DIRECT_URL env: where leader locks are taken (bypass PgBouncer transaction pooling in prod).
  * WORKER_MODE env: `all` (default — API processes run loops, leader lock prevents duplicates), `off` (API only; run
    `python -m app.worker` as the single worker). Tests run loops never (they call loop bodies directly)."""
import hashlib, json, logging, os, threading, time
from sqlalchemy import text

log = logging.getLogger("vibeloop.jobs")
MODE = os.environ.get("WORKER_MODE", "all").strip().lower()
_beats: dict[str, dict] = {}
_expected: dict[str, float] = {}      # every job this version has, also where WORKER_MODE=off: one that never ran has no heartbeat to be late
_elsewhere: set[str] = set()          # another process leads it
_erred: set[str] = set()              # logged an error since its last wait()
_told: dict[str, float] = {}
_last: dict[str, tuple[str, float]] = {}      # the last error of each job (the kind only, never whom it was about), for the staff list (job_control)
_fails: dict[str, int] = {}             # runs in a row that logged an error
_lock = threading.Lock()
KEY = "vl:jobs:hb:"


def _key(name: str) -> int: return int.from_bytes(hashlib.sha256(f"vl-job:{name}".encode()).digest()[:4], "big") & 0x7FFFFFFF

def _redis():
    from .observability import _redis as r
    return r()

class _Errors(logging.Handler):
    """Errors that a job logs reach the admin's error list (observability.capture), at most one every 10 minutes for each job, and the alert "Background job failing"."""
    def handle(self, r: logging.LogRecord):      # without the handler's lock (no shared stream): a slow Redis must not hold up every request that logs an error
        if (ok := self.filter(r)): self.emit(r)
        return ok
    def filter(self, r: logging.LogRecord):
        name = threading.current_thread().name
        if name not in _expected or r.levelno < logging.ERROR: return False
        _erred.add(name); _last[name] = (str(r.msg)[:160] + (f" ({r.exc_info[0].__name__})" if r.exc_info and r.exc_info[0] else ""), time.time())
        if time.time() - _told.get(name, 0) < 600: return False
        _told[name] = time.time(); return True
    def emit(self, r: logging.LogRecord):
        name = threading.current_thread().name
        try:
            import traceback
            from .observability import capture
            e = r.exc_info[1] if r.exc_info else None
            capture("job", f"{name}: {r.getMessage()}" + (f" ({type(e).__name__}: {e})" if e else ""), "".join(traceback.format_exception(e)[-6:]) if e else "")
        except Exception: pass

_ERRORS = _Errors(level=logging.ERROR)

def each(db, *steps):
    """Several things in one job: one that fails doesn't stop the rest."""
    for f in steps:
        try: f(db)
        except Exception: db.rollback(); log.exception("%s.%s failed", f.__module__, f.__name__)

def beat(name: str, interval: float, fails: int = 0):
    d = {"at": time.time(), "interval": float(interval), "pid": os.getpid(), "fails": fails}
    if name in _last: d["err"], d["errAt"] = _last[name]
    from .server_bridge import bridge
    bridge.send("job", name, d); take(name, d)

def take(name: str, d: dict):
    """Here, or from another server that leads this job (server_bridge): it isn't late there."""
    with _lock:
        if d["at"] >= _beats.get(name, {}).get("at", 0): _beats[name] = d
    r = _redis()
    if r:
        try: r.set(KEY + name, json.dumps(d), ex=int(max(600, d["interval"] * 6)))
        except Exception: pass

def beats() -> dict[str, dict]:
    out = dict(_beats); r = _redis()
    if r:
        try:
            for k in r.scan_iter(KEY + "*"):
                v = r.get(k)
                if v: out[(k.decode() if isinstance(k, bytes) else k)[len(KEY):]] = json.loads(v)
        except Exception: pass
    now = time.time()
    out = {n: {**d, "ageSec": round(now - d["at"], 1), "stale": now - d["at"] > 3 * d["interval"] + 60} for n, d in out.items()}
    for n, since in list(_expected.items()):
        if n not in out and n not in _elsewhere and now - since > 300 and (r or MODE != "off"):
            out[n] = {"at": 0, "interval": 60, "pid": None, "ageSec": round(now - since, 1), "stale": True, "never": True}
    return out

class _Beat:
    """Looks like threading.Event to the loop; records a heartbeat on every wait()."""
    def __init__(self, name: str, ev: threading.Event, token=None): self.name, self.ev, self.token = name, ev, token
    def wait(self, timeout=None):
        _fails[self.name] = _fails.get(self.name, 0) + 1 if self.name in _erred else 0; _erred.discard(self.name)
        beat(self.name, timeout or 60, _fails[self.name])
        done = _nap(self.name, self.ev, timeout)
        if not done and self.token is not None and not _still(self.name, self.token): raise LostLock(self.name)
        return done
    def is_set(self): return self.ev.is_set()
    def set(self): self.ev.set()

def _nap(name: str, ev, timeout) -> bool:
    """The waiting between two runs. Staff may end it early or hold the job back (job_control, OFF). True: the program stops."""
    from .job_control import woken
    if timeout is None: return ev.wait()
    end, since = time.monotonic() + timeout, int(time.time() * 1000)
    while True:
        left = end - time.monotonic()
        if left <= 0 or woken(name, since): return ev.is_set() or _hold(name, ev)
        if ev.wait(min(left, 10)): return True

def _hold(name: str, ev) -> bool:
    from .job_control import held
    while held(name):
        beat(name, 60, _fails.get(name, 0))
        if ev.wait(10): return True
    return False

class LostLock(Exception): """The connection with the leader locks ended: another process may lead this job now."""

_lock_engine = None
_conn = None                          # ONE connection holds the leader locks of every job in this process
_conn_lock = threading.RLock()
_held: dict[str, object] = {}
_seen_alive = 0.0

def _engine():
    """Leader locks are session advisory locks, which PgBouncer transaction pooling can't hold: use DATABASE_DIRECT_URL
    (straight to Postgres) when set, else DATABASE_URL. Not the pool that serves requests."""
    global _lock_engine
    if _lock_engine is None:
        from sqlalchemy import create_engine
        from sqlalchemy.pool import NullPool
        from .config import DATABASE_URL, PGBOUNCER
        url = os.environ.get("DATABASE_DIRECT_URL", "").strip()
        if not url and PGBOUNCER: log.error("DATABASE_DIRECT_URL isn't set: behind PgBouncer a job may run twice or never")
        _lock_engine = create_engine(url or DATABASE_URL, hide_parameters=True, poolclass=NullPool,
                                     connect_args={"connect_timeout": 10, "keepalives_idle": 30, "keepalives_interval": 10, "keepalives_count": 3, "tcp_user_timeout": 30000})
    return _lock_engine

def _drop():
    """The session really ends, and every lock with it. Each job notices at its next wait() and asks for its lock again."""
    global _conn
    c, _conn = _conn, None; _held.clear()
    if c is not None:
        try: c.invalidate(); c.close()
        except Exception: pass

def _ask(sql: str, **kw):
    global _conn, _seen_alive
    try:
        if _conn is None: _conn = _engine().connect()
        v = _conn.execute(text(sql), kw).scalar(); _conn.commit(); _seen_alive = time.time(); return v
    except Exception: _drop(); raise

def _take(name: str):
    """A token while this process leads the job, else None. Postgres gives one session the same lock twice, so _held is asked first."""
    with _conn_lock:
        if name in _held or not _ask("SELECT pg_try_advisory_lock(:k)", k=_key(name)): return None
        _held[name] = t = object(); return t

def _give(name: str, token) -> None:
    with _conn_lock:
        if _held.get(name) is not token: return
        del _held[name]
        try: _ask("SELECT pg_advisory_unlock(:k)", k=_key(name))
        except Exception: pass        # the session ended, and the lock with it

def _still(name: str, token) -> bool:
    with _conn_lock:
        if _held.get(name) is token and time.time() - _seen_alive > 30:
            try: _ask("SELECT 1")
            except Exception: pass
        return _held.get(name) is token

def _run(name: str, fn, stop: threading.Event, args: tuple, leader: bool = True):
    while not stop.is_set():
        token = None
        try:
            if leader and (token := _take(name)) is None: _elsewhere.add(name)
            else:      # leader=False: every process runs one (e.g. render claims jobs with SKIP LOCKED), heartbeats only
                if leader: _elsewhere.discard(name); beat(name, 60); log.info("job %s: leader in pid %s", name, os.getpid())
                if _hold(name, stop): return None
                if token is not None and not _still(name, token): raise LostLock(name)
                return fn(_Beat(name, stop, token), *args)
        except LostLock: log.warning("job %s: the lock connection ended, asking again", name)
        except Exception: log.exception("job %s crashed — retrying", name)
        finally:
            if token is not None: _give(name, token)
        stop.wait(30)

def start(name: str, fn, stop: threading.Event, *args, leader: bool = True, everywhere: bool = False):
    """everywhere: also in API processes with WORKER_MODE=off, because it saves what that process has in memory."""
    _expected.setdefault(name, time.time()); root = logging.getLogger()
    if _ERRORS not in root.handlers: root.addHandler(_ERRORS)
    if MODE == "off" and not everywhere: return None
    t = threading.Thread(target=_run, args=(name, fn, stop, args, leader), daemon=True, name=name); t.start(); return t
