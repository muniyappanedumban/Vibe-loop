"""VibeMap control centre (owner's list, 27 Dec 2026): one admin page over the map parts that are there, and Google Maps as an optional second source under them.
Nothing here is a second map, a second list of places or a second set of switches: every line names the switch, the setting and the counter that already decide.

  GET /admin/vibemap                 each service: its switches, who answers it, is it ready, what is wrong; use today; Google; the last changes
  PUT /admin/vibemap/switch          {key, on, sure}: through the settings layer, like every switch

Google (routes_places.py asks google() before each question). It is asked only when ALL of it is true: mapGoogle is ON, the switch of that one service is ON, a Google key is
saved (Admin > All keys, encrypted), and staff typed how many questions a day are allowed (Vibe Connect, plug "maps"; 0 or empty = none, never "no limit"). The caps on money,
the emergency stop and the counting are Vibe Connect's (connect.py). VibeMap is always asked first; Google's terms don't let its answers be drawn on another map or be
kept, so an answer from Google goes out as words with its credit, without a position, and no picture of it is kept here."""
import time
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from . import connect as K
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .security import audit

router = APIRouter(tags=["vibemap"]); READ = perm("config.read"); WRITE = perm("config.write")
MASTER, PLUG, CREDIT = "mapGoogle", "maps", "Google Maps"
GOOGLE = {"search": "mapGoogleSearch", "address": "mapGoogleAddress", "picture": "mapGooglePicture"}
for _k in (MASTER, *GOOGLE.values()): BASE["features"].setdefault(_k, False); META.setdefault(_k, ("glow", "vibeloop2", "normal", [] if _k == MASTER else [MASTER]))

# id: name, what it does, its switches (the first one opens it), the Google service beside it
SERVICES = {
    "map": ("Map", "Streets and places to look at", ("travel", "travelMap"), "picture"),
    "search": ("Search", "Streets, shops, areas and villages by name", ("travelStreets", "travelVillages"), "search"),
    "address": ("Address of a point", "The name of an area from a point, never a house", ("places",), "address"),
    "road": ("Directions", "The road, the kilometres and about how long", ("travelRoute", "mapChoice"), None),
    "near": ("Near me", "Food, shops, fuel, cash and health around a person", ("travelNearMe", "travelParking", "travelChargers"), None),
    "live": ("Live location in a chat", "A person shares where they are with one chat, for a set time", ("liveLocation", "onMyWay"), None),
    "chat": ("Places in a chat", "A place sent as a card in a chat", ("travelSendPlace",), None),
    "track": ("Orders and rides on the map", "Where an order or a ride is, only while it is on the way", ("shopLiveMap", "liveEta"), None),
    "zones": ("Areas drawn on the map", "Circles and shapes that switches, limits and ads can use", ("mapZones",), None),
    "offline": ("Maps without internet", "A city kept on the phone", ("travelOfflineMap",), None),
    "three": ("3D", "Cities in 3D and the tilted map", ("travelCity3d", "travelMap3d"), None),
    "suggest": ("Corrections by people", "A missing place, or a mistake on one; staff check it first", ("travelSuggest", "travelReviews"), None),
}
KEYS = {k for s in SERVICES.values() for k in s[2]} | {MASTER, *GOOGLE.values()}
SLOW_MS, MANY = 3000, 5


# ---------- Google, asked by routes_places ----------
def _stop(db: Session, service: str, f: dict) -> str | None:
    """Why Google may not be asked now; None: it may."""
    from .routes_places import google_key
    if f.get(MASTER) is not True: return "Google Maps is off"
    if f.get(GOOGLE[service]) is not True: return "This part is off"
    if not google_key(db): return "No Google key is saved"
    if not K.policy(db, PLUG)["dailyCallQuota"]: return "No number of questions a day is set"
    return K.allow(db, PLUG)

