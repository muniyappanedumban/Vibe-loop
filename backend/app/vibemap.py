"""VibeMap control centre (owner's list, 27 Dec 2026): one admin page over the map parts that are there, and Google Maps as an optional second source under them.
Nothing here is a second map, a second list of places or a second set of switches: every line names the switch, the setting and the counter that already decide.

  GET /admin/vibemap                 each service: its switches, who answers it, is it ready, what is wrong; use today; Google; the last changes
  GET /admin/vibemap/report          one day, a week or a month in plain lines: questions, no answers, money, changes, what needs a look; also RAJI's
  PUT /admin/vibemap/switch          {key, on, sure}: through the settings layer, like every switch
  PUT /admin/vibemap/source          {service, where, name, on}: another source for one state, one town or one app. The same settings layers, nothing of its own

Google (routes_places.py asks google() before each question). It is asked only when ALL of it is true: mapGoogle is ON, the switch of that one service is ON, a Google key is
saved (Admin > All keys, encrypted), staff typed how many questions a day are allowed, what one costs and how much a month (Vibe Connect, plug "maps"; 0 or empty = none,
never "no limit"), and a SECOND person said yes to exactly these limits (KV "vibemap"/"opened"; raised limits need a new yes, wherever they were raised). The caps on money,
the emergency stop and the counting are Vibe Connect's (connect.py). VibeMap is always asked first; Google's terms don't let its answers be drawn on another map or be
kept, so an answer from Google goes out as words with its credit, without a position, and no picture of it is kept here."""
import re, time
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from . import connect as K
from . import makerchecker as MC
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_put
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
    "address": ("Address of a point", "The name of an area from a point, never a house", ("places", "myPlaces", "pinMove"), "address"),
    "road": ("Directions", "The road, the kilometres and about how long", ("travelRoute", "routeStops", "mapChoice", "bookingWay", "arriveSpots"), None),
    "near": ("Near me", "Food, shops, fuel, cash and health around a person", ("travelNearMe", "travelParking", "travelChargers"), None),
    "live": ("Live location in a chat", "A person shares where they are with one chat, for a set time", ("liveLocation", "onMyWay", "liveSeen"), None),
    "chat": ("Places in a chat", "A place, or a way from one place to another, sent as a card in a chat", ("travelSendPlace", "placeWay"), None),
    "track": ("Orders and rides on the map", "Where an order or a ride is, only while it is on the way", ("shopLiveMap", "liveEta"), None),
    "zones": ("Areas drawn on the map", "Circles and shapes that switches, limits and ads can use", ("mapZones",), None),
    "offline": ("Maps without internet", "A city kept on the phone", ("travelOfflineMap",), None),
    "three": ("3D", "Cities in 3D and the tilted map", ("travelCity3d", "travelMap3d"), None),
    "suggest": ("Corrections by people", "A missing place, or a mistake on one; staff check it first", ("travelSuggest", "travelReviews"), None),
}
OPENED = ("vibemap", "opened"); LIMITS = {"dailyCallQuota": "questions a day", "callCostPaise": "price of a question", "monthlySpendCapPaise": "budget for a month"}
WHERE = {"state": "state", "city": "town", "device": "app"}; APPS = {"android": "Android", "ios": "iPhone", "web": "Website"}
KEYS = {k for s in SERVICES.values() for k in s[2]} | {MASTER, *GOOGLE.values()}
SLOW_MS, MANY = 3000, 5


# ---------- Google, asked by routes_places ----------
def _stop(db: Session, service: str, f: dict) -> str | None:
    """Why Google may not be asked now; None: it may."""
    from .routes_places import google_key
    if f.get(MASTER) is not True: return "Google Maps is off"
    if f.get(GOOGLE[service]) is not True: return "This part is off"
    if not google_key(db): return "No Google key is saved"
    p = K.policy(db, PLUG)
    if m := _missing(p): return m
    if not _agreed(db, p): return "A second person has not said yes to these limits"
    return K.allow(db, PLUG, cost_paise=p["callCostPaise"])

def _missing(p: dict) -> str | None: return next((f"The {w} is not set" for k, w in LIMITS.items() if not p[k]), None)

def _agreed(db: Session, p: dict) -> bool:
    """The yes covers lower limits, never higher ones. A lower price of a question would let the same budget buy more: a new yes too."""
    r = db.get(M.KV, OPENED); v = r.value if r else {}
    return bool(v) and p["dailyCallQuota"] <= v["dailyCallQuota"] and p["monthlySpendCapPaise"] <= v["monthlySpendCapPaise"] and p["callCostPaise"] >= v["callCostPaise"]

