"""Observability (ENT-2): request metrics, error capture, client error intake, alert rules, optional Sentry.

- MetricsMiddleware: per-minute counters (requests, 4xx, 5xx, latency histogram) in Redis when REDIS_URL is set, so all
  API processes add up; otherwise per process. Kept 2 h. /health*, /ws and OPTIONS are not counted.
- Unhandled server exceptions are recorded (type, message, short stack, path, request id; no bodies, no tokens) in a ring
  of the last 200 errors, and sent to Sentry when SENTRY_DSN is set (sentry-sdk, PII off, release = GIT_SHA).
- POST /client-errors: the mobile app and the admin app report crashes. Anonymous allowed, rate-limited per IP; message
  and stack are truncated and scrubbed of tokens/emails before storing.
- GET /admin/observability (ops.read): last 60 min series, p95 estimate, error ring, and alert rules evaluated live:
  5xx rate > 2 % (last 5 min, ≥ 50 req), p95 > 1500 ms (last 5 min), push failures > 5 % (24 h), backup older than 26 h,
  client crash burst (≥ 20 in 15 min). Each alert names its runbook section.
"""
import json, os, re, time, traceback
from collections import deque
from threading import Lock
from fastapi import APIRouter, Depends, Request, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from typing import Literal
from . import models as M
from .perms import perm

router = APIRouter()
BUCKETS = (50, 100, 250, 500, 1000, 2500, 5000)
SKIP = re.compile(r"^/(health|ws)")
RING_MAX = 200
_lock = Lock(); _local: dict[int, dict] = {}; _ring: deque = deque(maxlen=RING_MAX)
SCRUB = [(re.compile(r"Failing row contains \(.*", re.S), "Failing row contains ‹row›"), (re.compile(r"input_value=.*?(?=, input_type=|\n|$)"), "input_value=‹value›"), (re.compile(r"(invalid input (?:syntax|value) for [^:]{1,40}): \"[^\"]*\""), r"\1: ‹value›"),
         (re.compile(r"(?i)bearer\s+[\w\-.]+"), "Bearer ‹redacted›"), (re.compile(r"(?i)(token|code|password|secret|key)=[^&\s\"']+"), r"\1=‹redacted›"),
         (re.compile(r"[\w.+-]{1,64}@[\w-]+\.[\w.]+"), "‹email›"), (re.compile(r"Key \(([^)]*)\)=\([^)]*\)"), r"Key (\1)=‹value›"), (re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)"), "‹phone›"),      # Postgres repeats a value itself
         (re.compile(r"eyJ[\w-]{10,}\.[\w-]{10,}\.[\w-]+"), "‹jwt›")]
SENTRY = False


def scrub(s: str | None, n: int) -> str:
    s = (s or "")[: n * 2]
    for rx, rep in SCRUB: s = rx.sub(rep, s)
    return s[:n]


def _redis():
    from .config import REDIS_URL
    if not REDIS_URL: return None
    from .cache import cache
    try: return cache._redis()
    except Exception: return None


