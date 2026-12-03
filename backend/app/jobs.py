"""ENT-05 background jobs: one leader per loop, heartbeats, and an optional dedicated worker.

Every background loop (purge, addons, render, schedule, risk, subs, recon, alerts) runs through `start(name, fn, stop)`:
  * leader: the thread first takes a Postgres session advisory lock for that loop name on its own connection; only the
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
_lock = threading.Lock()
KEY = "vl:jobs:hb:"


def _key(name: str) -> int: return int.from_bytes(hashlib.sha256(f"vl-job:{name}".encode()).digest()[:4], "big") & 0x7FFFFFFF

def _redis():
    from .observability import _redis as r
    return r()

def beat(name: str, interval: float):
    d = {"at": time.time(), "interval": float(interval), "pid": os.getpid()}
    with _lock: _beats[name] = d
    r = _redis()
    if r:
        try: r.set(KEY + name, json.dumps(d), ex=int(max(600, interval * 6)))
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
    return {n: {**d, "ageSec": round(now - d["at"], 1), "stale": now - d["at"] > 3 * d["interval"] + 60} for n, d in out.items()}

class _Beat:
    """Looks like threading.Event to the loop; records a heartbeat on every wait()."""
    def __init__(self, name: str, ev: threading.Event): self.name, self.ev = name, ev
    def wait(self, timeout=None):
        beat(self.name, timeout or 60); return self.ev.wait(timeout)
    def is_set(self): return self.ev.is_set()
    def set(self): self.ev.set()

_lock_engine = None
def _engine():
    """Leader locks are session advisory locks, which PgBouncer transaction pooling can't hold: use DATABASE_DIRECT_URL
    (straight to Postgres) when set, else the normal engine."""
    global _lock_engine
    if _lock_engine is None:
        url = os.environ.get("DATABASE_DIRECT_URL", "").strip()
        if url:
            from sqlalchemy import create_engine
            # every leader loop keeps ONE connection for as long as it runs (the session lock lives on it), so this pool must
            # hold all loops at once: 2 + 10 starved the 13th loop onward on production (payorders, chatdue, postexpiry,
            # hiring, mediascope retried forever with QueuePool TimeoutError, 2 Dec)
            _lock_engine = create_engine(url, hide_parameters=True, pool_size=2, max_overflow=int(os.environ.get("LOCK_POOL_MAX_OVERFLOW", "48")),
                                         pool_pre_ping=True)
        else:
            from .db import engine as _lock_engine  # noqa: F811
    return _lock_engine

def _run(name: str, fn, stop: threading.Event, args: tuple, leader: bool = True):
    engine = _engine()
    if not leader:  # concurrent-safe loops (e.g. render claims jobs with SKIP LOCKED): every process runs one, heartbeats only
        try: fn(_Beat(name, stop), *args)
        except Exception: log.exception("job %s crashed", name)
        return
    while not stop.is_set():
        conn = None
        try:
            conn = engine.connect()
            if conn.execute(text("SELECT pg_try_advisory_lock(:k)"), {"k": _key(name)}).scalar():
                conn.commit(); log.info("job %s: leader in pid %s", name, os.getpid())
                beat(name, 60)
                fn(_Beat(name, stop), *args)
                return
        except Exception: log.exception("job %s crashed — retrying", name)
        finally:
            if conn is not None:
                try: conn.invalidate(); conn.close()  # the session really ends, and its lock with it: a connection only handed back to the pool would keep the lock
                except Exception: pass
        stop.wait(30)

def start(name: str, fn, stop: threading.Event, *args, leader: bool = True):
    if MODE == "off": return None
    t = threading.Thread(target=_run, args=(name, fn, stop, args, leader), daemon=True, name=name); t.start(); return t
