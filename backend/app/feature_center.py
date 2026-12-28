"""R152 part B: who may use a feature or an add-on, as one rule per feature on top of feature_registry (docs: .coord/R152_PLAN_vibeloop1.md).

A feature's id is its own switch: a features.<key>, or the setting of an add-on ("addons.glow.vibeMeter"). resolve() (config_resolver) asks narrow()
for every viewer, so every server check of a switch follows the rules, not only the app. A rule only takes away; no rule = as before.
Order (spec section 6), the first "no" wins: legal, the feature's own switch, disabled, status, denied, audience, region, business (category or id, R169), platform, mode, plan, own choice.
Allow and block lists are the access_grants rows (access.py, features.access_v2): a block always counts; an allow passes audience, region and plan.
Rules are one versioned document: KV appcfg/featureRules, the last versions in featureRulesLog."""
import copy, functools, json, os, re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_controls import NOBODY, SCREENS, controls
from .feature_registry import ALIASES, CLIENT, META, NEVER_LIFTED, NEW_OFF, NO_CLIENT_LIMIT, PAIR_KEYS, PAIRED, PLATFORMS, PROTECTS, SIDES, V2_KEYS
from .loop_modules import FUNCTIONS, MODULES
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["feature-center"])
STAFF = perm("config")
BASE["features"].setdefault("extensions", False); META["extensions"] = ("core", "vibeloop2", "normal", [])
CATEGORIES = ("core", "social", "utility", "future")
STATUS = ("planned", "development", "testing", "ready", "approved", "active", "maintenance", "disabled", "deprecated")
STAFF_ONLY = ("testing", "ready", "approved")
NEW_DAYS, KEEP_VERSIONS, INFO_TTL, RECENT = 30, 20, 30, 12
PLATFORM_OK: set[str] = set()      # new modules (feature_registry.NEW_OFF) that guard neither money, privacy nor safety: a platform limit is allowed
# never remembered as used or pinned: whoever makes a person unlock the phone must not see it
QUIET = {"hiddenVault", "vaultTap", "duressPin", "chatLock", "emergency_info", "speakUp", "addons.hush.emergencyCard", "addons.hush.safeArrival", "addons.hush.silentCheck", "safeCircle"}
LAYOUT, PREF = "ext_layout", "access_pref"
ESSENTIAL = {"passwordChange", "passkeys", "realtime", "push", "wellbeing", "access_v2", "extensions", "addons.hush.safeArrival", "addons.hush.emergencyCard",
             "staff_scopes", "adNumbersFloor", "duressPin", "vaultTap", "screenProtection", "chatPrivacyMode", "chatSafety", "sealedGroups", "sealedOnly", "followRequests", "emailOldAddress", "securityMail",
             "emergency_info", "location_consent", "aiLabels", "ai_abuse", "ai_spam", "safetySignals", "safeCircle", "deviceBlock", "supportRules", "adworks.appeals", "businessAppeals", "reportDeepfake",   # reportDeepfake: a report reason; once the admin opens it, no person rule may take it away (tab vibeloop4)
             "safetyNumbers", "sealedCache", "webKeyWrap"}      # E2EE protections of the person themselves: the admin switch turns them on or off for all, no person rule takes them from one
ABOUT_PEOPLE = ("minAge", "audience", "regions", "notRegions", "cities", "notCities", "plans", "bizCategories", "notBizCategories", "bizIds", "notBizIds")


# ---------------------------------------------------------------- what there is
@functools.lru_cache(maxsize=1)
def inventory() -> dict:
    """Part A's list, if it is there: {id: {name, purpose, category, place, screen, status}}."""
    try:
        with open(os.path.join(os.path.dirname(__file__), "data", "feature_inventory.json"), encoding="utf-8") as f: d = json.load(f)
    except FileNotFoundError: return {}
    return {k: v for k, v in d.items() if isinstance(v, dict)} if isinstance(d, dict) else {}

@functools.lru_cache(maxsize=1)
def switch_lines() -> dict:
    """Easy admin (13 Dec): a plain name and one line on what people notice, for the switches Part A's list does not describe.
    {id: {name, line, ready?}}, written from what the code does; ready false = registered but not built, or no screen uses it (data/switch_lines.json). Part A's list wins where it has the switch."""
    try:
        with open(os.path.join(os.path.dirname(__file__), "data", "switch_lines.json"), encoding="utf-8") as f: d = json.load(f)
    except FileNotFoundError: return {}
    return {k: v for k, v in d.items() if isinstance(v, dict) and v.get("name") and v.get("line")} if isinstance(d, dict) else {}

@functools.lru_cache(maxsize=1)
def addons() -> dict:
    from .user_app import SETTINGS
    return {s["path"]: s for s in SETTINGS if s["path"].startswith("addons.") and s["type"] == "bool"}

def ids() -> set: return (set(BASE["features"]) | set(V2_KEYS) | set(addons())) - set(PAIR_KEYS) - set(ALIASES)

def essential(key: str) -> bool:
    from .settings_guard import PROTECT
    return key in ESSENTIAL or key in NEVER_LIFTED or key in PROTECTS or f"features.{key}" in PROTECT

def side(key: str) -> str | None:
    """The one section a feature lives in, or None: both, or not known."""
    if key.startswith("addons."): return key.split(".")[1]
    m = key.split(".")[0] if key in V2_KEYS else META.get(key, ("core",))[0]
    return m if m in SIDES else None

def about(key: str, rule: dict | None = None) -> dict:
    inv = inventory().get(key) or {}; name, purpose = key, ""
    if s := addons().get(key):
        m = re.match(r"(?:Add-on: )?([^(]+?) *(?:\((.*)\))?$", s["label"]); name, purpose = (m[1], m[2] or "") if m else (s["label"], "")
    cat = (rule or {}).get("category") or inv.get("category")
    if mod := MODULES.get(key): name = mod[0]      # R155
    if (ln := switch_lines().get(key)) and not (inv.get("purpose") or purpose):
        name, purpose = (name if name != key else ln["name"]), ln["line"]
    return {"id": key, "name": inv.get("name") or name, "purpose": inv.get("purpose") or purpose, "place": inv.get("place"), **({"notReady": True} if (ln or {}).get("ready") is False else {}),
            "category": cat if cat in CATEGORIES else "utility" if key in addons() else "core",
            **({"module21": True, "builtOn": mod[1], "built": key in FUNCTIONS, "functions": FUNCTIONS.get(key, {})} if mod else {})}


# ---------------------------------------------------------------- the check
def rules_of(db: Session) -> dict:
    r = db.get(M.KV, ("appcfg", "featureRules")); old = db.get(M.KV, ("appcfg", LEGACY_TOGGLE))
    return with_legacy(readable(r.value if r else None), old.value if old else None)

LEGACY_TOGGLE = "featureUserToggle"      # R44's own store of "people may switch it off"; now only read, as a rule's userOff (AD7)

def with_legacy(rules: dict, legacy) -> dict:
    """AD7: one source for "people may switch it off themselves": a rule's userOff. A key the old Switch Desk store allowed, whose rule
    says nothing of userOff, reads as userOff true (migrated on read; the next Switch Desk write moves it into the rule and drops it there)."""
    if not isinstance(legacy, dict) or not legacy: return rules
    out = dict(rules)
    for k, x in legacy.items():
        r = out.get(k, {})
        if isinstance(x, dict) and x.get("allowed") is True and k in ids() and isinstance(r, dict) and "userOff" not in r: out[k] = {**r, "userOff": True}
    return out

def switchable(stored, legacy) -> list[str]:
    """/app-config userToggles: what the admin let people switch off for themselves (add-ons, which may be by default, only where a rule says so)."""
    return sorted(k for k, r in with_legacy(readable(stored), legacy).items() if isinstance(r, dict) and "userOff" in r and may_switch_off(k, r))

def readable(v) -> dict: return {k: r for k, r in ((v.get("rules") if isinstance(v, dict) else None) or {}).items()}

