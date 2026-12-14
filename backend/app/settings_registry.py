"""R168 VibeControl + VibeGovern (owner, 5 Dec): ONE registry of the person's own settings, and ONE home that shows them in the owner's 24 sections.
Not a second settings store: every row points at where the setting already lives (user settings/social/profile, or a route) and the route that
changes it; the home only reads. Not a second Feature Centre: who may use a setting (Hush/Glow, account type, plan, region, rollout, own off)
is the Feature Centre rule of the row's gate; this registry adds only what a setting needs on its own (spec 24): enabled, default, allowed
values, may the person override, minimum app version, effective and expiry dates. Those overrides are one versioned document
(KV appcfg/settingsRules, the last versions in settingsRulesLog), written by the admin side (bg vibeloop5) through save_rules(): audited,
rollback by version. Three layers (spec 15C): platform default (row/rule default) < person's choice (stored value) < mandatory restriction
(gate off, disabled, out of dates, app too old): the last always wins, and a person's stored choice is never rewritten by a default change.
  GET /me/vibecontrol      the sections, each setting with its value for me, whether I may change it now, and why not."""
from fastapi import APIRouter, Depends, Header
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE, plan_of
from .db import get_db
from .feature_registry import META, in_cohort
from .security import current_user

BASE["features"].setdefault("vibeControl", False); META["vibeControl"] = ("core", "vibeloop2", "normal", [])
router = APIRouter(tags=["vibecontrol"])
KEEP_VERSIONS = 20

# the owner's 24 names (R168 B), in the owner's order; ids are stable keys, names are what people read
SECTIONS = [("id", "VibeID"), ("shield", "VibeShield"), ("hush", "HushSpace"), ("glow", "GlowWorld"), ("connect", "VibeConnect"), ("talk", "VibeTalk"),
            ("circle", "VibeCircle"), ("pulse", "VibePulse"), ("flow", "VibeFlow"), ("flicks", "Flicks Studio"), ("blinks", "BlinkSpace"), ("lingo", "VibeLingo"),
            ("sound", "Soundlab"), ("map", "VibeMap"), ("taste", "VibeTaste"), ("creator", "VibeCreator"), ("plus", "VibePlus"), ("market", "VibeMarket"),
            ("reach", "VibeReach"), ("notify", "VibeNotify"), ("vault", "VibeVault"), ("assist", "VibeAssist"), ("control", "VibeControl"), ("govern", "VibeGovern")]
WHO = ["everyone", "friends", "nobody"]

def row(id, section, store, kind, default, change, gate=None, allowed=None, name=None, platform=None, high=False):
    """platform: the user_app SETTINGS path that holds the platform default (layer 1), when there is one; high: privacy, safety or money
    (the admin side asks a second person before changing its rule)."""
    return {"id": id, "section": section, "store": store, "kind": kind, "default": default, "change": change, "gate": gate, "allowed": allowed, "name": name or id,
            "platform": platform, "high": high}

