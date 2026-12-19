"""Rules, names, icons and open hours of every module and section (owner 20 Dec; switch moduleRules, OFF). One admin page, one list.
It extends what is there and builds no second system: on/off of a section stays in app-config `sections` (sections_cfg; safety sections are never
hidden), module names in `moduleNames`/ownNames, long help pages in the CMS (support_help). Here only what was missing:
  key  "shop", "lift", "hush" (a module) or "ShopHome.near" (screen.section, the same ids as `sections`)
  {name: {en, ta, hi}, icon, rules: {en, ta, hi}, mustRead, mandatory, hours: [{days: [0-6], from: "HH:MM", to: "HH:MM"}], prices: [price book codes]}
  mustRead   the person reads the rules once (again after each change) before using it; mandatory: the person can't switch it off for themselves
  hours      India time; outside them the section is closed (safety sections never); none = always open
  prices     price-book codes (price_book.slab_of), or lift:<bike|auto|car|way|parcel> (Lift's own fares per vehicle kind): shown read-only as lines
  GET/PUT /admin/module-rules {items, was, reason}       config.read / config.write; every change audited, open apps reload (config version)
  GET  /app-config → moduleRules {items (with slab lines), read: {key: v}, off: [keys]}      only when the switch is on for this person
  POST /me/module-rules/{key}/read {v}                   read this version
  PUT  /me/module-rules/{key} {off}                      a person's own off; not for a mandatory one"""
import re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .cache import cache
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["module-rules"])
BASE["features"].setdefault("moduleRules", False); META.setdefault("moduleRules", ("both", "vibeloop8", "normal", []))
NS, KEY, READ, OWN, CACHE_KEY = "modrules", "items", "modrules_read", "modrules_me", "modrules:items"
LANGS = ("en", "ta", "hi"); MOST = 400
KEY_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,40}(\.[A-Za-z0-9_-]{1,64})?$"); HHMM = r"^([01][0-9]|2[0-3]):[0-5][0-9]$"


class Words(BaseModel): en: str = Field("", max_length=4000); ta: str = Field("", max_length=4000); hi: str = Field("", max_length=4000)
class Name(BaseModel): en: str = Field("", max_length=40); ta: str = Field("", max_length=40); hi: str = Field("", max_length=40)
class Hours(BaseModel): days: list[int] = Field(default_factory=lambda: list(range(7)), max_length=7); from_: str = Field(alias="from", pattern=HHMM); to: str = Field(pattern=HHMM)
class Item(BaseModel):
    name: Name = Field(default_factory=Name); icon: str = Field("", max_length=30, pattern=r"^([a-z][a-zA-Z0-9-]{0,29})?$"); rules: Words = Field(default_factory=Words)
    mustRead: bool = False; mandatory: bool = False; hours: list[Hours] = Field(default_factory=list, max_length=14); prices: list[str] = Field(default_factory=list, max_length=12)


def items(db: Session) -> dict:
    r = db.get(M.KV, (NS, KEY)); return dict(r.value) if r and isinstance(r.value, dict) else {}

def _clean(db: Session, raw: dict) -> dict:
    if len(raw) > MOST: raise HTTPException(422, f"At most {MOST} modules and sections")
    old = items(db); out = {}
    for k, v in raw.items():
        if not KEY_RE.match(k): raise HTTPException(422, f"{k}: use a module name or Screen.section")
        x = Item.model_validate(v); d = x.model_dump(by_alias=True)
        if any(not 0 <= n <= 6 for h in x.hours for n in h.days): raise HTTPException(422, f"{k}: days are 0 (Monday) to 6 (Sunday)")
        if "." in k:
            from .sections_cfg import is_safety
            if d["hours"] and is_safety(*k.split(".", 1)): raise HTTPException(422, f"{k}: a safety section is never closed")
        same = {kk: vv for kk, vv in (old.get(k) or {}).items() if kk != "v"} == d
        d["v"] = (old.get(k) or {}).get("v", 0) + (0 if same or d["rules"] == (old.get(k) or {}).get("rules") else 1); out[k] = d      # a new version only when the rules change
    return out

NAMES = {"bike": "Bike", "auto": "Auto", "car": "Car", "way": "Shared ride", "parcel": "Parcel"}
def _lift(db: Session, service: str) -> list[str]:
    """Lift's own fares for all of India (lift.limits, the admin's settings and busy hours), read only."""
    from .lift import limits
    from .models_lift import SERVICES
    if service not in SERVICES: return []
    v = limits(db, service, None, None)
    if not v: return []
    rs = lambda p: f"₹{p / 100:,.2f}".replace(".00", "")
    return [f"{NAMES.get(service, service)}: start {rs(v['start'])}, then {rs(v['least'])} to {rs(v['most'])} a km"]