def person(db: Session, u: M.User) -> dict:
    """What has to be looked up about somebody, for half a minute: their kinds, and the lists they are on ({feature: {glow|hush: allow|deny}})."""
    from .cache import cache
    from .config import CONFIG_CACHE_TTL_SEC as ttl
    def look():
        from .access import LEVEL, AccessGrant as G, _subjects
        subs, now = _subjects(db, u), M.now_ms(); best: dict = {}
        for g in db.scalars(select(G).where(G.revoked_at.is_(None), G.start_at <= now, or_(G.end_at.is_(None), G.end_at > now), G.model.in_(("free", "partial", "denied")),
                                            or_(*[(G.subject == s) & (G.subject_id == i) for s, i in subs]))):
            for m in SIDES if g.mode == "both" else (g.mode,):
                new = (-LEVEL[g.subject], g.model == "denied")      # the most specific wins; at the same level a block does
                if (old := best.get((g.feature, m))) is None or new > old: best[(g.feature, m)] = new
        lists: dict = {}; only: dict = {}      # only: decided by a rule of the widest level, so a group another part keeps may still speak
        for (f, m), (lv, deny) in best.items():
            lists.setdefault(f, {})[m] = "deny" if deny else "allow"
            if -lv == LEVEL["group"]: only.setdefault(f, []).append(m)
        from .routes_account_mode import account_mode
        kinds, acct = {s for s, _ in subs}, account_mode(db, u)
        return {"kinds": [n for n, yes in (("creators", "creator" in kinds or acct == "professional"), ("businesses", "advertiser" in kinds or acct == "organisation")) if yes] or ["general"], "lists": lists, "wide": only}
    return cache.get_or_set(f"fperson:{u.id}", INFO_TTL if ttl > 0 and not db.info.get("cfg_dirty") else 0, look)

def forget(uid: str) -> None:
    from .cache import cache
    cache.delete(f"fperson:{uid}"); cache.delete("fgroups")

def group_rules(db: Session) -> list[dict]:
    """The rules for groups another part keeps (people_groups: a family, a college, a special account ...). The rules are read once in half a minute for everybody;
    who is in the group is asked each time, so who left is out at once. Start and end are looked at when they are used."""
    from .cache import cache
    from .config import CONFIG_CACHE_TTL_SEC as ttl
    def look():
        from .access import AccessGrant as G
        return [{"k": g.subject_id, "f": g.feature, "m": list(SIDES) if g.mode == "both" else [g.mode], "deny": g.model == "denied", "a": g.start_at, "z": g.end_at} for g in
                db.scalars(select(G).where(G.subject == "group", G.subject_id.contains(":"), G.revoked_at.is_(None), or_(G.end_at.is_(None), G.end_at > M.now_ms()), G.model.in_(("free", "partial", "denied"))))]
    return cache.get_or_set("fgroups", INFO_TTL if ttl > 0 and not db.info.get("cfg_dirty") else 0, look)

class Viewer:
    """One viewer; what costs a query is looked up only when a rule asks."""
    def __init__(self, db: Session, u: M.User | None, features: dict, zone: str | None, client: dict | None):
        self.db, self.u, self.zone = db, u, zone; self.client = {**(CLIENT.get() or {}), **(client or {})}      # most routes don't pass on which phone is asking
        self.listed = u is not None and features.get("access_v2") is True; self.own = u is not None and (features.get("extensions") is True or features.get("newParts") is True)      # either page takes a person's own choices
    @functools.cached_property
    def info(self) -> dict: return person(self.db, self.u)
    @functools.cached_property
    def prefs(self) -> dict:
        r = self.db.get(M.KV, (PREF, self.u.id)) if self.own else None; return r.value if r and isinstance(r.value, dict) else {}
    @functools.cached_property
    def business(self):
        """R169 (vibeloop5 bg): the business this person owns, asked only when a rule names business categories or ids. One per owner: the database
    holds that (unique advertisers.owner_id), so there's no "which one". Team members (biz_access) are not the business: rules decide what a PERSON gets."""
        from . import models_ads as A
        return self.db.scalar(select(A.Advertiser).where(A.Advertiser.owner_id == self.u.id)) if self.u else None
    @functools.cached_property
    def plan(self) -> str:
        from .config_resolver import plan_of
        return plan_of(self.db, self.u)
    @functools.cached_property
    def lists(self) -> dict:
        """{feature: {section: allow|deny}}: the rules about this person, with those of the groups they are in now. A closer rule counts before a group's; between groups a refusal does."""
        now = M.now_ms(); rs = [r for r in (group_rules(self.db) if self.db is not None else ()) if r["a"] <= now and (not r["z"] or r["z"] > now)]
        if not rs: return self.info["lists"]
        from .people_groups import any_of
        have = any_of(self.db, self.u.id, {r["k"] for r in rs}); rs = [r for r in rs if r["k"] in have]
        if not rs: return self.info["lists"]
        out = {k: dict(v) for k, v in self.info["lists"].items()}; wide = self.info.get("wide") or {}
        for r in sorted(rs, key=lambda r: r["deny"]):
            for m in r["m"]:
                was = (self.info["lists"].get(r["f"]) or {}).get(m)
                if was is None or (m in wide.get(r["f"], ()) and r["deny"]): out.setdefault(r["f"], {})[m] = "deny" if r["deny"] else "allow"
        return out
    def on_list(self, key: str, mode: str | None) -> str | None:
        x = (self.lists.get(key) or {}) if self.listed else {}
        if mode: return x.get(mode)
        return x["glow"] if len(x) == 2 and x["glow"] == x["hush"] else None      # which section isn't known: only what holds in both

USER_OFF = {"vibeId", "vibeConstellation", "vibeTrace", "vibeCapsule", "vibeEcho", "vibeArchive", "vibeFlow", "vibeStage", "vibeCapsulePlace", "moodArchive"}      # R167 (owner 5 Dec): every innovation module can be switched off by the person, unless the admin's rule says userOff false
# Admin switch audit (vibeloop7, .coord/ADMIN_SWITCH_GAPS_vibeloop7.md): Glow switches the code reads but META had no owner for.
# Each stays at its BASE default (setdefault: never changes a released ON, unset ones start OFF), the app keeps reading `=== true`.
GLOW7 = ("algorithmGuide audienceGrowth audioPosts autoEdits blinkChains blinkChoose canvasPosts captionExport captionGuide competitions creatorAnalytics "
         "creatorGrowth creatorTools darkroom drafts dswitch duets feedDial followRequests glowComments glowLikes glowShares learningCentre lifeReel linkPosts "
         "loopBattles loopExtras magicFilters mediaViewer moodRing notInterested personas postInteractionControls questionPosts savedSearches scheduledLive "
         "shoppingTags smartFilters sfAnimatedText sfAutoTime sfCustomTemplates sfDate sfFestival sfMood sfMultilingual sfSmartText sfTime sfWeather sfWeatherInfo "
         "sounds statuses stickerStudio swipeWorlds topicFollow trendcheck videoGuide videoRender videoTimeline watchEvents").split()
LATE_ON = {"glowComments", "glowLikes", "glowShares"}      # interactions.py loads later and sets these ON (released app); a False here first would win
for _k in GLOW7:
    if _k not in LATE_ON: BASE["features"].setdefault(_k, False)
    META.setdefault(_k, ("glow", "vibeloop7", "normal", []))
