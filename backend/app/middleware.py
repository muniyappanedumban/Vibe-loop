"""Pure-ASGI middlewares: security headers, request body cap, kill switches."""
import json
from sqlalchemy import select
from .db import SessionLocal
from . import models as M
from .route_path import route_path
from .security import SOURCE, WHY, why_of

MAX_BODY = 1_000_000  # 1 MB
DESIGN_BODY = 8_100_000  # POST /maker/design/pdf: the picture as base64
DOC_BODY = 10 * 1024 * 1024 + 65_536  # 10 MB document + form slack
CHUNK_BODY = 5 * 1024 * 1024 + 64 * 1024  # v4 resumable chunk (5 MB) + slack
MEDIA_BODY = 50 * 1024 * 1024 + 400_000  # 50 MB video + multipart overhead
SEC_HEADERS = [(b"x-content-type-options", b"nosniff"), (b"x-frame-options", b"DENY"), (b"referrer-policy", b"no-referrer"),
               (b"permissions-policy", b"camera=(), microphone=(), geolocation=(), payment=()"), (b"cache-control", b"no-store")]
CHAT_PREFIXES = ("/friends", "/pings", "/conv", "/messages", "/search/messages", "/bridge", "/status", "/towns")
# Glow-only APIs: the "social" module switch and kill switch must cover all of them, not just /posts (HGV2-01).
# Shared surfaces (/me, /users, /search, /notices, /uploads, /media) stay open so Hush keeps working when Glow is off.
SOCIAL_PREFIXES = ("/posts", "/comments", "/collections", "/feed", "/follow", "/sparks", "/stickers", "/chains", "/echoes",
                   "/vouches", "/trends", "/sounds", "/creators")   # not /lifereel: it spans Glow and Hush
OTP_PATHS = ("/auth/otp/request", "/auth/register", "/auth/phone/start")

BUSY_WAIT = 2      # seconds a caller waits after "busy"; the app adds a little by chance so they don't all come back at once

