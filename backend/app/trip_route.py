"""Directions by vehicle inside the map, and the trip cost calculator (owner yes 14 Dec 2026, all of India). Both OFF, two switches of Places and travel.

Directions come from our own road server (Valhalla, MIT, on open map data): its address is TRAVEL_ROUTER_URL on the server or, when that is empty,
the optional box in the admin (a public https address; owner 16 Dec). No company is asked that the staff did not choose. Without it the app opens the phone's own map. The two points are used for the answer only: not stored, not written to a log.
Prices are what the staff typed, with the day they typed them; nothing typed = nothing shown, and the person types their own. No toll amount is ever guessed."""
import logging, os, time
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .geo_india import STATES
from .security import audit, current_user
from .perms import perm
from .travel import Side, _need, km, may
from .config_resolver import BASE
from .feature_registry import META

router = APIRouter(tags=["travel"]); log = logging.getLogger(__name__)
READ = perm("config"); WRITE = perm("config")      # named here so the static guard check sees it (test_staff_access)
STATE_NAMES = {c: n for c, n, *_ in STATES}
Fuel = Literal["petrol", "diesel", "cng", "ev"]; FUELS = ("petrol", "diesel", "cng", "ev")
By = Literal["walk", "two", "auto", "car", "bus"]
# how the road server should think: a three-wheeler keeps off expressways like a scooter does
COSTING = {"walk": "pedestrian", "two": "motorcycle", "auto": "motor_scooter", "car": "auto", "bus": "bus"}
MOST_KM = {"walk": 60, "two": 3000, "auto": 300, "car": 4500, "bus": 4500}
PER_HOUR, MAX_STEPS = 120, 400
STOPS, MOST_STOPS = "routeStops", 8      # places on the way, in the person's own order (owner's VibeMap list, 27 Dec; OFF)
BASE["features"].setdefault(STOPS, False); META[STOPS] = ("glow", "vibeloop2", "normal", ["travel", "travelMap", "travelRoute"])
# Typical figures to start from; the person changes them, and the staff edit the list. Not a claim by any maker.
VEHICLES = [{"id": i, "kind": k, "name": n, "fuel": f, "per": p, "tank": t} for i, k, n, f, p, t in (
    ("splendor", "two", "Everyday bike", "petrol", 60, 9.8), ("activa", "two", "Scooter", "petrol", 45, 5.3), ("classic350", "two", "Big bike (350 cc)", "petrol", 35, 13), ("ola-s1-pro", "two", "Electric scooter", "ev", 30, 4),
    ("auto-cng", "auto", "Auto (CNG)", "cng", 35, 4), ("swift", "car", "Small car", "petrol", 20, 37), ("ertiga-cng", "car", "7-seat car (CNG)", "cng", 22, 10), ("creta-d", "car", "SUV (diesel)", "diesel", 18, 50),
    ("nexon-ev", "car", "Electric car", "ev", 7, 40), ("innova", "car", "Big family car (diesel)", "diesel", 12, 55), ("ace", "car", "Small goods carrier (diesel)", "diesel", 18, 30), ("traveller", "bus", "Tempo traveller", "diesel", 10, 70))]


def _server() -> str:
    u = os.environ.get("TRAVEL_ROUTER_URL", "").strip().rstrip("/"); return u if u.startswith(("http://", "https://")) else ""
def router_url(db: Session | None = None) -> str:
    """The server's own setting first, then the admin's box. Empty: the app opens the phone's own map."""
    if u := _server(): return u
    if db is None:
        from .db import SessionLocal
        with SessionLocal() as s: return router_url(s)
    u = _kv(db).get("roadServer"); return u if isinstance(u, str) and u.startswith("https://") else ""

def _kv(db: Session) -> dict:
    r = db.get(M.KV, ("settings", "travelCost")); return r.value if r is not None and isinstance(r.value, dict) else {}

def vehicles(db: Session) -> list[dict]:
    v = _kv(db).get("vehicles"); return v if isinstance(v, list) and v else VEHICLES