# Screen sweep (vibeloop7): Glow screens of the released app (android-prod-2026120202) that had only screens.<route>; ON like
# the released app, now an admin switch each (app: sectionSwitches.SECTION_SWITCH; entry rows: lib/useSection).
GLOW7_SCREENS = {"scheduledPosts": "Scheduled", "profileBadges": "Badges", "vibeMoji": "Emoji", "brainMap": "Memory", "loveTrail": "LoveTrail", "saveStack": "SaveStack", "moodDrop": "MoodDrop"}
for _k in GLOW7_SCREENS: BASE["features"].setdefault(_k, True); META.setdefault(_k, ("glow", "vibeloop7", "normal", []))
# Moved to Glow from vibeloop2's audit answer (vibeloop1, 5 Dec): registry row only, BASE untouched (some load ON later, as released).
for _k in ("blinkRichReplies", "storyViewers", "gifLibrary", "glowFadeChat"): META.setdefault(_k, ("glow", "vibeloop7", "normal", []))
GLOW7_LOOKS = {"darkroom", "magicFilters", "moodRing", "smartFilters", "sfAnimatedText", "sfCustomTemplates", "sfFestival", "sfMood", "sfWeather", "stickerStudio"}
# Main app login and account redesign (owner order, 7 Dec): the new screens ship behind this switch, OFF, so nothing changes for users.
BASE["features"].setdefault("newAuthUI", False); META.setdefault("newAuthUI", ("core", "vibeloop7", "normal", []))
# Owner, 12 Dec: sign-in and sign-up open on the mobile number; the SMS code, date of birth and name follow, the @ID is chosen last (auth_otp /auth/phone/*). OFF until the owner has seen it on a phone.
BASE["features"].setdefault("phoneFirstSignup", False); META.setdefault("phoneFirstSignup", ("core", "vibeloop2", "normal", []))
BASE["features"].setdefault("addEmailReminder", False); META.setdefault("addEmailReminder", ("core", "vibeloop2", "normal", []))   # the day-after "add your email" card on Home, for accounts made by a number alone
# Roadmap M52 recent files: my documents across chats, newest first. OFF until approved.
BASE["features"].setdefault("recentFiles", False); META.setdefault("recentFiles", ("hush", "vibeloop7", "normal", []))
# Roadmap M52 share permission: a sender can ask that a file they send isn't forwarded. OFF until approved.
BASE["features"].setdefault("fileSharePermission", False); META.setdefault("fileSharePermission", ("hush", "vibeloop7", "normal", []))
# One-off repair, staff-run: older frames of chosen-people Blink Chains get the chain's people and a private file. Changes stored data: OFF until the owner approves.
BASE["features"].setdefault("chainFrameRepair", False); META.setdefault("chainFrameRepair", ("glow", "vibeloop7", "normal", []))
# L1567 group stories: a Blink for one Hush group that its members can add to (a Blink Chain for chosen people). OFF until approved.
BASE["features"].setdefault("groupStories", False); META.setdefault("groupStories", ("hush", "vibeloop7", "normal", ["blinkChains", "blinkChoose"]))
# L1567 friend badges: a flame and the day count beside a friend with a Chat Flame of 3+ days (Hush chat list). OFF until approved.
BASE["features"].setdefault("flameBadges", False); META.setdefault("flameBadges", ("hush", "vibeloop7", "normal", ["addons.hush.chatStreak"]))
# L1648 (register): my Drops' moods over time. OFF until approved.
BASE["features"].setdefault("moodTimeline", False); META.setdefault("moodTimeline", ("glow", "vibeloop7", "normal", []))
# L1567 (register): a push when a Chat Flame ends tonight. OFF until approved.
# L1531 (register): proven reports of sealed Hush messages (message franking). OFF until approved.
# L1514 (register): sealed sender: the server delivers sealed Hush messages without learning who sent them. OFF until approved.
# Owner item 12 Dec (register): pinch zoom and fit/fill while a video plays in the media viewer. OFF until approved.
# Owner 12 Dec (register): cinematic sign-in hero (moving light, bobbing moji, Sign in / Create account inside the hero). OFF until approved.
BASE["features"].setdefault("signinCinema", False); META.setdefault("signinCinema", ("both", "vibeloop3", "normal", []))
BASE["features"].setdefault("chatLayoutV2", False); META.setdefault("chatLayoutV2", ("hush", "vibeloop3", "normal", []))   # owner 12 Dec: messenger layout in Hush chats
BASE["features"].setdefault("viewerVideoZoom", False); META.setdefault("viewerVideoZoom", ("glow", "vibeloop7", "normal", ["mediaViewer"]))
BASE["features"].setdefault("sealedSender", False); META.setdefault("sealedSender", ("hush", "vibeloop7", "high", ["e2ee"]))
BASE["features"].setdefault("bootstrapBundle", False); META.setdefault("bootstrapBundle", ("core", "vibeloop7", "normal", []))
BASE["features"].setdefault("callBackground1to1", False); META.setdefault("callBackground1to1", ("hush", "vibeloop7", "normal", []))
BASE["features"].setdefault("callBeauty", False); META.setdefault("callBeauty", ("hush", "vibeloop7", "normal", []))
BASE["features"].setdefault("callFilters", False); META.setdefault("callFilters", ("hush", "vibeloop7", "normal", []))
BASE["features"].setdefault("messageFranking", False); META.setdefault("messageFranking", ("hush", "vibeloop7", "high", ["e2ee"]))
BASE["features"].setdefault("flameExpiryPush", False); META.setdefault("flameExpiryPush", ("hush", "vibeloop7", "normal", ["addons.hush.chatStreak"]))
# R187 s21: repost a public Blink, crediting the original (owner rule via the coordinator, 11 Dec). OFF until approved.
BASE["features"].setdefault("blinkReposts", False); META.setdefault("blinkReposts", ("glow", "vibeloop7", "normal", []))
# L1270 (register): a photo chain in a chat, replies are photos. OFF until approved.
BASE["features"].setdefault("photoReplyChain", False); META.setdefault("photoReplyChain", ("hush", "vibeloop7", "normal", ["chatPhotos"]))
# L1159 (register): react to a friend's Drop with a selfie, sent privately in Hush. OFF until approved.
BASE["features"].setdefault("postReactionSelfie", False); META.setdefault("postReactionSelfie", ("glow", "vibeloop7", "normal", []))
# L673 (register): switch a live voice call to video (needs callsV2 for the renegotiation). OFF until approved.
BASE["features"].setdefault("callVideoUpgrade", False); META.setdefault("callVideoUpgrade", ("hush", "vibeloop7", "normal", ["calls", "callsV2"]))
# L184 (register): share a Mood into a chat, and insights on my Moods. Both OFF until approved.
BASE["features"].setdefault("sharedMoods", False); META.setdefault("sharedMoods", ("hush", "vibeloop7", "normal", ["statuses"]))
# Owner, 16 Dec: a person keeps their own ended Moods in their Archive (mood_archive.py). OFF, and then off for each person until they turn it on.
BASE["features"].setdefault("moodArchive", False); META.setdefault("moodArchive", ("hush", "vibeloop7", "normal", ["vibeArchive", "statuses"]))
BASE["features"].setdefault("moodInsights", False); META.setdefault("moodInsights", ("hush", "vibeloop7", "normal", ["statuses"]))
# R187 / owner order (7 Dec): the modern Hush chat list (appLayoutV2 section 1). OFF: the classic list stays.
BASE["features"].setdefault("appLayoutV2", False); META.setdefault("appLayoutV2", ("both", "vibeloop7", "normal", []))   # Hush tabs now; the Glow feed and Flicks come next on the same switch
# Simple LoopVib (owner 13 Dec): an easy app for everyone. A person can turn "More tools" on for themselves (settings.moreTools).
# ON by default since 29 Dec: the owner saw the full app on the phone (APK 2026122801) and said the entire app is too complicated; the 13 Dec plan
# held the production default until then. Admin OFF = the full app, unchanged. Nothing is removed either way (LoopVib15, phone fault 7).
BASE["features"].setdefault("simpleMode", True); META.setdefault("simpleMode", ("both", "vibeloop2", "normal", []))
for _mk in ("designMaker", "storyMaker", "photoMaker", "myStyle", "makerFromLink"): BASE["features"].setdefault(_mk, False); META.setdefault(_mk, ("glow", "vibeloop2", "normal", []))   # owner 13 Dec: Design maker + Story maker, OFF
BASE["features"].setdefault("designLibrary", False); META.setdefault("designLibrary", ("glow", "vibeloop5", "normal", ["designMaker"]))   # owner 14 Dec: ready-made designs inside the Design maker, OFF
BASE["features"].setdefault("designToProfile", False); META.setdefault("designToProfile", ("both", "vibeloop2", "normal", ["designLibrary"]))   # owner 28 Dec: a design as my profile picture or cover
BASE["features"].setdefault("postFollowChip", False); META.setdefault("postFollowChip", ("glow", "vibeloop2", "normal", []))   # owner 28 Dec: Follow beside the name on a post
BASE["features"].setdefault("heroPosters", False); META.setdefault("heroPosters", ("both", "vibeloop2", "normal", ["designLibrary"]))   # owner 27 Dec: film-poster scenes on the person's own photo, ten kinds of person, poster and story, for Glow posts and Hush Moods
for _mk in ("storyMap", "storyTimeline", "storyQuiz", "storyComic"): BASE["features"].setdefault(_mk, False); META.setdefault(_mk, ("glow", "vibeloop6", "normal", ["storyMaker"]))   # owner 14 Dec: what a story can become, OFF (its video: maker_video.py)
# R187 publish rules (per-destination media rules in the new post flow): OFF until approved.
BASE["features"].setdefault("publishRules", False); META.setdefault("publishRules", ("core", "vibeloop7", "normal", []))
MAGIC = {"magicEdit", "magicErase", "magicTextRemove", "magicTextFix", "magicSizes", "magicOwnMark", "magicFonts", "magicIcons", "magicOwnFonts", "magicPicture", "magicChange"}      # owner 13 Dec: each person may switch these off for themselves
USER_OFF |= MAGIC
USER_OFF |= {"loopPassport", "shopOrderChat", "liveEta", "mapChoice", "contentLicencePaid", "familyPeople", "groupKinds", "callCaptions", "shopTimesShown", "shopHandCode", "onMyWay", "helpNow", "driverMyDay", "shopRing", "liftRing", "shopDrivers", "shopLiveMap", "liveLocation", "roundVideo", "trialVideo"}
BASE["features"].setdefault("homeWidget", False); META.setdefault("homeWidget", ("core", "vibeloop7", "normal", [])); USER_OFF |= {"homeWidget"}      # owner 16 Dec: LoopVib on the phone's home screen, OFF
USER_OFF |= GLOW7_LOOKS      # looks: each person may switch them off for themselves (feature_center user toggle), unless the admin's rule says userOff false
from .engines26 import NEW_KEYS as _E26  # noqa: E402
USER_OFF |= set(_E26)      # owner 26 Dec: every new engine can be switched off by the person too
from .social_engines import NEW_KEYS as _SE  # noqa: E402
USER_OFF |= set(_SE)      # owner 26 Dec: and every social engine
from .engines27 import NEW_KEYS as _E27  # noqa: E402
USER_OFF |= set(_E27) | {"myAvatar", "avatarUse", "studioVoice"}      # the live engines too, and one's own avatar
USER_OFF |= {"webDesk", "qrPairCode", "msgMarks"}   # owner 15 Dec (web, "OK all"): each person may switch off the computer layout and the 6-digit step for themselves

