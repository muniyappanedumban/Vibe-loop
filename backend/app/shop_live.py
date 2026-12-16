"""The live map before ordering (owner yes 16 Dec, SHOP_PLAN "14:15" part 3). shop + shopDrivers + shopLiveMap, OFF.

  GET /shop/live?lat&lng&km       {map, stores: [a store of /shop/near + minutes: {from, to} | null], drivers: [{lat, lng, vehicle}], free, times: [{id, name, from, to, unit, n}], again}
  GET /shop/live/interest?storeId=   for a store's people, or a delivery person at their own work place: {people: number | null, minutes}; null below five people

A free delivery person's phone is never shown and never asked: LoopVib shares a place only during a job. What the map shows is where they chose to work (their PIN code's middle), rounded to about
200 m, without a name or a number. Who looks at the map is told to nobody: an hour's people are counted by a one-way code that changes every hour, and a number is said from five people on.
Usual times come only from orders that were really delivered there; with too few of them there is no time."""
import hashlib, hmac, math
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_base as B, shop_drivers as D
from .cache import cache
from .db import get_db
from .kvutil import kv_lock
from .models_shop_drivers import LIVE, ShopDriver, ShopJob
from .security import current_user

router = APIRouter(tags=["shop-live"]); P, ST = S.ShopOrderPart, S.ShopStore; NS = "shoplook"; ROUGH = 0.002      # about 200 m
B.NUMBERS.update({"liveDrivers": (1, 0, 1, "Live map: buyers see free delivery people, without a name"), "liveStores": (1, 0, 1, "Live map: stores see how many people look"), "liveJobs": (1, 0, 1, "Live map: delivery people see how many people look"), "liveAgainS": (20, 10, 300, "Live map: seconds until it looks again"), "liveDays": (90, 7, 365, "Usual times: from the orders of so many days"),
                  "liveLeast": (5, 3, 100, "Usual times: at least so many delivered orders"), "livePeople": (5, 5, 100, "How many people look: said from so many on, never less than 5")})
def _n(db: Session, name: str, s: ST | None = None) -> int: f = getattr(B, "rule", None); v = f(db, name, store=s) if f else None; return B.setting(db, name) if v is None else v
def rough(v: float) -> float: return round(round(v / ROUGH) * ROUGH, 4)
def _need(db: Session, u: M.User) -> None:
    if not D.on(db, u, "shopLiveMap"): raise HTTPException(404, "Not available")


# ---------------------------------------------------------------- usual times
def _spans(db: Session, where) -> list[tuple[str, int]]:
    """(service, ms from the store's yes to the door) of delivered orders."""
    out = []
    for service, steps, end in db.execute(select(P.service, P.steps, P.state_at).join(ST, ST.id == P.store_id).where(P.state == "delivered", P.service != "collect", P.state_at > M.now_ms() - _n(db, "liveDays") * B.DAY, where).order_by(P.state_at.desc()).limit(2000)):
        if (a := next((x["at"] for x in steps or [] if x.get("to") == "accepted"), None)) and end > a: out.append((service, end - a))
    return out
def usual(ms: list[int], least: int, unit: int) -> tuple[int, int] | None:
    """What most of them took: without the fastest and the slowest tenth. None with too few."""
    if len(ms) < least: return None
    v = sorted(ms); cut = len(v) // 10; v = v[cut:len(v) - cut]; return max(1, math.floor(v[0] / unit)), max(1, math.ceil(v[-1] / unit))
