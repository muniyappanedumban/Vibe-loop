"""Map guard for Lift (vibeloop6, 19 Dec, gap part 6; switch mapGuard, OFF; admin + per-person like every Lift part):
  service areas  the admin draws circles (GET/PUT /admin/map-guard/areas); a request that starts outside every circle is refused.
                 No circle: no limit (the Lift state/district rules still apply as before).
  fake place     a phone that says its place is mocked (Android "mock location") can't send the driver's live place.
  old place      a fix older than the admin's seconds (B.NUMBERS mapGuardStaleSec) is not kept; the app says to turn on GPS.
Nothing here keeps a place: the check uses the point in the request and forgets it."""
import math
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import lift as F, models as M, shop_base as B
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .security import audit

router = APIRouter(tags=["map-guard"]); NS, KEY = "map_guard", "areas"
F.PARTS.setdefault("mapGuard", ("Map guard", "Lifts only inside the service areas; a fake or old place from a driver's phone is not used."))
BASE["features"].setdefault("mapGuard", False); META.setdefault("mapGuard", ("core", "vibeloop6", "normal", [F.MASTER]))
B.NUMBERS.setdefault("mapGuardStaleSec", (120, 15, 1800, "Map guard: a driver's place older than these seconds is not used"))

def km(a: float, b: float, c: float, d: float) -> float:
    p = math.radians; x = math.sin(p(c - a) / 2) ** 2 + math.cos(p(a)) * math.cos(p(c)) * math.sin(p(d - b) / 2) ** 2
    return 12_742 * math.asin(math.sqrt(x))
def areas(db: Session) -> list[dict]: r = db.get(M.KV, (NS, KEY)); return list((r.value or {}).get("areas") or []) if r else []
def inside(db: Session, lat: float, lng: float) -> bool:
    a = [x for x in areas(db) if x.get("on", True)]
    return not a or any(km(lat, lng, x["lat"], x["lng"]) <= x["km"] for x in a)

def ask_guard(db: Session, u: M.User, lat: float, lng: float) -> None:
    if F.on(db, u, "mapGuard") and not inside(db, lat, lng): raise HTTPException(404, "Lifts are not available here yet")
def place_guard(db: Session, u: M.User, mock: bool, fix_at: int | None) -> None:
    if not F.on(db, u, "mapGuard"): return
    if mock: raise HTTPException(422, "Your phone shows a fake place. Turn off the fake location app to share your place")
    if fix_at and M.now_ms() - fix_at > B.setting(db, "mapGuardStaleSec") * 1000: raise HTTPException(409, "Your place is old. Turn on GPS and try again")
F.ASK_GUARD.append(ask_guard); F.PLACE_GUARD.append(place_guard)

class Area(BaseModel): name: str = Field(min_length=1, max_length=80); lat: float = Field(ge=6, le=38); lng: float = Field(ge=68, le=98); km: float = Field(gt=0, le=500); on: bool = True
class AreasIn(BaseModel): areas: list[Area] = Field(max_length=200)
@router.get("/admin/map-guard/areas")
def get_areas(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)): return {"areas": areas(db)}
@router.put("/admin/map-guard/areas")
def put_areas(b: AreasIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    r = kv_lock(db, NS, KEY, {}); r.value = {"areas": [x.model_dump() for x in b.areas]}; audit(db, a.handle, "map_guard.areas", str(len(b.areas))); db.commit(); return {"areas": areas(db)}
