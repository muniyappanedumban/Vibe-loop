"""ADMIN-5 media filter/effect presets (contract agreed with vibeloop2 / app PR #133).
Served in GET /app-config as `media.presets`, filtered for the caller's zone and teen status, sorted.
  {id, kind: filter|effect, lens: <v2common.LENS_KEYS>, name, i18n: {lang: name}, params: {light: -0.5..0.5, …numbers},
   thumb?: https url, zones?: [zoneId] (missing = all), teen: bool (false = hidden for teens), sort: int, enabled: bool}
The app renders kind=filter only and applies params.light; other numeric params are kept for later. Max 60.
Admin: GET/PUT /admin/media/presets (config perm, audited, bumps the config version so apps refetch on ETag)."""
import re
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import audit
from .perms import perm

router = APIRouter()
CFG = perm("config")
MAX = 60
ID = re.compile(r"^[a-z0-9_]{2,32}$")


def stored(db: Session) -> list[dict]:
    r = db.get(M.KV, ("media", "presets")); return list(((r.value if r else None) or {}).get("items") or [])

def for_client(db: Session, zone: str | None, teen: bool) -> list[dict]:
    from . import rights  # rights registry: an admin preset needs an APPROVED rights record (type preset, refId = preset id)
    ok = (lambda pid: True) if not rights.settings(db)["enforce"] else (lambda pid, ids=rights.usable_ids(db, "preset"): pid in ids)
    out = [p for p in stored(db) if p.get("enabled") and ok(p["id"]) and (not p.get("zones") or zone in p["zones"]) and (p.get("teen", True) or not teen)]
    return sorted(out, key=lambda p: (p.get("sort", 0), p["id"]))

def validate(items) -> list[dict]:
    from .filter_catalog import known
    if not isinstance(items, list): raise HTTPException(400, "Body is a list of presets")
    if len(items) > MAX: raise HTTPException(400, f"At most {MAX} presets")
    seen, out = set(), []
    for i, p in enumerate(items):
        if not isinstance(p, dict): raise HTTPException(400, f"#{i}: preset must be an object")
        bad = set(p) - {"id", "kind", "lens", "name", "i18n", "params", "thumb", "zones", "teen", "sort", "enabled"}
        if bad: raise HTTPException(400, f"#{i}: unknown fields {sorted(bad)}")
        pid = p.get("id")
        if not isinstance(pid, str) or not ID.match(pid): raise HTTPException(400, f"#{i}: id must match {ID.pattern}")
        if pid in seen: raise HTTPException(400, f"{pid}: duplicate id")
        seen.add(pid)
        if p.get("kind", "filter") not in ("filter", "effect"): raise HTTPException(400, f"{pid}: kind is filter or effect")
        if not isinstance(p.get("lens"), str) or not known(p["lens"]): raise HTTPException(400, f"{pid}: unknown lens")
        name = p.get("name")
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 40: raise HTTPException(400, f"{pid}: name is 1–40 characters")
        i18n = p.get("i18n") or {}
        if not isinstance(i18n, dict) or len(i18n) > 30 or any(not (isinstance(k, str) and 2 <= len(k) <= 3 and k.isalpha()) or not isinstance(v, str) or not 1 <= len(v) <= 40 for k, v in i18n.items()):
            raise HTTPException(400, f"{pid}: i18n is {{lang: name}} (2–3 letter codes, names 1–40)")
        params = p.get("params") or {}
        if not isinstance(params, dict) or len(params) > 12 or any(not isinstance(k, str) or not re.match(r"^[a-zA-Z]{2,20}$", k) or isinstance(v, bool) or not isinstance(v, (int, float)) or not -10 <= v <= 10 for k, v in params.items()):
            raise HTTPException(400, f"{pid}: params are up to 12 numbers (-10..10)")
        if "light" in params and not -0.5 <= params["light"] <= 0.5: raise HTTPException(400, f"{pid}: light is -0.5..0.5")
        thumb = p.get("thumb")
        if thumb is not None and (not isinstance(thumb, str) or not thumb.startswith("https://") or len(thumb) > 300): raise HTTPException(400, f"{pid}: thumb must be an https URL")
        zones = p.get("zones")
        if zones is not None and (not isinstance(zones, list) or len(zones) > 50 or any(not isinstance(z, str) or not re.match(r"^[A-Za-z0-9_-]{1,32}$", z) for z in zones)):
            raise HTTPException(400, f"{pid}: zones is a list of zone ids")
        for k in ("teen", "enabled"):
            if k in p and not isinstance(p[k], bool): raise HTTPException(400, f"{pid}: {k} must be true/false")
        if "sort" in p and (isinstance(p["sort"], bool) or not isinstance(p["sort"], int) or not -1000 <= p["sort"] <= 1000): raise HTTPException(400, f"{pid}: sort is an integer")
        out.append({"id": pid, "kind": p.get("kind", "filter"), "lens": p["lens"], "name": name.strip(), "i18n": i18n, "params": params,
                    **({"thumb": thumb} if thumb else {}), **({"zones": zones} if zones else {}), "teen": p.get("teen", True), "sort": p.get("sort", 0), "enabled": p.get("enabled", True)})
    return out

@router.get("/admin/media/presets")
def get_presets(a: M.User = Depends(CFG), db: Session = Depends(get_db)): return {"items": stored(db), "max": MAX}

@router.put("/admin/media/presets")
def put_presets(items: list[dict], a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    clean = validate(items)
    db.merge(M.KV(ns="media", key="presets", value={"items": clean}))
    from .routes_config import bump
    v = bump(db); audit(db, a.handle, "media.presets", f"{len(clean)} presets: {','.join(p['id'] for p in clean)}"[:500]); db.commit()
    return {"items": clean, "configVersion": v}