def _lines(db: Session, code: str) -> list[str]:
    if code.startswith("lift:"): return _lift(db, code[5:])      # lift:bike, lift:auto, lift:car, lift:way, lift:parcel
    from .price_book import slab_of
    s = slab_of(db, code)
    if not s: return []
    rs = lambda p: f"₹{p / 100:,.2f}".replace(".00", "")
    t = s.get("type")
    if t == "flat": return [rs(s["amount"])]
    if t in ("per_unit", "time"): return [f"{rs(s['unit'])} per {s.get('per') or 'unit'}"]
    if t in ("graduated", "volume"): return [f"{x['from']}–{x.get('to') or '…'}: {rs(x['unit'])} each" for x in s["tiers"]]
    if t == "package": return [f"{p['qty']} for {rs(p['amount'])}" for p in s["packs"]]
    if t == "pct_cap": return [f"{s['bps'] / 100:g}%" + (f", at least {rs(s['min'])}" if s.get("min") else "") + f", at most {rs(s['cap'])}"]
    if t == "free": return [f"First {s['free']} free", *_lines_of(s["then"], rs)]
    return []
def _lines_of(s: dict, rs) -> list[str]:
    t = s.get("type")
    if t == "flat": return [rs(s["amount"])]
    if t in ("per_unit", "time"): return [f"then {rs(s['unit'])} each"]
    if t in ("graduated", "volume"): return [f"{x['from']}–{x.get('to') or '…'}: {rs(x['unit'])} each" for x in s["tiers"]]
    return []

def _shown(db: Session) -> dict:
    return {k: {**{kk: vv for kk, vv in v.items() if kk != "prices"}, "prices": [{"code": c, "lines": _lines(db, c)} for c in v.get("prices") or []]} for k, v in items(db).items()}

def public(db: Session, u: M.User | None, features: dict) -> dict | None:
    if features.get("moduleRules") is not True: return None
    out = {"items": cache.get_or_set(CACHE_KEY, 30, lambda: _shown(db)), "read": {}, "off": []}
    if u:
        out["read"] = {r.key.split(":", 1)[1]: (r.value or {}).get("v", 0) for r in db.scalars(select(M.KV).where(M.KV.ns == READ, M.KV.key.like(f"{u.id}:%")).limit(MOST))}
        own = db.get(M.KV, (OWN, u.id)); out["off"] = [k for k in ((own.value or {}).get("off") or []) if not (out["items"].get(k) or {}).get("mandatory")] if own else []
    return out

def sections_off(cfg_sections: dict | None, off: list[str]) -> dict:
    """The person's own off sections on top of the admin's (safety sections stay)."""
    from .sections_cfg import is_safety
    s = {k: dict(v) for k, v in (cfg_sections or {}).items()}
    for k in off:
        if "." not in k: continue
        sc, sid = k.split(".", 1)
        if not is_safety(sc, sid): s.setdefault(sc, {})[sid] = {**(s.get(sc, {}).get(sid) or {}), "shown": False}
    return s


@router.get("/admin/module-rules")
def admin_get(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    return {"items": items(db), "langs": list(LANGS)}

class AdminIn(BaseModel): items: dict[str, dict]; was: dict[str, dict]; reason: str = Field(min_length=3, max_length=300)

@router.put("/admin/module-rules")
def admin_put(b: AdminIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    from .routes_config import bump
    r = kv_lock(db, NS, KEY, {})
    if (r.value or {}) != b.was: db.rollback(); raise HTTPException(409, "Somebody changed these since. Load the page again")
    new = _clean(db, b.items); gone = sorted(set(r.value or {}) - set(new)); changed = sorted(k for k in new if (r.value or {}).get(k) != new[k])
    r.value = new; bump(db)
    audit(db, a.handle, "module.rules", f"({b.reason}): changed {', '.join(changed) or '-'}; removed {', '.join(gone) or '-'}"); db.commit(); cache.delete(CACHE_KEY)
    return {"items": new}

class ReadIn(BaseModel): v: int = Field(ge=0)

@router.post("/me/module-rules/{key}/read")
def read(key: str, b: ReadIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    it = items(db).get(key)
    if not it: raise HTTPException(404, "Not found")
    if b.v != it.get("v", 0): raise HTTPException(409, "The rules changed. Read them again")
    db.merge(M.KV(ns=READ, key=f"{u.id}:{key}", value={"v": b.v, "at": M.now_ms()})); db.commit(); return {"v": b.v}

class OffIn(BaseModel): off: bool

@router.put("/me/module-rules/{key}")
def own_off(key: str, b: OffIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    it = items(db).get(key)
    if not KEY_RE.match(key) or "." not in key: raise HTTPException(404, "Only a section can be switched off by a person")
    if b.off and it and it.get("mandatory"): raise HTTPException(409, "This one can't be switched off")
    r = kv_lock(db, OWN, u.id, {}); off = [k for k in ((r.value or {}).get("off") or []) if k != key] + ([key] if b.off else [])
    r.value = {"off": off[-MOST:]}; db.commit(); return {"off": r.value["off"]}
