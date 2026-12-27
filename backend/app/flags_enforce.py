"""Switchboard v2: server-side kill switches for the newer user-facing modules.

Each rule maps (method, path pattern) → a feature flag in app-config (`features.<flag>`, editable in admin
Feature Dials, resolved per user through config layers: base → country → zone → slab → lang).
If the flag resolves False the request is refused with 403 *before* the route runs, so a module switched off in
admin is off for every client version, not just hidden in the app. Admin/staff routes (/admin/...) are never gated.

Kept as one table so route owners don't each re-implement the check; adding a module = one line here.
"""
import os, re
from starlette.responses import JSONResponse
from .route_path import route_path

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
    # R67 part 4: the Ads Manager master (OFF by default). Its billing records stay open: invoices and reading the account (wallet balance,
    # history), so switching it off never hides what someone was charged.
    (None, r"^/business/(?!invoices(/[^/]+)?$)(?!account$)(?!(home|me)$).+$", "adsManager"),      # home and me: the list of all business tools, under its own switch (loopvibBusiness)
    ({"POST", "PUT", "PATCH", "DELETE"}, r"^/business/account$", "adsManager"),
    # Parts of the Ads Manager that only the website hid. A running test can always be ended, and its results and the monthly report stay open.
    (None, r"^/business/measure(/keys)?$", "adworks.measure"),
    ({"POST"}, r"^/business/experiments$", "adworks.abTests"),
    ({"PUT"}, r"^/org/members/[^/]+$", "adworks.teamRoles"),      # taking somebody out of the team stays open
    (None, r"^/business/campaigns/[^/]+/audience$", "adworks.audienceReport"),
    ({"POST"}, r"^/business/campaigns(/from-package)?$", "adworks.newCampaigns"),   # 12 Dec sweep: no new campaigns; running ones, edits and reports stay open
    ({"POST"}, r"^/business/wallet/topup$", "adworks.walletTopup"),   # no new top-ups; balance, bills and invoices stay open
    ({"POST"}, r"^/org/members$", "adworks.team"),                   # no new team members; removing someone stays open
    (None, r"^/me/drafts(/[^/]+)?$", "drafts"),                    # Draftbox
    ({"POST"}, r"^/posts/[^/]+/not-interested$", "notInterested"),  # HGV2-01: server-enforced, not only hidden in the app
    (None, r"^/me/not-interested(/.*)?$", "notInterested"),
    # R6 section switches (owner, 30 Nov): off refuses NEW actions only; end/leave, status, stop-sharing and own results stay open
    # live: already refused for all of /live/* by middleware.config_area (screens.Live + features.live); /live/{id}/end is let through there
    (None, r"^/places/nearby$", "nearby"),                          # Nearby: no location queries when off
    ({"POST"}, r"^/orbit/shares$", "nearby"),                       #   no new shares (DELETE /orbit/shares stays open)
    ({"PUT"}, r"^/orbit/me/location$", "nearby"),                   #   no location updates
    ({"POST"}, r"^/studio/fx$", "studioFx"),                        # Studio FX: no new render jobs; GET /studio/fx/{jid} stays open
    # R90 (owner): the remaining app section switches with a server side. NEW actions only — leaving, withdrawing, deleting and
    # reading what you already have stay open. Sections that are only app menus (createHub, addonsHub, iconKit, memeMaker, posterMaker,
    # levelUp, recall, keepers → hiddenVault's own rule, feedPrefs → feedDial above) have no server endpoint to refuse.
    ({"POST"}, r"^/loops$", "loops"),                                                     # Loops: no new Loops
    ({"POST"}, r"^/loops/[^/]+/(clone|publish|invite|reactions|gift|kudos|questions|support|join-requests|thumbnails|thumbnails/vote)$", "loops"),
    ({"PUT"}, r"^/loops/[^/]+/(join|public-post)$", "loops"),
    ({"GET"}, r"^/posts/[^/]+/insights$", "insights"),                                    # Creator insights
    ({"GET"}, r"^/me/(growth|audience/quality|audience-languages)$", "insights"),
    ({"POST"}, r"^/me/audience/review-request$", "insights"),
    ({"GET"}, r"^/catalog10k/public$", "catalog"),                                         # the Features catalogue section
    # R185 area masters (owner, 8 Dec): a master OFF refuses NEW actions only. Leaving, archiving, deleting, reading and export stay open.
    ({"POST"}, r"^/conv$", "messaging"),
    ({"POST"}, r"^/conv/self$", "messaging"),
    ({"POST"}, r"^/conv/[^/]+/(messages|messages/batch|planned|pay-request|file-request)$", "messaging"),
    ({"POST"}, r"^/chats/[^/]+/messages$", "messaging"),
    ({"POST"}, r"^/conv/[^/]+/(batch|catalogue-card|stickers|games|members|guests|rooms|rooms/template|rooms/[^/]+/join)$", "messaging"),      # new chat content, new people, new rooms, a game started
    ({"GET"}, r"^/discovery/.*$", "discovery"),
]]
NEW_FLAGS = ["searchV2", "highlights", "blinkStickers", "wellbeing", "copyrightFlow", "commentsV2",
             "notInterested", "watchEvents", "drafts", "audioPosts", "sounds", "moodCircle", "richReplies", "hoodWatch", "places"]  # all default ON (see config_resolver.BASE)


