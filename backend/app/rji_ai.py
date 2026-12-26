"""RAJI (owner GO 12 Dec 2026): the assistant inside LoopVib. This file is the core: switches, the entitlement engine, the person's own
controls, the ten-check gate every RAJI route passes, usage counting and the Super Admin desk. Chat lives in rji_chat, plans and the
separate RAJI subscription in rji_plans, models in rji_models. Preview the owner approved: VIBELOOP-DOCUMENTATION/SCREENSHOTS/RJI-AI/.

Switches (features.*, all OFF until the owner turns them on; the registry test keeps a row for each):
  rji (master; off = hidden everywhere, every job refused) and one per engine: rjiChat rjiVoice rjiAutomation rjiSocial rjiMessaging
  rjiPhone rjiAds rjiVideo rjiScheduling rjiIntegrations rjiMemory rjiLearning rjiExternalModels rjiStudio rjiSupport (all depend on rji).
Order of checks in gate() (spec section 20), the first "no" wins:
  1 signed in · 2 not suspended for RAJI · 3 tier entitlement (rji_plans.tier_of: admin override > paid RAJI plan > bundled in the
  LoopVib plan > Free) · 4 the person's own switch for the feature (and "pause all" for anything that acts) · 5 the admin switch of
  the engine and the master · 6 connection (the caller checks its own integration) · 7 usage limit of the day · 8 policy (AI stop,
  the person's AI switch) · 9 risk: high always needs a fresh confirm · 10 the caller validates its input.
Nothing here trains on anything. Admin controls can only take away; they never turn a private switch on for a person.
  GET  /rji/status                      what is on for me, my tier, today's usage, the catalogue with my values
  GET/PUT /rji/settings                 my switches, approval mode, language, voice, model
  POST /rji/pause {on}                  pause all automations (nothing that acts runs)
  POST /rji/stop                        stop everything of mine now (pause + every engine switch off)
  GET  /rji/activity                    what RAJI did for me (audit rows)
  GET  /rji/export                      my RAJI data
  GET  /admin/rji/overview              counts
  GET/PUT /admin/rji/entitlements       feature × tier values (config perm, audited)
  GET/PUT /admin/rji/users/{uid}        tier override, limits, per-feature off, suspend (config perm, audited)"""
import datetime as dt
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE, resolve
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["rji-ai"])
NAME = "RAJI"
ENGINES = {"rjiShield": "RAJI Shield (scam and safety checks)", "rjiChat": "RAJI chat", "rjiVoice": "Voice assistant", "rjiAutomation": "Automation engine", "rjiSocial": "Social media automation",
           "rjiMessaging": "Messaging automation", "rjiPhone": "Phone assistant", "rjiAds": "Advertising assistant", "rjiVideo": "Video assistance",
           "rjiScheduling": "Scheduling", "rjiIntegrations": "External integrations", "rjiMemory": "AI memory", "rjiLearning": "AI learning",
           "rjiExternalModels": "External AI models", "rjiStudio": "Avatar video and voice studio", "rjiSupport": "AI support desk"}
BASE["features"].setdefault("rji", False); META["rji"] = ("core", "vibeloop-rji", "normal", [])
for _k in ENGINES: BASE["features"].setdefault(_k, False); META[_k] = ("core", "vibeloop-rji", "normal", ["rji"])