def google(db: Session, u: M.User, service: str) -> str | None:
    """The key when Google may be asked for this person and service, else None. Whoever asks says how it went: counted()."""
    from .config_resolver import features_of
    from .feature_registry import CLIENT
    from .routes_places import google_key
    return google_key(db) if _stop(db, service, features_of(db, u, client=CLIENT.get())) is None else None      # the app asking counts: a source can be for one app

def ask(db: Session, get, url: str, params: dict, timeout: float):
    """One question to Google, counted whether it was answered or not. Errors go on to the caller."""
    cost = K.policy(db, PLUG)["callCostPaise"]; db.commit(); t0 = time.perf_counter(); ok = False      # nothing is held while Google is asked
    try:
        r = get(url, params=params, timeout=timeout); ok = r.status_code == 200
        if ok and "json" in r.headers.get("content-type", "json"): ok = r.json().get("status", "OK") in ("OK", "ZERO_RESULTS")
        return r
    finally: K.record(PLUG, ok, (time.perf_counter() - t0) * 1000, cost)      # a question without an answer may be on the bill too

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
        g = K.usage(PLUG); p = K.policy(db, PLUG); q, cap = p["dailyCallQuota"], p["monthlySpendCapPaise"]
        for s, key in GOOGLE.items():
            if f.get(key) is True and (w := _stop(db, s, f)): out.append({"service": "google", "say": f"Google Maps is on but is not asked: {w[0].lower()}{w[1:]}"}); break
        if q and g["calls"] * 10 >= q * 8: out.append({"service": "google", "say": f"Google Maps: {g['calls']} of {q} questions of today are used"})
        if cap and g["monthSpendPaise"] * 10 >= cap * 8: out.append({"service": "google", "say": f"Google Maps: {g['monthSpendPaise'] * 100 // cap}% of the budget for this month is used"})
        if g["failures"] >= MANY and g["failures"] * 4 >= g["calls"]: out.append({"service": "google", "say": f"Google Maps: {g['failures']} of {g['calls']} questions had no answer today"})
    return out

def _choices(db: Session) -> list[dict]:
    """Where a source is not as for everybody: one state, town or app."""
    from .config_resolver import layers
    of = {k: s for s, k in GOOGLE.items()}; out = []
    for layer, v in sorted(layers(db).items()):
        way, _, name = layer.partition(":"); f = v.get("features") if isinstance(v, dict) else None
        if way in WHERE and isinstance(f, dict): out += [{"service": of[k], "where": way, "name": name, "say": f"{WHERE[way]} {APPS.get(name, name.replace('-', ' ').title())}", "on": f[k] is True} for k in GOOGLE.values() if k in f]
    return out

def _waiting(db: Session) -> dict | None:
    from .makerchecker import ApprovalRequest as R
    r = db.scalar(select(R).where(R.target == "vibemap.open", R.status == "pending").order_by(R.at.desc()).limit(1))
    return {"by": r.requested_handle, "at": r.at} if r else None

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
                       "price": p["callCostPaise"], "perMonth": p["monthlySpendCapPaise"], "month": g["monthSpendPaise"], "agreed": _agreed(db, p), "waiting": _waiting(db), "choices": _choices(db),
                       "today": g["calls"], "failures": g["failures"], "ms": g["p50Ms"], "here": g["scope"] != "shared", "emergency": bool(K.global_state(db).get("emergencyOff"))}}

@router.get("/admin/vibemap")
def overview(a: M.User = Depends(READ), db: Session = Depends(get_db)): return _view(db)

def report_lines(db: Session, days: int) -> list[str]:
    """Counted numbers only: no person, no place, nothing guessed. What was not counted is said."""
    n = lambda x: f"{x:,}"  # noqa: E731
    out = []; here = False
    for p, name in (("vibemap-search", "Search"), ("vibemap-road", "Directions"), (PLUG, "Google Maps")):
        u = K.days(p, days); here = here or u["scope"] != "shared"
        if u["calls"]: out.append(f"{name}: {n(u['calls'])} questions, {n(u['failures'])} without an answer" + (f", ₹{u['spendPaise'] / 100:.2f} counted" if p == PLUG else ""))
        else: out.append(f"{name}: no question counted")
    k = db.scalar(select(func.count()).select_from(M.Audit).where(or_(M.Audit.action.like("vibemap.%"), M.Audit.action == "map_guard.areas", M.Audit.action == "config.zones"), M.Audit.at >= M.now_ms() - days * 86_400_000)) or 0
    out.append(f"Changes to the map by staff: {n(k)}")
    p = problems(db); out += [f"Needs a look: {x['say']}" for x in p] or ["Nothing needs a look now"]
    if here: out.append("Counted on this server only, since its last start")
    return out

