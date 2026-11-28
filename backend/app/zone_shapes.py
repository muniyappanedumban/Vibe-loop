"""India-only admin spec §03 (vibeloop4, vlq #315): map-drawn zones — polygons and radius circles — on top of the
state → district → PIN hierarchy (#349 keeps the named hierarchy; this adds shapes). Used only with a location the person
consented to share; nothing here stores anyone's position.

  GET  /admin/zone-shapes                     all shapes (+ overlaps)                         perm config.read
  PUT  /admin/zone-shapes/{key}               {name, type: polygon|radius, polygon[[lat,lng]…] | centre[lat,lng]+km,
                                               priority 0–100, state?, reason}   → saved with a new dataset version
  DELETE /admin/zone-shapes/{key}?reason=     perm config.write
  POST /admin/zone-shapes/preview             {lat, lng} → zones containing the point, highest priority first
  GET  /admin/zone-shapes/versions            dataset history · POST /admin/zone-shapes/rollback/{version} {reason}
Rules: India bounding box only (lat 6–37.5, lng 68–97.5); polygons 3–200 points, simple area > 0; radius 0.2–200 km;
overlaps are allowed but reported (warning) so staff decide with priority; strict callers must treat "no zone" as
"not eligible" (fail closed); coordinates are never returned to advertisers — only zone keys.
"""
import math, re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import audit
from .perms import perm

router = APIRouter()
NS = "zone_shapes"
READ = perm("config.read")
WRITE = perm("config.write")
LAT, LNG = (6.0, 37.5), (68.0, 97.5)


def _state(db: Session) -> dict:
    r = db.get(M.KV, (NS, "current")); return dict(r.value) if r else {"version": 0, "shapes": {}}

def _in_india(lat: float, lng: float) -> bool: return LAT[0] <= lat <= LAT[1] and LNG[0] <= lng <= LNG[1]

def _haversine_km(a, b) -> float:
    (la1, lo1), (la2, lo2) = [(math.radians(x), math.radians(y)) for x, y in (a, b)]
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))

def _in_polygon(pt, poly) -> bool:
    y, x = pt; inside = False; n = len(poly)
    for i in range(n):
        y1, x1 = poly[i]; y2, x2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / ((y2 - y1) or 1e-12) + x1: inside = not inside
    return inside

def _area(poly) -> float:
    return abs(sum(poly[i][1] * poly[(i + 1) % len(poly)][0] - poly[(i + 1) % len(poly)][1] * poly[i][0] for i in range(len(poly)))) / 2

def contains(shape: dict, lat: float, lng: float) -> bool:
    if shape["type"] == "radius": return _haversine_km(shape["centre"], (lat, lng)) <= shape["km"]
    return _in_polygon((lat, lng), shape["polygon"])

def _sample(shape: dict) -> list:
    """Points used for the overlap check: polygon vertices + centroid, or the circle centre + 8 rim points."""
    if shape["type"] == "radius":
        (la, lo), km = shape["centre"], shape["km"]; d = km / 111.0
        return [(la, lo)] + [(la + d * math.sin(a) * 0.98, lo + d * math.cos(a) * 0.98 / max(0.2, math.cos(math.radians(la)))) for a in [i * math.pi / 4 for i in range(8)]]
    p = shape["polygon"]; return list(map(tuple, p)) + [(sum(x for x, _ in p) / len(p), sum(y for _, y in p) / len(p))]

def overlaps(shapes: dict) -> list[dict]:
    out, keys = [], sorted(shapes)
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            if any(contains(shapes[b], *pt) for pt in _sample(shapes[a])) or any(contains(shapes[a], *pt) for pt in _sample(shapes[b])):
                out.append({"a": a, "b": b, "winner": a if shapes[a]["priority"] >= shapes[b]["priority"] else b})
    return out

def zones_at(db: Session, lat: float | None, lng: float | None) -> list[str]:
    """Zone keys containing a consented location, highest priority first. No location / outside India → [] (fail closed)."""
    if lat is None or lng is None or not _in_india(lat, lng): return []
    sh = _state(db)["shapes"]
    hit = [k for k, s in sh.items() if contains(s, lat, lng)]
    return sorted(hit, key=lambda k: (-sh[k]["priority"], k))


