"""The live map before ordering (owner yes 16 Dec, SHOP_PLAN "14:15" part 3). shop + shopDrivers + shopLiveMap, OFF.

  GET /shop/live?lat&lng&km       {map, stores: [a store of /shop/near + minutes: {from, to} | null], drivers: [{lat, lng, vehicle}], free, times: [{id, name, from, to, unit, n}], again}
  POST /shop/live/tell {on}       the buyer asks once to be told when Quick is ready again; /shop/live says "tell"
  GET /shop/live/interest?storeId=   for a store's people, or a delivery person at their own work place: {people: number | null, minutes}; null below five people

A free delivery person's phone is never shown and never asked: LoopVib shares a place only during a job. What the map shows is where they chose to work (their PIN code's middle), rounded to about
200 m, without a name or a number. Who looks at the map is told to nobody: an hour's people are counted by a one-way code that changes every hour, and a number is said from five people on.
Usual times come only from orders that were really delivered there; with too few of them there is no time."""
import hashlib, hmac, math
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M, models_shop as S, shop_base as B, shop_drivers as D
from .cache import cache
from .db import get_db
from .kvutil import kv_lock
from .models_shop_drivers import LIVE, ShopDriver, ShopJob
from .ratelimit import write_limit
from .security import current_user

router = APIRouter(tags=["shop-live"]); P, ST = S.ShopOrderPart, S.ShopStore; NS = "shoplook"; ROUGH = 0.002      # about 200 m
B.NUMBERS.update({"liveDrivers": (1, 0, 1, "Live map: buyers see free delivery people, without a name (1 yes, 0 no)"), "liveAgainS": (20, 10, 300, "Live map: seconds until it looks again"), "liveDays": (90, 7, 365, "Usual times: from the orders of so many days"),
                  "liveLeast": (5, 3, 100, "Usual times: at least so many delivered orders"), "livePeople": (5, 5, 100, "How many people look: said from so many on, never less than 5"),
                  "liveStores": (1, 0, 1, "Live map: stores see how many people look (1 yes, 0 no)"), "liveJobs": (1, 0, 1, "Live map: delivery people see how many people look (1 yes, 0 no)"),
                  "liveTellBuyers": (0, 0, 1, "Live map: tell a buyer who asked when Quick is ready again (1 yes, 0 no)"), "liveTellStores": (0, 0, 1, "Live map: tell an open store when many people look (1 yes, 0 no)"),
                  "liveTellDrivers": (0, 0, 1, "Live map: tell a delivery person who is off duty when their area is busy (1 yes, 0 no)"), "liveTellMost": (1, 1, 5, "Live map: most alerts in a day for one person")})
def _n(db: Session, name: str, s: ST | None = None, district: str | None = None) -> int:
    """The closest rule of the admin: one store, its city, its state, everyone."""
    f = getattr(B, "rule", None); v = f(db, name, store=s, place={"state": district.split(":")[0], "district": district} if district else None) if f else None
    return B.setting(db, name) if v is None else v
def district_at(db: Session, lat: float, lng: float) -> str | None:
    from .geo_india import GeoPin
    return db.scalar(select(GeoPin.district_id).where(GeoPin.lat.between(lat - .2, lat + .2), GeoPin.lng.between(lng - .2, lng + .2)).order_by((GeoPin.lat - lat) * (GeoPin.lat - lat) + (GeoPin.lng - lng) * (GeoPin.lng - lng)).limit(1))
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
def looked(db: Session, uid: str, lat: float, lng: float, stuck: bool = False) -> None:
    """stuck: no open store or nobody free to bring it, so this person could not order Quick."""
    from .config import JWT_SECRET
    h = _hour(); who = hmac.new(JWT_SECRET.encode(), f"{h}:{uid}".encode(), hashlib.sha256).hexdigest()[:16]
    k = f"shoplook:{who}:{_cell(lat, lng, h)}:{int(stuck)}"      # the page asks again every few seconds: counted once
    if cache.peek(k): return
    cache.put(k, 1, 3600)
    r = kv_lock(db, NS, _cell(lat, lng, h)); have = (r.value or {}).get("who") or []
    no = (r.value or {}).get("no") or []; d = (r.value or {}).get("d") or district_at(db, lat, lng)
    if len(have) < 500: r.value = {"who": have if who in have else [*have, who], "no": no if not stuck or who in no else [*no, who], "d": d}; db.flush()