@router.get("/admin/vibemap/report")
def report(days: Literal["1", "7", "30"] = "1", a: M.User = Depends(READ), db: Session = Depends(get_db)): return {"days": int(days), "lines": report_lines(db, int(days))}

class SwitchIn(BaseModel): key: str; on: bool; sure: bool = False

@router.put("/admin/vibemap/switch")
def switch(b: SwitchIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """For everybody. A state, a city, a plan or one person: All switches, as for every other switch."""
    from .travel import _set
    if b.key not in KEYS: raise HTTPException(422, "Unknown switch")
    if b.on and b.key in (MASTER, *GOOGLE.values()):
        from .routes_places import google_key
        if not google_key(db): raise HTTPException(409, "Save the Google Maps key first (All keys)")
        p = K.policy(db, PLUG)
        if m := _missing(p): raise HTTPException(409, f"{m}. Set the three limits first")
        if not _agreed(db, p):
            if b.key != MASTER: raise HTTPException(409, "First switch Google Maps on: a second person says yes to the limits")
            if _waiting(db): raise HTTPException(409, "This already waits for a second person (Approvals)")
            say = f"Open Google Maps as a second source: at most {p['dailyCallQuota']} questions a day, ₹{p['callCostPaise'] / 100:.2f} each, ₹{p['monthlySpendCapPaise'] / 100:.2f} a month"
            if g := MC.gate(db, a, "policy", "vibemap.open", {"by": a.id, **{k: p[k] for k in LIMITS}}, p["monthlySpendCapPaise"], say, always=True): return g      # always two people, also for the owner: it is a bill
    if not b.on and not b.sure and b.key in SERVICES["track"][2] + SERVICES["live"][2]:
        r = _running(db); n = r["live"] if b.key in SERVICES["live"][2] else r["orders"] + r["rides"]
        if n: raise HTTPException(409, {"code": "under_way", "n": n, "message": f"{n} on the way right now. Their map stops when this is off."})
    _set(db, "base", b.key, b.on, a); audit(db, a.handle, "vibemap.switch", f"{b.key} {'on' if b.on else 'off'}"); db.commit(); return _view(db)


@MC.register("vibemap.open")
def _open(db: Session, b: dict, approver: M.User) -> dict:
    """The second person said yes. Only to the limits they read: when these changed meanwhile, nothing is opened."""
    from .travel import _set
    p = K.policy(db, PLUG)
    if any(p[k] != b[k] for k in LIMITS): raise HTTPException(409, "The limits changed after this was asked for. Nothing was opened: ask again")
    _set(db, "base", MASTER, True, approver); kv_put(db, *OPENED, {**{k: b[k] for k in LIMITS}, "by": b["by"], "yes": approver.id, "at": M.now_ms()})
    audit(db, approver.handle, "vibemap.open", "Google Maps opened with limits"); db.commit(); return {"ok": True}

class SourceIn(BaseModel): service: str; where: str; name: str; on: bool | None

@router.put("/admin/vibemap/source")
def source(b: SourceIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """on None: as for everybody. A question is answered by one source from start to end; roads and jobs under way are VibeMap's always, so no job changes its source."""
    from .travel import _set
    name = re.sub(r"\s+", "-", b.name.strip().lower())[:40]
    if b.service not in GOOGLE or b.where not in WHERE or not re.fullmatch(r"[a-z0-9-]{2,40}", name) or (b.where == "device" and name not in APPS): raise HTTPException(422, "Choose a part and a state, a town or an app")
    if b.on is not None and b.where != "device":
        c = M.User.state if b.where == "state" else M.User.city      # as people have it in their profile: a wrong spelling would change nothing, silently
        if db.scalar(select(select(M.User.id).where(func.replace(func.lower(func.trim(c)), " ", "-") == name).exists())) is not True: raise HTTPException(422, f"Nobody has this {WHERE[b.where]} in their profile. Check the spelling")
    if b.on and not _agreed(db, K.policy(db, PLUG)): raise HTTPException(409, "First switch Google Maps on: a second person says yes to the limits")
    _set(db, f"{b.where}:{name}", GOOGLE[b.service], b.on, a)
    audit(db, a.handle, "vibemap.source", f"{b.service} {WHERE[b.where]} {name}: {'as for everybody' if b.on is None else 'on' if b.on else 'off'}"); db.commit(); return _view(db)