def times(db: Session, district: str | None) -> list[dict]:
    if not district: return []
    def work():
        rows = _spans(db, ST.district == district); out = []
        for k in ("quick", "standard", "courier"):
            v = [m for s, m in rows if s == k]; day = k == "courier" or bool(v) and sorted(v)[len(v) // 2] > B.DAY; t = usual(v, _n(db, "liveLeast"), B.DAY if day else B.MIN)
            out.append({"id": k, "name": B.NAMES[k], "from": t and t[0], "to": t and t[1], "unit": "day" if day else "minute", "n": len(v) if t else 0})
        return out
    return cache.get_or_set(f"shoplive:t:{district}", 600, work)
def store_minutes(db: Session, sid: str) -> dict | None:
    def work(): t = usual([m for s, m in _spans(db, ST.id == sid) if s == "quick"], _n(db, "liveLeast"), B.MIN); return {"v": t and {"from": t[0], "to": t[1]}}
    return cache.get_or_set(f"shoplive:s:{sid}", 600, work)["v"]


# ---------------------------------------------------------------- who is free, by area
def free_near(db: Session, lat: float, lng: float, km: float, me: str | None = None) -> list[dict]:
    """Free delivery people who work around here: their work place, rounded. A store's own people are left out: they bring only that store's orders."""
    most = D.cfg(db)["atOnce"]; a, b = km / 111, km / (111 * max(0.2, math.cos(math.radians(lat))))
    busy = select(func.count()).select_from(ShopJob).where(ShopJob.driver_id == ShopDriver.user_id, ShopJob.state.in_(LIVE)).scalar_subquery()
    rows = db.execute(select(ShopDriver.user_id, ShopDriver.lat, ShopDriver.lng, ShopDriver.vehicle).where(ShopDriver.state == "open", ShopDriver.on_since.is_not(None), ShopDriver.store_id.is_(None), ShopDriver.lat.between(lat - a, lat + a), ShopDriver.lng.between(lng - b, lng + b), busy < most).limit(500))
    return sorted(({"lat": rough(y), "lng": rough(x), "vehicle": v} for i, y, x, v in rows if i != me and (d := B.km(lat, lng, y, x)) is not None and d <= km), key=lambda r: (r["lat"], r["lng"], r["vehicle"]))


# ---------------------------------------------------------------- how many people look
def _cell(lat: float, lng: float, hour: int) -> str: return f"{math.floor(lat / 0.02)}:{math.floor(lng / 0.02)}:{hour}"
def _hour() -> int: return M.now_ms() // B.HOUR
def looked(db: Session, uid: str, lat: float, lng: float) -> None:
    from .config import JWT_SECRET
    h = _hour(); who = hmac.new(JWT_SECRET.encode(), f"{h}:{uid}".encode(), hashlib.sha256).hexdigest()[:16]
    k = f"shoplook:{who}:{_cell(lat, lng, h)}"      # the page asks again every few seconds: counted once
    if cache.peek(k): return
    cache.put(k, 1, 3600)
    r = kv_lock(db, NS, _cell(lat, lng, h)); have = (r.value or {}).get("who") or []
    if who not in have and len(have) < 500: r.value = {"who": [*have, who]}; db.flush()
def people(db: Session, lat: float, lng: float) -> int | None:
    """This hour and the one before. None until there are enough of them."""
    h = _hour(); n = max((len((r.value or {}).get("who") or []) for x in (h, h - 1) if (r := db.get(M.KV, (NS, _cell(lat, lng, x))))), default=0)
    return n if n >= max(5, _n(db, "livePeople")) else None
def sweep(db: Session) -> int:
    """Counts of hours that are over go away."""
    from sqlalchemy import delete, Integer, cast
    return db.execute(delete(M.KV).where(M.KV.ns == NS, cast(func.split_part(M.KV.key, ":", 3), Integer) < _hour() - 2)).rowcount


# ---------------------------------------------------------------- the two addresses
@router.get("/shop/live")
def live(lat: float | None = Query(None, ge=-90, le=90), lng: float | None = Query(None, ge=-180, le=180), km: int = Query(5, ge=1, le=50), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The point is used for this answer; only a rough square of about 2 km is counted, without who."""
    from . import shop_cart as C
    from .geo_india import GeoPin
    from .map_shapes import map_tiles
    from .routes_shop import _look, near
    _need(db, u); again = _n(db, "liveAgainS")
    if lat is None or lng is None: a = C.point(_look(db, u)[1]); lat, lng = a.get("lat"), a.get("lng")
    if lat is None or lng is None: return {"map": None, "stores": [], "drivers": [], "free": None, "times": [], "again": again}
    stores = near(lat, lng, km, u, db)["items"]; show = _n(db, "liveDrivers") == 1; free = free_near(db, lat, lng, km, u.id) if show else []
    district = db.scalar(select(GeoPin.district_id).where(GeoPin.lat.between(lat - .2, lat + .2), GeoPin.lng.between(lng - .2, lng + .2)).order_by((GeoPin.lat - lat) * (GeoPin.lat - lat) + (GeoPin.lng - lng) * (GeoPin.lng - lng)).limit(1))
    out = {"map": map_tiles(db), "stores": [{**s, "minutes": store_minutes(db, s["id"])} for s in stores], "drivers": free[:60], "free": len(free) if show else None, "times": times(db, district), "again": again}
    looked(db, u.id, lat, lng); db.commit(); return out

@router.get("/shop/live/interest")
def interest(storeId: str | None = Query(None, max_length=40), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); x = B.store_of(db, u, storeId) if storeId else db.get(ShopDriver, u.id)
    if not x: raise HTTPException(404, "Not found")
    if _n(db, "liveStores" if storeId else "liveJobs", x if storeId else None) != 1: return {"people": None, "minutes": 60}
    return {"people": people(db, x.lat, x.lng) if x.lat is not None and x.lng is not None else None, "minutes": 60}