# store: "settings.a.b" | "social.a.b" | "profile.a" | "user.<column>" — read only; change: the ONE route that writes it
ROWS = [
    row("vibeid.accountMode", "id", "route:/me/account-mode", "route", None, "/me/account-mode", name="Account type"),
    row("vibeid.handle", "id", "user.handle", "text", None, "/me/handle", name="Your @ID"),
    row("vibeid.export", "vault", "route:/me/export", "route", None, "/me/export", name="Download your data", high=True),
    row("shield.private", "shield", "profile.social_private", "bool", False, "/me/profile", name="Private account", platform="defaults.glow.privateProfile", high=True),
    row("shield.lastSeen", "shield", "user.last_seen_visible", "bool", True, "/me/profile", name="Show last seen", high=True),
    row("shield.searchEngines", "shield", "social.privacy.searchEngines", "bool", False, "/me/seo", name="Show in search engines", high=True),
    row("shield.hideLikes", "pulse", "social.privacy.hideLikes", "bool", False, "/social-prefs", name="Hide like counts"),
    row("shield.commentGuard", "pulse", "social.privacy.commentGuard", "bool", True, "/social-prefs", name="Hold comments with hidden words"),
    row("shield.guardWords", "pulse", "social.privacy.guardWords", "list", [], "/social-prefs", name="Hidden words"),
    row("shield.twoFactor", "shield", "route:/me/2fa", "route", None, "/me/2fa", name="Two-step sign-in", high=True),
    # shield.twoStepPin joins with refs/keep/vl2-people (its route lives there)
    row("shield.sessions", "shield", "route:/me/sessions", "route", None, "/me/sessions", name="Signed-in devices"),
    row("shield.screenProtect", "shield", "settings.hush.blockScreenshots", "bool", False, "/me/hush-settings", name="Screenshot protection in Hush", platform="defaults.hush.screenshotProtection", high=True),
    row("hush.photoVisibility", "hush", "settings.hush.photoVisibility", "enum", "everyone", "/me/hush-settings", allowed=WHO, name="Who sees my Hush photo", high=True),
    row("hush.photoHideFrom", "hush", "settings.hush.photoHideFrom", "list", [], "/me/hush-settings", gate="photoExcept", name="Hide my photo from"),
    row("hush.moodAudience", "hush", "settings.hush.mood.audience", "enum", "friends", "/me/hush-settings", allowed=["friends", "close", "public", "selected"], name="Who sees my Moods"),
    row("hush.chatLock", "hush", "settings.hush.chatLock", "bool", False, "/me/hush-settings", name="Lock Hush", high=True),
    row("glow.discovery", "glow", "route:/me/discovery", "route", None, "/me/discovery", name="Discovery"),
    row("glow.allowDuets", "flicks", "settings.allowDuets", "bool", False, "/settings", name="Allow duets"),
    row("connect.friendCode", "connect", "route:/me/friend-code", "route", None, "/me/friend-code", gate="friendCode", name="Friend code"),
    row("connect.vibeLink", "connect", "route:/vibe-link", "route", None, "/vibe-link", gate="vibeLink", name="Circuit Mode"),
    row("talk.whoCanMessage", "talk", "profile.who_can_message", "enum", "everyone", "/me/profile", allowed=WHO, name="Who can message me", platform="defaults.hush.whoCanMessage", high=True),
    row("talk.whoCanCall", "talk", "settings.hush.whoCanCall", "enum", "friends", "/me/hush-settings", allowed=WHO, name="Who can call me", high=True),
    row("talk.whoCanAdd", "talk", "settings.hush.whoCanAdd", "enum", "everyone", "/me/hush-settings", allowed=["everyone", "friends", "ask", "nobody"], gate="groupAddChoice", name="Who can add me to groups"),
    row("talk.silenceUnknown", "talk", "settings.hush.silenceUnknown", "bool", False, "/me/hush-settings", name="Silence unknown callers"),
    row("talk.typing", "talk", "settings.hush.typingVisible", "bool", True, "/me/hush-settings", name="Show when I'm typing", platform="defaults.hush.typing"),
    row("talk.readReceipts", "talk", "profile.chat_read_receipts", "bool", True, "/me/profile", name="Read receipts", platform="defaults.hush.readReceipts"),
    row("talk.privateReactions", "talk", "settings.hush.privateReactions", "bool", False, "/me/hush-settings", name="Private reactions"),
    row("talk.allowUrgent", "talk", "settings.hush.allowUrgent", "enum", "nobody", "/me/hush-settings", allowed=["nobody", "friends"], name="Who may mark urgent"),
    row("talk.defaultFade", "talk", "settings.hush.defaultFadeSec", "enum", None, "/me/hush-settings", allowed=[None, 3600, 86400, 604800], name="New chats fade after"),
    row("circle.vibeCircle", "circle", "route:/vibe-circle", "route", None, "/vibe-circle", gate="vibeCircle", name="My Circle"),
    row("pulse.feedDial", "taste", "social.feedDial", "object", {"friends": 0.5, "hype": 0.5}, "/me/feed-dial", gate="feedDial", name="Feed Dial"),
    row("taste.personalized", "taste", "settings.personalization.activity", "bool", True, "/me/personalization", name="Use my activity for recommendations"),
    row("taste.searchHistoryPaused", "taste", "settings.search.historyPaused", "bool", False, "/me/search-prefs", name="Pause search history"),
    row("taste.safeSearch", "taste", "settings.safeSearch", "bool", False, "/me/safe-search", name="Safe search"),
    row("taste.adsPersonalized", "reach", "social.adPrefs.personalized", "bool", True, "/me/ad-preferences", name="Personalised ads", high=True),
    row("sound.autoplay", "sound", "settings.mediaPrefs.autoplay", "enum", "always", "/me/media-prefs", allowed=["always", "wifi", "never"], name="Autoplay"),
    row("control.lowBattery", "control", "settings.lowBattery", "enum", "auto", "/settings", gate="lowBatteryMode", allowed=["off", "on", "auto"], name="Low-battery mode"),
    row("lingo.language", "lingo", "settings.lang", "text", "en", "/settings", name="App language"),
    row("lingo.talkMode", "lingo", "settings.talkMode", "enum", "auto", "/settings", gate="regionalTalkModes", allowed=["auto", "english", "hinglish", "tanglish", "script"], name="Conversation style"),
    row("lingo.region", "lingo", "route:/me/region", "route", None, "/me/region", gate="homeDistrict", name="Home state and district"),
    row("map.location", "map", "route:/me/location-consent", "route", None, "/me/location-consent", name="Location", high=True),
    row("notify.push", "notify", "settings.push", "object", {}, "/me/push-prefs", name="Push notifications"),
    row("notify.quietHours", "notify", "settings.quietHours", "object", {}, "/settings", name="Quiet hours"),
    row("notify.priority", "notify", "settings.notifRules.priority", "list", [], "/me/notif-rules", name="Priority contacts"),
    row("vault.storage", "vault", "settings.storageTools", "object", {}, "/me/storage/prefs", name="Storage"),
    row("assist.help", "assist", "route:/speakup", "route", None, "/speakup", name="Help and reports"),
]
BY_ID = {r["id"]: r for r in ROWS}
assert len(BY_ID) == len(ROWS) and all(r["section"] in dict(SECTIONS) for r in ROWS)

