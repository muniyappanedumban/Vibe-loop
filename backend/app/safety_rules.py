"""R132 safety rules, alerts and actions (prototype screens 59-63). features.safetyRules (OFF) gates all of it.

Screen 59: some content is never allowed in any app (LOCKED below). No setting can turn those rules off. The admin can only make the action on a
match stricter: block → block_alert → block_urgent → block_suspend. Config: BASE["contentRules"]["rules"] ("safety.*" are user_app settings)[category][app] = action.
Screen 60: the person is told plainly ("This can't be posted", "warning n of 3") and can appeal through Speak Up (IT Rules 2021). How the checks
work is never said.
Screens 61/62: each match is an alert (KV ns "safety_alert"). Staff see a blurred summary. Opening the content needs a reason and is audited. Actions are
warn, suspend and block (block = suspended with no appeal window), sent to the person with a reason.
Screen 63: honest limit. With end-to-end encryption the server can't read private chats and calls; safety there is on-phone checks plus reports.
Detection is pluggable: DETECTORS is a list of functions (text, media_ids) → category | None. No model is shipped (downloads need the owner's yes),
so in production nothing matches until one is registered; tests register a fake one."""
import secrets
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .kvutil import kv_ms
from .db import get_db
from .perms import perm
from .security import audit

router = APIRouter(tags=["safety"])
MOD = perm("moderation")
APPS = ("glow", "hush", "flicks", "blinks", "drift")
ACTIONS = ("block", "block_alert", "block_urgent", "block_suspend")       # in order of strictness
LOCKED = {"adult_sexual": "block_alert", "csam": "block_suspend", "terrorism": "block_urgent", "illegal_goods": "block_alert",
          "gambling": "block_alert", "hate_threats": "block_alert"}
WORDS = {"adult_sexual": "adult content", "csam": "child safety", "terrorism": "violent extremism", "illegal_goods": "illegal goods",
         "gambling": "gambling", "hate_threats": "hate and threats"}
DEFAULT = {"rules": {c: {a: act for a in APPS} for c, act in LOCKED.items()}, "warningsBeforeSuspend": 3, "newAccountDays": 0}
DETECTORS: list = []                    # (text, media_ids) -> category | None; registered by a model once the owner allows the download
NS_ALERT, NS_WARN = "safety_alert", "safety_warn"


def validate(override: dict) -> str | None:
    """A layer may only make an action stricter; a locked rule can never be removed, loosened or switched off. newAccountDays is extra on top: the narrower layer's number counts, also 0."""
    s = override.get("contentRules")
    if s is None: return None
    if not isinstance(s, dict) or set(s) - set(DEFAULT): return "contentRules has rules, warningsBeforeSuspend and newAccountDays"
    w = s.get("warningsBeforeSuspend")
    if w is not None and (not isinstance(w, int) or isinstance(w, bool) or not 1 <= w <= 3): return "contentRules.warningsBeforeSuspend is 1, 2 or 3 (never looser than 3)"
    d = s.get("newAccountDays")
    if d is not None and (not isinstance(d, int) or isinstance(d, bool) or not 0 <= d <= 30): return "contentRules.newAccountDays is a whole number from 0 to 30"
    rules = s.get("rules", {})
    if not isinstance(rules, dict): return "contentRules.rules must be an object"
    for c, per in rules.items():
        if c not in LOCKED: return f"contentRules.rules: unknown rule {str(c)[:40]}"
        if not isinstance(per, dict) or set(per) - set(APPS): return f"contentRules.rules.{c}: apps are {', '.join(APPS)}"
        for a, act in per.items():
            if act not in ACTIONS: return f"contentRules.rules.{c}.{a}: one of {', '.join(ACTIONS)}"
            if ACTIONS.index(act) < ACTIONS.index(LOCKED[c]): return f"contentRules.rules.{c}.{a}: can only be stricter than {LOCKED[c]} (this rule is locked)"
    return None


def on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return feature(db, u, "safetyRules")


def _cfg(db: Session, u: M.User | None) -> dict:
    from .config_resolver import resolve
    s = (resolve(db, u).get("contentRules") or {})
    rules = {c: {a: max(((s.get("rules") or {}).get(c) or {}).get(a, LOCKED[c]), LOCKED[c], key=ACTIONS.index) for a in APPS} for c in LOCKED}
    return {"rules": rules, "warningsBeforeSuspend": min(int(s.get("warningsBeforeSuspend") or 3), 3), "newAccountDays": int(s.get("newAccountDays") or 0)}


def detect(text: str | None, media_ids: list | None = None) -> str | None:
    for d in DETECTORS:
        try:
            c = d(text or "", list(media_ids or []))
        except Exception: continue      # a broken detector never stops posting; it is just not asked
        if c in LOCKED: return c
    return None


