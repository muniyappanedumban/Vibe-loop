"""Arriving at a booked visit (owner's VibeMap list, 27 Dec: rows 6 and 10). Two parts under shop and shopBookings, both OFF. No table of their own.

  arriveSpots   GET/PUT /shop/stores/{id}/arrive        the entrance, the parking and the pickup point the store itself pointed at (shop_stores.settings["arrive"])
  bookingWay    PUT/DELETE /shop/bookings/{id}/way      how the customer goes there and how long it takes (shop_bookings.data["way"]), so the booking says when to leave

The points are the store's own word: each lies within NEAR km of the store's place on the map. The way keeps no start and no line, only the kind, the minutes and the km; the store never
sees it. After a change of time the hour to leave is worked out from the new time. Switched OFF: nothing is shown, what was kept stays until it is taken away."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_admin as SA, shop_base as B, shop_book as K
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .map_guard import km
from .ratelimit import write_limit
from .security import audit, current_user
from .trip_route import By

SPOTS, WAY = "arriveSpots", "bookingWay"; NAMES = ("entrance", "parking", "pickup"); NEAR = 2
SA.PARTS.setdefault(SPOTS, ("Entrance, parking, pickup point", "A store shows on the map where to go in, where to park and where to collect. People with a booking see it.", "Ways to buy"))
SA.PARTS.setdefault(WAY, ("The way kept with a booking", "A person keeps how they get to a visit, and the booking says when to leave. The store does not see it.", "Ways to buy"))
for _k in (SPOTS, WAY): BASE["features"].setdefault(_k, False); META[_k] = ("core", "vibeloop2", "normal", [SA.MASTER, "shopBookings"])
router = APIRouter(tags=["shop-arrive"]); WRITE = write_limit("shop")


class SpotIn(BaseModel):
    lat: float = Field(ge=-90, le=90); lng: float = Field(ge=-180, le=180); note: str = Field("", max_length=120)

class ArriveIn(BaseModel): entrance: SpotIn | None = None; parking: SpotIn | None = None; pickup: SpotIn | None = None

class WayIn(BaseModel): by: By; min: int = Field(ge=1, le=1440); km: float = Field(ge=0, le=2000)


def spots(s: S.ShopStore) -> dict:
    v = (s.settings or {}).get("arrive") or {}
    return {k: v[k] for k in NAMES if isinstance(v.get(k), dict)}

def _page(s: S.ShopStore) -> dict: return {"at": {"lat": s.lat, "lng": s.lng} if s.lat is not None and s.lng is not None else None, "spots": spots(s), "near": NEAR}

def _store(db: Session, u: M.User, sid: str, role: str, lock: bool = False) -> S.ShopStore:
    s = B.store_of(db, u, sid[:40], role, lock=lock)
    if not B.on(db, u, SPOTS, s) or not B.on(db, u, K.PART, s): raise HTTPException(404, "Not available")
    return s


@router.get("/shop/stores/{sid}/arrive")
def get_arrive(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _page(_store(db, u, sid, "orders"))

@router.put("/shop/stores/{sid}/arrive")
def put_arrive(sid: str, b: ArriveIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    from .routes_meetings import check_words
    s = _store(db, u, sid, "manager", lock=True); new = {k: {**v, "note": v["note"].strip()} for k, v in b.model_dump(exclude_none=True).items()}
    if new and (s.lat is None or s.lng is None): raise HTTPException(400, "Set the store's own place on the map first")
    if any(km(s.lat, s.lng, v["lat"], v["lng"]) > NEAR for v in new.values()): raise HTTPException(400, f"This point is more than {NEAR} km from the store")
    if words := tuple(v["note"] for v in new.values() if v["note"]): check_words(loose=words)
    s.settings = {**(s.settings or {}), "arrive": new}; audit(db, u.handle, "shop.arrive", f"{s.id} {' '.join(new) or 'none'}"); db.commit(); return _page(s)


def _own(db: Session, u: M.User, bid: str) -> S.ShopBooking:
    """The customer's own booking. The store's people get the same 404 as everybody else."""
    r, store = K._mine(db, u, bid, lock=True)
    if store or (r.data or {}).get("home"): raise HTTPException(404, "Booking not found")
    return r

@router.put("/shop/bookings/{bid}/way")
def put_way(bid: str, b: WayIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    r = _own(db, u, bid)
    if not B.on(db, u, WAY, db.get(S.ShopStore, r.store_id)): raise HTTPException(404, "Not available")
    if r.state not in K.LIVE or r.from_at <= M.now_ms(): raise HTTPException(409, "This visit is over")
    r.data = {**(r.data or {}), "way": {"by": b.by, "min": b.min, "km": round(b.km, 1)}}; db.commit(); return K.view(db, r, u, False)

@router.delete("/shop/bookings/{bid}/way")
def drop_way(bid: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):      # also with the switch off
    r = _own(db, u, bid); r.data = {k: v for k, v in (r.data or {}).items() if k != "way"}; db.commit(); return K.view(db, r, u, False)


def view(db: Session, r: S.ShopBooking, s: S.ShopStore, u: M.User, store: bool) -> dict:
    """What a coming booking shows its customer more than before. Nothing for the store, and nothing while both parts are off."""
    if store or r.state not in K.LIVE: return {}
    out: dict = {}; ways = B.on(db, u, WAY, s); points = spots(s) if B.on(db, u, SPOTS, s) else {}
    if points: out["spots"] = points
    if ways and (at := points.get("entrance") or _page(s)["at"]): out["goal"] = {"lat": at["lat"], "lng": at["lng"]}
    if ways and (w := (r.data or {}).get("way")): out["way"] = {**w, "leaveAt": r.from_at - w["min"] * B.MIN}
    return out
