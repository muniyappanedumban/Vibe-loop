"""Switchboard v2: server-side kill switches for the newer user-facing modules.

Each rule maps (method, path pattern) → a feature flag in app-config (`features.<flag>`, editable in admin
Feature Dials, resolved per user through config layers: base → country → zone → slab → lang).
If the flag resolves False the request is refused with 403 *before* the route runs, so a module switched off in
admin is off for every client version, not just hidden in the app. Admin/staff routes (/admin/...) are never gated.

Kept as one table so route owners don't each re-implement the check; adding a module = one line here.
"""
import re
from starlette.responses import JSONResponse

# (methods or None for all, regex on the path, flag)
RULES: list[tuple[set[str] | None, re.Pattern, str]] = [(m, re.compile(p), f) for m, p, f in [
    (None, r"^/search/(v2|suggest)$", "searchV2"),
    (None, r"^/discovery/timebox$", "timeBox"),
    (None, r"^/discovery/moods?$", "moodDiscovery"),
    (None, r"^/discovery/pulse$", "loopPulse"),
    ({"POST"}, r"^/me/discovery/reset$", "discoveryReset"),
    (None, r"^/me/search-history$", "searchV2"),
    (None, r"^/me/blinks/archive$", "highlights"),
    (None, r"^/me/highlights(/[^/]+)?$", "highlights"),
    (None, r"^/users/[^/]+/highlights$", "highlights"),
    (None, r"^/sparks/[^/]+/stickers$", "blinkStickers"),
    (None, r"^/stickers/[^/]+/(answer|responses)$", "blinkStickers"),
    (None, r"^/me/wellbeing(/usage|/status)?$", "wellbeing"),
    (None, r"^/copyright/notices(/[^/]+/counter)?$", "copyrightFlow"),
    (None, r"^/me/copyright$", "copyrightFlow"),
    ({"PATCH"}, r"^/comments/[^/]+$", "commentsV2"),
    ({"POST", "DELETE"}, r"^/comments/[^/]+/pin$", "commentsV2"),
    (None, r"^/posts/[^/]+/echoes$", "echoes"),
    (None, r"^/echoes/[^/]+$", "echoes"),
    (None, r"^/moods/rings$", "moodRing"),
    (None, r"^/me/feed-dial$", "feedDial"),
    (None, r"^/places/(search|reverse|preview|nearby)$", "places"),
    ({"POST"}, r"^/orbit/shares$", "orbit"),                       # Orbit Map: no new shares / updates when off;
    ({"PUT"}, r"^/orbit/me/location$", "orbit"),                   #   status + stop stay open so owners can end sharing
    (None, r"^/me/earnings(/ledger)?$", "money"),
    (None, r"^/me/mood-mutes(/[^/]+)?$", "moodCircle"),             # Mood Circle
    (None, r"^/me/drafts(/[^/]+)?$", "drafts"),                    # Draftbox
    ({"POST"}, r"^/posts/[^/]+/not-interested$", "notInterested"),  # HGV2-01: server-enforced, not only hidden in the app
    (None, r"^/me/not-interested(/.*)?$", "notInterested"),
]]
NEW_FLAGS = ["searchV2", "highlights", "blinkStickers", "wellbeing", "copyrightFlow", "commentsV2",
             "notInterested", "watchEvents", "drafts", "audioPosts", "sounds", "moodCircle", "richReplies", "hoodWatch", "places"]  # all default ON (see config_resolver.BASE)


def flag_for(method: str, path: str) -> str | None:
    if path.startswith("/admin"): return None
    for methods, rx, flag in RULES:
        if (methods is None or method in methods) and rx.match(path): return flag
    return None


def _enabled(flag: str, authorization: str) -> bool:
    from .db import SessionLocal
    from . import config_resolver as R, models as M
    from .security import decode_access
    db = SessionLocal()
    try:
        u = None
        if authorization.lower().startswith("bearer "):
            try: u = db.get(M.User, decode_access(authorization[7:].strip()).get("sub"))
            except Exception: u = None  # bad token → route's own auth answers 401; we only judge the flag
        return bool(R.resolve(db, u)["features"].get(flag, True))
    finally: db.close()


class FeatureGateMiddleware:
    """Pure ASGI (no BaseHTTPMiddleware) so streaming/websocket routes are untouched."""
    def __init__(self, app): self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            flag = flag_for(scope["method"], scope["path"])
            if flag:
                from starlette.concurrency import run_in_threadpool
                auth = dict(scope.get("headers") or []).get(b"authorization", b"").decode("latin-1")
                if not await run_in_threadpool(_enabled, flag, auth):
                    await JSONResponse({"detail": "This feature is switched off", "feature": flag}, status_code=403)(scope, receive, send)
                    return
        await self.app(scope, receive, send)