def check(db: Session, u: M.User, app: str, text: str | None, media_ids: list | None = None, ref: str = "") -> None:
    """Called before content is saved. Raises 403 with the person's words when a rule matches; records a warning and an alert."""
    if not on(db, u) or app not in APPS: return
    c = detect(text, media_ids)
    if not c: return
    cfg = _cfg(db, u); act = cfg["rules"][c][app]; limit = cfg["warningsBeforeSuspend"]
    # vibeloop5 LOW-1: written in a session of its own, so nothing the calling route had pending is committed with it
    from .db import SessionLocal
    fresh = M.now_ms() - int(u.created_at or 0) < cfg["newAccountDays"] * 86_400_000      # screen 63: a new account's first match already asks a person
    uid = u.id; db.rollback()      # the request is refused anyway; a caller that already holds this person's row would wait for itself
    with SessionLocal() as s2:
        x = s2.get(M.User, uid, with_for_update=True)
        w = s2.get(M.KV, (NS_WARN, uid)); n = int(((w.value if w else None) or {}).get("n") or 0) + 1
        s2.merge(M.KV(ns=NS_WARN, key=uid, value={"n": n, "at": M.now_ms()}))
        # vibeloop5 LOW-2: an automated match suspends at once only for block_suspend rules (CSAM-type); reaching the warning limit raises an
        # urgent alert for a person to decide, unless the owner chooses otherwise later
        suspended = act == "block_suspend"
        if act != "block" or n >= limit or fresh: _alert(s2, x, app, c, ref, urgent=act in ("block_urgent", "block_suspend") or n >= limit or fresh)
        if suspended: _suspend(s2, x, f"safety rule: {c}")
        audit(s2, "system", "safety.block", f"{uid} {app} {c} {act} w{n}"); s2.commit()
    raise HTTPException(403, {"code": "blocked_content", "message": "This can't be posted", "rule": WORDS[c],
                              "warning": min(n, limit), "of": limit, "suspended": suspended, "appeal": "/speakup"})


def _alert(db: Session, u: M.User, app: str, category: str, ref: str, urgent: bool):
    aid = "sa_" + secrets.token_hex(6)
    db.add(M.KV(ns=NS_ALERT, key=aid, value={"id": aid, "at": M.now_ms(), "app": app, "type": category, "uid": u.id, "ref": ref[:80],
                                             "status": "open", "urgent": urgent}))


def _suspend(db: Session, u: M.User, why: str):
    from .routes_speakup import mark_suspended
    mark_suspended(db, u)
    u.suspended = True; u.token_version = (u.token_version or 0) + 1
    from .session_end import drop_tokens; drop_tokens(db, u.id)
    from .routes_orbit import end_for; end_for(db, u.id)
    audit(db, "system", "safety.suspend", f"{u.id} {why}")


