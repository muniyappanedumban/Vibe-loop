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
    app.add_middleware(ConfigVersion)


class ConfigVersion:
    def __init__(self, app): self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http": return await self.app(scope, receive, send)
        async def out(msg):
            if msg["type"] == "http.response.start" and (v := current_version()) is not None:
                msg = {**msg, "headers": [h for h in msg.get("headers") or [] if h[0].lower() != b"x-config-version"] + [(b"x-config-version", str(v).encode())]}
            await send(msg)
        await self.app(scope, receive, out)
