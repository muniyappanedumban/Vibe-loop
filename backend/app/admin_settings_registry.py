"""R168 VibeGovern, the admin side of the settings registry (vibeloop5 bg; the registry and /me/vibecontrol are tab vibeloop2's settings_registry.py).
One registry, no second one: the rows are settings_registry.ROWS, the admin's rules are its document appcfg/settingsRules, written only through
its save_rules (versions, log, audit). This adds:

  GET  /admin/settings-registry                    (config.read)  every row with its rule, the version, the last versions
  PUT  /admin/settings-registry {rules, was, reason} (config.write) replaces the rules; 409 when somebody saved since `was`;
                                                    a change to a "high" row (privacy, safety, money) waits for a second person (maker-checker "policy")
  POST /admin/settings-registry/rollback/{version} {was, reason}  back to an older version's rules, the same checks
  GET  /admin/settings-registry/{id}/choices       (analytics.read) how many people chose each value: counts only, small groups folded
                                                    (small_groups.folded), never who; only for yes/no and pick-one rows kept in a person's own settings"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from . import settings_registry as SR
from .db import get_db
from .perms import perm
from .security import audit

router = APIRouter(tags=["admin"])
READ = perm("config.read")
WRITE = perm("config.write")
PEOPLE = perm("users.read")   # a named person's state is people data: needs this as well as config.read
NUMBERS = perm("analytics.read")
TARGET = "settings.registry"


def _version(db: Session) -> int:
    r = db.get(M.KV, ("appcfg", "settingsRules")); return int(((r.value or {}) if r else {}).get("version") or 0)


def _log(db: Session) -> list:
    r = db.get(M.KV, ("appcfg", "settingsRulesLog")); return list(((r.value or {}) if r else {}).get("items") or [])


def _high_changed(old: dict, new: dict) -> list[str]:
    return sorted(k for k in set(old) | set(new) if SR.BY_ID.get(k, {}).get("high") and old.get(k) != new.get(k))


def _clean(rules: dict) -> dict:
    """The same filter save_rules applies, so what a second person approves is exactly what gets saved."""
    out = {k: {a: b for a, b in x.items() if a in SR.RULE_KEYS} for k, x in (rules or {}).items() if k in SR.BY_ID and isinstance(x, dict)}
    for k, x in out.items():
        if "access" in x and x["access"] not in SR.ACCESS: raise HTTPException(422, f"{k}: access must be any, free or paid")
        if "rolloutPct" in x and not (isinstance(x["rolloutPct"], int) and not isinstance(x["rolloutPct"], bool) and 0 <= x["rolloutPct"] <= 100):
            raise HTTPException(422, f"{k}: rolloutPct must be a whole number from 0 to 100")
    return out


@router.get("/admin/settings-registry")
def get_registry(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    rules = SR.rules_of(db)
    return {"version": _version(db), "sections": [{"id": i, "name": n} for i, n in SR.SECTIONS],
            "rows": [{**r, "rule": rules.get(r["id"], {})} for r in SR.ROWS],
            "versions": [{"version": x["version"], "at": x["at"], "by": x["by"], "reason": x.get("reason", "")} for x in _log(db)]}


class SaveIn(BaseModel):
    rules: dict; was: int = Field(ge=0); reason: str = Field(min_length=5, max_length=300)


def _save(db: Session, a: M.User, new: dict, was: int, reason: str, what: str):
    if _version(db) != was: raise HTTPException(409, {"code": "settings_changed", "message": "Somebody saved the settings rules since you opened them. Load them again."})
    old = SR.rules_of(db); high = _high_changed(old, new)
    if high:
        from . import makerchecker as MC
        g = MC.gate(db, a, "policy", "settings.registry", {"rules": new, "was": was, "reason": reason}, 0, f"{what}: privacy, safety or money settings {', '.join(high)[:200]}", always=True)
        if g: return g
    v = SR.save_rules(db, new, a.handle, reason); db.commit(); return {"version": v, "secondPerson": False}


@router.put("/admin/settings-registry")
def put_registry(b: SaveIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    db.get(M.KV, ("appcfg", "settingsRules"), with_for_update=True)
    return _save(db, a, _clean(b.rules), b.was, b.reason.strip(), "settings rules")


class BackIn(BaseModel):
    was: int = Field(ge=0); reason: str = Field(min_length=5, max_length=300)


@router.post("/admin/settings-registry/rollback/{version}")
def rollback(version: int, b: BackIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    db.get(M.KV, ("appcfg", "settingsRules"), with_for_update=True)
    old = next((x for x in _log(db) if x["version"] == version), None)
    if not old: raise HTTPException(404, "That version is no longer kept")
    return _save(db, a, _clean(old["rules"]), b.was, f"back to v{version}: {b.reason.strip()}", f"back to v{version}")


@router.get("/admin/settings-registry/{rid}/choices")
def choices(rid: str, a: M.User = Depends(NUMBERS), db: Session = Depends(get_db)):
    r = SR.BY_ID.get(rid)
    if not r: raise HTTPException(404, "No such setting")
    head, _, path = r["store"].partition(".")
    if head not in ("settings", "social", "profile") or r["kind"] not in ("bool", "enum") or not path: return {"id": rid, "counts": None, "why": "Only yes/no and pick-one settings kept on the person are counted."}
    col = {"settings": M.User.settings, "social": M.User.social, "profile": M.User.profile}[head]
    v = col[tuple(path.split("."))].as_string().label("v")
    from .leaving import away_sql
    from .perms import STAFF_ROLES
    real = (M.User.role.notin_(STAFF_ROLES), M.User.suspended.is_(False), M.User.settings["deletedAt"].as_string().is_(None), away_sql(M.User.id, ""))   # people, not staff, suspended, erased or leaving (vibeloop4 LOW)
    sub = select(v).where(*real).subquery()      # a labelled subquery: no bound value in both SELECT and GROUP BY (psycopg)
    counts = {("not set" if k is None else str(k)): n for k, n in db.execute(select(sub.c.v, func.count()).group_by(sub.c.v)).all()}
    from .small_groups import folded
    audit(db, a.handle, "settings.choices", rid); db.commit()
    return {"id": rid, "counts": folded(counts), "default": r["default"], "note": "Counts only, rounded; groups under 50 people are folded into other."}


def _register():
    from . import makerchecker as MC
    def apply(db, p, ap):
        if _version(db) != p["was"]: raise HTTPException(409, "Somebody saved the settings rules since this was asked: ask again with what is there now")
        return {"version": SR.save_rules(db, p["rules"], ap.handle, p["reason"])}
    MC.register(TARGET)(apply)
    MC.LOOK[TARGET] = "Settings rules: compare the privacy, safety or money settings asked for with what people have now."
_register()


@router.get("/admin/settings-registry/{rid}/preview")
def preview(rid: str, state: str = "", district: str = "", pin: str = "", a: M.User = Depends(READ), db: Session = Depends(get_db)):
    """The effective value of one setting for a place the admin types (state code, STATE:district id, PIN), via its feature's location rule.
    A setting with no feature gate has no location rule, and says so. Reads no person."""
    from . import location_rules as LR
    r = SR.BY_ID.get(rid)
    if r is None: raise HTTPException(404, "Setting not found")
    out = {"id": rid, "gate": r.get("gate"), "rule": SR.rules_of(db).get(rid) or {}, "location": None}
    if r.get("gate"):
        out["location"] = LR.effective_view(r["gate"], state, district, pin, None, None, "", a, db)
    return out


@router.get("/admin/settings-registry/{rid}/people/{uid}/preview")
def preview_person(rid: str, uid: str, state: str = "", district: str = "", pin: str = "", a: M.User = Depends(READ), _p: M.User = Depends(PEOPLE), db: Session = Depends(get_db)):
    """One person's value for one setting, optionally at a place. A private read: logged with who looked, whose, and which setting."""
    from . import location_rules as LR
    r = SR.BY_ID.get(rid)
    if r is None: raise HTTPException(404, "Setting not found")
    u = db.get(M.User, uid)
    if u is None: raise HTTPException(404, "Person not found")
    audit(db, a.handle, "settings.preview_read", f"{rid} uid={uid}"[:300]); db.commit()
    out = {"id": rid, "gate": r.get("gate"), "person": SR.state(db, u, r, SR.rules_of(db), None), "location": None}
    if r.get("gate"):
        out["location"] = LR.effective_view(r["gate"], state, district, pin, None, None, uid, a, db)
    return out
