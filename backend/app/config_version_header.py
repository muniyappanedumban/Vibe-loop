"""Platform audit 12 Dec (vibeloop7): an open app learns that an admin changed the config. Every API answer carries
X-Config-Version; the app reloads /app-config when it is newer than its own. The number is read from the database at most
once per VERSION_TTL seconds per server process (one tiny query, whatever the traffic), so 1M-10M people cost nothing extra;
an admin change reaches open apps within VERSION_TTL plus their next request."""
import time
from .db import SessionLocal
from . import config_resolver as R

VERSION_TTL = 30.0
_cache = {"v": None, "at": 0.0}


def current_version() -> int | None:
    now = time.monotonic()
    if _cache["v"] is None or now - _cache["at"] >= VERSION_TTL:
        try:
            with SessionLocal() as db: _cache["v"] = R.version(db)
        except Exception: pass      # the header is a hint: a failed read keeps the last number (or none)
        _cache["at"] = now
    return _cache["v"]


def install(app):
    @app.middleware("http")
    async def _config_version(request, call_next):
        res = await call_next(request)
        v = current_version()
        if v is not None: res.headers["X-Config-Version"] = str(v)
        return res