NOT_MINE = {"shopHandCode"}      # the store's rule for its packets, not a taste of the buyer (27 Dec)


def may_switch_off(key: str, rule: dict) -> bool:
    """Whether people may switch it off for themselves: add-ons yes, the rest only where the admin says so."""
    return not essential(key) and key not in NOT_MINE and rule.get("userOff", key.startswith("addons.") or key in USER_OFF) is True

def _too_young(rule: dict, u) -> bool:
    from .adult import birth_of, is_minor
    from .routes_trust import age_of
    b = birth_of(u) if u else None
    return not b or age_of(b) < rule["minAge"] or (rule["minAge"] >= 18 and is_minor(u))      # no date of birth: not old enough


def _status_closed(rule: dict, u) -> bool:
    st = rule.get("status", "active")
    if st == "active": return False
    from .perms import STAFF_ROLES
    return st not in STAFF_ONLY or not u or u.role not in STAFF_ROLES


def _who_and_where(rule: dict, v: Viewer, u) -> str | None:
    """Audience, then region or city: asked only when this person isn't on the feature's allow list."""
    if _audience(rule.get("audience") or {}, v): return "audience"
    city = ((u.city if u else "") or "").strip().lower()
    if _place(v.zone, rule.get("regions"), rule.get("notRegions")) or _place(city, rule.get("cities"), rule.get("notCities")): return "region"
    return None


def _mode_closed(rule: dict, mode: str | None) -> bool:
    m = rule.get("modes") or {}
    return (m.get(mode) is False) if mode else (m.get("glow") is False and m.get("hush") is False)


def _plan_closed(rule: dict, v: Viewer, u, listed) -> bool:
    a = rule.get("audience") or {}
    plans = {**({"free": False} if a.get("freePlan") is False else {}), **(rule.get("plans") or {})}
    if listed != "allow" and (a.get("paidPlan") is False or False in plans.values()):
        if not u or (v.plan and a.get("paidPlan") is False) or plans.get(v.plan or "free") is False: return True
    return False


def why(key: str, rule, v: Viewer, mode: str | None = None) -> str | None:
    """The first reason this viewer can't use it, or None. The feature's own switch was asked before. mode: the section, when it is known.
    The reasons are asked in this order, and the first one counts (complexity backlog split, no change in behaviour)."""
    if essential(key): return None
    if not isinstance(rule, dict): return "disabled"      # nobody can read it
    u, mode = v.u, side(key) or mode or (v.client.get("mode") if v.client.get("mode") in SIDES else None)
    if rule.get("minAge") and _too_young(rule, u): return "legal"
    if rule.get("enabled") is False: return "disabled"
    if _status_closed(rule, u): return "status"
    listed = v.on_list(key, mode)
    if listed == "deny": return "denied"
    if listed != "allow" and (no := _who_and_where(rule, v, u)): return no
    if any(rule.get(k) for k in BIZ_LEVELS) and _biz_off(v, rule): return "business"
    if rule.get("platforms") and v.client.get("platform") and v.client["platform"] not in rule["platforms"]: return "platform"
    if _mode_closed(rule, mode): return "mode"
    if _plan_closed(rule, v, u, listed): return "plan"
    if v.own and may_switch_off(key, rule) and _off(v.prefs.get(key), mode, rule.get("startsOff") is True): return "pref_off"
    return None

BIZ_LEVELS = ("bizCategories", "notBizCategories", "bizIds", "notBizIds")
BASE["features"].setdefault("featureRulesBusiness", False); META["featureRulesBusiness"] = ("core", "vibeloop5", "normal", ["extensions"])


def _biz_off(v: "Viewer", rule: dict) -> bool:
    """Levels by business category and by business id (R169), while features.featureRulesBusiness is on. Off, an only-list closes the feature
    (switching it off never opens a feature wider than the admin set) and never-lists are not asked.
    Only lists (bizCategories, bizIds) keep out everybody without a business; never lists (notBiz…) only the businesses they name."""
    from .realtime import feature
    if not feature(v.db, None, "featureRulesBusiness"): return bool(rule.get("bizCategories") or rule.get("bizIds"))      # vibeloop4 FIX 1: OFF never widens: an only-list closes, never-lists are ignored
    b = v.business; cat = ((b.category if b else "") or "").strip().lower()
    if _place(cat if b else None, [x.lower() for x in rule["bizCategories"]] if rule.get("bizCategories") else None, [x.lower() for x in rule.get("notBizCategories") or []]): return True
    return _place(b.id if b else None, rule.get("bizIds"), rule.get("notBizIds"))

def _place(mine, only, never) -> bool: return (only is not None and mine not in only) or mine in (never or [])

def _off(p, mode: str | None, starts_off: bool) -> bool:
    p = p if isinstance(p, dict) else {}
    return all(p.get(s, not starts_off) is not True for s in ([mode] if mode else SIDES))

def _audience(a: dict, v: Viewer) -> bool:
    """True: shut out. Somebody who isn't signed in is only let in where no group is shut out."""
    kinds = {k: a[k] for k in ("newUsers", "existingUsers", "general", "creators", "businesses") if a.get(k) is False}
    if not kinds and not a.get("verifiedOnly"): return False
    u = v.u
    if not u: return True
    if a.get("verifiedOnly") and not u.verified: return True
    new = M.now_ms() - (u.created_at or 0) < NEW_DAYS * 86_400_000
    if a.get("newUsers" if new else "existingUsers") is False: return True
    if not {"general", "creators", "businesses"} & set(kinds): return False
    return all(a.get(k) is False for k in v.info["kinds"])      # somebody who is both gets in with either

def lifts(k: str, v: Viewer, modules: dict, own_off, mode: str | None = None) -> bool:
    """AD6: an "allow" on a person's list (access_v2) turns ON, for them only, a registered feature whose own switch is OFF (a beta).
    AD8: add-ons too (by their setting id, addons.<side>.<name>), and a per-section (PAIRED) key one section at a time: mode is the
    section asked for (an allow for glow lifts glow.<key>, for hush hush.<key>, for both both).
    Never: an essential or never-lifted key, their own OFF (person layer), a closed module. why() still asks legal (minAge), the rule's
    enabled, status, deny, mode, platform and their own choice; holds, emergency stops, modes, rollouts and parents come after, in
    feature_registry.apply, and close it again."""
    from . import feature_registry as FR
    if not v.listed or k not in ids() or essential(k) or k in FR.NEVER_LIFTED or k in (own_off or ()): return False
    from .settings_guard import money_switches
    if k.split(".")[-1] in money_switches(): return False      # money switches are never lifted by a grant (finance decides them)
    mod = None if k.startswith("addons.") else FR.module_of(k)
    return v.on_list(k, side(k) or mode) == "allow" and not (mod and mod in modules and modules[mod] is not True)

