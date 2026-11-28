"""§06 festival themes / scheduled accents. Admin lists time-boxed entries (kv appcfg/themeSchedule); while one is active
(startAt ≤ now < endAt, optional zone list) its preset or accent is laid over the resolved theme. Applied after the config
cache so entries switch on time without a version bump. Contrast of the result is validated on save."""
import copy, re, time
from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import audit
from .perms import perm
from . import config_resolver as R

router = APIRouter()
READ, WRITE = perm("config.read"), perm("config.write")
ID_RE = re.compile(r"^[a-z0-9-]{2,30}$")
MAX = 40

def active(sched: list, zone: str, now: int | None = None) -> list:
    now = now if now is not None else int(time.time() * 1000)
    return [e for e in sched if e.get("enabled", True) and e["startAt"] <= now < e["endAt"] and (not e.get("zones") or zone in e["zones"])]

def _patch(theme: dict, e: dict) -> dict:
    th = copy.deepcopy(theme)
    for m in (("social", "chat") if e["module"] == "both" else (e["module"],)):
        if e.get("preset"): th[m] = {**th[m], **R.THEME_PRESETS[m][e["preset"]], "preset": e["preset"]}
        if e.get("accent"): th[m] = {**th[m], "accent": e["accent"]}
    return th

def apply(cfg: dict, zone: str, sched: list) -> dict:
    act = active(sched, zone)
    if not act: return cfg
    th = cfg["theme"]
    for e in sorted(act, key=lambda e: e["startAt"]): th = _patch(th, e)  # later start wins
    return {**cfg, "theme": th, "themeEvent": {"id": act[-1]["id"], "name": act[-1]["name"]}}

def validate(sched) -> str | None:
    if not isinstance(sched, list) or len(sched) > MAX: return f"schedule must be a list of at most {MAX} entries"
    seen = set()
    for e in sched:
        if not isinstance(e, dict): return "each entry must be an object"
        if not ID_RE.match(str(e.get("id", ""))) or e["id"] in seen: return "each entry needs a unique id (a-z, 0-9, -)"
        seen.add(e["id"])
        if not 2 <= len(str(e.get("name", "")).strip()) <= 60: return f"{e['id']}: name 2–60 characters"
        if e.get("module") not in ("social", "chat", "both"): return f"{e['id']}: module must be social|chat|both"
        if not isinstance(e.get("startAt"), int) or not isinstance(e.get("endAt"), int) or e["endAt"] <= e["startAt"]: return f"{e['id']}: endAt must be after startAt (ms)"
        if e["endAt"] - e["startAt"] > 31 * 86400_000: return f"{e['id']}: an event lasts at most 31 days"
        if not e.get("preset") and not e.get("accent"): return f"{e['id']}: give a preset or an accent colour"
        mods = ("social", "chat") if e["module"] == "both" else (e["module"],)
        if e.get("preset") and any(e["preset"] not in R.THEME_PRESETS[m] for m in mods): return f"{e['id']}: preset not available for {e['module']}"
        if e.get("accent") and not R.HEX_RE.match(str(e["accent"])): return f"{e['id']}: accent must be #RRGGBB"
        if e.get("zones") is not None and (not isinstance(e["zones"], list) or not all(isinstance(z, str) for z in e["zones"])): return f"{e['id']}: zones must be a list of zone keys"
        if not isinstance(e.get("enabled", True), bool): return f"{e['id']}: enabled must be true/false"
        if err := R.check_contrast(_patch(R.BASE["theme"], e)): return f"{e['id']}: {err}"
    return None

@router.get("/admin/theme/schedule")
def get_schedule(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    s = R.kv(db, "appcfg", "themeSchedule") or []
    return {"schedule": s, "activeNow": [e["id"] for e in s if e.get("enabled", True) and e["startAt"] <= int(time.time() * 1000) < e["endAt"]]}

@router.put("/admin/theme/schedule")
def put_schedule(body: dict = Body(...), a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    s = body.get("schedule")
    if err := validate(s): raise HTTPException(422, err)
    from .routes_config import bump
    db.merge(M.KV(ns="appcfg", key="themeSchedule", value=s)); bump(db)
    audit(db, a.handle, "config.themeSchedule", ",".join(e["id"] for e in s)); db.commit(); return {"schedule": s}

@router.get("/admin/theme/contrast")
def contrast(country: str = "IN", a: M.User = Depends(READ), db: Session = Depends(get_db)):
    cfg = R.resolve(db, None, country=country[:2])
    return {"report": R.contrast_report(cfg["theme"]), "note": "Text pairs (4.5:1) are enforced on save; UI pairs (3:1) are warnings."}