def _minute() -> int: return int(time.time() // 60)


def record(status: int, ms: float):
    m = _minute(); b = next((f"b{x}" for x in BUCKETS if ms <= x), "binf")
    fields = {"n": 1, b: 1, "sum": int(ms)}
    if status >= 500: fields["e5"] = 1
    elif status >= 400: fields["e4"] = 1
    r = _redis()
    if r is not None:
        try:
            p = r.pipeline(transaction=False); k = f"vl:m:{m}"
            for f, v in fields.items(): p.hincrby(k, f, v)
            p.expire(k, 7200); p.execute(); return
        except Exception: pass
    with _lock:
        row = _local.setdefault(m, {})
        for f, v in fields.items(): row[f] = row.get(f, 0) + v
        for old in [x for x in _local if x < m - 120]: _local.pop(old, None)


def _series(minutes: int = 60) -> list[dict]:
    now = _minute(); keys = list(range(now - minutes + 1, now + 1)); r = _redis(); rows = {}
    if r is not None:
        try:
            p = r.pipeline(transaction=False)
            for k in keys: p.hgetall(f"vl:m:{k}")
            for k, h in zip(keys, p.execute()): rows[k] = {x.decode(): int(y) for x, y in h.items()}
        except Exception: rows = {}
    if not rows:
        with _lock: rows = {k: dict(_local.get(k, {})) for k in keys}
    return [{"minute": k * 60_000, **rows.get(k, {})} for k in keys]


def p95(rows: list[dict]) -> int | None:
    n = sum(r.get("n", 0) for r in rows)
    if not n: return None
    need, acc = 0.95 * n, 0
    for x in BUCKETS:
        acc += sum(r.get(f"b{x}", 0) for r in rows)
        if acc >= need: return x
    return 10_000


def capture(source: str, message: str, stack: str = "", **meta):
    item = {"id": os.urandom(5).hex(), "at": M.now_ms(), "source": source, "message": scrub(message, 300), "stack": scrub(stack, 4000),
            **{k: scrub(str(v), 120) for k, v in meta.items() if v is not None}}
    from .server_bridge import bridge
    bridge.send("err", item)      # staff see the faults of every server, whichever one answers them
    return keep(item)

def keep(item: dict):
    r = _redis()
    if r is not None:
        try: r.pipeline(transaction=False).lpush("vl:err", json.dumps(item)).ltrim("vl:err", 0, RING_MAX - 1).execute(); return item
        except Exception: pass
    with _lock: _ring.appendleft(item)
    return item


def recent(n: int = 50) -> list[dict]:
    r = _redis()
    if r is not None:
        try: return [json.loads(x) for x in r.lrange("vl:err", 0, n - 1)]
        except Exception: pass
    with _lock: return list(_ring)[:n]


def _plain(scope) -> str:
    """The address without what stands in it for one person (an id, an invite code): /invites/{code}."""
    p = scope["path"]
    for k, v in (scope.get("path_params") or {}).items():
        if v not in (None, ""): p = p.replace(f"/{v}", f"/{{{k}}}")
    return p


_VARIES = re.compile(r"0x[0-9a-f]+|'[^']*'|\"[^\"]*\"|\b(?=\w*\d)[\w-]+\b", re.I)      # ids, numbers and quoted values: the same fault names another one each time

def grouped(items: list[dict]) -> list[dict]:
    """R71: the same fault once, the one that comes most first. items: newest first (recent())."""
    out: dict[tuple, dict] = {}
    for e in items:
        last = next((ln.strip() for ln in reversed((e.get("stack") or "").splitlines()) if "File " in ln or ln.strip().startswith("at ")), "")
        k = (e["source"], _VARIES.sub("#", e["message"].splitlines()[0] if e["message"] else ""), re.sub(r"[:,]? ?(line )?\d+(:\d+)?", "", last))
        g = out.setdefault(k, {"count": 0, "source": e["source"], "message": e["message"], "where": e.get("path") or e.get("route"), "last": e["at"]})
        g["count"] += 1; g["first"] = e["at"]; g.setdefault("items", []).append(e); g["key"] = k
    return sorted(out.values(), key=lambda g: (-g["count"], -g["last"]))


class MetricsMiddleware:
    def __init__(self, app): self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("method") == "OPTIONS" or SKIP.match(scope["path"]):
            return await self.app(scope, receive, send)
        t0 = time.perf_counter(); st = {"code": 500}
        async def wrapped(msg):
            if msg["type"] == "http.response.start": st["code"] = msg["status"]
            await send(msg)
        try:
            await self.app(scope, receive, wrapped)
        except Exception as e:
            rid = scope.get("vl_rid") or dict(scope.get("headers") or []).get(b"x-request-id", b"").decode("latin-1")[:32]
            capture("api", f"{type(e).__name__}: {e}", "".join(traceback.format_exception(e)[-6:]), path=_plain(scope), method=scope.get("method"), rid=rid)
            raise
        finally:
            try: record(st["code"], (time.perf_counter() - t0) * 1000)
            except Exception: pass


def init_sentry():
    global SENTRY
    dsn = os.environ.get("SENTRY_DSN", "").strip()
    if not dsn: return
    try:
        import sentry_sdk
        from .config import ENV
        sentry_sdk.init(dsn=dsn, environment=ENV, release=os.environ.get("GIT_SHA") or None, send_default_pii=False, include_local_variables=False, max_request_body_size="never",
                        traces_sample_rate=float(os.environ.get("SENTRY_TRACES", "0") or 0))
        SENTRY = True
    except Exception: SENTRY = False


def install(app):
    """Call once from main.py: adds the metrics middleware and starts Sentry if SENTRY_DSN is set."""
    app.add_middleware(MetricsMiddleware); init_sentry()


class ClientErr(BaseModel):
    source: Literal["mobile", "admin", "web", "website"]
    message: str = Field(min_length=1, max_length=2000)
    stack: str | None = Field(None, max_length=20000)
    route: str | None = Field(None, max_length=200)
    appVersion: str | None = Field(None, max_length=40)
    platform: str | None = Field(None, max_length=40)
    fatal: bool = False
    sessionId: str | None = Field(None, pattern=r"^[A-Za-z0-9_-]{8,40}$")   # EM-25-028: links a fatal crash to its app session


# ---------- EM-25-028 crash-free sessions (service target: at least 99.5 %) ----------
# A "session" is one app start (cold start or return after 30 min in the background). The app reports it with a random
# id; a fatal crash report carrying that id marks the session crashed (once). Daily counters in KV ns "quality"
# (key YYYY-MM-DD, IST), so the number survives restarts and is the same on every API worker.
TARGET_CRASH_FREE = 99.5

def _ist_day(ms: int | None = None) -> str:
    import datetime as dt
    return dt.datetime.fromtimestamp((ms or M.now_ms()) / 1000, dt.timezone(dt.timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d")

def _bump(field: str):
    """Atomic +1 on today's counter (row created once; concurrent workers serialise on the row lock)."""
    from .db import SessionLocal
    from sqlalchemy.dialects.postgresql import insert
    with SessionLocal() as db:
        day = _ist_day()
        db.execute(insert(M.KV).values(ns="quality", key=day, value={"sessions": 0, "crashed": 0}).on_conflict_do_nothing())
        row = db.execute(select(M.KV).where(M.KV.ns == "quality", M.KV.key == day).with_for_update()).scalar_one()
        v = dict(row.value); v[field] = int(v.get(field, 0)) + 1; row.value = v; db.commit()

class SessionIn(BaseModel):
    sessionId: str = Field(pattern=r"^[A-Za-z0-9_-]{8,40}$"); platform: str | None = Field(None, max_length=40); appVersion: str | None = Field(None, max_length=40)

@router.post("/client-sessions")
def client_session(b: SessionIn, req: Request):
    from .ratelimit import limiter, client_ip
    if limiter.hit(f"csess:ip:{client_ip(req)}", 600, 600): raise HTTPException(429, "Too many sessions")   # carrier NAT: many phones share one IP
    if limiter.hit(f"csess:id:{b.sessionId}", 1, 86400): return {"ok": True, "duplicate": True}   # count each session once
    _bump("sessions"); return {"ok": True}

@router.get("/admin/quality/crash-free")
def crash_free(days: int = 30, staff: M.User = Depends(perm("ops.read"))):
    from .db import SessionLocal
    import datetime as dt
    days = max(1, min(days, 120)); today = dt.datetime.strptime(_ist_day(), "%Y-%m-%d")
    keys = [(today - dt.timedelta(days=i)).strftime("%Y-%m-%d") for i in range(days)]
    with SessionLocal() as db:
        vals = {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == "quality", M.KV.key.in_(keys)))}
    rows = [{"day": k, "sessions": int(vals.get(k, {}).get("sessions", 0)), "crashed": int(vals.get(k, {}).get("crashed", 0))} for k in reversed(keys)]
    for r in rows: r["crashFreePct"] = round(100 * (1 - r["crashed"] / r["sessions"]), 2) if r["sessions"] else None
    n = sum(r["sessions"] for r in rows); c = sum(r["crashed"] for r in rows)
    pct = round(100 * (1 - c / n), 3) if n else None
    return {"target": TARGET_CRASH_FREE, "windowDays": days, "sessions": n, "crashed": c, "crashFreePct": pct,
            "meetsTarget": None if pct is None else pct >= TARGET_CRASH_FREE, "days": rows,
            "note": "Measured from app reports; sessions on apps that can't reach the server are not counted."}


@router.post("/client-errors")
def client_error(b: ClientErr, req: Request):
    from .ratelimit import limiter, client_ip
    dev = (req.headers.get("x-device-id") or "").strip()[:64]      # many phones share one address on mobile networks: each phone has its own small count, the address a wide one
    if dev and limiter.hit(f"cerr:d:{dev}", 30, 600): raise HTTPException(429, "Too many error reports")
    if limiter.hit(f"cerr:ip{'s' if dev else ''}:{client_ip(req)}", 3000 if dev else 30, 600): raise HTTPException(429, "Too many error reports")      # ips: phones with an id, together
    item = capture("web" if b.source == "mobile" and (b.platform or "").startswith("web") else b.source, b.message, b.stack or "", route=b.route, version=b.appVersion, platform=b.platform, fatal=b.fatal)
    if b.fatal and b.sessionId and not limiter.hit(f"ccrash:id:{b.sessionId}", 1, 86400): _bump("crashed")   # one crash per session
    if SENTRY:
        try:
            import sentry_sdk
            with sentry_sdk.push_scope() as s:
                s.set_tag("source", b.source); s.set_tag("platform", b.platform or ""); s.set_tag("route", item.get("route", ""))
                sentry_sdk.capture_message(item["message"], level="fatal" if b.fatal else "error")
        except Exception: pass
    return {"ok": True}


def alerts(rows: list[dict], vit: dict | None = None) -> list[dict]:
    last5 = rows[-5:]; n5 = sum(r.get("n", 0) for r in last5); e5 = sum(r.get("e5", 0) for r in last5); p = p95(last5)
    out = []
    def a(key, ok, sev, title, detail, runbook): out.append({"key": key, "firing": not ok, "severity": sev, "title": title, "detail": detail, "runbook": runbook})
    a("http_5xx", not (n5 >= 50 and e5 / n5 > 0.02), "high", "Server errors > 2 % (5 min)", f"{e5}/{n5} requests", "RUNBOOK §3 Bad deploy / Outage")
    a("latency_p95", not (p is not None and p > 1500), "medium", "p95 latency > 1.5 s (5 min)", f"p95 ≈ {p} ms" if p else "no traffic", "SCALING §2b")
    crash = [e for e in recent(200) if e["source"] in ("mobile", "admin", "web", "website") and e["at"] > M.now_ms() - 15 * 60_000]
    a("client_crashes", len(crash) < 20, "medium", "Client crash burst (≥ 20 in 15 min)", f"{len(crash)} reports", "RUNBOOK §2 Every incident")
    if vit:
        push = vit.get("push") or {}
        a("push_failures", not ((push.get("total") or 0) >= 20 and (push.get("failureRate") or 0) > 0.05), "low", "Push failures > 5 % (24 h)",
          f"{round((push.get('failureRate') or 0) * 100, 1)} % of {push.get('total') or 0}", "Admin → Push")
        bk = vit.get("backups") or {}
        a("backup_age", bk.get("ok") is not False, "high", "Newest backup older than 26 h / missing",
          f"{bk.get('ageHours', '—')} h · {bk.get('newest') or bk.get('status') or ''}", "RUNBOOK §4 Backups")
        st = (vit.get("media") or {}).get("storage") or {}
        a("media_storage", st.get("healthy") is not False, "high", "Media storage (S3) not healthy", str(st.get("detail") or st.get("backend") or "local disk"), "docs/operations/MEDIA_STORAGE.md §6")
    return out


@router.get("/admin/observability/breakers")
def breakers(staff: M.User = Depends(perm("ops.read"))):
    """EM-21-032: circuit-breaker state per provider host in this API process (closed / open / half-open)."""
    from .resilience import snapshot
    return snapshot()

@router.get("/admin/observability")
def admin_observability(staff: M.User = Depends(perm("ops.read"))):
    from .db import SessionLocal
    from .alert_sink import current_alerts
    rows = _series(60)
    from .watch import may_see_names, shown
    with SessionLocal() as s: now = current_alerts(s); full = may_see_names(s, staff)      # the same list that is sent
    tot = sum(r.get("n", 0) for r in rows)
    return {"sentry": SENTRY, "release": os.environ.get("GIT_SHA") or None,
            "lastHour": {"requests": tot, "e5": sum(r.get("e5", 0) for r in rows), "e4": sum(r.get("e4", 0) for r in rows), "p95ms": p95(rows)},
            "series": [{"minute": r["minute"], "n": r.get("n", 0), "e5": r.get("e5", 0)} for r in rows],
            "alerts": [shown(a, full) for a in now], "errors": (errs := recent(RING_MAX))[:50], "groups": [{k: v for k, v in g.items() if k not in ("items", "key")} for g in grouped(errs)[:30]]}


from . import alert_sink as _AS  # noqa: E402  ENT-09 /metrics + alert webhook
router.include_router(_AS.router)
from . import error_desk as _ED  # noqa: E402
router.include_router(_ED.router)      # faults kept in the database: search, solved, note

# ---------- EM-25-029 availability (target 99.9 % per month) ----------
# Server-side view: share of API requests that did not fail with 5xx, rolled up per IST day from the per-minute counters
# (Valkey/Redis in production, shared by all workers). It can't see time when the whole API is down or unreachable;
# an external uptime probe covers that (owner action, see docs/PRODUCTION_READINESS.md G7). Both are reported, neither assumed.
TARGET_AVAILABILITY = 99.9

def rollup_availability(db) -> int:
    """Add every finished minute since the last roll-up to today's counters. Called each minute by the alert loop (leader)."""
    from sqlalchemy.dialects.postgresql import insert
    st = db.get(M.KV, ("quality", "_avail_last_minute")); last = int((st.value or {}).get("m", 0)) if st else 0
    rows = [r for r in _series(120) if last < r["minute"] // 60_000 < _minute()]
    for r in rows:
        day = _ist_day(r["minute"])
        db.execute(insert(M.KV).values(ns="quality", key=day, value={"sessions": 0, "crashed": 0}).on_conflict_do_nothing())
        row = db.execute(select(M.KV).where(M.KV.ns == "quality", M.KV.key == day).with_for_update()).scalar_one()
        v = dict(row.value); v["requests"] = int(v.get("requests", 0)) + int(r.get("n", 0)); v["errors5xx"] = int(v.get("errors5xx", 0)) + int(r.get("e5", 0)); row.value = v
    if rows: db.merge(M.KV(ns="quality", key="_avail_last_minute", value={"m": max(r["minute"] // 60_000 for r in rows)}))
    db.commit(); return len(rows)

@router.get("/admin/quality/availability")
def availability(days: int = 30, staff: M.User = Depends(perm("ops.read"))):
    from .db import SessionLocal
    import datetime as dt
    days = max(1, min(days, 120)); today = dt.datetime.strptime(_ist_day(), "%Y-%m-%d")
    keys = [(today - dt.timedelta(days=i)).strftime("%Y-%m-%d") for i in range(days)]
    with SessionLocal() as db:
        vals = {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == "quality", M.KV.key.in_(keys)))}
    out = []
    for k in reversed(keys):
        n, e = int(vals.get(k, {}).get("requests", 0)), int(vals.get(k, {}).get("errors5xx", 0))
        out.append({"day": k, "requests": n, "errors5xx": e, "availabilityPct": round(100 * (1 - e / n), 3) if n else None})
    n = sum(r["requests"] for r in out); e = sum(r["errors5xx"] for r in out); pct = round(100 * (1 - e / n), 4) if n else None
    return {"target": TARGET_AVAILABILITY, "windowDays": days, "requests": n, "errors5xx": e, "availabilityPct": pct,
            "meetsTarget": None if pct is None else pct >= TARGET_AVAILABILITY, "days": out,
            "note": "Counts only requests that reached our server. When the server itself is down, only the outside check notices it."}