def narrow(db: Session, cfg: dict, stored, u: M.User | None, client: dict | None, own_off=None, legacy=None) -> dict:
    """Called by resolve() before the registry's holds and dependencies. A copy: cfg may come from the cache.
    own_off: features (and addons.<side>.<name>) this person's own layer (user:<id>) turned off; an allow never turns those on.
    legacy: the old featureUserToggle store (with_legacy)."""
    f = cfg["features"]; v = Viewer(db, u, f, (cfg.get("resolvedFor") or {}).get("zone"), client)
    rules = with_legacy(readable(stored), legacy); keys = set(rules)
    if v.listed: keys |= set(v.lists)
    if v.own: keys |= set(v.prefs)      # what starts off has a rule, so it is in already
    if not keys: return cfg
    f = dict(f); a = {s: dict((cfg.get("addons") or {}).get(s) or {}) for s in SIDES}
    for k in keys:
        bits = k.split(".")
        box, name = (a[bits[1]], bits[2]) if k.startswith("addons.") and len(bits) == 3 and bits[1] in SIDES else (f, k)
        if box.get(name) is not True:
            mods, r = cfg.get("modules") or {}, rules.get(k, {})
            if k in PAIRED:      # AD8: section by section; a section the admin closed (glow.<key> false) stays closed
                opened = [s for s in SIDES if f.get(f"{s}.{k}") is not False and lifts(k, v, mods, own_off, s) and not why(k, r, v, s)]
                if opened:
                    f[k] = True
                    for s in SIDES:
                        if s not in opened: f[f"{s}.{k}"] = False
            elif lifts(k, v, mods, own_off) and not why(k, r, v): box[name] = True
            continue
        if why(k, rules.get(k, {}), v): box[name] = False
        elif k in PAIRED:
            for s in SIDES:
                if why(k, rules.get(k, {}), v, s): f[f"{s}.{k}"] = False
    return {**cfg, "features": f, "addons": {**(cfg.get("addons") or {}), **a}}


# ---------------------------------------------------------------- for other modules
def may(db: Session, u: M.User | None, key: str, mode: str | None = None, function: str | None = None) -> bool:
    """May this person use it, in this section, and is that function of it on? A function nobody switched on is off."""
    from .config_resolver import resolve
    cfg = resolve(db, u, client={"mode": mode} if mode else None)
    if key.startswith("addons."): b = key.split("."); on = key in addons() and cfg["addons"][b[1]].get(b[2]) is True and mode in (None, b[1])
    else: on = cfg["features"].get(key) is True and (key not in PAIRED or mode is None or cfg["features"].get(f"{mode}.{key}") is True)
    if not on or function is None: return on
    r = rules_of(db).get(key); return isinstance(r, dict) and (r.get("functions") or {}).get(function) is True

def limit(db: Session, u: M.User, key: str) -> int | None:
    """How many this person's plan allows ("free" without one), or None: the admin set no limit for it."""
    from .config_resolver import plan_of
    r = rules_of(db).get(key); return ((r.get("limits") if isinstance(r, dict) else None) or {}).get(plan_of(db, u) or "free")

def usable(db: Session, key: str, kind: str) -> bool:
    """kind private | group | public: whether the admin left this way of using it open."""
    r = rules_of(db).get(key); return not isinstance(r, dict) or (r.get("use") or {}).get(kind) is not False

def silent(db: Session, u: M.User, data: dict | None) -> bool:
    """An add-on's push that isn't sent, by its rule or by the person's own choice. What would cost safety, time or money (push_always) arrives."""
    key = (data.get("feature") or SCREENS.get(data.get("route"))) if isinstance(data, dict) and not data.get("must") else None
    if not key: return False
    r = rules_of(db).get(key)
    if isinstance(r, dict) and r.get("notifications") is False: return True
    from .realtime import feature
    return feature(db, u, "extensions") and key in _layout(db, u.id)["muted"]

def need(db: Session, u: M.User, key: str, mode: str | None = None, function: str | None = None) -> None:
    if not may(db, u, key, mode, function): raise HTTPException(403, "This isn't available to you right now")


# ---------------------------------------------------------------- one person's view
def _own_switches(db: Session, u: M.User | None, client: dict | None = None) -> tuple[dict, dict]:
    """(every feature by its own switch, holds, modes and rollouts, but without the rules; the resolved config)"""
    from . import config_resolver as R, feature_registry as FR
    cfg = R.resolve(db, u, narrow=False, client=client)
    rolls = FR.rollouts(db)
    f, _ = FR.apply(cfg["features"], rolls, FR.holds(db), u.id if u else None, FR.modes(db), cfg.get("modules") or {}, client, FR.where_for(db, u, rolls))
    from .first_release import overlay
    f = overlay({**cfg, "features": f})["features"]
    return {**{k: f.get(k) is True for k in f}, **{k: ((cfg.get("addons") or {}).get(k.split(".")[1]) or {}).get(k.split(".")[2]) is True for k in addons()}}, cfg

def check(db: Session, u: M.User, key: str, mode: str | None = None) -> dict:
    client = {"mode": mode} if mode else None; on, cfg = _own_switches(db, u, client); rule = rules_of(db).get(key, {})
    if u.suspended or (u.settings or {}).get("deletedAt"): code = "legal"
    elif not on.get(key):      # AD7: off for everybody, but an allow grant may turn it on for this person (lifts)
        from .config_resolver import own_off, user_layer
        v = Viewer(db, u, on, cfg["resolvedFor"].get("zone"), client); sides = [mode] if mode else ([None] if key not in PAIRED else list(SIDES))
        up = [s for s in sides if lifts(key, v, cfg.get("modules") or {}, own_off(user_layer(db, u.id)), s)]
        code = "switch_off" if not up else next((c for s in up if (c := why(key, rule, v, s))), None) or "granted"
        if code == "granted" and not may(db, u, key, mode): code = "switch_off"      # a hold, an emergency stop, a closed section or a parent closed it again
    else: code = why(key, rule, Viewer(db, u, on, cfg["resolvedFor"].get("zone"), client)) or "ok"
    if code == "ok" and not key.startswith("addons."):      # a feature it depends on may be closed
        from .config_resolver import resolve
        if resolve(db, u, client=client)["features"].get(key) is not True: code = "switch_off"
    return {"id": key, "mode": mode, "allowed": code in ("ok", "granted"), "why": code, **({"lift": "allow_grant"} if code == "granted" else {})}


def _need(db: Session, u: M.User) -> None:
    from .realtime import feature
    if not feature(db, u, "extensions"): raise HTTPException(404, "Not found")

def _layout(db: Session, uid: str, lock: bool = False) -> dict:
    r = db.get(M.KV, (LAYOUT, uid), with_for_update=True) if lock else db.get(M.KV, (LAYOUT, uid))
    v = r.value if r and isinstance(r.value, dict) else {}
    return {k: [x for x in v.get(k) or [] if isinstance(x, str) and (x not in QUIET or k in ("hidden", "muted"))] for k in ("hidden", "pinned", "recent", "muted")}

def _save_layout(db: Session, uid: str, v: dict) -> None:
    from .kvutil import kv_put
    kv_put(db, LAYOUT, uid, v)

SHOWN = ("ok", "pref_off", "legal", "audience", "region", "platform", "plan")      # the rest says nothing to people: it isn't there for them