def people(db: Session, lat: float, lng: float) -> int | None:
    """This hour and the one before. None until there are enough of them."""
    h = _hour(); n = max((len((r.value or {}).get("who") or []) for x in (h, h - 1) if (r := db.get(M.KV, (NS, _cell(lat, lng, x))))), default=0)
    return n if n >= max(5, _n(db, "livePeople")) else None
def could_not(db: Session, district: str) -> int | None:
    """For the admin's desk: how many looked but could not order Quick in this city, this hour and the one before. None below five."""
    n = sum(len(v.get("no") or []) for v in db.scalars(select(M.KV.value).where(M.KV.ns == NS)) if v.get("d") == district); return n if n >= max(5, _n(db, "livePeople", district=district)) else None
def _clean(db: Session) -> int:
    """Counts of hours that are over go away."""
    from sqlalchemy import delete, Integer, cast
    return db.execute(delete(M.KV).where(M.KV.ns == NS, cast(func.split_part(M.KV.key, ":", 3), Integer) < _hour() - 2)).rowcount


# ---------------------------------------------------------------- alerts (each with its own number above, 0 at the start)
ASKED, TOLD = "shoplivetell", "shoplivetold"; KEEP = 2 * B.DAY
def _asked(db: Session, uid: str) -> bool: return db.get(M.KV, (ASKED, uid)) is not None
def _may(db: Session, uid: str, kind: str, most: int) -> bool:
    """At most so many in a day for one person, and three hours between two."""
    r = kv_lock(db, TOLD, uid); now = M.now_ms(); t = [x for x in (r.value or {}).get(kind) or [] if x > now - B.DAY]
    if len(t) >= most or t and t[-1] > now - 3 * B.HOUR: return False
    r.value = {**(r.value or {}), kind: [*t, now]}; db.flush(); return True
def _people(n: int) -> str: return f"{n} people near you look at the shop"
def alerts(db: Session) -> int:
    from . import shop_cart as C
    from .routes_shop import _look, near
    n = 0; now = M.now_ms(); h = _hour(); most = lambda s=None, d=None: _n(db, "liveTellMost", s, d)  # noqa: E731
    for uid in list(db.scalars(select(M.KV.key).where(M.KV.ns == ASKED).limit(500))):
        r = db.get(M.KV, (ASKED, uid)); u = db.get(M.User, uid)
        if not r: continue
        if not u or r.value.get("at", 0) < now - KEEP: db.delete(r); db.commit(); continue
        p = C.point(_look(db, u)[1])
        if p.get("lat") is None or not D.on(db, u, "shopLiveMap"): continue
        d = district_at(db, p["lat"], p["lng"])
        if _n(db, "liveTellBuyers", district=d) != 1: continue
        free = free_near(db, p["lat"], p["lng"], 5, uid)
        if not free or not near(p["lat"], p["lng"], 5, u, db)["items"] or not _may(db, uid, "buyer", most(d=d)): continue
        db.delete(r); k = len(free); B.tell(db, uid, "Quick is ready again", f"{k} {'delivery person is' if k == 1 else 'delivery people are'} free near your address", "ShopHome", ""); db.commit(); n += 1
    for key in list(db.scalars(select(M.KV.key).where(M.KV.ns == NS, M.KV.key.endswith(f":{h}")).limit(2000))):
        a, b, _ = (int(x) for x in key.split(":")); lat, lng = (a + .5) * .02, (b + .5) * .02; k = people(db, lat, lng)
        if k is None: continue
        box = lambda t: (t.lat.between(a * .02, (a + 1) * .02), t.lng.between(b * .02, (b + 1) * .02))  # noqa: E731
        for s in db.scalars(select(ST).where(ST.state == "open", *box(ST)).limit(200)):
            if _n(db, "liveTellStores", s) != 1 or _n(db, "liveStores", s) != 1 or not B.open_now(s, now)["open"] or not D.on(db, db.get(M.User, s.owner_id), "shopLiveMap") or not _may(db, s.owner_id, "store", most(s)): continue
            f = len(free_near(db, s.lat, s.lng, 5)); B.tell(db, s.owner_id, _people(k), f"{f} delivery {'person is' if f == 1 else 'people are'} free" if f else "Is your stock right?", "ShopStoreOrders", s.id); n += 1
        for x in db.scalars(select(ShopDriver).where(ShopDriver.state == "open", ShopDriver.on_since.is_(None), ShopDriver.store_id.is_(None), *box(ShopDriver)).limit(200)):
            d = district_at(db, x.lat, x.lng); u = db.get(M.User, x.user_id)
            if _n(db, "liveTellDrivers", district=d) != 1 or _n(db, "liveJobs", district=d) != 1 or not D.on(db, u, "shopLiveMap") or not _may(db, x.user_id, "driver", most(d=d)): continue
            B.tell(db, x.user_id, "Your area is busy", f"{_people(k)}. Going online gives a better chance, not a promise", "DriverWork", ""); n += 1
        db.commit()
    return n