TIERS = ("free", "plus", "pro", "business", "enterprise")
RISK = ("low", "medium", "high")
# The catalogue: id → (name, engine switch, risk, value per tier). A value is "off", "basic", "advanced", or a number = uses a day.
# The Free column's core: an admin may lower a number but not turn a LOCKED_FREE feature off (the whole Free plan is priced or switched off on the plans page).
CATALOGUE: dict[str, tuple[str, str, str, tuple]] = {
    "chat":          ("AI chat",                      "rjiChat",        "low",    (100, 500, 2000, 10000, 100000)),
    "voice":         ("Voice assistant",              "rjiVoice",       "low",    ("basic", "advanced", "advanced", "advanced", "advanced")),
    "memory":        ("AI memory items",              "rjiMemory",      "low",    (50, 500, 5000, 50000, 500000)),
    "documents":     ("Document understanding",       "rjiChat",        "low",    (3, 30, 200, 1000, 10000)),
    "autoReply":     ("Automatic replies",            "rjiMessaging",   "medium", ("basic", "advanced", "advanced", "advanced", "advanced")),
    "autoSend":      ("Replies sent without asking",  "rjiMessaging",   "medium", ("advanced", "advanced", "advanced", "advanced", "advanced")),   # the ADMIN's limit per plan: off = drafts only · basic = only in chats the person picked · advanced = wherever the person's own mode allows
    "autoPost":      ("Automatic posting",            "rjiSocial",      "medium", ("basic", "advanced", "advanced", "advanced", "advanced")),
    "comments":      ("Comment replies",              "rjiSocial",      "medium", ("basic", "advanced", "advanced", "advanced", "advanced")),
    "automations":   ("Automation rules",             "rjiAutomation",  "medium", (3, 15, 50, 200, 2000)),
    "scheduling":    ("Scheduled items",              "rjiScheduling",  "medium", (5, 30, 200, 1000, 10000)),
    "video":         ("Video assistance",             "rjiVideo",       "low",    ("basic", "advanced", "advanced", "advanced", "advanced")),
    "avatarVideo":   ("Avatar video clips",           "rjiStudio",      "low",    (2, 10, 40, 200, 2000)),
    "voiceClone":    ("Own voice clone",              "rjiStudio",      "low",    ("off", "basic", "advanced", "advanced", "advanced")),
    "ads":           ("Advertising assistant",        "rjiAds",         "medium", ("basic", "advanced", "advanced", "advanced", "advanced")),
    "adSpend":       ("Change ad spend",              "rjiAds",         "high",   ("off", "off", "basic", "advanced", "advanced")),
    "integrations":  ("Connected accounts",           "rjiIntegrations","medium", (2, 4, 8, 25, 250)),
    "phone":         ("Phone actions (alarm, open app, call, message, UPI link)", "rjiPhone", "medium", ("basic", "basic", "advanced", "advanced", "advanced")),
    "autoAnswer":    ("Auto call accept",             "rjiPhone",       "medium", ("off", "off", "basic", "advanced", "advanced")),
    "support":       ("Help and support by RAJI",   "rjiSupport",     "low",    ("basic", "advanced", "advanced", "advanced", "advanced")),
    "team":          ("Team seats",                   "rjiAutomation",  "medium", (0, 0, 0, 5, 500)),
    "externalModels":("Advanced cloud model",         "rjiExternalModels","low",  ("off", "basic", "advanced", "advanced", "advanced")),
    "payments":      ("Payments through RAJI",      "rjiAutomation",  "high",   ("off", "off", "off", "basic", "advanced")),
    "shield":        ("RAJI Shield scam and safety check", "rjiShield",   "low",    ("basic", "advanced", "advanced", "advanced", "advanced")),
}
LOCKED_FREE = ("chat", "voice", "memory", "automations", "scheduling", "support", "shield")   # the Free plan's core: never "off" on Free
USER_SWITCHES = ("chat", "voice", "microphone", "voiceReplies", "autoReply", "autoComments", "autoPost", "scheduling", "video", "messaging",
                 "email", "sms", "phone", "calls", "memory", "notifications", "ads", "social", "externalApps", "background",
                 "avatarVideo", "voiceClone", "autoAnswer", "support", "shield", "accountChecks", "web", "pictures", "sites")
# what each user switch guards, by catalogue id
GUARD = {"chat": ("chat", "documents"), "voice": ("voice",), "autoReply": ("autoReply",), "autoComments": ("comments",), "autoPost": ("autoPost",),
         "scheduling": ("scheduling",), "video": ("video",), "messaging": ("autoReply",), "phone": ("phone",), "calls": ("autoAnswer",),
         "memory": ("memory",), "ads": ("ads", "adSpend"), "social": ("autoPost", "comments"), "background": ("automations",),
         "avatarVideo": ("avatarVideo",), "voiceClone": ("voiceClone",), "autoAnswer": ("autoAnswer",), "support": ("support",), "shield": ("shield",)}