class ShapeIn(BaseModel):
    name: str = Field(min_length=2, max_length=80); type: Literal["polygon", "radius"]
    polygon: list[list[float]] | None = Field(default=None, max_length=200); centre: list[float] | None = None
    km: float | None = Field(default=None, ge=0.2, le=200); priority: int = Field(default=50, ge=0, le=100)
    state: str | None = Field(default=None, max_length=4); reason: str = Field(min_length=3, max_length=300)

def _save(db: Session, a: M.User, shapes: dict, reason: str, action: str) -> dict:
    from .kvutil import kv_lock
    cur = kv_lock(db, NS, "current", {"version": 0, "shapes": {}})
    v = int((cur.value or {}).get("version", 0)) + 1
    db.add(M.KV(ns=NS, key=f"v{v}", value={"version": v, "shapes": shapes, "by": a.handle, "at": M.now_ms(), "reason": reason, "action": action}))
    cur.value = {"version": v, "shapes": shapes}
    audit(db, a.handle, f"zones.{action}", f"v{v} · {reason[:120]}"); db.commit()
    return {"version": v, "shapes": shapes, "overlaps": overlaps(shapes)}

@router.get("/admin/zone-shapes")
def list_shapes(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    st = _state(db); return {**st, "overlaps": overlaps(st["shapes"])}

@router.put("/admin/zone-shapes/{key}")
def put_shape(key: str, b: ShapeIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    if not re.match(r"^[a-z0-9][a-z0-9_-]{1,40}$", key): raise HTTPException(400, "Zone key: lowercase letters, digits, - and _")
    if b.type == "polygon":
        p = b.polygon or []
        if not 3 <= len(p) <= 200 or any(len(x) != 2 for x in p): raise HTTPException(400, "A polygon needs 3–200 [lat, lng] points")
        if any(not _in_india(x, y) for x, y in p): raise HTTPException(400, "Every point must be inside India")
        if _area(p) <= 1e-8: raise HTTPException(400, "That polygon has no area")
        shape = {"type": "polygon", "polygon": [[round(x, 6), round(y, 6)] for x, y in p]}
    else:
        if not b.centre or len(b.centre) != 2 or not b.km: raise HTTPException(400, "A radius zone needs centre [lat, lng] and km")
        if not _in_india(*b.centre): raise HTTPException(400, "The centre must be inside India")
        shape = {"type": "radius", "centre": [round(b.centre[0], 6), round(b.centre[1], 6)], "km": round(b.km, 2)}
    if b.state:
        from .geo_india import STATES
        if b.state.upper() not in {c for c, *_ in STATES}: raise HTTPException(400, "Unknown state")
    shapes = {**_state(db)["shapes"], key: {**shape, "name": b.name.strip(), "priority": b.priority, "state": (b.state or "").upper() or None}}
    return _save(db, a, shapes, b.reason, "save")

@router.delete("/admin/zone-shapes/{key}")
def delete_shape(key: str, reason: str = Query(min_length=3, max_length=300), a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    shapes = _state(db)["shapes"]
    if key not in shapes: raise HTTPException(404, "No such zone")
    return _save(db, a, {k: v for k, v in shapes.items() if k != key}, reason, "delete")

class PointIn(BaseModel): lat: float = Field(ge=-90, le=90); lng: float = Field(ge=-180, le=180)

@router.post("/admin/zone-shapes/preview")
def preview(b: PointIn, a: M.User = Depends(READ), db: Session = Depends(get_db)):
    keys = zones_at(db, b.lat, b.lng); sh = _state(db)["shapes"]
    return {"inIndia": _in_india(b.lat, b.lng), "zones": [{"key": k, "name": sh[k]["name"], "priority": sh[k]["priority"]} for k in keys],
            "strictResult": keys[0] if keys else None, "note": "No zone → strict targeting treats this place as not eligible."}

@router.get("/admin/zone-shapes/versions")
def versions(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    from sqlalchemy import select
    rows = [r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.like("v%")))]
    return {"current": _state(db)["version"], "items": [{k: v for k, v in r.items() if k != "shapes"} | {"zones": len(r.get("shapes", {}))}
                                                         for r in sorted(rows, key=lambda r: -r["version"])][:100]}

class RollbackIn(BaseModel): reason: str = Field(min_length=3, max_length=300)

@router.post("/admin/zone-shapes/rollback/{version}")
def rollback(version: int, b: RollbackIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    r = db.get(M.KV, (NS, f"v{version}"))
    if not r: raise HTTPException(404, "No such version")
    return _save(db, a, dict(r.value.get("shapes", {})), f"rollback to v{version}: {b.reason}", "rollback")