def sweep(db: Session) -> int:
    """Once a minute is enough, whoever runs it first."""
    k = f"shoplive:clock:{M.now_ms() // B.MIN}"
    if cache.peek(k): return 0
    cache.put(k, 1, 120); _clean(db); db.commit(); return alerts(db)


# ---------------------------------------------------------------- the addresses
@router.get("/shop/live")
def live(lat: float | None = Query(None, ge=-90, le=90), lng: float | None = Query(None, ge=-180, le=180), km: int = Query(5, ge=1, le=50), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The point is used for this answer; only a rough square of about 2 km is counted, without who."""
    from . import shop_cart as C
    from .map_shapes import map_tiles
    from .routes_shop import _look, near
    _need(db, u); again = _n(db, "liveAgainS")
    if lat is None or lng is None: a = C.point(_look(db, u)[1]); lat, lng = a.get("lat"), a.get("lng")
    if lat is None or lng is None: return {"map": None, "stores": [], "drivers": [], "free": None, "times": [], "again": again, "tell": _asked(db, u.id)}
    stores = near(lat, lng, km, u, db)["items"]; district = district_at(db, lat, lng); show = _n(db, "liveDrivers", district=district) == 1; free = free_near(db, lat, lng, km, u.id) if show else []
    out = {"map": map_tiles(db), "stores": [{**s, "minutes": store_minutes(db, s["id"])} for s in stores], "drivers": free[:60], "free": len(free) if show else None, "times": times(db, district), "again": again, "tell": _asked(db, u.id)}
    looked(db, u.id, lat, lng, not stores or show and not free); db.commit(); return out

class TellIn(BaseModel): on: bool
@router.post("/shop/live/tell")
def tell_me(b: TellIn, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    """"Tell me when Quick is ready again": one notice, then it is over. Nothing else is kept than that they asked; the place is their own delivery address, read when needed."""
    from . import shop_cart as C
    from .routes_shop import _look
    if b.on:
        _need(db, u)
        if C.point(_look(db, u)[1]).get("lat") is None: raise HTTPException(409, "Add your address first")
        r = kv_lock(db, ASKED, u.id); r.value = {"at": M.now_ms()}
    elif r := db.get(M.KV, (ASKED, u.id)): db.delete(r)
    db.commit(); return {"tell": b.on}

@router.get("/shop/live/interest")
def interest(storeId: str | None = Query(None, max_length=40), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); x = B.store_of(db, u, storeId) if storeId else db.get(ShopDriver, u.id)
    if not x: raise HTTPException(404, "Not found")
    show = _n(db, "liveStores", x) if storeId else _n(db, "liveJobs", district=district_at(db, x.lat, x.lng) if x.lat is not None else None)
    return {"people": people(db, x.lat, x.lng) if show == 1 and x.lat is not None and x.lng is not None else None, "minutes": 60}