ACTS = ("medium", "high")           # risks that "pause all" stops
DEFAULT_SETTINGS = {"switches": {k: (k in ("chat", "voice", "voiceReplies", "scheduling", "memory", "notifications", "support", "video", "shield", "accountChecks", "web", "pictures", "externalApps", "sms")) for k in USER_SWITCHES},      # externalApps and sms count only while "phone" is on, and that is off
                    "approval": "approve", "paused": False, "lang": "en-IN", "voice": "", "model": "auto", "awayText": "",
                    "autoDetect": True, "saveVoiceTranscripts": False, "speechRate": 1.0, "elderMode": False, "wakeWord": False, "callVoice": False, "voice247": False, "memoryDays": 0}      # R192 voice: the other side's language may override lang per conversation; voice turns are kept only with consent
NS = "rji"


# ---------------------------------------------------------------- stored documents
def entitlements(db: Session) -> dict:
    """{featureId: {tier: value}}: the catalogue's defaults under the admin's changes."""
    r = db.get(M.KV, (NS, "entitlements")); over = (r.value if r else None) or {}
    out = {}
    for fid, (_n, _sw, _risk, vals) in CATALOGUE.items():
        d = dict(zip(TIERS, vals)); d.update({t: v for t, v in (over.get(fid) or {}).items() if t in TIERS})
        if fid in LOCKED_FREE and d["free"] == "off": d["free"] = dict(zip(TIERS, vals))["free"]
        out[fid] = d
    from .paid_ai import on as paid_on
    if not paid_on(db): out["externalModels"] = {t: "off" for t in TIERS}      # not offered in any plan while the paid-AI lock is off
    return out

def user_admin(db: Session, uid: str) -> dict:
    """The admin's row for one person: {tier, until, limits: {fid: n}, off: [fid], suspended, note}."""
    r = db.get(M.KV, (NS, f"admin:{uid}")); return dict((r.value if r else None) or {})

def web_for(db: Session, u: M.User | None, features: dict) -> dict:
    """RAJI on the web app: the admin's switch (rajiWeb, OFF) and the person's own. The phone app does not read this."""
    admin = features.get("rji") is True and features.get("rajiWeb") is True
    return {"admin": admin, "mine": bool(admin and (u is None or settings_of(db, u)["switches"]["web"]))}

def settings_of(db: Session, u: M.User) -> dict:
    r = db.get(M.KV, (NS, f"settings:{u.id}")); v = (r.value if r else None) or {}
    out = {**DEFAULT_SETTINGS, **{k: v[k] for k in v if k in DEFAULT_SETTINGS}}
    out["switches"] = {**DEFAULT_SETTINGS["switches"], **{k: bool(x) for k, x in (v.get("switches") or {}).items() if k in USER_SWITCHES}}
    return out

def _day() -> str: return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")

BASE["features"].setdefault("rajiInviteBonus", False); META["rajiInviteBonus"] = ("core", "vibeloop10", "normal", ["rji", "inviteAttribution"])

def usage(db: Session, uid: str) -> dict:
    r = db.get(M.KV, (NS, f"use:{uid}:{_day()}")); return dict((r.value if r else None) or {})

def count_use(db: Session, uid: str, fid: str, n: int = 1) -> int:
    row = kv_lock(db, NS, f"use:{uid}:{_day()}", {}); v = dict(row.value or {}); v[fid] = int(v.get(fid) or 0) + n; row.value = v; db.flush(); return v[fid]


# ---------------------------------------------------------------- the gate
class Denied(HTTPException): pass

def value_for(db: Session, u: M.User, fid: str) -> tuple[str, object]:
    """(tier, the value this person has for the feature): entitlement of the tier, then the admin's per-person limit or off.
    A number set for this person wins, also where the plan has a word (no number a day); what the plan has "off" stays off."""
    from .rji_plans import tier_of
    tier = tier_of(db, u); v = entitlements(db)[fid][tier]; a = user_admin(db, u.id)
    if fid in (a.get("off") or []): v = "off"
    elif v != "off" and isinstance((a.get("limits") or {}).get(fid), int): return tier, a["limits"][fid]      # exactly this many: no bonus on top
    if isinstance(v, int) and not isinstance(v, bool) and v > 0: v += invite_bonus(db, u)
    return tier, v


