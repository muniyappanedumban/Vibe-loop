"""bootstrapBundle (OFF): GET /bootstrap?with=<path>,<path> also answers the app's other first-paint reads, so a cold start
is one round trip instead of ~24. Each listed path is run through this same server in-process, with the caller's own headers,
so auth, switches, rate limits and every route's own rules apply exactly as if the phone had asked; only whitelisted GETs are
run, at most MAX_PATHS, and only 200 answers are returned. Anything missing makes the app fetch it the normal way."""
import asyncio, gzip, json, time
import httpx
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from .db import SessionLocal
from . import config_resolver as R
from .route_path import route_path

ALLOWED = ("/me/hush-settings", "/me/consents", "/me/wellbeing", "/status", "/pulse", "/moods/rings", "/addons/spark",
           "/announcements/pending", "/promos/slot", "/motion/assets", "/apps/family", "/follow/requests", "/me/creator/analytics")
MAX_PATHS = 16
FLAG_TTL = 30.0
_flag = {"on": False, "at": -1e9}
PASS_HEADERS = ("authorization", "x-app-version", "x-platform", "x-device-id", "x-private-unlock", "x-device-name", "user-agent", "x-forwarded-for", "x-real-ip")


def allowed(p: str) -> bool:
    if not p.startswith("/") or ".." in p or "//" in p or len(p) > 300: return False
    base = p.split("?", 1)[0]
    return any(base == a or base.startswith(a + "/") for a in ALLOWED)


def wanted(raw: str | None) -> list[str]:
    out = []
    for p in (raw or "").split(","):
        p = p.strip()   # already decoded once by the query parser: keys must equal the app's own paths
        if p and allowed(p) and p not in out: out.append(p)
    return out[:MAX_PATHS]


def is_on() -> bool:
    now = time.monotonic()
    if now - _flag["at"] >= FLAG_TTL:
        try:
            with SessionLocal() as db: _flag["on"] = bool(R.resolve(db, None)["features"].get("bootstrapBundle"))
        except Exception: pass
        _flag["at"] = now
    return _flag["on"]


async def _one(client, path, headers):
    try:
        r = await client.get(path, headers=headers)
        return path, (r.json() if r.status_code == 200 else None)
    except Exception: return path, None


def install(app):
    async def _bundle(request, call_next):
        paths = wanted(request.query_params.get("with"))
        res = await call_next(request)
        if res.status_code != 200 or not paths: return res
        body = b"".join([c async for c in res.body_iterator])
        enc = res.headers.get("content-encoding", "")
        try: data = json.loads(gzip.decompress(body) if enc == "gzip" else body)
        except Exception: return _raw(res, body, keep=True)
        hs = {k: v for k, v in request.headers.items() if k.lower() in PASS_HEADERS}
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app, client=(request.client.host, request.client.port) if request.client else ("127.0.0.1", 0)), base_url="http://in-process") as c:
            got = await asyncio.gather(*[_one(c, p, hs) for p in paths])
        data["bundle"] = {p: v for p, v in got if v is not None}
        return _raw(res, json.dumps(data, separators=(",", ":")).encode())

    class Bundle:
        """Only a bundled /bootstrap takes the long way; every other request passes straight through."""
        def __init__(self, inner): self.app, self.long = inner, BaseHTTPMiddleware(inner, dispatch=_bundle)

        async def __call__(self, scope, receive, send):
            ask = scope["type"] == "http" and scope["method"] == "GET" and route_path(scope) == "/bootstrap" and "with" in Request(scope).query_params and is_on()
            await (self.long if ask else self.app)(scope, receive, send)
    app.add_middleware(Bundle)


def _raw(res, body: bytes, keep: bool = False):
    from starlette.responses import Response
    h = {k: v for k, v in res.headers.items() if k.lower() not in (("content-length",) if keep else ("content-length", "content-encoding"))}
    return Response(content=body, status_code=res.status_code, headers=h, media_type="application/json")