def flags_for(method: str, path: str) -> list[str]:
    """Every flag whose rule matches, in table order: a path can sit under two switches (/places/nearby is places AND nearby)."""
    if path.startswith("/admin"): return []
    out: list[str] = []
    for methods, rx, flag in RULES:
        if (methods is None or method in methods) and rx.match(path) and flag not in out: out.append(flag)
    return out


def flag_for(method: str, path: str) -> str | None:
    f = flags_for(method, path)
    return f[0] if f else None


def _state(flag: str, authorization: str, client: dict | None = None) -> tuple[bool, str]: return _states([flag], authorization, client)[flag]

def _states(flags: list[str], authorization: str, client: dict | None = None) -> dict[str, tuple[bool, str]]:
    """{flag: (on?, mode)} for one viewer, all from one look at the settings. mode is on | read_only | maintenance (V2 §0.5)."""
    from .db import SessionLocal
    from . import config_resolver as R, models as M
    from .security import decode_access
    db = SessionLocal()
    try:
        u = None
        if authorization.lower().startswith("bearer "):
            try: u = db.get(M.User, decode_access(authorization[7:].strip()).get("sub"))
            except Exception: u = None  # bad token → route's own auth answers 401; we only judge the flag
        cfg = R._resolve(db, u, client=client)      # read only here
        from .feature_registry import asked
        return {f: (asked(cfg["features"], f), (cfg.get("featureModes") or {}).get(f, "on")) for f in flags}
    finally: db.close()

def _enabled(flag: str, authorization: str) -> bool: return _state(flag, authorization)[0]


class FeatureGateMiddleware:
    """Pure ASGI (no BaseHTTPMiddleware) so streaming/websocket routes are untouched."""
    def __init__(self, app): self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            flags = flags_for(scope["method"], route_path(scope)); h = dict(scope.get("headers") or [])
            from .feature_registry import CLIENT, PLATFORMS
            from .billing_rules import CHANNEL; CHANNEL.set(h.get(b"x-app-channel", b"").decode("latin-1").strip().lower()[:10])
            plat = h.get(b"x-platform", b"").decode("latin-1")[:10].lower(); CLIENT.set({"platform": plat, "version": h.get(b"x-app-version", b"").decode("latin-1")[:12] or None} if plat in PLATFORMS else None)
            states = {}
            if flags:
                from starlette.concurrency import run_in_threadpool
                auth = h.get(b"authorization", b"").decode("latin-1")
                client = {"platform": h.get(b"x-platform", b"").decode("latin-1")[:10].lower() or None, "version": h.get(b"x-app-version", b"").decode("latin-1")[:12] or None}
                states = await run_in_threadpool(_states, flags, auth, client)
            for flag in flags:
                on, mode = states[flag]
                if not on:
                    await JSONResponse({"detail": "This feature is switched off", "feature": flag}, status_code=403, headers={"X-Error-Code": "feature_off"} if os.environ.get("ERROR_CODES") == "1" else None)(scope, receive, send)
                    return
                if mode == "maintenance":
                    await JSONResponse({"detail": "This feature is paused for a short while", "feature": flag}, status_code=503)(scope, receive, send)
                    return
                if mode == "read_only" and scope["method"] not in ("GET", "HEAD", "OPTIONS"):
                    await JSONResponse({"detail": "This feature is read-only right now", "feature": flag}, status_code=423)(scope, receive, send)
                    return
        await self.app(scope, receive, send)