def invite_bonus(db: Session, u: M.User) -> int:
    """RAJI allowance for bringing friends (owner via vibeloop4, 21 Dec; features.rajiInviteBonus OFF). Extra uses a day for each real
    friend counted by the existing invite system (invite_links.real_friends: verified, active, other phones, monthly cap). Amounts are
    admin settings: limits.rajiBonusPerFriend (default 2) and limits.rajiBonusMost (default 10). Never money."""
    from .realtime import feature
    if feature(db, u, "rajiInviteBonus") is not True: return 0
    from .invite_links import _limit, real_friends
    return min(real_friends(db, u.id) * _limit(db, "rajiBonusPerFriend", 2), _limit(db, "rajiBonusMost", 10))

def on_for(db: Session, u: M.User | None) -> bool:
    """The master switch, resolved for this person (layers, holds, rollouts)."""
    from .realtime import feature
    return feature(db, u, "rji") is True and not emergency(db)

KILL = "rji"      # KV kill:rji, RAJI's own emergency stop (off for everyone now); the generic stops stay as they are
def emergency(db: Session) -> bool:
    """RAJI off for everyone now. No row = running; a row that is not {"on": false} or cannot be read = stopped."""
    try:
        from .v2common import stop_row
        return stop_row(db, KILL)
    except Exception: db.rollback(); return True

def _plans_shown(db: Session, u: M.User) -> bool:
    """RAJI's plans are named only to a person for whom paying for them is switched on (REST_23 Z2)."""
    from .raji_paywords import shown
    return shown(db, u, "rji")

def gate(db: Session, u: M.User, fid: str, *, risk: str | None = None, confirm: bool = False, count: bool = True, switches: bool = True) -> dict:
    """Every RAJI action passes here first. Returns {tier, value, risk}; raises with one plain sentence otherwise."""
    if fid not in CATALOGUE: raise HTTPException(500, f"unknown RAJI feature {fid}")
    name, engine, base_risk, _ = CATALOGUE[fid]; risk = risk or base_risk
    from .realtime import feature
    if not on_for(db, u) or feature(db, u, engine) is not True: raise HTTPException(404, "Not available")                       # 5 admin
    from .ai_stop import refuse, refuse_own, switch_off
    refuse_own(u); refuse(db)                                                                                                        # 8 policy
    a = user_admin(db, u.id)
    if a.get("suspended"): raise HTTPException(403, f"{NAME} is suspended for this account")                                       # 2
    s = settings_of(db, u)
    off = [sw for sw, ids in GUARD.items() if fid in ids and not s["switches"].get(sw, True)] if switches else []      # switches=False: editing one's own rules and lists is allowed with the switch off; acting is not
    if off: every = ",".join(off); raise switch_off(every, f"{name} is off in your {NAME} settings")                                               # 4 own switch (every one that stops it, so one yes is enough)
    if switches and risk in ACTS and s["paused"]: raise HTTPException(403, f"Your {NAME} automations are paused. Start them again in {NAME} settings.")                  # 4 pause all (reads with switches=False still answer)
    tier, v = value_for(db, u, fid)                                                                                                 # 3 tier
    if tier == "free":
        from .rji_plans import free_open
        if not free_open(db, u): raise HTTPException(402, f"Choose an {NAME} plan to use {name}." if _plans_shown(db, u) else f"{name} isn't open right now.")       # the admin priced Free or switched it off
    if v == "off": raise HTTPException(403, (f"{name} is not in your {NAME} plan" if _plans_shown(db, u) else f"{name} isn't open right now.") if fid not in (a.get("off") or []) else f"{name} is off for this account")
    if isinstance(v, int):                                                                                                          # 7 limit
        used = int(usage(db, u.id).get(fid) or 0)
        if used + (1 if count else 0) > v: raise HTTPException(429, f"Today's limit for {name} is {v}. It resets at midnight.")
        if count: count_use(db, u.id, fid)
    from .rji_limits import take; take(db, u, fid, tier, name, count)      # the month's limit (OFF: nothing)
    if risk == "high" and not confirm: raise HTTPException(409, f"{name} needs your confirmation")                                  # 9 risk
    if risk in ACTS: audit(db, u.handle, "rji.act", f"{fid} risk={risk} tier={tier}")
    return {"tier": tier, "value": v, "risk": risk, "approval": s["approval"]}