RULE_KEYS = {"enabled", "default", "allowed", "userOverride", "minAppVersion", "effectiveFrom", "expiresAt", "access", "rolloutPct"}
ACCESS = ("any", "free", "paid")


def rules_of(db: Session) -> dict:
    r = db.get(M.KV, ("appcfg", "settingsRules")); v = (r.value or {}) if r else {}
    return {k: x for k, x in (v.get("rules") or {}).items() if k in BY_ID and isinstance(x, dict)}


def save_rules(db: Session, rules: dict, who: str, reason: str) -> int:
    """For the admin side: replaces the document, keeps the last KEEP_VERSIONS for rollback, audits. Only known ids and keys."""
    from .security import audit
    clean = {k: {a: b for a, b in x.items() if a in RULE_KEYS} for k, x in (rules or {}).items() if k in BY_ID and isinstance(x, dict)}
    cur = db.get(M.KV, ("appcfg", "settingsRules"), with_for_update=True); ver = int(((cur.value or {}) if cur else {}).get("version") or 0) + 1
    db.merge(M.KV(ns="appcfg", key="settingsRules", value={"version": ver, "rules": clean}))
    log = db.get(M.KV, ("appcfg", "settingsRulesLog")); items = list(((log.value or {}) if log else {}).get("items") or [])
    db.merge(M.KV(ns="appcfg", key="settingsRulesLog", value={"items": [{"version": ver, "rules": clean, "at": M.now_ms(), "by": who, "reason": reason[:300]}, *items][:KEEP_VERSIONS]}))
    audit(db, who, "settings.rules", f"v{ver} {reason}"[:300]); return ver


def _read(u: M.User, store: str):
    if store.startswith("route:"): return None
    head, _, path = store.partition(".")
    if head == "user": return getattr(u, path, None)
    cur = {"settings": u.settings, "social": u.social, "profile": u.profile}.get(head) or {}
    for p in path.split("."):
        if not isinstance(cur, dict): return None
        cur = cur.get(p)
    return cur


def _version(v: str | None) -> tuple:
    try: return tuple(int(x) for x in (v or "").split("-")[0].split(".")[:3])
    except ValueError: return ()


def state(db: Session, u: M.User, r: dict, rules: dict, app_version: str | None) -> dict:
    """value: what is in force for me; may: whether I may change it now; why: the first reason not (the mandatory layer wins)."""
    from .feature_center import may
    rule = rules.get(r["id"]) or {}; now = M.now_ms(); why = None
    if rule.get("enabled") is False: why = "off"
    elif r["gate"] and not may(db, u, r["gate"]): why = "not available"
    elif rule.get("effectiveFrom") and now < rule["effectiveFrom"]: why = "not yet"
    elif rule.get("expiresAt") and now >= rule["expiresAt"]: why = "ended"
    elif rule.get("minAppVersion") and _version(app_version) < _version(rule["minAppVersion"]): why = "update the app"
    elif rule.get("userOverride") is False: why = "set by LoopVib"
    elif rule.get("access") in ("free", "paid") and (rule["access"] == "paid") != bool(plan_of(db, u)): why = "paid plan only" if rule["access"] == "paid" else "free only"
    elif "rolloutPct" in rule and not in_cohort("settings", r["id"], u.id, rule["rolloutPct"]): why = "not in this rollout"
    stored = _read(u, r["store"]); default = rule.get("default", r["default"])
    if "default" not in rule and r["platform"]:      # layer 1: the platform default the admin already sets (user_app), never a second copy
        from .user_app import setting
        try: default = setting(db, r["platform"], u)
        except Exception: pass
    return {"id": r["id"], "name": r["name"], "kind": r["kind"], "high": r["high"], "value": default if stored is None else stored, "default": default,
            "allowed": rule.get("allowed", r["allowed"]), "change": r["change"], "may": why is None, **({"why": why} if why else {})}