# ---------------- staff ----------------
@router.get("/admin/safety/alerts")
def alerts(status: str = "open", a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    q = select(M.KV).where(M.KV.ns == NS_ALERT)
    if status != "all": q = q.where(M.KV.value["status"].as_string() == status)
    rows = [r.value for r in db.scalars(q.order_by(M.KV.value["urgent"].as_string().desc(), kv_ms("at").desc()).limit(200))]      # urgent first, newest first, before the limit
    return {"items": [{k: r.get(k) for k in ("id", "at", "app", "type", "uid", "status", "urgent")} | {"preview": "blurred"} for r in rows[:200]]}


@router.get("/admin/safety/summary")
def summary(a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    """R132 screen 61: the figures above the list. Counted at most every 30 seconds."""
    from .cache import cache
    from sqlalchemy import func
    n = lambda m, *w: db.scalar(select(func.count()).select_from(m).where(*w)) or 0  # noqa: E731
    midnight = (M.now_ms() + 19_800_000) // 86_400_000 * 86_400_000 - 19_800_000      # India time
    new = [M.KV.ns == NS_ALERT, M.KV.value["status"].as_string() == "open"]
    return cache.get_or_set("safety:totals", 30, lambda: {"urgent": n(M.KV, *new, M.KV.value["urgent"].as_string() == "true"), "open": n(M.KV, *new), "blockedToday": n(M.Audit, M.Audit.at >= midnight, M.Audit.action == "safety.block", M.Audit.actor == "system"),
            "appeals": n(M.Appeal, M.Appeal.status == "open")})

class ViewIn(BaseModel): reason: str = Field(min_length=10, max_length=300)

@router.post("/admin/safety/alerts/{aid}/view")
def view(aid: str, b: ViewIn, a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    """The full content needs a reason; every opening is audited."""
    r = db.get(M.KV, (NS_ALERT, aid[:40]))
    if not r: raise HTTPException(404, "Alert not found")
    audit(db, a.handle, "safety.alert_view", f"{aid} {b.reason.strip()[:200]}"); db.commit()
    return {**r.value}


class ActionIn(BaseModel):
    action: str = Field(pattern="^(warn|suspend|block|dismiss|quiet|unquiet)$"); reason: str = Field(min_length=5, max_length=300); alertId: str | None = Field(default=None, max_length=40)
    days: int | None = Field(default=None, ge=1, le=365)      # suspend: ends by itself (features.suspendDays) · quiet: how long, always needed (features.quietAccount)
    devices: bool = False                   # block only: their phones and browsers too (features.deviceBlock)

@router.post("/admin/safety/accounts/{uid}/action")
def act(uid: str, b: ActionIn, a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    from .perms import STAFF_ROLES
    u = db.get(M.User, uid)
    if not u: raise HTTPException(404, "Account not found")
    if u.id == a.id: raise HTTPException(403, "Somebody else has to act on your own account")
    if u.role in STAFF_ROLES and b.action != "dismiss": raise HTTPException(400, "Staff accounts are handled by the owner")
    from . import device_block as DB, suspend_days as SD
    until, devices = None, 0
    if b.devices:
        if b.action != "block": raise HTTPException(400, "Only a block can reach the devices")
        if not DB.on(db): raise HTTPException(403, "Blocking devices is off")
    if b.action in ("quiet", "unquiet"):
        if not SD.quiet_on(db): raise HTTPException(403, "Quiet for a time is off")
        if b.action == "quiet" and not b.days: raise HTTPException(400, "Say for how many days")
    if b.days and b.action != "quiet":
        if b.action != "suspend": raise HTTPException(400, "Only a suspension can end after some days")
        if not SD.on(db): raise HTTPException(403, "Suspensions with an end are off")
        db.refresh(u, with_for_update=True)
        if "suspendedAt" in (u.settings or {}): raise HTTPException(409, "This account is suspended already, without an end. Lift that first.")
    if b.action in ("quiet", "unquiet"): until = SD.quiet(db, u, b.days if b.action == "quiet" else None)
    elif b.action == "warn":
        w = db.get(M.KV, (NS_WARN, u.id), with_for_update=True); n = int(((w.value if w else None) or {}).get("n") or 0) + 1
        db.merge(M.KV(ns=NS_WARN, key=u.id, value={"n": n, "at": M.now_ms()}))
    elif b.action in ("suspend", "block"):
        away = SD.away_since(u) if b.days else None
        _suspend(db, u, b.reason)
        if b.days: until = SD.end_after(db, u, b.days, away)
        if b.action == "block": db.merge(M.KV(ns="safety_blocked", key=u.id, value={"at": M.now_ms(), "by": a.id}))   # a block has no appeal window
        if b.devices: devices = DB.block(db, u.id)
    if b.action != "dismiss":
        db.add(M.Notice(user_id=u.id, kind="system", title={"warn": "A warning on your account", "suspend": "Your account is suspended", "block": "Your account is blocked", "quiet": "You can read but not post for a time", "unquiet": "You can post again"}[b.action], body=b.reason + (f" It ends after {b.days} day{'s' if b.days > 1 else ''}." if b.days else "") + (" You can ask us to look at it again." if b.action == "quiet" else "")))
    if b.alertId and (r := db.get(M.KV, (NS_ALERT, b.alertId[:40]), with_for_update=True)): r.value = {**r.value, "status": "dismissed" if b.action == "dismiss" else "actioned", "closedAt": M.now_ms()}
    audit(db, a.handle, f"safety.{b.action}", f"{uid} {f'{b.days} days: ' if b.days else ''}{f'{devices} devices: ' if b.devices else ''}{b.reason[:200]}"); db.commit()
    return {"ok": True, "action": b.action, "until": until, "devices": devices}


@router.get("/admin/safety/rules")
def rules(a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    from .suspend_days import CHOICES, on as days_on, quiet_on
    from .device_block import on as devices_on
    return {**_cfg(db, None), "suspendDays": CHOICES if days_on(db) else [], "anyDays": days_on(db), "quiet": quiet_on(db), "deviceBlock": devices_on(db), "locked": LOCKED, "actions": ACTIONS, "apps": APPS,
            "honestLimit": "With end-to-end encryption LoopVib cannot read private chats and calls; safety there is on-phone checks and reports (a lawyer to confirm IT Rules 2021 rule 4(2))."}


def closed_before(cut: int) -> list:
    """Alerts staff closed before this time, the word checks' (sw_) too. Which ones go, and when: retention policy safetyAlertsDays."""
    from sqlalchemy import func
    return [M.KV.ns == NS_ALERT, M.KV.value["status"].as_string() != "open", func.coalesce(kv_ms("closedAt"), kv_ms("at")) < cut]


def erase(db: Session, uid: str):
    """The alerts stay: they may be evidence. They go with the retention policy (safetyAlertsDays), never by a person's own erasure."""
    from .device_block import forget; forget(db, uid)
    for ns in (NS_WARN, "safety_blocked", "suspend_until"):
        if (r := db.get(M.KV, (ns, uid))): db.delete(r)