async def _send_json(send, status: int, detail: str, extra=(), more: dict | None = None):
    body = json.dumps({"detail": detail, **(more or {})}).encode()
    await send({"type": "http.response.start", "status": status, "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode()), *SEC_HEADERS, *extra]})
    await send({"type": "http.response.body", "body": body})

def _match(path: str, prefixes) -> bool: return any(path == p or path.startswith(p + "/") for p in prefixes)

def kill_for(path: str) -> str | None:
    if _match(path, CHAT_PREFIXES): return "chat"
    if _match(path, SOCIAL_PREFIXES): return "social"
    if path in OTP_PATHS: return "otp"
    return None

SCREEN_AREAS = {"/payouts": ("Payout", "payouts"), "/live": ("Live", "live"), "/towns": ("Towns", "towns"), "/status": ("Vibes", "statuses")}

_WAYS_OUT = __import__("re").compile(r"^/live/[^/]+/end$")

def config_area(path: str):
    """Server-driven config enforcement: (kind, key) for paths gated by app-config."""
    if path == "/status/public": return None      # is the service working: not a person's status, open whatever is off
    if _WAYS_OUT.match(path): return None   # R6: a switched-off section never traps a person mid-action (a host can always end a live)
    for pre, k in SCREEN_AREAS.items():
        if _match(path, (pre,)): return "screen", k
    if _match(path, CHAT_PREFIXES): return "module", "chat"
    if _match(path, SOCIAL_PREFIXES): return "module", "social"
    return None

# The Glow and Hush main switches also cover these (14 Dec): they answered with their side switched off. Only the module switch reads this list;
# the kill switches keep the two lists above.
MODULE_MORE = {"chat": ("/status", "/towns", "/calls", "/channels", "/sealed-sender", "/upi-requests", "/biz-orders", "/biz-inbox", "/hush-business", "/transfers",
                        "/groups", "/chats", "/rooms", "/vibe-rooms", "/smart-filters", "/call-plans", "/rtc", "/bots", "/bot", "/friend-code", "/loop-chat",
                        "/moods", "/vibe-link", "/vibe-circle", "/pay-requests", "/me/mood", "/me/mood-mutes", "/me/moods", "/me/broadcast-lists", "/me/chat-lists", "/me/hush-archive", "/me/hush-business",
                        "/me/starred", "/me/call-plans", "/me/private", "/me/friend-code", "/me/friend-orbit", "/moment", "/me/friend-requests", "/me/saved-hoods", "/me/snap-score"),
               "social": ("/premieres", "/live", "/loops", "/loops-open", "/loop-battles", "/blinks", "/spotlight", "/glow",
                          "/trails", "/topics", "/series", "/competitions", "/discovery", "/discover", "/asks", "/fame", "/colorday", "/moments",
                          "/collab-requests", "/sphere", "/search/trending", "/search/colour", "/search/mood",
                          "/_site/p", "/_site/embed", "/_site/watch", "/_site/trending", "/_site/categories", "/_site/c", "/_site/communities",
                          "/creator", "/cutroom", "/namma-voice", "/quests", "/quest", "/market", "/matches", "/constellation", "/deck", "/me/week-recap", "/vibe-flow", "/vibe-capsules", "/vibemarks", "/scripts", "/studio", "/maker",
                          "/private-links", "/me/drafts", "/me/archive", "/me/chosen", "/me/creator", "/me/highlights", "/me/likes", "/me/blinks", "/me/blink-prefs", "/me/blink-reposts", "/me/story-prefs", "/me/tags",
                          "/me/topics", "/me/trails", "/me/series", "/me/drop-series", "/me/loops", "/me/grid-preview", "/me/profile-layout", "/me/growth", "/me/feed-dial", "/me/algorithm", "/me/hype-circle", "/me/team",
                          "/me/cheers", "/me/collab-requests", "/me/library", "/me/media-kit", "/me/vibe-trace")}
_PERSONS_GLOW = __import__("re").compile(r"^/users/[^/]+/(posts|pinned|tagged|highlights|layout|cheer|first100)$")      # what a person put in Glow; the person stays findable
# /loop-posts and /loop-sessions have a Hush and a Glow side of their own: feature_registry closes the side that is off.
_LET_GO = __import__("re").compile(r"/(leave|end|finish|cancel|close|withdraw|mute|consent|stats)$")

def module_more(path: str, method: str) -> str | None:
    """The side (module) of a path on the list above. Deleting one's own things, leaving and ending always stay open."""
    if method in ("DELETE", "OPTIONS") or path == "/status/public" or _LET_GO.search(path): return None
    if path.startswith("/_site/@") or _PERSONS_GLOW.match(path): return "social"      # public profile pages
    return next((m for m, pre in MODULE_MORE.items() if _match(path, pre)), None)

ACCESS_EXEMPT = ("/admin", "/auth", "/app-config", "/status/public", "/health", "/healthz", "/ready", "/docs", "/openapi.json", "/media", "/pages", "/apps/update")   # the last one: where to get the new version, asked by an app that is too old

def _ver(v: str):
    try: return tuple(int(x) for x in v.strip().split(".")[:3])
    except ValueError: return None

def access_gate(headers: dict, method: str = "GET"):
    """User App Settings → access.*: maintenance mode (503 for non-staff) and minimum app version (426 when forceUpdate)."""
    from .config_resolver import resolve
    from .routes_config import optional_user
    hc = headers.get(b"x-country", b"").decode("latin-1")
    db = SessionLocal()
    try:
        u = optional_user(db, headers.get(b"authorization", b"").decode("latin-1"))
        # EM-11-018: resolve for the signed-in person, so a zone layer (state / district / PIN) can put just that region in maintenance
        acc = resolve(db, u, country=u and (u.profile or {}).get("country") or (hc if len(hc) == 2 and hc.isalpha() else None)).get("access") or {}
        from .perms import STAFF_ROLES
        if acc.get("maintenance") and not (u and u.role in STAFF_ROLES):
            return 503, acc.get("maintenanceMessage") or "Down for maintenance", [(b"retry-after", b"300")]
        # CAT10K M081 read-only mode: people can still read and sign in; writes wait (staff exempt). Safer than full maintenance.
        if acc.get("readOnly") and method not in ("GET", "HEAD", "OPTIONS") and not (u and u.role in STAFF_ROLES):
            msg = acc.get("readOnlyMessage") or ""      # released apps cover everything with the maintenance page for a 503 that has Retry-After or says "maint": people should still browse
            return 503, msg if msg and "maint" not in msg.lower() else "LoopVib is read-only for a short while — you can browse, posting will be back soon", []
        cv = _ver(headers.get(b"x-app-version", b"").decode("latin-1"))
        mv = _ver(acc.get("minAppVersion") or "0.0.0")
        if acc.get("forceUpdate") and cv and mv and cv < mv:
            return 426, f"Please update LoopVib to {acc['minAppVersion']} or newer", []
    finally: db.close()
    return None

def _gates(headers: dict, path: str, raw_path: str, method: str = "GET"):
    """Maintenance/min-version, kill switches and per-region module/screen switches. Sync (DB); returns a block or None."""
    if not _match(path, ACCESS_EXEMPT):
        if blocked := access_gate(headers, method): return blocked
    if k := kill_for(raw_path):
        db = SessionLocal()
        try: flag = db.scalar(select(M.KV).where(M.KV.ns == "kill", M.KV.key == k))
        finally: db.close()
        from .v2common import stopped
        if flag and stopped(flag.value):
            return 503, f"{k.capitalize()} is paused by the platform (kill switch)", []
    area, more = config_area(raw_path), module_more(raw_path, method)
    if area or more:
        from .routes_config import optional_user
        from .config_resolver import _resolve      # read only here: no copy
        db = SessionLocal()
        try: cfg = _resolve(db, optional_user(db, headers.get(b"authorization", b"").decode("latin-1")))
        finally: db.close()
        if more and cfg["modules"].get(more) is not True: return 503, f"{more.capitalize()} is turned off in your region", []
        kind, key = area or (None, None)
        if kind == "module" and cfg["modules"].get(key) is not True: return 503, f"{key.capitalize()} is turned off in your region", []
        if kind == "screen" and (cfg["screens"].get(key[0]) is not True or not (cfg["features"].get(key[1]) is True)): return 403, "This is turned off in your region", []
    return None

class SecurityMiddleware:
    def __init__(self, app): self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http": return await self.app(scope, receive, send)
        headers = dict(scope.get("headers") or [])
        path, meth = route_path(scope), scope.get("method")
        if path in ("/media", "/sound/note") and meth == "POST": cap = MEDIA_BODY  # photo/video uploads only
        elif meth == "PUT" and path.startswith("/uploads/") and path.endswith("/chunk"): cap = CHUNK_BODY  # resumable upload chunks
        elif meth == "POST" and path == "/me/trust/files": cap = DOC_BODY  # one ID document (trust.py checks the exact 10 MB)
        elif meth == "POST" and path in ("/maker/design/pdf", "/maker/photo/video", "/maker/story/video", "/maker/story/flight/part", "/maker/story/flight/finish"): cap = DESIGN_BODY  # one design's own picture (maker.py checks size and form)
        else: cap = MAX_BODY
        cl = headers.get(b"content-length")
        if cl is not None:
            try: too_big = int(cl) > cap
            except ValueError: too_big = True
            if too_big: return await _send_json(send, 413, "Request body too large")
        else:
            # No declared length (chunked): buffer up to the cap, then replay.
            chunks, size, more = [], 0, True
            while more:
                msg = await receive()
                if msg["type"] != "http.request": chunks.append(msg); break
                size += len(msg.get("body", b""))
                if size > cap: return await _send_json(send, 413, "Request body too large")
                chunks.append(msg); more = msg.get("more_body", False)
            body = b"".join(m.get("body", b"") for m in chunks if m["type"] == "http.request")
            done, orig_receive = False, receive
            async def receive():  # noqa: F811
                nonlocal done
                if not done: done = True; return {"type": "http.request", "body": body, "more_body": False}
                return await orig_receive()  # block until the real disconnect (streaming responses listen for it)

        if scope.get("method") != "OPTIONS":
            # The gates below query the DB with a blocking driver: run them in the thread pool, never on the event loop
            # (LOAD-1: on the loop they serialised every request in the worker). Pool exhausted → shed with 503.
            import anyio
            from sqlalchemy.exc import TimeoutError as _PoolTimeout
            try: blocked = await anyio.to_thread.run_sync(_gates, headers, path, path, scope.get("method", "GET"))
            except _PoolTimeout: blocked = (503, "Busy right now — please try again in a moment", [])
            if blocked: return await _send_json(send, *blocked)

        async def send_wrapped(msg):
            if msg["type"] == "http.response.start":
                existing = {h[0].lower() for h in msg.get("headers", [])}
                msg["headers"] = list(msg.get("headers", [])) + [h for h in SEC_HEADERS if h[0] not in existing]
                if path.startswith("/media/"):  # web app runs on another origin: same-site CORP → ERR_BLOCKED_BY_ORB on <img>/<video>.
                    ct = next((v for k, v in msg["headers"] if k.lower() == b"content-type"), b"")  # access is already gated by grant/signature
                    if ct.startswith((b"image/", b"video/")):
                        msg["headers"] = [(k, v) for k, v in msg["headers"] if k.lower() != b"cross-origin-resource-policy"] + [(b"cross-origin-resource-policy", b"cross-origin")]
            await send(msg)
        await self.app(scope, receive, send_wrapped)


# ---------- v4: request id + structured log + presence + viewer context ----------
import logging, time, uuid, re as _re
import jwt as _jwt
from .v2common import METHOD, PATH, UNLOCK, VIEWER, MODULE
log = logging.getLogger("vibeloop.request")
if not log.handlers:
    _h = logging.StreamHandler(); _h.setFormatter(logging.Formatter("%(message)s")); log.addHandler(_h); log.setLevel(logging.INFO); log.propagate = False
    from .logsafe import install as _install_redaction; _install_redaction("vibeloop.request")
PRESENCE_EVERY_MS = 60_000
RID_RE = _re.compile(r"^[A-Za-z0-9._-]{1,64}$")

def module_for(path: str) -> str: return "chat" if _match(path, CHAT_PREFIXES) else "social"

def touch_presence(authz: str) -> dict | None:
    """Who is signed in; record last_seen_at at most once per 60 s. Returns the viewer context or None."""
    if not authz.startswith("Bearer "): return None
    from .security import signed_in
    from .v2common import ghost_now
    db = SessionLocal()
    try:
        u = signed_in(db, authz)
        if not u: return None
        now = M.now_ms()
        if not u.last_seen_at or now - u.last_seen_at >= PRESENCE_EVERY_MS:
            if not ghost_now(u): u.last_seen_at = now; db.commit(); from .reqcache import keep_user; keep_user(u)
        return {"id": u.id, "lsv": u.last_seen_visible is not False}
    except Exception: return None
    finally: db.close()

class RequestContextMiddleware:
    def __init__(self, app): self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http": return await self.app(scope, receive, send)
        headers = dict(scope.get("headers") or [])
        rid = headers.get(b"x-request-id", b"").decode("latin-1")
        if not RID_RE.match(rid): rid = uuid.uuid4().hex[:16]
        scope["vl_rid"] = rid      # the number the person sees is the number in the error desk
        t0 = time.perf_counter(); status = {"code": 500}
        authz = headers.get(b"authorization", b"").decode("latin-1")
        viewer = None
        from .reqcache import begin as _rc_begin, end as _rc_end; rc = _rc_begin()   # per-request memo (users row, session, config layer, follower count)
        if scope.get("method") != "OPTIONS" and authz:   # DB work: in the thread pool, not on the event loop (LOAD-1)
            import anyio
            viewer = await anyio.to_thread.run_sync(touch_presence, authz)
        tp = PATH.set(route_path(scope)); tv, tm, tw, tl = VIEWER.set(viewer), MODULE.set(module_for(route_path(scope))), METHOD.set(scope.get("method") or "GET"), UNLOCK.set(headers.get(b"x-private-unlock", b"").decode("latin-1"))
        ty = WHY.set(why_of(headers.get(b"x-reason", b"").decode("latin-1")) if route_path(scope).startswith("/admin/") and scope.get("method") != "GET" else "")      # UX 45: why staff make this change
        ts = SOURCE.set(f"{scope['method']} {route_path(scope)[:140]} {rid}" if route_path(scope).startswith("/admin/") and scope.get("method") not in ("GET", "HEAD", "OPTIONS") else "")
        async def send_wrapped(msg):
            if msg["type"] == "http.response.start":
                status["code"] = msg["status"]; msg["headers"] = list(msg.get("headers", [])) + [(b"x-request-id", rid.encode())]
            await send(msg)
        try: await self.app(scope, receive, send_wrapped)
        finally:
            VIEWER.reset(tv); MODULE.reset(tm); METHOD.reset(tw); PATH.reset(tp); UNLOCK.reset(tl); WHY.reset(ty); SOURCE.reset(ts); _rc_end(rc)
            try:  # EM-22-017: per-route usage for Vibe Pulse (route template, never ids or query strings)
                from .pulse import record_api
                r = scope.get("route"); record_api(scope.get("method", ""), getattr(r, "path", None) or "(unmatched)", status["code"], (time.perf_counter() - t0) * 1000)
            except Exception: pass
            log.info(json.dumps({"rid": rid, "method": scope.get("method"), "path": scope["path"], "status": status["code"],
                                 "ms": round((time.perf_counter() - t0) * 1000, 1), "uid": (viewer or {}).get("id")}))


class JsonGZipMiddleware:
    """GZip API responses (≥1 KB); media files stream untouched (already-compressed formats, range/file responses)."""
    def __init__(self, app):
        from starlette.middleware.gzip import GZipMiddleware
        self.app, self.gz = app, GZipMiddleware(app, minimum_size=1024, compresslevel=5)      # 9 took three times as long for 3% less
    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and not route_path(scope).startswith(("/media/", "/uploads/")): return await self.gz(scope, receive, send)
        return await self.app(scope, receive, send)


class TimeoutMiddleware:
    """Caps wall-clock time per HTTP request (REQUEST_TIMEOUT_SEC). If nothing was sent yet → 504; if the response already
    started, the connection is cut. Uploads, media streaming and WebSockets are exempt (long by design).
    Note: sync endpoints run in a worker thread that cannot be killed — the DB statement_timeout bounds their queries."""
    EXEMPT = ("/media", "/uploads", "/ws", "/engine-packs")
    def __init__(self, app, timeout: float | None = None):
        from .config import REQUEST_TIMEOUT_SEC
        self.app, self.timeout = app, REQUEST_TIMEOUT_SEC if timeout is None else timeout

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or self.timeout <= 0 or _match(route_path(scope), self.EXEMPT):
            return await self.app(scope, receive, send)
        import asyncio
        started = {"v": False}
        async def send_wrapped(msg):
            if msg["type"] == "http.response.start": started["v"] = True
            await send(msg)
        try: await asyncio.wait_for(self.app(scope, receive, send_wrapped), self.timeout)
        except asyncio.TimeoutError:
            logging.getLogger("vibeloop").warning("request timeout after %.1fs: %s %s", self.timeout, scope.get("method"), scope.get("path"))
            if not started["v"]: await _send_json(send, 504, "Request timed out")


class AdmissionMiddleware:
    """PERF-2 backpressure. The stress test showed that past saturation the API gets slower for everyone and serves
    fewer requests overall. Each worker now admits at most MAX_INFLIGHT requests at once; the next one gets an immediate
    503 {code: "busy", retryIn} instead of queueing; the app asks again by itself (reads only). Retry-After goes only to callers that
    are not our app: installed versions take 503 + Retry-After for maintenance and would close the whole screen. Exempt: health checks, sign-in, payment webhooks,
    staff/admin and WebSockets, so recovery, money and operations keep working under load.
    OFF by default (MAX_INFLIGHT=0). Local measurement (28 Nov, 2 workers, 50 readers): a limit of 12 per worker made
    p95 worse (2.3 s vs 0.9-1.2 s) and served fewer requests on that machine, so the value must be chosen from a load test
    on the production host, not guessed."""
    EXEMPT = ("/health", "/healthz", "/ready", "/auth", "/webhooks", "/admin", "/ws")
    def __init__(self, app, limit: int | None = None):
        import os
        self.app = app
        self.limit = int(os.environ.get("MAX_INFLIGHT", "0")) if limit is None else limit   # off by default: tune on the production host
        self.inflight = 0; self.shed = 0

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or self.limit <= 0 or _match(route_path(scope), self.EXEMPT):
            return await self.app(scope, receive, send)
        if self.inflight >= self.limit:
            self.shed += 1
            ours = any(k == b"x-app-version" for k, _ in scope.get("headers") or ())
            return await _send_json(send, 503, "LoopVib is busy — try again in a moment", () if ours else ((b"retry-after", str(BUSY_WAIT).encode()),), {"code": "busy", "retryIn": BUSY_WAIT})
        self.inflight += 1
        try: await self.app(scope, receive, send)
        finally: self.inflight -= 1


class AddressLimitMiddleware:
    """R162: limits.perAddressPerMinute requests per network address (the /64 for IPv6), on every route; 0 = off (the default).
    The setting is read at most once a minute, never per request. 429 with Retry-After: apps read 503 as maintenance.
    Payment webhooks and health checks are never counted (the gateway retries; the load balancer asks often)."""
    SKIP = ("/webhooks/", "/health", "/ready", "/live")
    def __init__(self, app): self.app, self._most, self._at = app, 0, 0.0

    def most(self) -> int:
        import time
        if time.monotonic() - self._at > 60:
            self._at = time.monotonic()
            try:
                from .db import SessionLocal
                from .user_app import setting
                with SessionLocal() as db: self._most = int(setting(db, "limits.perAddressPerMinute") or 0)
            except Exception: pass      # the last known value stays
        return self._most

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http": return await self.app(scope, receive, send)
        from .route_path import route_path
        if route_path(scope).startswith(self.SKIP): return await self.app(scope, receive, send)      # the route's address, also behind a root_path (route_path.py)
        from starlette.concurrency import run_in_threadpool
        most = await run_in_threadpool(self.most) if time_due(self._at) else self._most
        if most:
            from starlette.requests import Request
            from .ratelimit import client_ip, limiter, net
            if (retry := await run_in_threadpool(limiter.hit, f"addr:min:{net(client_ip(Request(scope)))}", most, 60)):      # Redis is a network call: never on the event loop
                from starlette.responses import JSONResponse
                return await JSONResponse({"detail": "Too many requests from this network. Try again in a moment."}, status_code=429, headers={"Retry-After": str(retry)})(scope, receive, send)
        return await self.app(scope, receive, send)


def time_due(at: float) -> bool:
    import time
    return time.monotonic() - at > 60