def google(db: Session, u: M.User, service: str) -> str | None:
    """The key when Google may be asked for this person and service, else None. Whoever asks says how it went: counted()."""
    from .config_resolver import resolve
    from .routes_places import google_key
    return google_key(db) if _stop(db, service, resolve(db, u)["features"]) is None else None

def ask(db: Session, get, url: str, params: dict, timeout: float):
    """One question to Google, counted whether it was answered or not. Errors go on to the caller."""
    db.commit(); t0 = time.perf_counter(); ok = False      # nothing is held while Google is asked
    try:
        r = get(url, params=params, timeout=timeout); ok = r.status_code == 200
        if ok and "json" in r.headers.get("content-type", "json"): ok = r.json().get("status", "OK") in ("OK", "ZERO_RESULTS")
        return r
    finally: K.record(PLUG, ok, (time.perf_counter() - t0) * 1000)

def counted(service: str, ok: bool, ms: float = 0) -> None: K.record(f"vibemap-{service}", ok, ms)      # our own services, in the same counters


# ---------- the admin's page ----------
def _running(db: Session) -> dict:
    """How many are on the way now. Numbers only: no person, no place."""
    from .lift import L, O
    from .shop_drivers import LIVE, ShopJob
    n = lambda s: int(db.scalar(s) or 0)  # noqa: E731
    now = M.now_ms(); live = sum(1 for v in db.scalars(select(M.KV.value).where(M.KV.ns == "liveloc")) if not v.get("end") and v.get("until", 0) > now)
    return {"live": live, "orders": n(select(func.count()).select_from(ShopJob).where(ShopJob.state.in_(LIVE))), "rides": n(select(func.count()).select_from(O).where(O.state.in_(L.HOLDS[1:])))}

def _ready(db: Session) -> dict:
    """Is what a service needs there? Asked of the settings and the tables, never guessed. (ready, words)"""
    from .geo_india import GeoPin
    from .map_shapes import map_tiles
    from .travel import TravelPlace
    from .trip_route import router_url
    tiles, road = map_tiles(db) is not None, bool(router_url(db)); yes = (True, "")
    some = lambda q: db.scalar(select(q.exists())) is True  # noqa: E731
    places = some(select(TravelPlace.id)); pins = some(select(GeoPin.pin).where(GeoPin.lat.isnot(None)))
    m = yes if tiles else (False, "No map background is set: people see a plain grid with names"); p = yes if places else (False, "No places are loaded")
    return {"map": m, "search": p, "address": yes if pins else (False, "The list of post offices is not loaded"), "road": yes if road else (False, "No road server is set: directions open the phone's own map app"),
            "near": p, "offline": m, "zones": yes if pins else (False, "The list of post offices is not loaded"), "track": m, "live": m}

def _use(plug: str) -> dict:
    u = K.usage(plug); return {"calls": u["calls"], "failures": u["failures"], "ms": u["p50Ms"], "here": u["scope"] != "shared"}

def problems(db: Session, f: dict | None = None, ready: dict | None = None) -> list[dict]:
    """What needs a look, from settings and counted answers only. Also read by RAJI's desk (rji_admin.queues)."""
    from .config_resolver import resolve
    f = f or resolve(db, None)["features"]; ready = ready or _ready(db); out = []
    for k, (ok, why) in ready.items():
        if not ok and all(f.get(x) is True for x in SERVICES[k][2][:2 if k == "map" else 1]) and k != "address": out.append({"service": k, "say": f"{SERVICES[k][0]} is on, but: {why[0].lower()}{why[1:]}"})
    for k in ("road", "search"):
        u = _use(f"vibemap-{k}")
        if u["failures"] >= MANY and u["failures"] * 4 >= u["calls"]: out.append({"service": k, "say": f"{SERVICES[k][0]}: {u['failures']} of {u['calls']} questions had no answer today"})
        elif u["calls"] >= MANY and (u["ms"] or 0) > SLOW_MS: out.append({"service": k, "say": f"{SERVICES[k][0]} is slow today: usually {u['ms']} ms"})
    if f.get(MASTER) is True:
        g = K.usage(PLUG); q = K.policy(db, PLUG)["dailyCallQuota"]
        for s, key in GOOGLE.items():
            if f.get(key) is True and (w := _stop(db, s, f)): out.append({"service": "google", "say": f"Google Maps is on but is not asked: {w[0].lower()}{w[1:]}"}); break
        if q and g["calls"] * 10 >= q * 8: out.append({"service": "google", "say": f"Google Maps: {g['calls']} of {q} questions of today are used"})
        if g["failures"] >= MANY and g["failures"] * 4 >= g["calls"]: out.append({"service": "google", "say": f"Google Maps: {g['failures']} of {g['calls']} questions had no answer today"})
    return out