# ---------------------------------------------------------------- the person
def _off_status():
    return {"on": False, "name": NAME, "message": f"{NAME} is not available right now"}

@router.get("/rji/status")
def status(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not on_for(db, u): return _off_status()
    from .ai_stop import own_off, stopped
    from .realtime import feature
    from .rji_plans import tier_of, sub_json
    tier = tier_of(db, u); a = user_admin(db, u.id); use = usage(db, u.id)
    feats = {fid: {"name": c[0], "risk": c[2], "value": value_for(db, u, fid)[1], "used": int(use.get(fid) or 0), "engineOn": feature(db, u, c[1]) is True}
             for fid, c in CATALOGUE.items()}
    return {"on": True, "name": NAME, "tier": tier, "plan": sub_json(db, u), "stopped": stopped(db), "ownAiOff": own_off(u), "suspended": bool(a.get("suspended")),
            "engines": {k: feature(db, u, k) is True for k in ENGINES}, "left": __import__("app.rji_limits", fromlist=["x"]).left(db, u, tier), "features": feats, "settings": settings_of(db, u)}

class SettingsIn(BaseModel):
    switches: dict[str, bool] | None = None
    approval: Literal["suggest", "approve", "chat", "auto"] | None = None      # chat: by itself only in the 1:1 chats I picked (rji_auto autochat)
    lang: str | None = Field(default=None, max_length=10); voice: str | None = Field(default=None, max_length=40); model: str | None = Field(default=None, max_length=40)
    autoDetect: bool | None = None; saveVoiceTranscripts: bool | None = None; speechRate: float | None = Field(default=None, ge=0.5, le=2.0)
    callVoice: bool | None = None      # owner 13 Dec: let RAJI speak inside my live calls; the person's own opt-in, OFF by default (needs features.rjiCallVoice)
    memoryDays: Literal[0, 30, 90, 365] | None = None      # how long RAJI remembers: 0 = until I delete it
    voice247: bool | None = None       # owner 15 Dec: RAJI voice 24/7 (background listening); own opt-in, OFF by default (needs features.rjiVoice247)
    wakeWord: bool | None = None       # audit row 13: "Hello RAJI" listening on this phone; the person's own opt-in, OFF by default (needs features.rjiWakeWord)
    elderMode: bool | None = None      # preview #6: bigger text + slower voice + double-confirm (the app reads this; RAJI also slows the spoken voice)
    awayText: str | None = Field(default=None, max_length=300)      # what RAJI says for a missed call (autoAnswer); empty = the default in the caller's language

@router.get("/rji/settings")
def get_settings(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not on_for(db, u): raise HTTPException(404, "Not available")
    return settings_of(db, u)

@router.put("/rji/settings")
def put_settings(b: SettingsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A person may switch anything of theirs off or on; nothing an admin took away comes back from here (the gate asks the admin after)."""
    if not on_for(db, u): raise HTTPException(404, "Not available")
    row = kv_lock(db, NS, f"settings:{u.id}", {}); v = {**DEFAULT_SETTINGS, **dict(row.value or {})}
    if b.switches is not None:
        bad = [k for k in b.switches if k not in USER_SWITCHES]
        if bad: raise HTTPException(422, f"unknown switch {bad[0]}")
        v["switches"] = {**(v.get("switches") or {}), **b.switches}
    for k in ("approval", "lang", "voice", "model", "autoDetect", "saveVoiceTranscripts", "speechRate", "awayText", "elderMode", "wakeWord", "callVoice", "voice247", "memoryDays"):
        if getattr(b, k) is not None: v[k] = getattr(b, k)
    row.value = v; audit(db, u.handle, "rji.settings", ",".join(sorted(b.switches or {})) or "prefs"); db.commit()
    return settings_of(db, u)

class PauseIn(BaseModel): on: bool

@router.post("/rji/pause")
def pause(b: PauseIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not on_for(db, u): raise HTTPException(404, "Not available")
    row = kv_lock(db, NS, f"settings:{u.id}", {}); row.value = {**dict(row.value or {}), "paused": b.on}
    from .rji_auto import pause_all; held = pause_all(db, u.id, b.on)      # waiting tasks are held, and come back when the pause ends
    audit(db, u.handle, "rji.pause", "on" if b.on else "off"); db.commit(); return {"paused": b.on, "tasksHeld": held}

@router.post("/rji/stop")
def stop_all(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """STOP ALL: pause, every switch that acts goes off, queued automations of mine are cancelled. Chat stays, so the person can still ask what happened."""
    if not on_for(db, u): raise HTTPException(404, "Not available")
    row = kv_lock(db, NS, f"settings:{u.id}", {}); v = {**DEFAULT_SETTINGS, **dict(row.value or {})}
    v["paused"] = True; v["switches"] = {**(v.get("switches") or {}), **{k: False for k in USER_SWITCHES if k not in ("chat", "support", "notifications", "shield", "web")}}
    row.value = v
    n = 0
    try:
        from .rji_auto import pause_all; n = pause_all(db, u.id, True)      # every waiting task is held
        import copy
        irow = kv_lock(db, NS, f"inbox:{u.id}", {"items": []}); items = copy.deepcopy(list((irow.value or {}).get("items") or []))
        for x in items:
            if x.get("status") == "waiting": x["status"] = "dropped"; n += 1
        irow.value = {"items": items}
    except Exception: n = 0
    audit(db, u.handle, "rji.stop_all", f"cancelled={n}"); db.commit()
    return {"stopped": True, "paused": True, "cancelled": n}

@router.get("/rji/activity")
def activity(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not on_for(db, u): raise HTTPException(404, "Not available")
    rows = db.scalars(select(M.Audit).where(M.Audit.actor == u.handle, M.Audit.action.like("rji.%")).order_by(M.Audit.at.desc()).limit(100)).all()
    return {"items": [{"at": r.at, "action": r.action, "detail": r.detail} for r in rows], "usageToday": usage(db, u.id)}

@router.get("/rji/export")
def export(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not on_for(db, u): raise HTTPException(404, "Not available")
    from .rji_chat import export_of
    audit(db, u.handle, "rji.export", "")
    return {"settings": settings_of(db, u), "usageToday": usage(db, u.id), **export_of(db, u)}


# ---------------------------------------------------------------- the Super Admin
STAFF = perm("config")

@router.get("/admin/rji/overview")
def overview(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from .ai_stop import stopped
    from .rji_plans import RjiSub, plans
    now = M.now_ms()
    by_tier = {t: 0 for t in TIERS}
    for tier, n in db.execute(select(RjiSub.tier, func.count()).where(RjiSub.status == "active", RjiSub.ends_at > now).group_by(RjiSub.tier)): by_tier[tier] = n
    settled = db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == NS, M.KV.key.like("settings:%"))) or 0
    today = db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like(f"use:%:{_day()}"))).all()
    reqs = sum(int(x) for r in today for x in (r.value or {}).values() if isinstance(x, int))
    acts = db.scalar(select(func.count()).select_from(M.Audit).where(M.Audit.action == "rji.act", M.Audit.at > now - 86_400_000)) or 0
    live = resolve(db)["features"]      # what the switches say now, not the built-in defaults
    return {"on": live.get("rji") is True, "stopped": stopped(db), "emergency": emergency_json(db), "engines": {k: live.get(k) is True for k in ENGINES},
            "parts": {k: live.get(k) is True for k, m in __import__("app.feature_registry", fromlist=["x"]).META.items() if m[0] == "rji"},
            "people": {"withSettings": settled, "activeToday": len(today), "paidByTier": by_tier}, "requestsToday": reqs, "actionsToday": acts, "plans": plans(db)}

def emergency_json(db: Session) -> dict:
    r = db.get(M.KV, ("kill", KILL)); v = (r.value if r else None) or {}
    return {"on": emergency(db), "reason": v.get("reason", ""), "by": v.get("by", ""), "at": v.get("at")}

class EmergencyIn(BaseModel):
    on: bool; reason: str = Field(min_length=5, max_length=300)

@router.post("/admin/rji/emergency")
def set_emergency(b: EmergencyIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """RAJI off for everyone now (one person, at once) or back on (owner, or two people: owner decision 50, as every stop). Reason required, audited."""
    if not b.on:
        from . import makerchecker as MC
        if (g := MC.stop_off(db, a, "kill.off", {"key": KILL}, f"take the RAJI emergency stop off: {b.reason.strip()}")): return g
    row = kv_lock(db, "kill", KILL, {}); row.value = {"on": b.on, "reason": b.reason.strip(), "by": a.handle, "at": M.now_ms()}
    audit(db, a.handle, "rji.emergency", f"{'on' if b.on else 'off'}: {b.reason.strip()}"); db.commit(); return emergency_json(db)

@router.get("/admin/rji/entitlements")
def get_entitlements(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return {"tiers": TIERS, "catalogue": {fid: {"name": c[0], "engine": c[1], "risk": c[2], "lockedFree": fid in LOCKED_FREE} for fid, c in CATALOGUE.items()}, "values": entitlements(db)}

@router.put("/admin/rji/entitlements")
def put_entitlements(b: dict[str, dict[str, object]], a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """{featureId: {tier: value}}. A value: "off" | "basic" | "advanced" | a whole number of uses a day. The Free core cannot be turned off."""
    for fid, tv in b.items():
        if fid not in CATALOGUE: raise HTTPException(422, f"unknown feature {fid}")
        for t, v in tv.items():
            if t not in TIERS or not (v in ("off", "basic", "advanced") or (isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 10_000_000)): raise HTTPException(422, f"bad value for {fid}.{t}")
            if fid in LOCKED_FREE and t == "free" and v == "off": raise HTTPException(409, f"{CATALOGUE[fid][0]} is part of the Free plan's core and stays on for Free")
    row = kv_lock(db, NS, "entitlements", {}); cur = dict(row.value or {})
    for fid, tv in b.items(): cur[fid] = {**(cur.get(fid) or {}), **tv}
    row.value = cur; audit(db, a.handle, "rji.entitlements", ",".join(sorted(b))); db.commit()
    return entitlements(db)

class UserAdminIn(BaseModel):
    tier: Literal["free", "plus", "pro", "business", "enterprise"] | None = None
    until: int | None = Field(default=None, ge=0)          # ms; a temporary grant ends then (None with tier = until changed)
    limits: dict[str, int] | None = None
    off: list[str] | None = None
    suspended: bool | None = None
    note: str | None = Field(default=None, max_length=200)
    clearTier: bool = False

@router.get("/admin/rji/users/{uid}")
def get_user(uid: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    u = db.get(M.User, uid)
    if not u: raise HTTPException(404, "No such user")
    from .rji_plans import tier_of, sub_json
    audit(db, a.handle, "rji.user.view", uid); db.commit()
    return {"user": {"id": u.id, "handle": u.handle}, "tier": tier_of(db, u), "plan": sub_json(db, u), "admin": user_admin(db, uid), "settings": settings_of(db, u), "usageToday": usage(db, uid)}

@router.put("/admin/rji/users/{uid}")
def put_user(uid: str, b: UserAdminIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if not db.get(M.User, uid): raise HTTPException(404, "No such user")
    bad = [k for k in (b.limits or {}) if k not in CATALOGUE] + [k for k in (b.off or []) if k not in CATALOGUE]
    if bad: raise HTTPException(422, f"unknown feature {bad[0]}")
    if any(k in LOCKED_FREE for k in (b.off or [])): raise HTTPException(409, "The Free plan's core cannot be taken from one person; suspend the account instead")
    row = kv_lock(db, NS, f"admin:{uid}", {}); v = dict(row.value or {})
    if b.clearTier: v.pop("tier", None); v.pop("until", None)
    if b.tier is not None: v["tier"] = b.tier; v["until"] = b.until
    if b.limits is not None: v["limits"] = {k: int(x) for k, x in b.limits.items()}
    if b.off is not None: v["off"] = sorted(set(b.off))
    if b.suspended is not None: v["suspended"] = b.suspended
    if b.note is not None: v["note"] = b.note
    row.value = v; audit(db, a.handle, "rji.user.set", f"{uid} {b.model_dump(exclude_none=True)}"[:200]); db.commit()
    return user_admin(db, uid)