@router.get("/me/extensions")
def extensions(mode: Literal["glow", "hush"] = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What can be switched on and off, for one section. Nothing hidden, not released or switched off by the admin is in it."""
    _need(db, u); client = {"mode": mode}
    on, cfg = _own_switches(db, u, client); v = Viewer(db, u, on, cfg["resolvedFor"].get("zone"), client); rules, lay, out = rules_of(db), _layout(db, u.id), []
    for k in sorted(ids()):
        r = rules.get(k, {}); a = about(k, r if isinstance(r, dict) else None)
        if not on.get(k) or side(k) not in (None, mode) or (essential(k) and not k.startswith("addons.") and k != "safeSearch"): continue      # its own switch decides, whatever the list calls it; core ones too: the app shows their entries, but nobody switches them off. Of the essential ones only what has an entry in the app
        if not isinstance(r, dict) or r.get("visible") is False: continue
        code = why(k, r, v) or "ok"
        if code not in SHOWN: continue
        out.append({**a, "mode": side(k) or "both", "available": code in ("ok", "pref_off"), "why": code, "on": code == "ok", "canSwitchOff": may_switch_off(k, r),
                    "hidden": k in lay["hidden"], "pinned": k in lay["pinned"],
                    "notifications": None if "notifications" not in controls(k) or r.get("notifications") is False else k not in lay["muted"]})
    there = {x["id"] for x in out}
    return {"items": out, "pinned": [k for k in lay["pinned"] if k in there], "recent": [k for k in lay["recent"] if k in there]}

class ExtIn(BaseModel): on: bool | None = None; hidden: bool | None = None; pinned: bool | None = None; notifications: bool | None = None

def _ext(key: str) -> str:
    if key not in ids(): raise HTTPException(404, "Unknown extension")
    return key

def _own_choice(db: Session, u: M.User, key: str, yes: bool) -> None:
    """The person's own on or off for one feature (/me/extensions and /me/new-parts). The caller holds the person's row and commits."""
    rule = rules_of(db).get(key, {})
    if not yes and not (isinstance(rule, dict) and may_switch_off(key, rule)): raise HTTPException(403, "This can't be switched off")
    r = db.get(M.KV, (PREF, u.id), with_for_update=True); v = dict(r.value if r and isinstance(r.value, dict) else {})
    if yes: v.pop(key, None)
    else: v[key] = {s: False for s in ([side(key)] if side(key) else SIDES)}
    if yes and isinstance(rule, dict) and rule.get("startsOff"): v[key] = {s: True for s in ([side(key)] if side(key) else SIDES)}
    if r: r.value = v
    else: db.add(M.KV(ns=PREF, key=u.id, value=v))

def set_own(db: Session, u: M.User, key: str, yes: bool) -> dict:
    db.get(M.User, u.id, with_for_update=True); _own_choice(db, u, key, yes); db.commit(); return {"ok": True}

@router.put("/me/extensions/{key}")
def set_extension(key: str, b: ExtIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); _ext(key); db.get(M.User, u.id, with_for_update=True)      # one change of a person's choices at a time, also the first
    if b.on is not None: _own_choice(db, u, key, b.on)
    if b.notifications is not None and "notifications" not in controls(key): raise HTTPException(422, "This has no notifications to switch")
    if b.hidden is not None or b.pinned is not None or b.notifications is not None:
        lay = _layout(db, u.id, lock=True)
        for name, yes in (("hidden", b.hidden), ("pinned", b.pinned), ("muted", None if b.notifications is None else not b.notifications)):
            if yes is not None and (name != "pinned" or key not in QUIET): lay[name] = [x for x in lay[name] if x != key] + ([key] if yes else [])
        _save_layout(db, u.id, lay)
    db.commit(); return {"ok": True}

class OrderIn(BaseModel): pinned: list[str] = Field(max_length=100)

@router.put("/me/extensions")
def order(b: OrderIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); db.get(M.User, u.id, with_for_update=True); lay = _layout(db, u.id, lock=True)
    lay["pinned"] = [k for k in dict.fromkeys(b.pinned) if k in ids() and k not in QUIET]; _save_layout(db, u.id, lay); db.commit(); return {"pinned": lay["pinned"]}

@router.post("/me/extensions/{key}/opened")
def opened(key: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); _ext(key)
    if key in QUIET: return {"ok": True}
    db.get(M.User, u.id, with_for_update=True); lay = _layout(db, u.id, lock=True)
    lay["recent"] = [key, *[x for x in lay["recent"] if x != key]][:RECENT]; _save_layout(db, u.id, lay); db.commit(); return {"ok": True}

@router.delete("/me/extensions")
def restore(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Everything as it came: nothing hidden or pinned, and every extension on again."""
    _need(db, u); db.get(M.User, u.id, with_for_update=True)
    if r := db.get(M.KV, (LAYOUT, u.id)): db.delete(r)
    if (r := db.get(M.KV, (PREF, u.id), with_for_update=True)) and isinstance(r.value, dict): r.value = {k: v for k, v in r.value.items() if k not in ids()}      # choices about paid features (access.py) stay
    db.commit(); return {"ok": True}


# ---------------------------------------------------------------- the admin's side
class Strict(BaseModel): model_config = ConfigDict(extra="forbid")
class Audience(Strict):
    newUsers: bool | None = None; existingUsers: bool | None = None; general: bool | None = None; creators: bool | None = None; businesses: bool | None = None
    freePlan: bool | None = None; paidPlan: bool | None = None; verifiedOnly: bool | None = None
class Modes(Strict): hush: bool | None = None; glow: bool | None = None
class Use(Strict): private: bool | None = None; group: bool | None = None; public: bool | None = None
class Rule(Strict):
    use: Use | None = None; notifications: bool | None = None
    enabled: bool | None = None; status: Literal[STATUS] | None = None; visible: bool | None = None; category: Literal[CATEGORIES] | None = None  # type: ignore[valid-type]
    audience: Audience | None = None; modes: Modes | None = None; platforms: list[Literal[PLATFORMS]] | None = Field(default=None, min_length=1, max_length=3)  # type: ignore[valid-type]
    regions: list[str] | None = Field(default=None, min_length=1, max_length=200); userOff: bool | None = None; startsOff: bool | None = None
    notRegions: list[str] | None = Field(default=None, min_length=1, max_length=200); cities: list[str] | None = Field(default=None, min_length=1, max_length=200); notCities: list[str] | None = Field(default=None, min_length=1, max_length=200)
    minAge: int | None = Field(default=None, ge=13, le=99); plans: dict[str, bool] | None = Field(default=None, max_length=20)
    bizCategories: list[str] | None = Field(default=None, min_length=1, max_length=100); notBizCategories: list[str] | None = Field(default=None, min_length=1, max_length=100)
    bizIds: list[str] | None = Field(default=None, min_length=1, max_length=500); notBizIds: list[str] | None = Field(default=None, min_length=1, max_length=500)
    limits: dict[str, int] | None = Field(default=None, max_length=20); functions: dict[str, bool] | None = Field(default=None, max_length=40)
REASON = Field(min_length=5, max_length=300)
class RuleIn(Strict): rule: Rule; was: dict; reason: str = REASON      # was: this feature's rule as the page had it
class BulkIn(Strict):
    ids: list[str] | None = Field(default=None, min_length=1, max_length=500); category: Literal["social", "utility", "future", "nonessential"] | None = None
    enabled: bool; reason: str = REASON; dryRun: bool = False
class BackIn(Strict): version: int = Field(ge=0); seen: int = Field(ge=0); reason: str = REASON      # seen: the version the page had

def _doc(db: Session) -> tuple[int, dict]:
    r = db.get(M.KV, ("appcfg", "featureRules"), populate_existing=True); v = r.value if r and isinstance(r.value, dict) else {}
    return int(v.get("version") or 0), readable(v)

def _closed(db: Session) -> dict:
    """{id: version}: what a bulk OFF closed and nobody has opened since."""
    r = db.get(M.KV, ("appcfg", "featureRules"), populate_existing=True); v = r.value.get("bulkOff") if r and isinstance(r.value, dict) else None
    return v if isinstance(v, dict) else {}

def back_on(closed: dict, want) -> set:
    """Of these, what the latest bulk OFF that closed any of them closed. What somebody switched off alone, or an earlier bulk OFF closed, stays off."""
    mine = {k: closed[k] for k in want if k in closed}; last = max(mine.values(), default=None); return {k for k, v in mine.items() if v == last}

def set_user_off(db: Session, a: M.User, key: str, allowed: bool, reason: str) -> None:
    """AD7: Switch Desk's "people may switch it off" (PUT /admin/features/user-toggle) writes the rule's userOff, a new rules version.
    Drops the key from the old store. Commits."""
    from .feature_registry import _kv, _put
    if key not in ids(): raise HTTPException(404, "Unknown feature")
    if allowed and essential(key): raise HTTPException(400, f"{key} is essential: people can't switch it off")
    from .settings_guard import hold_settings
    hold_settings(db)      # a rules save at the same moment waits instead of being lost
    _, rules = _doc(db); r = dict(shown(rules.get(key)))
    if allowed or key.startswith("addons."): r["userOff"] = allowed
    else: r.pop("userOff", None)
    if r: rules[key] = r
    else: rules.pop(key, None)
    old = _kv(db, LEGACY_TOGGLE)
    if key in old: old.pop(key); _put(db, LEGACY_TOGGLE, old)
    _save(db, a, rules, reason, f"{key}: people may switch it off" if allowed else f"{key}: people may not switch it off")

def shown(r) -> dict: return {} if r is None else r if isinstance(r, dict) else {"enabled": False}      # a rule nobody can read closes its feature (why)

def _changed_since() -> None: raise HTTPException(409, "Somebody changed this after you opened the page. Nothing was saved: load it again")

def no_platforms(key: str) -> bool: return (key in NO_CLIENT_LIMIT and not (key in NEW_OFF and key in PLATFORM_OK)) or key in NEVER_LIFTED

def _guard(db: Session, a: M.User, key: str, old, new) -> None:
    """The registry's own guards: what protects people can't be limited, and a limit on money is lifted by finance only."""
    from .settings_guard import money_key, protect_key
    if old == new: return
    if new and essential(key): raise HTTPException(400, f"{key} is essential and can't be limited")
    if new and new.get("platforms") and no_platforms(key): raise HTTPException(422, "This feature guards money, privacy or safety, so it can't have a platform limit")
    if old or (new or {}).get("functions") or (new or {}).get("limits"): money_key(db, a, key)
    if new and key in NOBODY and (new.get("status") in STAFF_ONLY or any(new.get(k) for k in ABOUT_PEOPLE)):
        raise HTTPException(422, "The server also uses this without a person, so it can only be on or off for everybody")
    if new: protect_key(db, a, key)

def _save(db: Session, a: M.User, rules: dict, reason: str, what: str, closed: dict | None = None) -> int:
    from .feature_registry import _put
    ver, old = _doc(db); now = _closed(db); closed = {k: v for k, v in (now if closed is None else closed).items() if isinstance(rules.get(k), dict) and rules[k].get("enabled") is False}
    for k in {*old, *rules}: _guard(db, a, k, old.get(k), rules.get(k))
    log = db.get(M.KV, ("appcfg", "featureRulesLog"), populate_existing=True); items = list((log.value or {}).get("items") or []) if log else [{"version": ver, "rules": old, "at": 0, "by": None, "reason": "before the first change", "bulkOff": now}]
    items = [{"version": ver + 1, "rules": rules, "at": M.now_ms(), "by": a.handle, "reason": reason, "what": what, "bulkOff": closed}, *items][:KEEP_VERSIONS]
    db.merge(M.KV(ns="appcfg", key="featureRulesLog", value={"items": items})); _put(db, "featureRules", {"version": ver + 1, "rules": rules, "bulkOff": closed})
    audit(db, a.handle, "feature.rules", f"v{ver + 1} {what}: {reason}"[:300]); db.commit(); return ver + 1

@router.get("/admin/features/center")
def center(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from . import feature_registry as FR
    from .config_resolver import BASE, layers, resolve
    from .first_release import held
    ver, rules = _doc(db); cfg = resolve(db, None, narrow=False); hs, md, items = FR.holds(db), FR.modes(db), []
    lock, saved = held(), (layers(db).get("base") or {}).get("features") or {}      # held by a server lock: what is SAVED is shown, so it can be turned off before the lock goes
    for k in sorted(ids()):
        r = shown(rules.get(k)); b = k.split(".")
        on = ((cfg.get("addons") or {}).get(b[1]) or {}).get(b[2]) if k.startswith("addons.") else saved.get(k, BASE["features"].get(k)) if k in lock else cfg["features"].get(k)
        items.append({**about(k, r), **({"locked": True} if k in lock else {}), "module": side(k) or "core", "essential": essential(k), "controls": [*controls(k), *([] if no_platforms(k) else ["platforms"]), *([] if k in NOBODY else ["people"])], "switchOn": on is True, "rule": r, "hold": hs.get(k), "mode": (md.get(k) or {}).get("mode", "on")})
    return {"version": ver, "supports": sorted(Rule.model_fields), "items": items, "counts": {c: sum(i["category"] == c for i in items) for c in CATEGORIES}}

@router.put("/admin/features/center/{key}")
def put_rule(key: str, b: RuleIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from .config_resolver import zones
    from .settings_guard import hold_settings
    if key not in ids(): raise HTTPException(404, "Unknown feature")
    hold_settings(db); new = b.rule.model_dump(exclude_none=True)
    if bad := [z for z in (new.get("regions") or []) + (new.get("notRegions") or []) if z not in zones(db)]: raise HTTPException(422, f"Unknown region: {', '.join(bad)[:100]}")
    if bad := [c for c in [*(f"use.{k}" for k in new.get("use") or {}), *(["notifications"] if "notifications" in new else [])] if c not in controls(key)]: raise HTTPException(422, f"This feature has no {', '.join(bad)}")
    for c in ("cities", "notCities"):
        if c in new: new[c] = sorted({x.strip().lower()[:80] for x in new[c]})
    if bad := [p for p in {**new.get("plans", {}), **new.get("limits", {})} if p != "free" and not db.get(M.Plan, p)]: raise HTTPException(422, f"Unknown plan: {', '.join(bad)[:100]}")
    _, rules = _doc(db)
    if b.was != shown(rules.get(key)): _changed_since()
    rules = {**rules, key: new}
    if not new: rules.pop(key)
    return {"version": _save(db, a, rules, b.reason, key), "rule": new}

class SwitchIn(Strict): on: bool; reason: str = REASON

@router.put("/admin/features/center/{key}/switch")
def own_switch(key: str, b: SwitchIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """The feature's own switch in the base layer, and nothing else of it. The guards are those of every settings change (save_layer)."""
    from .routes_config import save_layer
    from .settings_guard import hold_settings
    if key not in ids(): raise HTTPException(404, "Unknown feature")
    hold_settings(db); r = db.get(M.KV, ("config", "base"), populate_existing=True); base = copy.deepcopy(r.value) if r and isinstance(r.value, dict) else {}
    box = base
    for part in key.split(".")[:2] if key.startswith("addons.") else ["features"]: box = box.setdefault(part, {})
    box[key.split(".")[2] if key.startswith("addons.") else key] = b.on
    audit(db, a.handle, "feature.switch", f"asked: {key} {'on' if b.on else 'off'}: {b.reason}"[:300]); return save_layer(db, a, "base", base)

@router.post("/admin/features/center/bulk")
def bulk(b: BulkIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """dryRun: only what would change. Off never touches an essential or a core feature, nor money (payouts, cancelling), nor what protects people (QUIET): those are switched one by one.
    On brings back only what the latest bulk OFF closed (back_on)."""
    from .settings_guard import hold_settings, money_switches
    if (b.ids is None) == (b.category is None): raise HTTPException(422, "Give ids or a category")
    hold_settings(db); ver, rules = _doc(db); rules, closed = dict(rules), _closed(db); money = {*money_switches(), "payouts", "earn", "subscriptions", "wallet", "credits", "money"}; cat = {k: about(k, shown(rules.get(k)))["category"] for k in ids()}
    if bad := [k for k in b.ids or [] if k not in cat]: raise HTTPException(404, f"Unknown feature: {', '.join(bad)[:100]}")
    want = b.ids or [k for k, c in cat.items() if (c != "core" if b.category == "nonessential" else c == b.category)]; changed, skipped = [], []; again = back_on(closed, want)
    for k in sorted(set(want)):
        cur = shown(rules.get(k))
        if essential(k) or (not b.enabled and (cat[k] == "core" or k in money or k in QUIET)): skipped.append(k); continue
        if (cur.get("enabled") is not False) == b.enabled: continue
        if b.enabled and k not in again: skipped.append(k); continue
        new = {x: y for x, y in cur.items() if x != "enabled"} | ({} if b.enabled else {"enabled": False}); changed.append(k)
        if new: rules[k] = new
        else: rules.pop(k)
    if b.dryRun or not changed: return {"changed": changed, "skipped": skipped, "dryRun": b.dryRun}
    return {"changed": changed, "skipped": skipped, "dryRun": False, "version": _save(db, a, rules, b.reason, f"{'on' if b.enabled else 'off'} {len(changed)} features", closed if b.enabled else {**closed, **{k: ver + 1 for k in changed}})}

@router.get("/admin/features/center/versions")
def versions(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    r = db.get(M.KV, ("appcfg", "featureRulesLog"))
    return {"version": _doc(db)[0], "items": [{k: i.get(k) for k in ("version", "at", "by", "reason", "what")} | {"features": len(i["rules"])} for i in ((r.value or {}).get("items") or [] if r else [])]}

@router.post("/admin/features/center/rollback")
def rollback(b: BackIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from .settings_guard import hold_settings
    hold_settings(db)
    if b.seen != _doc(db)[0]: _changed_since()
    r = db.get(M.KV, ("appcfg", "featureRulesLog"))
    old = next((i for i in ((r.value or {}).get("items") or [] if r else []) if i["version"] == b.version), None)
    if not old: raise HTTPException(404, "That version isn't kept any more")
    return {"version": _save(db, a, {k: v for k, v in old["rules"].items() if k in ids()}, b.reason, f"back to v{b.version}", old.get("bulkOff") or {})}

@router.get("/admin/features/center/check")
def check_one(user: str = Query(max_length=40), id: str = Query(max_length=80), mode: Literal["glow", "hush"] | None = None, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    CLIENT.set(None); u = db.get(M.User, user)      # not the phone or browser of the admin who asks
    if not u: raise HTTPException(404, "Account not found")
    if id not in ids(): raise HTTPException(404, "Unknown feature")
    audit(db, a.handle, "feature.check", f"{user} {id} {mode or ''}"); db.commit(); return check(db, u, id, mode)

@router.get("/admin/features/center/{key}/who")
def who_has(key: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """UX 60: who has one switch: everybody's value, the setting layers that set it (state, city, role, plan ...), location rules, the rollout,
    a hold, and the people with their own value or on a list. Names only for staff who may read people; counts for the rest."""
    from sqlalchemy import func
    from . import feature_registry as FR, location_rules as LR
    from .access import AccessGrant as G
    from .config_resolver import USER_NS, layers, resolve
    from .perms import user_perms
    if key not in ids(): raise HTTPException(404, "Unknown feature")
    b = key.split("."); path = ("addons", b[1], b[2]) if key.startswith("addons.") and len(b) == 3 else ("features", key)
    def at(v):
        for p in path: v = v.get(p) if isinstance(v, dict) else None
        return v
    cfg = resolve(db, None, narrow=False); lys = []
    for name, v in sorted(layers(db).items()):
        if name != "base" and isinstance(x := at(v), bool): lys.append({"layer": name, "kind": name.split(":")[0], "on": x})
    loc = LR.load(db)["rules"].get(key) or {}; roll = FR.rollouts(db).get(key) or None
    val = M.KV.value[path].as_string(); people = {"on": 0, "off": 0}
    for v, n in db.execute(select(val, func.count()).where(M.KV.ns == USER_NS, val.in_(("true", "false"))).group_by(val)): people["on" if v == "true" else "off"] = n
    now = M.now_ms(); lists: dict = {}
    for subj, model, n in db.execute(select(G.subject, G.model, func.count()).where(G.feature == key, G.revoked_at.is_(None), G.start_at <= now, or_(G.end_at.is_(None), G.end_at > now)).group_by(G.subject, G.model)):
        lists.setdefault(subj, {})[model] = n
    out = {"key": key, "name": about(key)["name"], "everyone": at(cfg) is True, "rule": shown(_doc(db)[1].get(key)), "layers": lys,
           "location": {"text": LR._text(loc), "rule": loc} if loc else None, "hold": FR.holds(db).get(key),
           "rollout": {k: roll.get(k) for k in ("state", "pct", "states", "cities", "exclude") if k in roll} if isinstance(roll, dict) else None,
           "people": people, "lists": lists}
    if "users.read" in user_perms(db, a) and (people["on"] or people["off"]):
        ids_ = {yes: [k for (k,) in db.execute(select(M.KV.key).where(M.KV.ns == USER_NS, val == yes).order_by(M.KV.key).limit(30))] for yes in ("true", "false")}
        hs = dict(db.execute(select(M.User.id, M.User.handle).where(M.User.id.in_(ids_["true"] + ids_["false"]))).all())
        out["names"] = {("on" if yes == "true" else "off"): [hs.get(i, i) for i in got] for yes, got in ids_.items()}
        audit(db, a.handle, "feature.who", key); db.commit()
    return out
# M22 (register): several photos/videos sent as one album (a grid in the chat). OFF until approved.
BASE["features"].setdefault("chatAlbums", False); META.setdefault("chatAlbums", ("hush", "vibeloop2", "normal", ["chatMultiSend"]))
# L304 (register): regional calendar, the admin festival themes coming up in the picked state. OFF until approved.
BASE["features"].setdefault("regionalCalendar", False); META.setdefault("regionalCalendar", ("glow", "vibeloop2", "normal", ["festivalFlow"]))
# L1621 (register): regional conversation modes, Saathi talks in English, Hinglish, Tanglish or the language's own script. OFF.
BASE["features"].setdefault("regionalTalkModes", False); META.setdefault("regionalTalkModes", ("core", "vibeloop2", "normal", ["saathiClaude"]))
# R172/R183 (owner OK 12 Dec: expo-contacts): pick numbers from the phone's contacts on Find by number, only on tap. OFF.
BASE["features"].setdefault("contactsPicker", False); META.setdefault("contactsPicker", ("core", "vibeloop2", "normal", ["contactMatch"]))
BASE["features"].setdefault("contactsPickAll", False); META.setdefault("contactsPickAll", ("core", "vibeloop4", "normal", ["contactsPicker"]))      # owner 16 Dec: "Select all" in the contact list
USER_OFF |= {"comparePosts", "soundsNearMe", "adsHiddenList"}
USER_OFF |= {"contactsPicker"}      # each person may put it away for themselves
# Owner OK 12 Dec (expo-media-library): copy one's own post to the phone gallery after upload, when the person turns it on. OFF.
BASE["features"].setdefault("autoSaveOwnPosts", False); META.setdefault("autoSaveOwnPosts", ("glow", "vibeloop2", "normal", ["mediaDownloads"]))
# Owner 12 Dec (#35): per state. OFF = all India. place_rules.py
BASE["features"].setdefault("placeLanguages", False); META.setdefault("placeLanguages", ("core", "vibeloop2", "normal", []))
BASE["features"].setdefault("placePayouts", False); META.setdefault("placePayouts", ("money", "vibeloop2", "high", ["earn"]))
# Owner decision 14 (12 Dec, expo-battery): low-battery mode, at limits.lowBatteryPct or the phone's power saver: no video autoplay, motion still. OFF.
BASE["features"].setdefault("lowBatteryMode", False); META.setdefault("lowBatteryMode", ("core", "vibeloop7", "normal", []))
# Owner decision 13 (12 Dec, expo-speech-recognition): voice-note transcript made on the phone, on-device only; server transcript as fallback. OFF.
BASE["features"].setdefault("phoneTranscripts", False); META.setdefault("phoneTranscripts", ("hush", "vibeloop7", "normal", []))
# Owner decision 12 (12 Dec, @livekit/track-processors): blur or replace the background on video calls (web group calls for now). OFF.
BASE["features"].setdefault("callBackground", False); META.setdefault("callBackground", ("hush", "vibeloop7", "normal", []))
# Owner decision 11 (12 Dec, expo-gl): beauty looks on photos (smooth skin, portrait blur, face light), baked on the phone. OFF.
BASE["features"].setdefault("beautyFilters", False); META.setdefault("beautyFilters", ("glow", "vibeloop7", "normal", []))
# Owner 15 Dec: three round message-status styles (our own). Master + one switch per style, all OFF; each person picks (Hush prefs "marks").
for _k in ("msgMarks", "msgMarksRings", "msgMarksFace", "msgMarksWords", "msgMarksLoop"):
    BASE["features"].setdefault(_k, False); META.setdefault(_k, ("hush", "vibeloop2", "normal", ["msgMarks"] if _k != "msgMarks" else []))
# Owner 15 Dec: tap the reactions under a message to see who reacted with what. OFF.
BASE["features"].setdefault("chatWhoReacted", False); META.setdefault("chatWhoReacted", ("hush", "vibeloop2", "normal", []))
# Owner 15 Dec ("go your recommend"): photos and videos I send sit on a calm dark card, not the purple text colour. OFF.
BASE["features"].setdefault("chatMediaCard", False); META.setdefault("chatMediaCard", ("hush", "vibeloop2", "normal", []))
# 26 Dec UX gaps (owner: build all 62, smoother everywhere), app parts only; all OFF. The server's own routes are unchanged by them.
BASE["features"].setdefault("actingAsChip", False); META.setdefault("actingAsChip", ("both", "vibeloop8", "normal", []))      # gap 9: who you are acting as, on the main top bars and the composer
BASE["features"].setdefault("avatarFallback", False); META.setdefault("avatarFallback", ("both", "vibeloop8", "normal", []))      # gap 15: a profile picture that fails to load shows the first letter
BASE["features"].setdefault("formResume", False); META.setdefault("formResume", ("core", "vibeloop8", "normal", []))      # gap 16: store and business set-up keep what was typed on the phone
BASE["features"].setdefault("publishFinalCheck", False); META.setdefault("publishFinalCheck", ("glow", "vibeloop8", "normal", []))      # gap 17: one last look before a post goes out