@router.get("/me/vibecontrol")
def home(u: M.User = Depends(current_user), db: Session = Depends(get_db), x_app_version: str = Header(default="")):
    from .realtime import section_on; section_on(db, u, "vibeControl")
    rules = rules_of(db)
    rows = [state(db, u, r, rules, x_app_version or None) for r in ROWS]      # a disabled one is shown as such ("off"), never silently missing
    by = {}
    for r, s in zip(ROWS, rows): by.setdefault(r["section"], []).append(s)
    doc = db.get(M.KV, ("appcfg", "settingsRules"))
    return {"sections": [{"id": k, "name": n, "settings": by.get(k, [])} for k, n in SECTIONS if by.get(k)], "version": ((doc.value or {}) if doc else {}).get("version", 0)}


def server_version() -> str | None:
    """The app version from the server's own client record (feature_registry.CLIENT), never a header the route reads itself.
    Missing counts as too old: a rule with minAppVersion refuses until a trusted version is known."""
    from .feature_registry import CLIENT
    c = CLIENT.get()
    if not c: return WEB      # web and admin: not an app that could be too old
    return c.get("version")   # the app's own word (only protects people from an app that can't show the setting); missing = too old

WEB = "99999"

BY_STORE = {r["store"]: r for r in ROWS}

def _rules_cached(db: Session) -> dict:
    """Per session, re-read after 30 s (a websocket's or a job's long session sees an admin change soon)."""
    import time
    info = getattr(db, "info", None)      # a session without a per-session dict (a stub, or any session-like object): read without the cache (CI, 7 Dec)
    if not isinstance(info, dict): return rules_of(db)      # no session dict: read it fresh; an error here fails the request (never drops the rules)
    c = info.setdefault("vc_rules_at", time.monotonic())
    if "vc_rules" not in info or time.monotonic() - c > 30:
        info["vc_rules"] = rules_of(db); info["vc_rules_at"] = time.monotonic(); info["vc_eff"] = {}
    return info["vc_rules"]

def check_write(db: Session, u: M.User, changes: dict) -> None:
    """Called by the owning route before it writes: 403 with the why when the registry forbids the change."""
    from fastapi import HTTPException
    rules = _rules_cached(db)
    for st, new in changes.items():
        r = BY_STORE.get(st)
        if not r or _read(u, st) == new: continue      # only what really changes
        if st == "profile.social_private" and new is True: continue      # more privacy is always allowed, whatever the rule
        if st == "settings.hush.photoHideFrom" and new == []: continue      # emptying the list always works, whatever the rule
        if st == "settings.hush.whoCanAdd" and new == "everyone": continue      # taking one's own limit back always works
        s = state(db, u, r, rules, server_version())
        if not s["may"]: raise HTTPException(403, f"{r['name']}: {s['why']}")
        allowed = s.get("allowed")
        if allowed and new is not None and r["kind"] == "enum" and new not in allowed: raise HTTPException(400, f"{r['name']}: not allowed")

def effective(db: Session, u: M.User, id: str):
    """The value in force: the person's choice unless a mandatory rule holds (then the rule/platform default)."""
    r = next((x for x in ROWS if x["id"] == id), None)
    if not r: return None
    s = state(db, u, r, _rules_cached(db), server_version())
    if s["may"] or s.get("why") == "update the app": return s["value"]
    return s["default"]


def held(u: M.User, store: str, value):
    """For readers with no db in hand (prof(), calls): the value in force for this stored setting. Only when the admin has a rule for its
    row (no rule: the person's own value, no extra query beyond one cached KV read per session)."""
    from sqlalchemy.orm import object_session
    r = BY_STORE.get(store)
    try: db = object_session(u)
    except Exception: return value      # not a stored person (a test double, a preview): nothing can hold
    if not r or db is None: return value
    rules = _rules_cached(db)
    if r["id"] not in rules: return value
    eff = db.info.setdefault("vc_eff", {}); k = (u.id, r["id"])      # lists call prof() for many people: once per person and row
    if k not in eff: eff[k] = effective(db, u, r["id"])
    return eff[k]
