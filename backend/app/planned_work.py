"""Planned maintenance with a start and an end (G7, 27 Dec; switch plannedWork, OFF): for the whole app, one part of it or one feature; everywhere or in some zones.

It pauses nothing in a new way. While a row runs (startAt <= now < endAt, the person's zone is one of its zones) it is the same as if staff had pressed the switch that exists:
  app         access.maintenance with the row's own words (middleware.access_gate; staff can still work, sign-in, help pages and the status page stay open)
  area:<id>   the part is closed (areas.py; what is under way can be finished, Safe never closes)
  <feature>   its mode is "maintenance" (feature_registry; the server answers "paused for a short while")
At the end everything is as before by itself: nothing is written at the start or the end. Before it starts, and while it runs, the people it touches get a note (app-config
`plannedWork`, app: MaintenanceSoon) and the public status page lists it.
KV appcfg/plannedWork = {"items": [{key, what, title, body, startAt, endAt, zones}]}
  GET/PUT /admin/planned-work   config permission; the rights, the second person and the history are those of the scheduled switches (feature_schedule.py)."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session
from . import models as M
from .areas import ALWAYS, AREAS, SCHEDULE
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META, NEVER_LIFTED
from .perms import perm
from .security import audit

router = APIRouter(tags=["planned-work"])
BASE["features"].setdefault("plannedWork", False); META["plannedWork"] = ("core", "vibeloop7", "normal", [])
BASE["features"].setdefault("sectionsBuild", False); META["sectionsBuild"] = ("core", "vibeloop7", "normal", [])      # move sections of a page and add own ones (sections_cfg.py)
STAFF = perm("config"); APP, AHEAD, MOST, LONGEST = "app", 48 * 3_600_000, 50, 7 * 86_400_000
NEVER = NEVER_LIFTED | {"walkHome", "plannedWork"}      # what protects people, and this list itself


class Work(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str = Field(pattern=r"^[a-z0-9_-]{2,30}$"); what: str = Field(max_length=80); title: str = Field(min_length=3, max_length=120); body: str = Field("", max_length=160)
    startAt: int = Field(gt=0); endAt: int = Field(gt=0); zones: list[str] = Field(default_factory=list, max_length=60)

def items(db: Session) -> list[dict]:
    r = db.get(M.KV, ("appcfg", "plannedWork")); return ((r.value if r else None) or {}).get("items", [])

def _name(what: str) -> str | None:
    """The part's own name for people; a feature has only a code, so its title says it."""
    return AREAS[what[len(SCHEDULE):]].get("name") if what.startswith(SCHEDULE) and what[len(SCHEDULE):] in AREAS else None

def _mine(rows: list, zone: str) -> list: return [w for w in rows if not w.get("zones") or zone in w["zones"]]
def said(w: dict) -> dict: return {"key": w["key"], "app": w["what"] == APP, "part": _name(w["what"]), "title": w["title"], "body": w.get("body") or "", "startsAt": w["startAt"], "until": w["endAt"]}

def apply(cfg: dict, rows: list, modes: dict, zone: str, now: int | None = None) -> tuple[dict, dict]:
    """The settings and the modes of one viewer with the work that runs now, and the notes for this person. Copies only: the kept answer is never changed."""
    if not rows or (cfg.get("features") or {}).get("plannedWork") is not True: return cfg, modes
    now = now or M.now_ms(); mine = [w for w in _mine(rows, zone) if w["endAt"] > now and w["startAt"] <= now + AHEAD]
    if not mine: return cfg, modes
    cfg = {**cfg, "plannedWork": [said(w) for w in sorted(mine, key=lambda w: w["startAt"])]}; modes = dict(modes) if isinstance(modes, dict) else {}
    for w in (w for w in mine if w["startAt"] <= now):
        if w["what"] == APP: cfg["access"] = {**(cfg.get("access") or {}), "maintenance": True, "maintenanceMessage": f"{w['title']}. {w.get('body') or ''}".strip()}
        elif w["what"].startswith(SCHEDULE):
            if w["what"][len(SCHEDULE):] not in ALWAYS: cfg["areas"] = {**(cfg.get("areas") or {}), w["what"][len(SCHEDULE):]: False}
        elif w["what"] not in NEVER and (modes.get(w["what"]) or {}).get("mode") != "off": modes[w["what"]] = {**(modes.get(w["what"]) or {}), "mode": "maintenance"}      # OFF stays OFF
    return cfg, modes