# ---------- trip cost ----------
@router.get("/travel/cost")
def cost(state: str = "", side: Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Vehicles, and the fuel prices the staff typed for this state (else for all India, else none). The sum is done on the phone, so it also works without internet."""
    _need(db, u, "travelCost", side); p = _kv(db).get("prices") or {}; st = state.upper()
    row = p.get(st) or p.get("IN")
    return {"vehicles": vehicles(db), "price": row, "priceFor": st if p.get(st) else "IN" if row else None, "states": [{"code": c, "name": n} for c, n in sorted(STATE_NAMES.items(), key=lambda x: x[1])], "directions": bool(router_url(db)) and may(db, u, "travelRoute", side)}


# ---------- directions ----------
class Pt(BaseModel): lat: float = Field(ge=6, le=38); lng: float = Field(ge=68, le=98)      # India
class RouteIn(BaseModel):
    start: Pt; to: Pt; by: By = "car"; avoidTolls: bool = False; side: Side = "glow"
    via: list[Pt] = Field(default_factory=list, max_length=MOST_STOPS)
    lang: str = Field("en-IN", pattern=r"^[a-z]{2}(-[A-Z]{2})?$")

TURN = {**{t: "start" for t in (1, 2, 3)}, **{t: "end" for t in (4, 5, 6)}, **{t: "right" for t in (9, 10, 11, 18, 20, 23)}, **{t: "left" for t in (14, 15, 16, 19, 21, 24)}, **{t: "turnback" for t in (12, 13)}, 26: "circle", 27: "circle", 28: "ferry", 29: "ferry"}

def _nums(s: str) -> list[int]:
    out, r, sh = [], 0, 0
    for ch in s:
        b = ord(ch) - 63; r |= (b & 31) << sh; sh += 5
        if b < 32: out.append(~(r >> 1) if r & 1 else r >> 1); r = sh = 0
    return out

def _one_line(shapes: list[str]) -> tuple[str, list[int]]:
    """The lines of the legs as one encoded line, and at which point of it each leg begins."""
    out, first, n, la, ln = [], [], 0, 0, 0
    def put(v: int):
        v = ~(v << 1) if v < 0 else v << 1
        while v >= 32: out.append(chr((32 | (v & 31)) + 63)); v >>= 5
        out.append(chr(v + 63))
    for s in shapes:
        a = _nums(s); y = x = 0; first.append(n)
        for i in range(0, len(a) - 1, 2): y += a[i]; x += a[i + 1]; put(y - la); put(x - ln); la, ln = y, x; n += 1
    return "".join(out), first

def _way(t: dict) -> dict:
    """One way from the road server's answer, in our own shape. Raises on anything we don't understand."""
    legs = t["legs"]; s = t["summary"]; line, first = (str(legs[0]["shape"]), [0]) if len(legs) == 1 else _one_line([str(x["shape"]) for x in legs])
    steps = [{"text": str(m.get("instruction") or "")[:200], "turn": TURN.get(m.get("type"), "straight"), "m": round(float(m.get("length") or 0) * 1000), "s": round(float(m.get("time") or 0)), "at": first[i] + int(m.get("begin_shape_index") or 0), "toll": bool(m.get("toll"))} for i, m in [(i, m) for i, leg in enumerate(legs) for m in leg["maneuvers"]][:MAX_STEPS]]
    return {"km": round(float(s["length"]), 2), "min": max(1, round(float(s["time"]) / 60)), "toll": bool(s.get("has_toll")), "ferry": bool(s.get("has_ferry")), "highway": bool(s.get("has_highway")), "line": line, "steps": steps, **({"stops": [{"km": round(float(x["summary"]["length"]), 2), "min": max(1, round(float(x["summary"]["time"]) / 60))} for x in legs]} if len(legs) > 1 else {})}

def ask(b: RouteIn, wait: float = 12) -> list[dict]:
    import httpx
    opts = {"use_tolls": 0.0} if b.avoidTolls and b.by != "walk" else {}
    body = {"locations": [{"lat": p.lat, "lon": p.lng} for p in (b.start, *b.via, b.to)], "costing": COSTING[b.by], "units": "kilometers", "language": b.lang, **({} if b.via else {"alternates": 2}), **({"costing_options": {COSTING[b.by]: opts}} if opts else {})}
    url = router_url()
    if not _server():
        from .safe_links import outbound_problem
        if not url or outbound_problem(url): log.warning("road server address refused"); raise HTTPException(503, "Directions aren't available right now. Try again in a moment.", headers={"Retry-After": "30"})
    try: r = httpx.post(url + "/route", json=body, timeout=wait, follow_redirects=False)
    except httpx.TimeoutException: raise HTTPException(503, "Directions are slow right now. Try again in a moment.", headers={"Retry-After": "30"})
    except httpx.HTTPError: log.warning("road server not reachable"); raise HTTPException(503, "Directions aren't available right now. Try again in a moment.", headers={"Retry-After": "30"})
    if r.status_code == 400: raise HTTPException(404, "No road found between these two places for this vehicle.")
    try:
        r.raise_for_status(); j = r.json()
        return [_way(j["trip"])] + [_way(a["trip"]) for a in (j.get("alternates") or [])[:2]]
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError): log.warning("road server answered something else"); raise HTTPException(503, "Directions aren't available right now. Try again in a moment.", headers={"Retry-After": "30"})

@router.post("/travel/route")
def route(b: RouteIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "travelMap", b.side); _need(db, u, "travelRoute", b.side)
    if not router_url(db): raise HTTPException(503, "Directions aren't set up on this server yet.")
    if b.via:
        from .realtime import feature
        if feature(db, u, STOPS) is not True: raise HTTPException(403, "This isn't available right now")
    all_ = [b.start, *b.via, b.to]
    if sum(km(p.lat, p.lng, q.lat, q.lng) for p, q in zip(all_, all_[1:])) > MOST_KM[b.by]: raise HTTPException(422, "That is too far to walk. Choose a vehicle." if b.by == "walk" else "That is too far for this vehicle.")
    from .ratelimit import _deny, limiter
    if (retry := limiter.hit(f"route:{u.id}", PER_HOUR, 3600)): _deny(retry)
    db.commit()      # no connection is held while the road server works
    from .vibemap import counted
    t0 = time.perf_counter(); said = True      # "no road between these two" is an answer
    try: ways = ask(b)
    except HTTPException as e: said = e.status_code == 404; raise
    finally: counted("road", said, (time.perf_counter() - t0) * 1000)
    return {"by": b.by, "ways": ways, "credit": __import__("app.map_shapes", fromlist=["x"]).CREDIT, "live": False}      # live False: no traffic, road work or weather


# ---------- admin ----------
class Price(BaseModel): petrol: float | None = Field(None, gt=0, le=1000); diesel: float | None = Field(None, gt=0, le=1000); cng: float | None = Field(None, gt=0, le=1000); ev: float | None = Field(None, gt=0, le=1000)
class PriceIn(BaseModel): state: str = Field(pattern=r"^[A-Za-z]{2}$"); price: Price
class Vehicle(BaseModel):
    id: str = Field(min_length=2, max_length=24, pattern=r"^[\w-]+$"); kind: Literal["two", "auto", "car", "bus"]; name: str = Field(min_length=2, max_length=40); fuel: Fuel
    per: float = Field(gt=0, le=200); tank: float = Field(gt=0, le=1000)
class VehiclesIn(BaseModel): vehicles: list[Vehicle] = Field(max_length=100)

def _admin(db: Session) -> dict:
    v = _kv(db); return {"roadServer": bool(router_url(db)), "roadServerFixed": bool(_server()), "roadServerUrl": "" if _server() else router_url(db), "prices": v.get("prices") or {}, "vehicles": vehicles(db), "ownVehicles": bool(v.get("vehicles")), "states": [{"code": "IN", "name": "All India"}] + [{"code": c, "name": n} for c, n in sorted(STATE_NAMES.items(), key=lambda x: x[1])]}

def _save(db: Session, a: M.User, what: str, note: str, **new):
    from .settings_guard import hold_settings
    hold_settings(db); r = db.get(M.KV, ("settings", "travelCost"), populate_existing=True)
    db.merge(M.KV(ns="settings", key="travelCost", value={**(r.value if r is not None and isinstance(r.value, dict) else {}), **new})); audit(db, a.handle, what, note); db.commit(); return _admin(db)

@router.get("/admin/travel/cost")
def admin_cost(a: M.User = Depends(READ), db: Session = Depends(get_db)): return _admin(db)

@router.put("/admin/travel/cost/price")
def set_price(b: PriceIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """One state's prices, or IN for all India. All four empty removes the row."""
    st = b.state.upper()
    if st != "IN" and st not in STATE_NAMES: raise HTTPException(422, "Unknown state")
    from .settings_guard import hold_settings
    hold_settings(db); p = dict(_kv(db).get("prices") or {}); row = {k: v for k, v in b.price.model_dump().items() if v is not None}
    if row: p[st] = {**row, "at": M.now_ms()}
    else: p.pop(st, None)
    return _save(db, a, "travel.prices", f"{st}: {', '.join(f'{k} {v}' for k, v in row.items()) or 'removed'}", prices=p)

@router.put("/admin/travel/cost/vehicles")
def set_vehicles(b: VehiclesIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """The whole list. An empty one puts the starting list back."""
    if len({v.id for v in b.vehicles}) != len(b.vehicles): raise HTTPException(422, "Two vehicles have the same ID")
    return _save(db, a, "travel.vehicles", f"{len(b.vehicles)} vehicles", vehicles=[v.model_dump() for v in b.vehicles])

class RoadIn(BaseModel): url: str = Field("", max_length=200, pattern=r"^(https://[A-Za-z0-9.-]+(:\d{1,5})?(/[A-Za-z0-9._~/-]*)?)?$")

@router.put("/admin/travel/route/server")
def set_road(b: RoadIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """Optional. The start and end of a trip go to this address, so it must be a road server (Valhalla) of our own. Empty: the phone's own map app, as before."""
    if _server(): raise HTTPException(409, "The address is set on the server itself (TRAVEL_ROUTER_URL), so this box isn't used")
    u = b.url.rstrip("/")
    if u:
        from .safe_links import outbound_problem
        if no := outbound_problem(u): raise HTTPException(422, no)
    return _save(db, a, "travel.road", u or "removed", roadServer=u)

@router.post("/admin/travel/route/test")
def test_route(a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """Bengaluru to Mysuru by car, so the staff see that the road server answers. Two fixed public places."""
    if not router_url(db): return {"ok": False, "says": "No road server is set (the box above, or TRAVEL_ROUTER_URL on the server). Directions open the phone's own map app."}
    db.commit()
    try: w = ask(RouteIn(start=Pt(lat=12.9767, lng=77.5713), to=Pt(lat=12.3052, lng=76.6552)))[0]
    except HTTPException as e: return {"ok": False, "says": str(e.detail)}
    return {"ok": True, "says": f"Bengaluru to Mysuru by car: {w['km']} km, {w['min']} min"}
