"""EM-02-031 · Scheduled feature switches: turn a feature (config `features` flag) on or off at a set time, optionally
only for some zones, and back again at the end — without anyone pressing a button at midnight.

KV appcfg/featureSchedules = {"items": [{key, feature, on, startAt, endAt?, zones?, note}]}
  While a schedule is live (startAt ≤ now < endAt, zone matches) its value overrides the layered config for that feature.
  When it ends the layered value returns. Later items in the list win over earlier ones for the same feature.
  GET/PUT /admin/feature-schedules   config perm, audited; features must exist in the config; ≤ 100 items.
  Safety: switches that hold the app together (modules, at least one nav tab) are not features, so they can't be
  scheduled; the emergency kill switches stay instant and separate. /app-config shows `scheduledFeatures` so the app
  and support can see what is in effect and until when."""
from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import audit
from .perms import perm

router = APIRouter()
STAFF = perm("config")
MAX_ITEMS = 100


def items(db: Session) -> list:
    r = db.get(M.KV, ("appcfg", "featureSchedules")); return ((r.value if r else None) or {}).get("items", [])

def live(sched: list, zone: str, now: int) -> list:
    return [s for s in sched if s["startAt"] <= now < (s.get("endAt") or 2**62) and (not s.get("zones") or zone in s["zones"])]

def apply(cfg: dict, sched: list, zone: str, now: int | None = None) -> dict:
    """Overlay live schedules on a resolved config (shallow copies only — the cached config is never mutated)."""
    from .feature_registry import PROTECTED   # e2ee and Speak Up follow the admin's own ON/OFF only, also against a stored schedule
    act = [s for s in live(sched, zone, now or M.now_ms()) if s["feature"] not in PROTECTED]
    if not act: return cfg
    feats = dict(cfg.get("features") or {}); areas = dict(cfg.get("areas") or {})
    for s in act:
        if s["feature"].startswith("area:"): areas[s["feature"][5:]] = bool(s["on"])      # areas.py: a whole part of the app
        else: feats[s["feature"]] = bool(s["on"])
    return {**cfg, "features": feats, "areas": areas, "scheduledFeatures": [{"feature": s["feature"], "on": s["on"], "until": s.get("endAt"), "key": s["key"]} for s in act]}

@router.get("/admin/feature-schedules")
def get_items(a: M.User = Depends(STAFF), db: Session = Depends(get_db)): return items(db)

@router.put("/admin/feature-schedules")
def put_items(b: list = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    import re
    from .config_resolver import BASE
    from .areas import ALWAYS, AREAS, SCHEDULE
    known = set(BASE.get("features", {})) | {SCHEDULE + k for k in AREAS if k not in ALWAYS}
    if not isinstance(b, list) or len(b) > MAX_ITEMS: raise HTTPException(400, f"Up to {MAX_ITEMS} schedules")
    keys = set()
    for s in b:
        if not isinstance(s, dict) or set(s) - {"key", "feature", "on", "startAt", "endAt", "zones", "note"}: raise HTTPException(400, "Fields: key, feature, on, startAt, endAt, zones, note")
        if not re.match(r"^[a-z0-9_-]{2,30}$", str(s.get("key", ""))) or s["key"] in keys: raise HTTPException(400, "Each schedule needs a unique key")
        keys.add(s["key"])
        if s.get("feature") not in known: raise HTTPException(400, f"{s['key']}: unknown feature {s.get('feature')!r}")
        from .feature_registry import PROTECTED
        if s["feature"] in PROTECTED: raise HTTPException(400, f"{s['key']}: this feature protects people and can't be scheduled")
        if not isinstance(s.get("on"), bool): raise HTTPException(400, f"{s['key']}: on is true/false")
        if not isinstance(s.get("startAt"), int) or ("endAt" in s and s["endAt"] is not None and (not isinstance(s["endAt"], int) or s["endAt"] <= s["startAt"])):
            raise HTTPException(400, f"{s['key']}: startAt (ms) and an optional later endAt")
        if not isinstance(s.get("zones", []), list): raise HTTPException(400, f"{s['key']}: zones is a list")
        if len(str(s.get("note", ""))) > 200: raise HTTPException(400, f"{s['key']}: note ≤ 200")
    from .settings_guard import hold_settings
    from . import config_approval as CA
    hold_settings(db); _may(db, a, b)
    return CA.gate(db, a, CA.SCHEDULES, CA.by_key(items(db)), CA.by_key(b)) or save(db, a, b)

def _may(db: Session, a: M.User, b: list):
    from .settings_guard import money_key, protect_key
    was = items(db)
    for s in [x for x in b if x not in was] + [x for x in was if x not in b]: money_key(db, a, s["feature"]); protect_key(db, a, s["feature"])      # a money switch can't be scheduled, changed or unscheduled without finance

def save(db: Session, a: M.User, b: list) -> list:
    _may(db, a, b); keys = {s["key"] for s in b}
    db.merge(M.KV(ns="appcfg", key="featureSchedules", value={"items": b}))
    from .routes_config import bump
    bump(db); audit(db, a.handle, "config.feature_schedules", ",".join(sorted(keys))[:300]); db.commit(); return b