def for_status(db: Session, cfg: dict, now: int) -> list[dict]:
    """The rows for the public status page: all of them, with where they count."""
    if (cfg.get("features") or {}).get("plannedWork") is not True: return []
    return [{"title": w["title"], "body": " ".join(x for x in (w.get("body"), f"Only in: {', '.join(w['zones'])}." if w.get("zones") else "") if x), "level": "info", "part": None, "until": w["endAt"], "at": w["startAt"], "startsAt": w["startAt"], "planned": True}
            for w in items(db) if w["endAt"] > now and w["startAt"] <= now + 14 * 86_400_000]


@router.get("/admin/planned-work")
def read(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from .config_resolver import layers, zones
    on = ((layers(db).get("base") or {}).get("features") or {}).get("plannedWork", False) is True
    return {"on": on, "items": items(db), "zones": sorted(z for z in zones(db) if z != "*"), "parts": [{"what": SCHEDULE + k, "name": v.get("name") or k} for k, v in AREAS.items() if k not in ALWAYS]}

def _may(db: Session, a: M.User, b: list) -> None:
    from .settings_guard import money_key, protect_key
    was = items(db)
    for w in [x for x in b if x not in was] + [x for x in was if x not in b]:
        if w["what"] != APP: money_key(db, a, w["what"]); protect_key(db, a, w["what"])

@router.put("/admin/planned-work")
def write(b: list[Work], a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from . import config_approval as CA
    from .config_resolver import zones
    from .settings_guard import hold_settings
    hold_settings(db); was = {w["key"]: w for w in items(db)}; now = M.now_ms(); zs = zones(db); known = {APP, *BASE["features"], *(SCHEDULE + k for k in AREAS if k not in ALWAYS)}; new = [w.model_dump() for w in b]
    if len(new) > MOST: raise HTTPException(400, f"Up to {MOST} rows")
    if len({w["key"] for w in new}) != len(new): raise HTTPException(400, "Each row needs its own name")
    for w in new:
        if was.get(w["key"]) == w: continue      # as it was: an old row never stands in the way of a new one
        n = w["title"]
        if w["what"] not in known: raise HTTPException(400, f"{n}: choose what is paused")
        if w["what"] in NEVER: raise HTTPException(400, f"{n}: this protects people and is never paused")
        if w["endAt"] <= w["startAt"]: raise HTTPException(400, f"{n}: the end must be after the start")
        if w["endAt"] <= now: raise HTTPException(400, f"{n}: the end has passed already")
        if w["endAt"] - w["startAt"] > LONGEST: raise HTTPException(400, f"{n}: at most 7 days")
        if bad := [z for z in w["zones"] if z not in zs]: raise HTTPException(400, f"{n}: there is no zone {bad[0]}")
    _may(db, a, new)
    return CA.gate(db, a, CA.PLANNED, CA.by_key(items(db)), CA.by_key(new)) or {"items": save(db, a, new)}

def save(db: Session, a: M.User, b: list) -> list:
    _may(db, a, b); was = {w["key"]: w for w in items(db)}; new = {w["key"]: w for w in b}
    db.merge(M.KV(ns="appcfg", key="plannedWork", value={"items": b}))
    from .routes_config import bump
    bump(db)
    for k in sorted({*was, *new}):
        if was.get(k) != new.get(k): w = new.get(k) or was[k]; audit(db, a.handle, "config.planned_work", f"{'taken out' if k not in new else 'changed' if k in was else 'added'} {k}: {w['what']} {w['startAt']}-{w['endAt']} {','.join(w['zones']) or 'everywhere'} {w['title']}"[:300])
    db.commit(); from .service_status import _cache; _cache.update(at=0.0, v=None); return b