def _view(db: Session) -> dict:
    from .config_resolver import resolve
    from .feature_center import inventory, switch_lines
    name_of = lambda k: (switch_lines().get(k) or inventory().get(k) or {}).get("name") or k  # noqa: E731
    from .routes_places import google_key
    f = resolve(db, None)["features"]; ready = _ready(db); run = _running(db); p = K.policy(db, PLUG); sw = lambda k: {"key": k, "name": name_of(k), "on": f.get(k) is True}  # noqa: E731
    items = [{"id": i, "name": n, "does": d, "switches": [sw(k) for k in ks], "ready": ready.get(i, (True, ""))[0], "why": ready.get(i, (True, ""))[1], "google": g,
              "use": _use(f"vibemap-{i}") if i in ("road", "search") else None} for i, (n, d, ks, g) in SERVICES.items()]
    act, det = M.Audit.action, M.Audit.detail; names = act.in_(("connect.policy", "integrations.put", "integrations.test")) & det.like("%maps%")
    rows = db.scalars(select(M.Audit).where(or_(act.like("travel.%"), act.like("vibemap.%"), act == "map_guard.areas", act == "config.zones", names)).order_by(M.Audit.id.desc()).limit(15))
    g = K.usage(PLUG)
    return {"services": items, "running": run, "problems": problems(db, f, ready), "changes": [{"at": r.at, "by": r.actor, "what": r.action, "detail": r.detail[:160]} for r in rows],
            "google": {"master": sw(MASTER), "parts": [{**sw(k), "id": s, "stop": _stop(db, s, f)} for s, k in GOOGLE.items()], "key": bool(google_key(db)), "perDay": p["dailyCallQuota"], "perMinute": p["ratePerMin"],
                       "today": g["calls"], "failures": g["failures"], "ms": g["p50Ms"], "here": g["scope"] != "shared", "emergency": bool(K.global_state(db).get("emergencyOff"))}}

@router.get("/admin/vibemap")
def overview(a: M.User = Depends(READ), db: Session = Depends(get_db)): return _view(db)

class SwitchIn(BaseModel): key: str; on: bool; sure: bool = False

@router.put("/admin/vibemap/switch")
def switch(b: SwitchIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """For everybody. A state, a city, a plan or one person: All switches, as for every other switch."""
    from .travel import _set
    if b.key not in KEYS: raise HTTPException(422, "Unknown switch")
    if b.on and b.key in (MASTER, *GOOGLE.values()):
        from .routes_places import google_key
        if not google_key(db): raise HTTPException(409, "Save the Google Maps key first (All keys)")
        if not K.policy(db, PLUG)["dailyCallQuota"]: raise HTTPException(409, "First set how many questions a day Google may be asked")
    if not b.on and not b.sure and b.key in SERVICES["track"][2] + SERVICES["live"][2]:
        r = _running(db); n = r["live"] if b.key in SERVICES["live"][2] else r["orders"] + r["rides"]
        if n: raise HTTPException(409, {"code": "under_way", "n": n, "message": f"{n} on the way right now. Their map stops when this is off."})
    _set(db, "base", b.key, b.on, a); audit(db, a.handle, "vibemap.switch", f"{b.key} {'on' if b.on else 'off'}"); db.commit(); return _view(db)
