"""Lift: go, or send, with people on the way (owner yes 16 Dec 2026). features.lift and one switch for each kind, all OFF. Contract: .coord/LIFT_API.md.

  GET  /lift                      what this person may use here, and their own choices; PUT /lift/me
  POST /lift/search               people on the same way and the price for each kind; nothing is kept
  POST /lift/orders, GET /lift/orders, GET /lift/orders/{id}, POST /lift/orders/{id}/{pick, cancel, not-there}
  GET  /lift/work, POST /lift/orders/{id}/answer, POST /lift/orders/{id}/step          the driver
  POST /lift/trips, GET /lift/trips, POST /lift/trips/{id}/{go, done, cancel}          own-way drop
Others use: allow(), on_the_way(), paid(), move(), ON_STEP, running(), vehicles(), decide_vehicle(), prices and places below.

ONE DRIVER, ONE SEAT, ONCE. Locks are always taken in this order: the order, the driver's row, the trip. A seat is taken with one UPDATE that only works while enough are free, and the database refuses less than 0.
EMPTY = OFF. No price for the place, no fee set, or no checked paper of the state for a paid lift: that kind isn't offered, searched, answered or booked. The fare goes to the driver; here it is only written down."""
import json, logging, math, re, secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from . import crypto_store as C, live_eta as LE, models as M, models_lift as L, ring
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .models_shop_drivers import ShopDriver
from .ratelimit import write_limit
from .security import audit, current_user
from .shop_times import TIMES, rule

log = logging.getLogger("vibeloop.lift"); router = APIRouter(tags=["lift"]); WRITE = write_limit("lift"); LOOK = write_limit("lift_search")
O, T, V, A = L.LiftOrder, L.LiftTrip, L.LiftVehicle, L.LiftAnswer; MIN, HOUR, DAY = 60_000, 3_600_000, 86_400_000
MASTER = "lift"
PARTS = {"liftBike": ("Bike lift", "A seat behind a bike or scooter."), "liftAuto": ("Auto lift", "An auto rickshaw."), "liftCar": ("Car lift", "A car."), "liftWay": ("Own-way drop", "A driver who goes there anyway takes people along; the cost is shared."),
         "liftParcels": ("Send a parcel", "Somebody on the way brings it."), "liftFar": ("Far trips", "Out of town and far away."), "liftPlanned": ("Plan ahead", "A lift for another day or hour."), "liftOffer": ("Offer a price", "The person offers a price, the driver says yes or no."),
         "liftWomen": ("Women only", "A woman can ask for a woman who drives."), "liftTips": ("Tips", "Say thank you after it, straight to the driver."), "liftRaji": ("RAJI in Lift", "RAJI helps people and drivers."),
         "liftTimes": ("Times of a lift", "When the driver comes, when you start and when you arrive, always as \"about\".")}
SWITCH = {"bike": "liftBike", "auto": "liftAuto", "car": "liftCar", "way": "liftWay", "parcel": "liftParcels"}
BASE["features"].setdefault(MASTER, False); META.setdefault(MASTER, ("core", "vibeloop4", "normal", []))
for _k in PARTS: BASE["features"].setdefault(_k, False); META.setdefault(_k, ("core", "vibeloop4", "normal", [MASTER]))
# Times and limits, with all others in "All times in one place": the closest place wins
TIMES.update({"liftAnswerSec": (30, 10, 300, "sec", "Driver answers a lift", "Lifts"), "liftAskMin": (5, 1, 60, "min", "A request ends when nobody takes it", "Lifts"), "liftPickMin": (5, 1, 60, "min", "Person chooses after the last yes", "Lifts"), "liftPayMin": (5, 1, 30, "min", "Seat is held on the pay page", "Lifts"),
              "liftPlanAskH": (12, 1, 72, "hours", "A planned request ends when nobody takes it", "Lifts"), "liftPlanDays": (14, 1, 60, "days", "How far ahead a lift can be planned", "Lifts"), "liftWaitMin": (10, 1, 60, "min", "Driver waits at the pick up", "Lifts"),
              "liftNearM": (1500, 100, 20_000, "count", "Metres from the driver's way that still count as on the way", "Lifts"), "liftRingMost": (10, 1, 50, "count", "Drivers asked for one lift", "Lifts"), "liftFarKm": (60, 5, 1000, "count", "Kilometres from which it is a far trip", "Lifts"),
              "liftAroundMin": (90, 10, 720, "min", "Own-way drops shown before and after the wanted time", "Lifts"), "liftCodeTries": (5, 3, 10, "count", "Wrong codes before staff must help", "Lifts"), "liftKeepDays": (30, 1, 365, "days", "Places of finished lifts are kept", "Lifts")})
NS, AREA, PRICES = "lift", "area", "prices"
SPEED = {"bike": 25, "auto": 20, "car": 28, "way": 40, "parcel": 25}      # km an hour, only for "about": always said as an estimate
EXTRA: list = []        # f(db, order, me) -> dict of more fields for order_json (the chat's id)
ON_STEP: list = []      # f(db, order, old): in the same transaction. vibeloop3: the chat and the alerts; vibeloop5: the fees and the books


# ---------------------------------------------------------------- may it be used here
def _kv(db: Session, key: str) -> dict:
    r = db.get(M.KV, (NS, key)); return r.value if r and isinstance(r.value, dict) else {}
def _near(v: dict, state: str | None, district: str | None) -> list[dict]:
    """The closest first: city, state, everyone."""
    return [x for k in (district, state, "IN") if k and isinstance(x := v.get(k), dict)]
def open_at(db: Session, part: str, state: str | None, district: str | None) -> bool:
    """Every part starts closed in every place; the admin opens it for all of India, a state or a city."""
    return next((x[part] is True for x in _near(_kv(db, AREA), state, district) if part in x), False)
def limits(db: Session, service: str, state: str | None, district: str | None) -> dict | None:
    """{start, least, most} in paise (least and most for each km), or None: not set, so this kind isn't there."""
    v = next((x[service] for x in _near(_kv(db, PRICES), state, district) if service in x), None)
    v = v if isinstance(v, dict) and all(isinstance(v.get(k), int) for k in ("start", "least", "most")) else None
    for f in LIMITS: v = f(db, service, state, district, v) if v else v      # vibeloop6 (lift_rides): busy hours raise "most"
    return v
LIMITS: list = []
GUARD: list = []      # vibeloop15 (city_zone): f(db, service, a, b, at) -> why this can't be asked for between these places, or None
FREE: list = []       # f(db, rows, a, service, begin, end) -> the rows of free_now that may be asked
DUTY: list = []       # vibeloop15 (city_rides): f(db, begin) -> who may be asked for a ride at that time, or None: people on duty
BEFORE_ASK: list = [] # f(db, u, place, begin, planned) -> 409: too many
KEEP_ON: list = []    # f(db, begin, planned) -> True: a request may start with nobody to ask yet
SWEEP: list = []      # f(db): with the clock of the lifts
def barred(db: Session, service: str, a, b, at: int) -> str | None: return next((w for f in GUARD if (w := f(db, service, a, b, at))), None)
def money():
    """vibeloop5's lift_money: person_fee(db, u, service, price, state, district) -> {amount, gst} or None (not set); driver_why(db, uid, vehicle) -> reason or None; start_pay(db, u, o) -> dict. None: not there, so nothing can be booked."""
    try: from . import lift_money; return lift_money
    except ImportError: return None
def paper_ok(db: Session, service: str, state: str | None) -> bool:
    """A paid lift needs the state's permission paper, checked by a person and not ended (vibeloop2's lift_permits). Own-way drop shares the cost and parcels are not a lift."""
    if service not in L.VEHICLES: return True
    try: from .lift_permits import paid_ok
    except ImportError: return False
    return bool(state) and paid_ok(db, state, service) is True
def mine(u: M.User) -> dict: v = (u.settings or {}).get("lift"); return v if isinstance(v, dict) else {}
RULES: set[str] = set()      # parts that are a rule for safety or price: the admin switches them, nobody can choose them away for themselves (27 Dec)
def on(db: Session, u: M.User, part: str = MASTER) -> bool:
    from .adult import is_known_adult
    from .feature_center import may
    return is_known_adult(u) and may(db, u, MASTER) and (part == MASTER or may(db, u, part) and (part in RULES or part not in (mine(u).get("off") or [])))
def allow(db: Session, u: M.User, service: str, state: str | None, district: str | None) -> str | None:
    """None: yes. Else why not, in plain words. Asked when it is shown, offered, searched, answered and booked, so a switch, a price or a paper that ends stops the next one at once."""
    k = SWITCH[service]
    if not on(db, u, k) or not open_at(db, k, state, district): return "This isn't available here"
    if not paper_ok(db, service, state): return "This isn't allowed in this state yet"
    m = money()
    if service == "parcel" and not _parcels_ready(db): return "This isn't set up here yet"
    if not limits(db, service, state, district) or m is None or m.person_fee(db, u, service, 0, state, district) is None: return "This isn't set up here yet"
    return None
def _parcels_ready(db: Session) -> bool:
    """vibeloop7's lift_parcels: at least one size has a weight from the admin."""
    try: from .lift_parcels import ready
    except ImportError: return bool(PARCEL)
    return ready(db) is True
def need(db: Session, u: M.User, part: str = MASTER) -> None:
    if on(db, u, part): return
    from .adult import need_adult
    from .feature_center import may
    if may(db, u, MASTER) and may(db, u, part): need_adult(u, "Lift is for people aged 18 or over")      # open here, only the age is missing: say so, "not available" helps nobody
    raise HTTPException(404, "Not available")
def check(db: Session, u: M.User, service: str, state: str | None, district: str | None) -> None:
    if why := allow(db, u, service, state, district): raise HTTPException(404 if why.endswith("available here") else 409, why)

def where(db: Session, lat: float, lng: float) -> tuple[str | None, str | None]:
    from .trip_local import nearest
    return nearest(db, lat, lng) or (None, None)


# ---------------------------------------------------------------- the way and the price
def metres(a: float, b: float, c: float, d: float) -> float:
    from .routes_places import _km
    return _km(a, b, c, d) * 1000
def _unpack(s: str) -> list[list[float]]:
    """The road server's line (Google's way of writing, six digits)."""
    out, i, at = [], 0, [0, 0]
    while i < len(s):
        for k in (0, 1):
            shift = v = 0
            while True:
                b = ord(s[i]) - 63; i += 1; v |= (b & 31) << shift; shift += 5
                if b < 32: break
            at[k] += ~(v >> 1) if v & 1 else v >> 1
        out.append([round(at[0] / 1e6, 5), round(at[1] / 1e6, 5)])
    return out
def thin(p: list, most: int = 120) -> list: return p if len(p) <= most else [p[round(i * (len(p) - 1) / (most - 1))] for i in range(most)]
def road(a: "Pt", b: "Pt", service: str) -> tuple[int, int, list, bool]:
    """(km, minutes, line, exact). Our own road server when there is one; else the straight way and three tenths, said as "about". No connection is held: the caller commits first."""
    from . import trip_route as R
    if R.router_url():
        try: w = R.ask(R.RouteIn(start=R.Pt(lat=a.lat, lng=a.lng), to=R.Pt(lat=b.lat, lng=b.lng), by={"bike": "two", "auto": "auto", "parcel": "two"}.get(service, "car")))[0]; return max(1, math.ceil(w["km"])), w["min"], thin(_unpack(w["line"])), True
        except (HTTPException, IndexError): pass      # no answer: the estimate
    km = max(1, math.ceil(metres(a.lat, a.lng, b.lat, b.lng) * 1.3 / 1000)); return km, max(1, round(km * 60 / SPEED[service])), [[a.lat, a.lng], [b.lat, b.lng]], False
def fare(lim: dict, per: int, km: int, seats: int = 1) -> int:
    """Whole rupees, so it can be paid in cash. With the prices of city_fare on it: the minutes, night and special day, and never under the least fare."""
    if not lim.get("plus"): return (lim["start"] + per * km) * seats // 100 * 100
    n = lim["start"] + per * km + lim["minute"] * lim["mins"]; n = max(n, lim["floor"]); return n * (100 + lim["night"] + lim["day"]) // 100 * seats // 100 * 100
TIMED: list = []      # vibeloop15 (city_fare): f(db, lim, service, state, district, mins, at, kind) -> lim with what depends on the time of this ride
def timed(db: Session, lim: dict | None, service: str, state, district, mins: int, at: int, kind: str | None = None) -> dict | None:
    for f in TIMED: lim = f(db, lim, service, state, district, mins, at, kind) if lim else lim
    return lim
def lim_of(db: Session, o: O) -> dict | None:
    """The prices this request was made with, else those of now."""
    from .lift_times import kept
    return kept(o).get("lim") or limits(db, o.service, o.state_code, o.district)
def along(line: list, lat: float, lng: float, near: int) -> float | None:
    """How far along the line this place is (0 to its number of pieces), when it is at most `near` metres away from it."""
    best = None; k = math.cos(math.radians(lat)) * 111_320
    for i in range(len(line) - 1):
        (ay, ax), (by, bx) = line[i], line[i + 1]; ax, bx, ay, by = (ax - lng) * k, (bx - lng) * k, (ay - lat) * 110_540, (by - lat) * 110_540
        dx, dy = bx - ax, by - ay; n = dx * dx + dy * dy; t = 0 if not n else min(1, max(0, -(ax * dx + ay * dy) / n)); d = math.hypot(ax + t * dx, ay + t * dy)
        if d <= near and (best is None or d < best[0]): best = (d, i + t)
    return best[1] if best else None


# ---------------------------------------------------------------- who fits
def _hidden(db: Session, u: M.User, d: M.User | None) -> bool:
    from .leaving import gone_for
    from .v2common import blocked_between
    return d is None or d.id == u.id or gone_for(u, d) or blocked_between(db, u.id, d.id)
def is_woman(db: Session, u: M.User) -> bool:
    """Only what the person said themselves; unsaid is never guessed."""
    from .ad_people import about
    return about(db, u).get("gender") == "woman"
WOMAN = "liftwoman"      # KV <person>: {by, at}. Staff saw the driver's papers and say: a woman
def woman_drives(db: Session, u: M.User) -> bool:
    """For "women only" what a driver says is not enough, anybody can type it: staff must have seen it too. Nobody seen yet: nobody is offered."""
    return is_woman(db, u) and db.get(M.KV, (WOMAN, u.id)) is not None
def set_woman(db: Session, a: M.User, uid: str, yes: bool) -> None:
    """For the drivers' desk, after looking at the papers. Rights, reason and commit are the desk's."""
    if a.id == uid: raise HTTPException(403, "Somebody else must decide about you")
    if not db.get(ShopDriver, uid): raise HTTPException(404, "Not found")
    if yes: db.merge(M.KV(ns=WOMAN, key=uid, value={"by": a.id, "at": M.now_ms()}))
    elif r := db.get(M.KV, (WOMAN, uid)): db.delete(r)
    audit(db, a.handle, "lift.woman", f"{uid}: {yes}"); db.flush()
def cannot(db: Session, u: M.User, v: V | None, service: str, kg: int = 0) -> str | None:
    """Why this driver may not take this now: papers, the vehicle, the opening fee, a plan. One place for search, answer and booking."""
    from . import shop_drivers as D
    d = db.get(ShopDriver, u.id)
    if not d or "rides" not in (d.allowed or []) and service != "parcel" or service == "parcel" and not {"rides", "parcels"} & set(d.allowed or []): return "Staff have not said yes to this work yet"
    if why := D.cannot(db, d, D.cfg(db)): return why
    if not v or v.user_id != u.id or v.state != "open": return "This vehicle isn't checked yet"
    if service in L.VEHICLES and v.kind != service: return "Another kind of vehicle is asked for"
    if service not in (v.works or []): return "You switched this work off"
    if kg > v.parcel_kg: return "This parcel is too heavy for your vehicle"
    if service == "bike" and v.helmets < 2: return "A bike lift needs two helmets"
    m = money(); return m.driver_why(db, u.id, v) if m else "This isn't set up yet"
def _kg(o: O) -> int: return int((o.parcel or {}).get("kg") or 0) if o.service == "parcel" else 0
def busy(db: Session, uid: str, a: int, b: int, trip: str | None = None, but: str = "") -> bool:
    """Is this driver's time taken between a and b? People on the same own-way drop travel together."""
    w = [O.driver_id == uid, O.state.in_(L.HOLDS), O.begin_at < b, O.end_at > a, O.id != but]
    if trip: w.append(or_(O.trip_id.is_(None), O.trip_id != trip))
    if db.scalar(select(O.id).where(*w).limit(1)): return True
    from .shop_drivers import at_work
    if not trip and at_work(db, uid, a): return True      # a delivery that runs now; an own-way drop may take deliveries along (multiStop)
    return bool(db.scalar(select(T.id).where(T.driver_id == uid, T.state.in_(("open", "going")), T.id != (trip or ""), T.leave_at < b, T.leave_at + T.km * 90_000 > a).limit(1)))      # about 40 km an hour

def stars_of(db: Session, ids: set[str]) -> dict[str, dict]:
    S = L.LiftStar; return {i: {"stars": round(float(a), 1), "of": n} for i, a, n in db.execute(select(S.about_id, func.avg(S.stars), func.count()).where(S.about_id.in_(ids or {""})).group_by(S.about_id))}
HOLE = 4000      # metres around the moved middle: 2 km, and at most 2 km from the real place to that middle
def _hide_about(driver: str, p: list) -> tuple[float, float]:
    """The middle of the circle that is left out around a start or an end: beside the real place by an amount only the server can work out, the same every time for one driver and one square kilometre."""
    import hashlib, hmac
    from .config import AI_HASH_KEY
    la, ln = round(p[0], 2), round(p[1], 2); h = hmac.new(f"vl-way-ends:{AI_HASH_KEY}".encode(), f"{driver}:{la}:{ln}".encode(), hashlib.sha256).digest(); turn, far = int.from_bytes(h[:4], "big") / 2**32 * math.tau, math.sqrt(int.from_bytes(h[4:8], "big") / 2**32) * 1200
    return la + far * math.sin(turn) / 110_540, ln + far * math.cos(turn) / (111_320 * math.cos(math.radians(la)))
def _open(t: T) -> tuple[list, list]:
    """What a stranger may know of an own-way drop: the middles of the two circles, and the way outside them as points of about a kilometre. The picture, the finding, the km and the price all come from this and from nothing else."""
    ends = [_hide_about(t.driver_id, p) for p in (t.line[0], t.line[-1])] if len(t.line) > 1 else []; p: list = []
    for x in t.line if ends else []:
        q = [round(x[0], 2), round(x[1], 2)]
        if (not p or p[-1] != q) and all(abs(q[0] - e[0]) > .04 or metres(q[0], q[1], *e) > HOLE for e in ends): p.append(q)
    return ends, p
def _fit(t: T, a: "Pt", b: "Pt", near: int) -> tuple[int, int] | None:
    """(km from the start to a, km from a to b) when the drop passes both in this order. A place inside a circle counts as that end; nothing is measured from the driver's real start or end, so the edge of what is found draws the moved circle, never a home.
    The km are in steps of five. Two points only (no road server, or a short drive): the straight way between the circles is a guess, so 2 km beside it still fit."""
    ends, p = _open(t)
    if not ends: return None
    way = [list(ends[0]), *p, list(ends[1])]; n = len(way) - 1; hole = max(HOLE, near + 2000); (a0, a1), (b0, b1) = ([metres(q.lat, q.lng, *e) <= hole for e in ends] for q in (a, b)); five = lambda m: 5 * round(m / 5000)  # noqa: E731
    if metres(*ends[0], *ends[1]) <= 2 * hole and (a0 or a1) and (b0 or b1):      # a short drive, the circles touch: only the direction can be told, and the km are the person's own
        (ay, ax), (by, bx) = ends; ok = (b.lat - a.lat) * (by - ay) + (b.lng - a.lng) * (bx - ax) * math.cos(math.radians(ay)) ** 2 > 0; return (0, max(5, five(metres(a.lat, a.lng, b.lat, b.lng) * 1.3))) if ok else None
    wide = max(near, 800 if p else 2000); i = 0 if a0 else n if a1 else along(way, a.lat, a.lng, wide); j = n if b1 else 0 if b0 else along(way, b.lat, b.lng, wide)
    if i is None or j is None or j <= i: return None
    run, base, mark = [0.0], 0.0, way[0]      # metres to each point, measured over pieces of 3 km: the steps of the rounding would make the way longer than it is
    for k, q in enumerate(way[1:], 1):
        d = metres(*mark, *q) * (1.3 if k in (1, n) else 1.1); run.append(max(run[-1], base + d))
        if d >= 3000: base, mark = run[-1], q
    at = lambda x: run[int(x)] + (run[min(n, int(x) + 1)] - run[int(x)]) * (x - int(x))  # noqa: E731
    return five(at(i)), max(5, five(at(j) - at(i)))
def _place_name(s: str) -> str:
    """The driver's own words when we know no name for the area: the last part that is not a number, a state or India. The first part of a longer address is the building or the street, so it is never shown."""
    from .geo_india import STATES
    ps = [x for x in s.split(",") if x.strip()]; ps = [y for x in (ps[1:] or ps) if (y := " ".join(w for w in x.split() if not re.search(r"\d", w))) and y.lower() != "india"]; big = {x[1].lower() for x in STATES}
    return next((x for x in reversed(ps) if x.lower() not in big), None) or (ps[-1] if ps else "A place on the map")
def area_names(db: Session, ts: list[T] | list[O]) -> dict[str, tuple[str, str]]:
    """Where each drop or each order starts and ends, for people it isn't settled with: the nearest post office of the square kilometre and its district, never the building. Two questions for the whole list."""
    from .geo_india import GeoDistrict, nearest_offices
    sq = lambda a, b: (round(a, 2), round(b, 2)) if a is not None and b is not None else None; ends = {t.id: (sq(t.from_lat, t.from_lng), sq(t.to_lat, t.to_lng)) for t in ts}; at = nearest_offices(db, [p for e in ends.values() for p in e if p])  # noqa: E731
    ds = dict(db.execute(select(GeoDistrict.id, GeoDistrict.name).where(GeoDistrict.id.in_({t.district for t in ts if t.district and ends[t.id][0] not in at}))).all()) if ts else {}
    return {t.id: (at.get(ends[t.id][0]) or ds.get(t.district) or _place_name(t.from_name), at.get(ends[t.id][1]) or _place_name(t.to_name)) for t in ts}
def on_the_way(db: Session, u: M.User, a: "Pt", b: "Pt", service: str, seats: int, at: int, women: bool, place: tuple, kg: int = 0) -> list[tuple[T, V, int]]:
    """Own-way drops that pass both places in this order, at about that time, with free seats. (trip, vehicle, km of the part). Anybody may ask this again and again: see _fit."""
    p = {"state": place[0], "district": place[1]}; near = rule(db, "liftNearM", place=p); far = rule(db, "liftAroundMin", place=p) * MIN; e = (max(HOLE, near + 2000) + 2000) / 85_000      # wide enough for the circles of _fit, so the box itself never says no first
    q = select(T, V).join(V, V.id == T.vehicle_id).where(T.state == "open", T.leave_at > M.now_ms(), T.leave_at.between(at - far, at + far), T.driver_id != u.id, *(x for q in (a, b) for x in (T.lat0 <= q.lat + e, T.lat1 >= q.lat - e, T.lng0 <= q.lng + e, T.lng1 >= q.lng - e)))
    q = q.where(T.parcels.is_(True)) if service == "parcel" else q.where(T.free >= seats)
    out = []; w = is_woman(db, u)
    for t, v in db.execute(q.order_by(func.abs(T.leave_at - at), T.id).limit(3000)):      # the box around a way is far bigger than the way: many that only come near must not hide one that fits
        if not (part := _fit(t, a, b, near)): continue
        d = db.get(M.User, t.driver_id)
        if _hidden(db, u, d) or t.women and not w or women and not woman_drives(db, d) or cannot(db, d, v, service, kg): continue
        out.append((t, v, part[1]))
        if len(out) == 30: break
    return sorted(out, key=lambda x: x[0].leave_at)
def free_now(db: Session, u: M.User, a: "Pt", service: str, begin: int, end: int, women: bool, place: tuple, most: int, kg: int = 0, kind: dict | None = None) -> list[tuple[M.User, V]]:
    """Drivers on duty near the pick up whose time is free, the nearest first. "Near" is their own work place, never where they are now."""
    from .shop_drivers import cfg, metres as m2
    c = cfg(db); box = c["maxKm"] / 90; kinds = L.VEHICLES if service == "parcel" else (service,)
    rows = db.execute(select(ShopDriver, V).join(V, V.user_id == ShopDriver.user_id).where(ShopDriver.state == "open", next((q for f in DUTY if (q := f(db, begin)) is not None), ShopDriver.on_since.isnot(None)), ShopDriver.store_id.is_(None), V.state == "open", V.kind.in_(kinds), ShopDriver.lat.between(a.lat - box, a.lat + box), ShopDriver.lng.between(a.lng - box, a.lng + box)).order_by(func.power(ShopDriver.lat - a.lat, 2) + func.power((ShopDriver.lng - a.lng) * math.cos(math.radians(a.lat)), 2), V.id).limit(500)).all()
    rows = sorted(((m2(d.lat, d.lng, a.lat, a.lng), d, v) for d, v in rows), key=lambda x: x[0]); out, had = [], set()
    if kind: rows = [r for r in rows if r[2].seats >= kind["seats"]]      # city_fare: a kind of the admin's list
    for f in FREE: rows = f(db, rows, a, service, begin, end)
    for f in ORDER: rows = f(db, rows)      # vibeloop6 (lift_rides, liftPriority): the admin's weight for stars, only the order changes
    for far, d, v in rows:
        if len(out) >= most: break
        if d.user_id in had or far > d.km * 1000: continue
        x = db.get(M.User, d.user_id)
        if _hidden(db, u, x) or women and not woman_drives(db, x) or allow(db, x, service, *place) or cannot(db, x, v, service, kg) or busy(db, d.user_id, begin, end): continue
        out.append((x, v)); had.add(d.user_id)
    return out


# ---------------------------------------------------------------- what is shown
def _first(u: M.User | None) -> str: return (u.name or "").split(" ")[0] if u else "Somebody who left"
def _left(db: Session, me: M.User, o: O, uid: str | None) -> bool:
    """A finished order names nobody who left, is leaving or was stopped. While it runs both must know who comes."""
    from .leaving import gone_for
    return bool(uid) and o.state in L.OVER and gone_for(me, db.get(M.User, uid))
def driver_card(db: Session, uid: str | None, v: V | None, full: bool, stars: dict | None = None, gone: bool = False) -> dict | None:
    """Before both said yes: first name, kind of vehicle and stars. The number plate and the chat only for that order, after it. gone: from _left, then no name, picture, plate or account."""
    d, full = db.get(M.User, uid) if uid and not gone else None, full and not gone
    if not v: return None
    return {"name": _first(d), "avatar": d.avatar_social if d else None, **((stars if stars is not None else stars_of(db, {uid} if uid else set())).get(uid) or {"stars": None, "of": 0}), "vehicle": {"kind": v.kind, "name": v.name, "colour": v.colour, "seats": v.seats, **({"plate": C.decrypt(v.plate_enc) if v.plate_enc else None} if full else {})}, **({"id": uid} if full and d else {})}
def _settled(o: O) -> bool: return any(s["to"] == "booked" for s in o.steps or [])      # both said yes at some time: only then the driver reads the person's own words for the places
def order_json(db: Session, o: O, me: M.User) -> dict:
    """The same order for both sides; each sees only what is theirs."""
    person = o.person_id == me.id; both = o.state in L.HOLDS[1:] or o.state in ("done", "not_there") and o.driver_id is not None; v = db.get(V, o.vehicle_id) if o.vehicle_id else None; now = M.now_ms()
    x = json.loads(C.decrypt(o.exact_enc)) if o.exact_enc and (person or both and o.state not in L.OVER) else {}
    map_ok = person or o.state not in L.OVER      # the driver sees where somebody lives only while it is needed
    d = {"id": o.id, "number": o.number, "side": "person" if person else "driver", "service": o.service, "state": o.state, "at": o.at, "seats": o.seats, "from": {"name": o.from_name, "lat": o.from_lat if map_ok else None, "lng": o.from_lng if map_ok else None, "text": x.get("from", "")}, "to": {"name": o.to_name, "lat": o.to_lat if map_ok else None, "lng": o.to_lng if map_ok else None, "text": x.get("to", "")}, "km": o.km, "far": o.far, "laterAt": o.later_at, "until": o.until_at,
         "price": o.price, "offer": o.offer, "tripId": o.trip_id, "women": o.women, "parcel": o.parcel or None, "why": o.why or None, "steps": [{"to": s["to"], "at": s["at"], "who": s["who"]} for s in o.steps or []], "live": LE.shown(o.live) if o.state in ("booked", "here", "riding") and o.begin_at < now + HOUR else None,
         "canCancel": o.state in ("asking", "paying", "booked", "here")}
    if not person and not _settled(o): (d["from"]["name"], d["to"]["name"]) = area_names(db, [o])[o.id]; d["from"] |= (_rough(d["from"]["lat"], d["from"]["lng"]) or {}); d["to"] |= (_rough(d["to"]["lat"], d["to"]["lng"]) or {})
    if person:
        d |= {"fee": o.fee, "feeGst": o.fee_gst, "driver": driver_card(db, o.driver_id, v, both, gone=_left(db, me, o, o.driver_id)) if o.driver_id else None, "code": C.decrypt(o.code_enc) if o.code_enc and o.state in ("booked", "here") else None, "endCode": C.decrypt(o.end_code_enc) if o.end_code_enc and o.state in ("booked", "here", "riding") else None}
        if o.state == "asking":
            rows = db.execute(select(A, V).join(V, V.id == A.vehicle_id).where(A.order_id == o.id, A.state == "yes").order_by(A.price, A.answered_at)).all(); rows = [r for r in rows if not _hidden(db, me, db.get(M.User, r[0].driver_id))]; s = stars_of(db, {a.driver_id for a, _ in rows}); d["answers"] = [{"id": a.id, "price": a.price, **driver_card(db, a.driver_id, w, False, s)} for a, w in rows]; d["asked"] = db.scalar(select(func.count()).select_from(A).where(A.order_id == o.id))
    else: there = o.person_id and not _left(db, me, o, o.person_id); d |= {"person": {"name": _first(db.get(M.User, o.person_id) if there else None), **({"id": o.person_id} if both and there else {})}, "driverFee": o.driver_fee}
    if d["live"]:
        from .map_shapes import map_tiles
        d["map"] = map_tiles(db)
    if d["canCancel"] and person: d["feeBack"] = _fee_back(db, o)
    for f in EXTRA: d |= f(db, o, me)
    return d
def _fee_back(db: Session, o: O) -> bool | None:
    """vibeloop5's rule, said before the person presses Cancel. None: nothing was paid, or it isn't known."""
    m = money(); f = getattr(m, "fee_back", None); return f(db, o, "P") if f and o.state in ("booked", "here") and o.fee else None
def tell(db: Session, uid: str | None, title: str, body: str, oid: str, route: str = "LiftOrder") -> None:
    if uid: db.add(M.Notice(user_id=uid, kind="orders", title=title, body=body[:300], route=route, params={"id": oid}))


# ---------------------------------------------------------------- the only way an order changes
MOVES = {("asking", "paying"): "P", ("asking", "booked"): "P", ("asking", "cancelled"): "PA", ("asking", "ended"): "T", ("paying", "booked"): "M", ("paying", "ended"): "TM", ("paying", "cancelled"): "PA", ("booked", "here"): "D", ("booked", "cancelled"): "PDA", ("here", "riding"): "D", ("here", "cancelled"): "PDA",
         ("here", "not_there"): "D", ("booked", "not_there"): "P", ("riding", "done"): "DA", ("riding", "cancelled"): "A"}
SAY = {"booked": ("Lift confirmed", "Lift confirmed"), "here": ("Your driver is here", None), "riding": ("On the way", "On the way"), "done": ("You have arrived", "Order done"), "cancelled": ("Lift cancelled", "Lift cancelled"), "ended": ("Nobody could take it", None), "not_there": ("Noted: nobody came", "Noted: nobody came")}
def locked(db: Session, oid: str) -> O | None: return db.scalar(select(O).where(O.id == oid).with_for_update().execution_options(populate_existing=True))
def move(db: Session, o: O, to: str, who: str, by: str = "", why: str = "") -> O:
    """o comes from locked(). who: P the person, D the driver, M the money, T the clock, A staff. The same step again changes nothing. The caller checked that `by` may act for `who`, and commits."""
    if o.state == to: return o
    if who not in MOVES.get((o.state, to), ""): raise HTTPException(409, "This can't be done now. Open it again to see what can")
    old, now = o.state, M.now_ms(); o.state, o.state_at = to, now; o.steps = [*(o.steps or []), {"to": to, "at": now, "who": who, "by": by, **({"why": why.strip()[:300]} if why.strip() else {})}]; o.why = why.strip()[:300] or o.why
    if to in L.OVER:
        o.code_enc = o.end_code_enc = o.live = o.until_at = None
        if o.trip_id and old in L.HOLDS and to != "done" and o.service != "parcel": db.execute(update(T).where(T.id == o.trip_id, T.state.in_(("open", "going"))).values(free=func.least(T.seats, T.free + o.seats)))      # the seat can be taken again
        o.end_at = min(o.end_at, max(now, o.begin_at))
    if to == "booked": o.until_at = None
    if old == "asking": db.execute(update(A).where(A.order_id == o.id, A.state.in_(("rang", "yes")), A.driver_id != (o.driver_id or "")).values(state="gone")); ring.stop(db, o.id)
    a, b = SAY.get(to, (None, None)); line = f"{o.number}: {o.from_name} to {o.to_name}" + (f". {why.strip()}" if why.strip() else "")
    if a and who != "P": tell(db, o.person_id, a, line, o.id)
    if b and who != "D" and o.driver_id: tell(db, o.driver_id, b, line if _settled(o) else line.replace(f"{o.from_name} to {o.to_name}", " to ".join(area_names(db, [o])[o.id]), 1), o.id, "LiftWork")
    db.flush()
    for f in ON_STEP: f(db, o, old)
    return o
def paid(db: Session, order_id: str, pay_id: str) -> bool:
    """Only from the verified payment path (vibeloop5). False: the seat was already free again, so the fee goes back. Safe to call twice."""
    o = locked(db, order_id)
    if not o: raise HTTPException(404, "Not found")
    if o.pay_id == pay_id and o.state in (*L.HOLDS[1:], "done"): return True
    if o.state != "paying": return False
    o.pay_id = pay_id; move(db, o, "booked", "M"); return True


# ---------------------------------------------------------------- for the person
ID = Field(min_length=3, max_length=40)
class Pt(BaseModel): lat: float = Field(ge=6, le=38); lng: float = Field(ge=68, le=98); name: str = Field("", max_length=120); text: str = Field("", max_length=300)      # India. text: the door, only for the one who was chosen
class MineIn(BaseModel): off: list[str] | None = Field(None, max_length=20)
@router.get("/lift")
def home(lat: float | None = Query(None, ge=6, le=38), lng: float | None = Query(None, ge=68, le=98), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Only what can really be used here. The place in the question is used for the answer and not kept."""
    need(db, u); p = where(db, lat, lng) if lat is not None and lng is not None else (None, None); off = mine(u).get("off") or []
    from .feature_center import may
    return {"services": [{"key": s, "name": PARTS[k][0], "line": PARTS[k][1]} for s, k in SWITCH.items() if allow(db, u, s, *p) is None and not (lat is not None and lng is not None and barred(db, s, Pt(lat=lat, lng=lng), None, M.now_ms()))], "parts": [k for k in ("liftFar", "liftPlanned", "liftOffer", "liftWomen", "liftTips", "liftRaji") if on(db, u, k) and open_at(db, k, *p)],
            "choices": [{"key": k, "name": n, "line": x, "on": k not in off} for k, (n, x) in PARTS.items() if k not in RULES and may(db, u, k)], "state": p[0], "district": p[1], "running": [order_json(db, o, u) for o in db.scalars(select(O).where(O.person_id == u.id, O.state.not_in(L.OVER)).order_by(O.begin_at).limit(20))]}
@router.put("/lift/me")
def set_mine(b: MineIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    from .private_account import fresh_settings
    need(db, u)
    if b.off is not None and (bad := set(b.off) - (set(PARTS) - RULES)): raise HTTPException(422, f"Unknown: {sorted(bad)[0]}")
    fresh_settings(db, u); u.settings = {**(u.settings or {}), "lift": {"off": sorted(set(b.off if b.off is not None else mine(u).get("off") or []))}}; db.commit(); return home(None, None, u, db)

class SearchIn(BaseModel):
    from_: Pt = Field(alias="from"); to: Pt; service: Literal[L.SERVICES] | None = None; seats: int = Field(1, ge=1, le=6); laterAt: int | None = Field(None, ge=0); women: bool = False; kg: int = Field(0, ge=0, le=1000); kind: str | None = Field(None, max_length=20)  # type: ignore[valid-type]
def _times(db: Session, u: M.User, later: int | None, place: tuple) -> int:
    now = M.now_ms()
    if later is None: return now
    if not on(db, u, "liftPlanned") or not open_at(db, "liftPlanned", *place): raise HTTPException(409, "Planning ahead isn't available here")
    if not now + 10 * MIN <= later <= now + rule(db, "liftPlanDays", place={"state": place[0], "district": place[1]}) * DAY: raise HTTPException(422, "Choose a time from 10 minutes from now, within the days that can be planned")
    return later
def _way(db: Session, u: M.User, a: Pt, b: Pt, service: str, place: tuple) -> tuple[int, int, list, bool, bool]:
    db.commit(); km, mins, line, exact = road(a, b, service); far = km >= rule(db, "liftFarKm", place={"state": place[0], "district": place[1]})
    if far and (not on(db, u, "liftFar") or not open_at(db, "liftFar", *place)): raise HTTPException(409, "Far trips aren't available here")
    return km, mins, line, exact, far
def _rough_way(t: T, b: "SearchIn") -> dict:
    """Live engine wayTogether: the middle of an own-way drop as at most 24 points of about a kilometre, and the piece the person rides along. All of it is worked out from _open, so asking many times says no more than asking once."""
    p = thin(_open(t)[1], 24)
    if len(p) < 2: return {}
    a, z = along(p, b.from_.lat, b.from_.lng, 10**8), along(p, b.to.lat, b.to.lng, 10**8)
    return {"way": {"line": p, "a": round(a, 2), "b": round(z, 2)}} if z > a else {}
@router.post("/lift/search")
def search(b: SearchIn, u: M.User = Depends(LOOK), db: Session = Depends(get_db)):
    need(db, u); place = where(db, b.from_.lat, b.from_.lng); at = _times(db, u, b.laterAt, place); kinds = [s for s in ([b.service] if b.service else L.SERVICES) if allow(db, u, s, *place) is None]
    if b.service and not kinds: check(db, u, b.service, *place)
    if b.women and (not on(db, u, "liftWomen") or not open_at(db, "liftWomen", *place)): raise HTTPException(409, "Women only isn't available here")
    shut = {s: w for s in kinds if (w := barred(db, s, b.from_, b.to, at))}; kinds = [s for s in kinds if s not in shut]
    if b.service and shut: raise HTTPException(409, shut[b.service])
    from . import feature_center as FC
    from .city_fare import before, kinds as kinds_
    out, people = [], []; m = money(); lines = FC.may(db, u, "wayTogether")
    for s in kinds:
        if s == "way": continue
        km, mins, _, exact, far = _way(db, u, b.from_, b.to, s, place); base = limits(db, s, *place)
        for kd in [None, *(x for x in kinds_(db) if x["base"] == s)]:
          lim = timed(db, base, s, *place, mins, at, kd and kd["key"]); lo, hi = fare(lim, lim["least"], km), fare(lim, lim["most"], km)
          n = len(free_now(db, u, b.from_, s, at, at + mins * MIN, b.women, place, 5, b.kg if s == "parcel" else 0, kd)) if b.laterAt is None else None
          out.append({"service": s, **({"kind": kd["key"], "kindName": kd["name"], "seats": kd["seats"]} if kd else {}), **before(db, u, s, *place, at), **({"adds": [x for x, y in (("night", lim["night"]), ("day", lim["day"])) if y]} if lim.get("plus") and (lim["night"] or lim["day"]) else {}), "km": km, "minutes": mins, "about": not exact, "far": far, "least": lo, "most": hi, "fee": _less(m, db, u, m.person_fee(db, u, s, lo, *place, at=(b.from_.lat, b.from_.lng), km=km), s, place, (b.from_.lat, b.from_.lng)), "freeNow": n})
    for s in ("way", "parcel"):
        if s not in kinds: continue
        rows = on_the_way(db, u, b.from_, b.to, s, b.seats, at, b.women, place, b.kg if s == "parcel" else 0); st = stars_of(db, {t.driver_id for t, _, _ in rows}); names = area_names(db, [t for t, _, _ in rows]); lim = limits(db, s, *place)
        for t, v, km in rows: p = fare(lim, min(max(t.per_km, lim["least"]), lim["most"]), km, b.seats if s == "way" else 1); people.append({"tripId": t.id, "service": s, "leaveAt": t.leave_at, "from": names[t.id][0], "to": names[t.id][1], "km": km, "free": t.free, "womenOnly": t.women, **(_rough_way(t, b) if lines and FC.may(db, db.get(M.User, t.driver_id), "wayTogether") else {}), "price": p, "fee": m.person_fee(db, u, s, p, *place, at=(b.from_.lat, b.from_.lng), km=km), **driver_card(db, t.driver_id, v, False, st)})
    from .cancel_rules import lift_say
    lift_say(db, u, out + people, place)
    return {"services": out, "people": people, "offer": on(db, u, "liftOffer") and open_at(db, "liftOffer", *place), **({"closed": [{"service": s, "why": w} for s, w in shut.items()]} if shut else {})}

class OrderIn(SearchIn):
    key: str = Field(min_length=8, max_length=80); service: Literal[L.SERVICES]; tripId: str | None = Field(None, max_length=40); offer: int | None = Field(None, ge=100, le=10_000_000); parcel: dict | None = None; cancelOk: bool = False  # type: ignore[valid-type]
PARCEL: list = []      # vibeloop7: f(db, u, parcel dict) -> the checked dict, or 422 (sizes, weight, forbidden things confirmed, photo)
def _number(db: Session) -> str:
    while True:
        n = "LF-" + "-".join("".join(secrets.choice("23456789ABCDEFGHJKLMNPQRSTUVWXYZ") for _ in range(4)) for _ in range(2))
        if not db.scalar(select(O.id).where(O.number == n)): return n
def _after(t: T, a: Pt, b: Pt, p: dict, db: Session) -> int:
    """Minutes from the driver's start to this pick up, from the same places as the finding."""
    x = _fit(t, a, b, rule(db, "liftNearM", place=p)); return round(x[0] * 60 / SPEED["way"]) if x else 0
@router.post("/lift/orders")
def ask(b: OrderIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """A request. It rings drivers on duty, or the one driver of that own-way drop. It ends by itself. The same key gives the same order."""
    need(db, u)
    if o := db.scalar(select(O).where(O.person_id == u.id, O.key == b.key)): return order_json(db, o, u)
    from . import lift_times as LT
    from .city_base import on as rides_on
    from .shop_cases import must_buy
    must_buy(db, u); place = where(db, b.from_.lat, b.from_.lng); p = {"state": place[0], "district": place[1]}; check(db, u, b.service, *place); now = M.now_ms()
    for f in ASK_GUARD: f(db, u, b.from_.lat, b.from_.lng)      # vibeloop6 (map_guard): service areas
    if w := barred(db, b.service, b.from_, b.to, b.laterAt or now): raise HTTPException(409, w)
    if b.service == "way" and not b.tripId: raise HTTPException(422, "Choose somebody who goes that way")
    if b.tripId and b.service not in ("way", "parcel"): raise HTTPException(422, "Own-way drops are booked as such")
    if b.women and (not on(db, u, "liftWomen") or not open_at(db, "liftWomen", *place) or not is_woman(db, u)): raise HTTPException(409, "Women only is for women, where it is available")
    if b.offer is not None and (not on(db, u, "liftOffer") or not open_at(db, "liftOffer", *place)): raise HTTPException(409, "Offering a price isn't available here")
    if b.service == "parcel":
        if not PARCEL or not b.parcel: raise HTTPException(409 if not PARCEL else 422, "Parcels aren't set up yet" if not PARCEL else "Say what the parcel is")
        b.parcel = PARCEL[0](db, u, b.parcel)
    kg = int((b.parcel or {}).get("kg") or 0) if b.service == "parcel" else 0
    from .city_fare import kind_of
    kd = kind_of(db, b.kind, b.service)
    if db.scalar(select(func.count()).select_from(O).where(O.person_id == u.id, O.state == "asking")) >= (most := rule(db, "liftOpenMost", place=p) if rides_on(db, "rideCaps") else 3): raise HTTPException(409, f"{'Three' if most == 3 else most} requests are open already. Choose or cancel one first")
    if b.tripId:
        t = db.get(T, b.tripId); at = t.leave_at if t else now; hit = next((x for x in on_the_way(db, u, b.from_, b.to, b.service, b.seats, at, b.women, place, kg) if x[0].id == b.tripId), None) if t else None
        if not hit: raise HTTPException(409, "This one isn't free any more. Search again")
        km, mins, far = hit[2], max(1, round(hit[2] * 60 / SPEED["way"])), hit[2] >= rule(db, "liftFarKm", place=p); who = [(db.get(M.User, t.driver_id), hit[1])]; begin, later = t.leave_at, t.leave_at; after = _after(t, b.from_, b.to, p, db)
    else: after = 0; begin = _times(db, u, b.laterAt, place); later = b.laterAt; km, mins, _, _, far = _way(db, u, b.from_, b.to, b.service, place); who = free_now(db, u, b.from_, b.service, begin, begin + mins * MIN, b.women, place, rule(db, "liftRingMost", place=p), kg, kd)
    lim = timed(db, limits(db, b.service, *place), b.service, *place, mins, begin, b.kind); n = b.seats if b.service == "way" else 1
    if b.offer is not None and not fare(lim, lim["least"], km, n) <= b.offer <= fare(lim, lim["most"], km, n): raise HTTPException(422, {"code": "offer", "message": "Offer a price between the smallest and the biggest", "least": fare(lim, lim["least"], km, n), "most": fare(lim, lim["most"], km, n)})
    if not who and not (b.tripId is None and any(f(db, begin, bool(later)) for f in KEEP_ON)): raise HTTPException(409, {"code": "nobody", "message": "Nobody is free right now. Try a little later, or plan it ahead"})
    for f in BEFORE_ASK: f(db, u, place, begin, bool(later))
    o = O(number=_number(db), person_id=u.id, key=b.key, service=b.service, trip_id=b.tripId, seats=b.seats, from_name=b.from_.name, from_lat=b.from_.lat, from_lng=b.from_.lng, to_name=b.to.name, to_lat=b.to.lat, to_lng=b.to.lng, exact_enc=C.encrypt(json.dumps({"from": b.from_.text, "to": b.to.text})), km=km, far=far, later_at=later, begin_at=begin, end_at=begin + (after + mins) * MIN,
          offer=b.offer, women=b.women, parcel=b.parcel or {}, until_at=min(begin, now + rule(db, "liftPlanAskH", place=p) * HOUR) if later else now + rule(db, "liftAskMin", place=p) * MIN, state_code=place[0], district=place[1], steps=[{"to": "asking", "at": now, "who": "P", "by": u.id, "keep": {**LT.keep(db, u, b.service, place, mins, after), **({"lim": lim} if lim.get("plus") else {}), **({"kind": kd} if kd else {}), **({"cancelOk": True} if b.cancelOk else {})}}]); db.add(o)
    try: db.flush()
    except IntegrityError: db.rollback(); return order_json(db, db.scalar(select(O).where(O.person_id == u.id, O.key == b.key)), u)      # the same tap twice
    area = " to ".join(area_names(db, [o])[o.id])      # who is only asked reads the area, never the building
    for x, v in who: db.add(A(order_id=o.id, driver_id=x.id, vehicle_id=v.id)); tell(db, x.id, "New parcel on your way" if b.service == "parcel" else "New lift request", f"{area}, {km} km", o.id, "LiftWork")
    db.flush(); ring.start(db, o.id, [x.id for x, _ in who], "lift", "LiftWork", {"id": o.id}, rule(db, "liftAnswerSec", place=p))
    for f in ON_STEP: f(db, o, "")
    out = order_json(db, o, u); db.commit(); return out
@router.get("/lift/orders")
def orders(side: Literal["person", "driver"] = "person", over: bool = False, cursor: str = Query("", max_length=20), limit: int = Query(20, ge=1, le=50), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """History is always there, also when the switch is off."""
    w = [(O.person_id if side == "person" else O.driver_id) == u.id, O.state.in_(L.OVER) if over else O.state.not_in(L.OVER)]
    if cursor.isdigit(): w.append(O.at < int(cursor))
    rows = list(db.scalars(select(O).where(*w).order_by(O.at.desc()).limit(limit + 1))); return {"items": [order_json(db, o, u) for o in rows[:limit]], "next": str(rows[limit - 1].at) if len(rows) > limit else None}
def _of(db: Session, u: M.User, oid: str, side: str = "", lock: bool = True) -> O:
    """The same 404 for "not there" and "not yours"."""
    o = locked(db, oid) if lock else db.get(O, oid)
    if not o or not (o.person_id == u.id and side != "driver" or o.driver_id == u.id and side != "person"): raise HTTPException(404, "Not found")
    return o
@router.get("/lift/orders/{oid}")
def one(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return order_json(db, _of(db, u, oid, lock=False), u)
def _less(m, db: Session, u: M.User, f: dict | None, service: str, place, at: tuple | None = None) -> dict | None:
    """The fee as it is shown: with the offer that comes by itself on it."""
    if not f or not f["amount"] or not hasattr(m, "less"): return f
    x = m.less(db, u, f, service, *place, at=at); return {"amount": x["amount"], "gst": x["gst"]}
class PickIn(BaseModel): code: str | None = Field(None, max_length=24); answerId: str | None = Field(None, min_length=3, max_length=40)      # None: the pay page again, for the one already chosen
@router.post("/lift/orders/{oid}/pick")
def pick(oid: str, b: PickIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """The person says yes to one driver and his price. From here the seat and the driver's time are theirs; with a fee it is sure when the fee is paid."""
    from . import lift_times as LT
    o = _of(db, u, oid, "person"); a = db.get(A, b.answerId) if b.answerId else db.scalar(select(A).where(A.order_id == o.id, A.driver_id == o.driver_id)) if o.driver_id else None
    if not a or a.order_id != o.id: raise HTTPException(404, "Not found")
    if o.driver_id == a.driver_id and o.state in L.HOLDS: return {**order_json(db, o, u), "pay": money().start_pay(db, u, o) if o.state == "paying" and money() else None}      # the same tap again
    if o.state != "asking" or a.state != "yes" or o.until_at and o.until_at <= M.now_ms(): raise HTTPException(409, "This one isn't free any more")      # the time is over, also when the clock hasn't come round yet
    check(db, u, o.service, o.state_code, o.district); db.scalar(select(ShopDriver.user_id).where(ShopDriver.user_id == a.driver_id).with_for_update())      # one driver is chosen by one person at a time
    d, v = db.get(M.User, a.driver_id), db.get(V, a.vehicle_id, populate_existing=True)
    if _hidden(db, u, d) or cannot(db, d, v, o.service, _kg(o)) or busy(db, a.driver_id, o.begin_at, o.end_at, o.trip_id, o.id): a.state = "gone"; db.commit(); raise HTTPException(409, "This one isn't free any more. Choose another")
    if o.trip_id:
        n = o.seats if o.service != "parcel" else 0
        if not db.execute(update(T).where(T.id == o.trip_id, T.state == "open", T.free >= n).values(free=T.free - n)).rowcount: a.state = "gone"; db.commit(); raise HTTPException(409, "The seats were taken a moment ago. Search again")
    m = money(); f = m.person_fee(db, u, o.service, a.price, o.state_code, o.district, at=(o.from_lat, o.from_lng), km=o.km) if m else None
    if f is None: raise HTTPException(409, "This isn't set up here yet")
    if m and hasattr(m, "less"): f = m.less(db, u, f, o.service, o.state_code, o.district, b.code, hold=True, at=(o.from_lat, o.from_lng))
    o.driver_id, o.vehicle_id, o.price, o.fee, o.fee_gst = a.driver_id, a.vehicle_id, a.price, f["amount"], f["gst"]; code = lambda yes: C.encrypt(f"{secrets.randbelow(10_000):04d}") if yes else None; from_, end = LT.codes(o); o.code_enc, o.end_code_enc = code(from_), code(end); LT.driver_side(db, o, d)  # noqa: E731
    o.until_at = M.now_ms() + rule(db, "liftPayMin", place={"state": o.state_code, "district": o.district}) * MIN if f["amount"] else None; m.note_offer(db, u, o, f) if f.get("offer") else None; move(db, o, "paying" if f["amount"] else "booked", "P", u.id); pay = m.start_pay(db, u, o) if f["amount"] else None; out = order_json(db, o, u); db.commit(); return {**out, "pay": pay}
class WhyIn(BaseModel): why: str = Field("", max_length=300)
@router.post("/lift/orders/{oid}/cancel")
def cancel(oid: str, b: WhyIn | None = None, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """Both may, until the ride began. A driver says why; the person's fee then goes back (vibeloop5 hears it in ON_STEP)."""
    o = _of(db, u, oid); who = "P" if o.person_id == u.id else "D"; why = (b.why if b else "").strip()
    if who == "D" and len(why) < 3: raise HTTPException(422, "Say why")
    move(db, o, "cancelled", who, u.id, why); out = order_json(db, o, u); db.commit(); return out
@router.post("/lift/orders/{oid}/not-there")
def not_there(oid: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """The driver didn't come (the person says it, after the time), or nobody was at the pick up (the driver says it, after waiting)."""
    from .lift_times import start_of
    o = _of(db, u, oid); now = M.now_ms(); wait = rule(db, "liftWaitMin", place={"state": o.state_code, "district": o.district}) * MIN; due = start_of(o); since = due if o.person_id == u.id else max(due, o.state_at)      # "I am here" three days early starts no clock
    if o.state in ("booked", "here") and now < since + wait: raise HTTPException(409, f"Please wait {math.ceil((since + wait - now) / MIN)} minutes more")
    move(db, o, "not_there", "P" if o.person_id == u.id else "D", u.id, "The driver didn't come" if o.person_id == u.id else "Nobody was at the pick up"); out = order_json(db, o, u); db.commit(); return out


# ---------------------------------------------------------------- for the driver
def _rough(a: float | None, b: float | None) -> dict | None: return None if a is None or b is None else {"lat": round(a, 2), "lng": round(b, 2)}      # about a kilometre, never the door
@router.get("/lift/work")
def work(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Requests that wait for this driver's answer, the soonest end first, and what is running. The door and the person's account are not in it."""
    rows = db.execute(select(O, A, V).join(A, A.order_id == O.id).join(V, V.id == A.vehicle_id).where(A.driver_id == u.id, A.state.in_(("rang", "yes")), O.state == "asking", O.until_at > M.now_ms()).order_by(O.until_at).limit(50)).all(); out = []; names = area_names(db, [o for o, _, _ in rows])
    for o, a, v in rows if on(db, u) else []:
        lim = lim_of(db, o)
        if not lim or not o.person_id or _hidden(db, u, db.get(M.User, o.person_id)): continue      # blocked, leaving or stopped since it rang: it is just gone
        n = o.seats if o.service == "way" else 1; t = db.get(T, o.trip_id) if o.trip_id else None; per = (t.per_km if t else v.per_km) or lim["least"]
        out.append({"id": o.id, "answer": a.state, "service": o.service, "from": names[o.id][0], "to": names[o.id][1], "fromAt": _rough(o.from_lat, o.from_lng), "toAt": _rough(o.to_lat, o.to_lng), "km": o.km, "far": o.far, "seats": o.seats, "laterAt": o.later_at, "until": o.until_at, "offer": o.offer, "price": a.price, "suggest": fare(lim, min(max(per, lim["least"]), lim["most"]), o.km, n), "least": fare(lim, lim["least"], o.km, n), "most": fare(lim, lim["most"], o.km, n),
                    "parcel": {k: v2 for k, v2 in (o.parcel or {}).items() if k in ("size", "kg", "what")} or None, "women": o.women, "person": {"name": _first(db.get(M.User, o.person_id) if o.person_id else None)}, "tripId": o.trip_id})
    from .map_shapes import map_tiles
    return {"map": map_tiles(db), "asked": out, "running": [order_json(db, o, u) for o in db.scalars(select(O).where(O.driver_id == u.id, O.state.in_(L.HOLDS[1:])).order_by(O.begin_at).limit(50))]}
class AnswerIn(BaseModel): yes: bool; price: int | None = Field(None, ge=0, le=10_000_000)
@router.post("/lift/orders/{oid}/answer")
def answer(oid: str, b: AnswerIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """Yes with a price, or no. The price stays between the admin's least and most; with the person's offer, a yes without a price takes the offer."""
    a = db.scalar(select(A).where(A.order_id == oid, A.driver_id == u.id))
    if not a: raise HTTPException(404, "Not found")
    o = locked(db, oid); db.refresh(a)
    if o.state != "asking" or a.state == "gone" or o.until_at <= M.now_ms(): raise HTTPException(409, "This request has ended")
    if b.yes and (not o.person_id or _hidden(db, db.get(M.User, o.person_id), u)): raise HTTPException(409, "This request has ended")      # the same words: nobody learns of a block
    if not b.yes: a.state, a.answered_at = "no", M.now_ms(); ring.stop(db, o.id, u.id); db.commit(); return {"ok": True}
    check(db, u, o.service, o.state_code, o.district); v = db.get(V, a.vehicle_id)
    if why := cannot(db, u, v, o.service, _kg(o)) or ("You have another order at that time" if busy(db, u.id, o.begin_at, o.end_at, o.trip_id, o.id) else None): raise HTTPException(409, why)
    for f in BEFORE_YES: f(db, o, u)      # vibeloop6 (lift_more): rest limits
    lim = lim_of(db, o); n = o.seats if o.service == "way" else 1; lo, hi = fare(lim, lim["least"], o.km, n), fare(lim, lim["most"], o.km, n); t = db.get(T, o.trip_id) if o.trip_id else None
    price = b.price if b.price is not None else o.offer if o.offer is not None else fare(lim, min(max((t.per_km if t else v.per_km) or lim["least"], lim["least"]), lim["most"]), o.km, n)
    if not lo <= price <= hi: raise HTTPException(422, {"code": "price", "message": "The price must stay between the smallest and the biggest", "least": lo, "most": hi})
    a.state, a.price, a.answered_at = "yes", price, M.now_ms(); o.until_at = min(o.begin_at, max(o.until_at, M.now_ms() + rule(db, "liftPickMin", place={"state": o.state_code, "district": o.district}) * MIN)) if o.later_at else max(o.until_at, M.now_ms() + rule(db, "liftPickMin", place={"state": o.state_code, "district": o.district}) * MIN)
    ring.stop(db, o.id, u.id); tell(db, o.person_id, f"{_first(u)} can take you" if o.service != "parcel" else f"{_first(u)} can bring it", f"{o.number}: choose and it is yours", o.id); db.commit(); return {"ok": True, "price": price}
class StepIn(BaseModel): to: Literal["here", "riding", "done"]; code: str = Field("", max_length=6); photo: str | None = Field(None, max_length=400)
ORDER: list = []      # vibeloop6 (lift_rides): f(db, [(metres, driver, vehicle)]) -> the same rows in the admin's order
ASK_GUARD: list = []      # vibeloop6 (map_guard): f(db, u, lat, lng) -> 404 outside the service areas
PLACE_GUARD: list = []      # vibeloop6 (map_guard): f(db, driver, mock, fix_at) -> 422/409 for a fake or old place
BEFORE_YES: list = []      # f(db, order, driver) -> 409 to stop a yes
BEFORE_STEP: list = []      # vibeloop7: f(db, order, to, photo) -> 409 when a parcel's proof is missing
@router.post("/lift/orders/{oid}/step")
def step(oid: str, b: StepIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """here, riding (with the person's code), done (a parcel: with the code at the door). An order that was booked can always be finished, also when the switch goes off."""
    o = _of(db, u, oid, "driver")
    if o.state == b.to: return order_json(db, o, u)      # the same tap again
    want = o.code_enc if b.to == "riding" else o.end_code_enc if b.to == "done" else None
    if (o.state, b.to) in MOVES and want:
        most = rule(db, "liftCodeTries", place={"state": o.state_code, "district": o.district})
        if o.tries >= most: raise HTTPException(409, "Too many wrong codes. Support will help you")
        if not secrets.compare_digest(C.decrypt(want).encode(), b.code.strip().encode()): o.tries += 1; db.commit(); raise HTTPException(409, "This code isn't right. Ask for it again")
        o.tries = 0
    for f in BEFORE_STEP: f(db, o, b.to, b.photo)
    move(db, o, b.to, "D", u.id); out = order_json(db, o, u); db.commit(); return out


# ---------------------------------------------------------------- own-way drop
class TripIn(BaseModel):
    key: str = Field(min_length=8, max_length=80); vehicleId: str = ID; from_: Pt = Field(alias="from"); to: Pt; leaveAt: int = Field(ge=0); seats: int = Field(ge=0, le=6); perKm: int = Field(ge=0, le=1_000_000); parcels: bool = False; women: bool = False
def trip_json(db: Session, t: T) -> dict:
    from .lift_times import of
    d = db.get(M.User, t.driver_id)
    return {"id": t.id, "state": t.state, "from": {"name": t.from_name, "lat": t.from_lat or None, "lng": t.from_lng or None}, "to": {"name": t.to_name, "lat": t.to_lat or None, "lng": t.to_lng or None}, "line": t.line, "km": t.km, "leaveAt": t.leave_at, "seats": t.seats, "free": t.free, "perKm": t.per_km, "parcels": t.parcels, "women": t.women, "vehicleId": t.vehicle_id,
            "people": [{"id": o.id, "number": o.number, "name": _first(db.get(M.User, o.person_id) if d and o.person_id and not _left(db, d, o, o.person_id) else None), "state": o.state, "seats": o.seats, "service": o.service, "times": of(db, o, d) if d else None} for o in db.scalars(select(O).where(O.trip_id == t.id, O.state.in_((*L.HOLDS, "done"))).order_by(O.at))]}
@router.post("/lift/trips")
def new_trip(b: TripIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    need(db, u)
    if t := db.scalar(select(T).where(T.driver_id == u.id, T.key == b.key)): return trip_json(db, t)
    place = where(db, b.from_.lat, b.from_.lng); p = {"state": place[0], "district": place[1]}; now = M.now_ms(); v = db.get(V, b.vehicleId); kinds = [k for k, yes in (("way", b.seats > 0), ("parcel", b.parcels)) if yes]
    if not kinds: raise HTTPException(422, "Give a seat or take parcels")
    for k in kinds:
        check(db, u, k, *place)
        if why := cannot(db, u, v, k) or barred(db, k, b.from_, b.to, b.leaveAt): raise HTTPException(409, why)
        lim = limits(db, k, *place)
        if not lim["least"] <= b.perKm <= lim["most"]: raise HTTPException(422, {"code": "price", "message": "The price for a kilometre must stay between the smallest and the biggest", "least": lim["least"], "most": lim["most"]})
    if b.seats > v.seats: raise HTTPException(422, f"This vehicle has {v.seats} seats for people")
    if b.women and (not woman_drives(db, u) or not on(db, u, "liftWomen")): raise HTTPException(409, "Women only is for women whose papers our team has seen")
    if not now + 5 * MIN <= b.leaveAt <= now + rule(db, "liftPlanDays", place=p) * DAY: raise HTTPException(422, "Choose a time from 5 minutes from now, within the days that can be planned")
    km, _, line, _, _ = _way(db, u, b.from_, b.to, "way", place); db.scalar(select(ShopDriver.user_id).where(ShopDriver.user_id == u.id).with_for_update())
    if busy(db, u.id, b.leaveAt, b.leaveAt + km * 90_000): raise HTTPException(409, "You have another order or trip at that time")
    la, ln = [x[0] for x in line], [x[1] for x in line]
    t = T(driver_id=u.id, vehicle_id=v.id, key=b.key, from_name=b.from_.name, from_lat=b.from_.lat, from_lng=b.from_.lng, to_name=b.to.name, to_lat=b.to.lat, to_lng=b.to.lng, line=line, km=km, leave_at=b.leaveAt, seats=b.seats, free=b.seats, per_km=b.perKm, parcels=b.parcels, women=b.women, state_code=place[0], district=place[1], lat0=min(la), lat1=max(la), lng0=min(ln), lng1=max(ln)); db.add(t)
    try: db.flush()
    except IntegrityError: db.rollback(); t = db.scalar(select(T).where(T.driver_id == u.id, T.key == b.key))
    out = trip_json(db, t); db.commit(); return out
@router.get("/lift/trips")
def trips(over: bool = False, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return {"items": [trip_json(db, t) for t in db.scalars(select(T).where(T.driver_id == u.id, T.state.in_(("done", "cancelled") if over else ("open", "going"))).order_by(T.leave_at.desc() if over else T.leave_at).limit(50))]}
@router.post("/lift/trips/{tid}/{what}")
def trip_step(tid: str, what: Literal["go", "done", "cancel"], b: WhyIn | None = None, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """cancel: everybody on it is told and gets the fee back; the driver says why when somebody is on it."""
    ids = list(db.scalars(select(O.id).where(O.trip_id == tid, O.state.in_(("asking", *L.HOLDS))).order_by(O.id))); os = [locked(db, i) for i in ids]      # orders first, then the trip: the one order of locks
    t = db.scalar(select(T).where(T.id == tid).with_for_update().execution_options(populate_existing=True)); why = (b.why if b else "").strip(); to = {"go": "going", "done": "done", "cancel": "cancelled"}[what]
    if not t or t.driver_id != u.id: raise HTTPException(404, "Not found")
    if t.state == to: return trip_json(db, t)
    if (t.state, to) not in (("open", "going"), ("open", "cancelled"), ("going", "done")): raise HTTPException(409, "This can't be done now")
    if what == "cancel":
        if any(o.state in L.HOLDS for o in os) and len(why) < 3: raise HTTPException(422, "Say why")
        for o in os:
            if o.state == "asking": move(db, o, "cancelled", "A", u.id, "The driver doesn't go")
            elif o.state in L.HOLDS: move(db, o, "cancelled", "A" if o.state == "paying" else "D", u.id, why)
    elif what == "done" and any(o.state in L.HOLDS[1:] for o in os): raise HTTPException(409, "Finish everybody on it first")
    elif what == "done":      # somebody is still on the pay page: that payment comes too late and goes back (paid() says False)
        for o in os:
            if o.state in ("asking", "paying"): move(db, o, "ended", "T")
    elif what == "go":
        for o in os:
            if o.state == "asking": move(db, o, "ended", "T")
    t.state = to; db.flush(); out = trip_json(db, t); db.commit(); return out


# ---------------------------------------------------------------- the clock
def sweep(db: Session) -> int:
    """Requests and held seats end by themselves; finished ones lose their places and doors after the admin's days."""
    now = M.now_ms(); n = 0
    for f in SWEEP: f(db)
    for i in list(db.scalars(select(O.id).where(O.until_at.isnot(None), O.until_at <= now, O.state.in_(("asking", "paying"))).order_by(O.until_at).limit(200))):
        o = locked(db, i)
        if o and o.state in ("asking", "paying") and o.until_at and o.until_at <= now: move(db, o, "ended", "T"); n += 1
        db.commit()
    for i in list(db.scalars(select(O.id).outerjoin(ShopDriver, ShopDriver.user_id == O.driver_id).outerjoin(V, V.id == O.vehicle_id).outerjoin(M.User, M.User.id == O.driver_id).where(O.state.in_(("booked", "here")), or_(ShopDriver.state == "blocked", V.state.in_(("paused", "ended")), M.User.suspended.is_(True))).limit(200))):
        o = locked(db, i)      # staff stopped this driver or vehicle: a lift that hasn't begun doesn't begin
        if o and o.state in ("booked", "here"): move(db, o, "cancelled", "A", "", "This driver can't come. Please ask again"); n += 1
        db.commit()
    old = now - rule(db, "liftKeepDays") * DAY
    db.execute(update(T).where(T.state.in_(("done", "cancelled")), T.leave_at < old, T.lat1 != 0).values(line=[], from_lat=0, from_lng=0, to_lat=0, to_lng=0, lat0=0, lat1=0, lng0=0, lng1=0))
    db.execute(update(O).where(O.state.in_(L.OVER), O.state_at < old, O.exact_enc.isnot(None)).values(exact_enc=None, from_lat=None, from_lng=None, to_lat=None, to_lng=None)); db.execute(update(T).where(T.state.in_(("open", "going")), T.leave_at < now - DAY, ~select(O.id).where(O.trip_id == T.id, O.state.in_(L.HOLDS)).exists()).values(state="done")); db.commit(); return n


# ---------------------------------------------------------------- for the five desks (vibeloop2). Plain functions: rights, the second person and the place of the staff are the desk's
def running(db: Session, state: str = "", district: str = "", after: int = 0, limit: int = 50) -> list[dict]:
    """What happens now, the one that should have begun longest ago first. `late`: its time has passed and it hasn't begun."""
    w = [O.state.not_in(L.OVER), O.begin_at > after, *([O.state_code == state] if state else []), *([O.district == district] if district else [])]; now = M.now_ms()
    return [{"id": o.id, "number": o.number, "service": o.service, "state": o.state, "from": o.from_name, "to": o.to_name, "km": o.km, "beginAt": o.begin_at, "price": o.price, "fee": o.fee, "stateCode": o.state_code, "district": o.district, "late": o.state in ("booked", "here") and now > o.begin_at + 15 * MIN or o.state == "riding" and now > o.end_at + 30 * MIN} for o in db.scalars(select(O).where(*w).order_by(O.begin_at).limit(min(limit, 200)))]
def vehicles(db: Session, state: str = "waiting", limit: int = 50) -> list[dict]:
    return [{"id": v.id, "userId": v.user_id, "kind": v.kind, "name": v.name, "colour": v.colour, "seats": v.seats, "helmets": v.helmets, "photos": v.photos, "state": v.state, "sentAt": v.sent_at, "openedAt": v.opened_at} for v in db.scalars(select(V).where(V.state == state).order_by(V.sent_at).limit(min(limit, 200)))]
def decide_vehicle(db: Session, a: M.User, vid: str, to: Literal["open", "refused", "paused"], reason: str = "") -> V:
    """The caller commits. Nobody decides about their own vehicle."""
    v = db.get(V, vid, with_for_update=True, populate_existing=True)
    if not v: raise HTTPException(404, "Not found")
    if v.user_id == a.id: raise HTTPException(403, "Somebody else must decide about your own vehicle")
    if v.state == to: return v
    if v.state not in {"open": ("waiting", "paused"), "refused": ("waiting",), "paused": ("open",)}[to]: raise HTTPException(409, "This can't be done now")
    if to != "open" and len(reason.strip()) < 3: raise HTTPException(422, "Say why")
    from . import paper_log as PL
    if to == "open": PL.may_finish(db, a)
    PL.add(db, a, "vehicle", "final", v.user_id, {"open": "yes", "refused": "no", "paused": "paused"}[to], ref=vid, kind="vehicle", reason="" if to == "open" else reason, remark=reason)
    v.state, v.reason, v.decided_by, v.decided_at = to, reason.strip()[:300], a.id, M.now_ms(); tell(db, v.user_id, {"open": "Your vehicle is ready", "refused": "Your vehicle needs a change", "paused": "Your vehicle is paused"}[to], v.reason or v.name, v.id, "LiftVehicles"); audit(db, a.handle, "lift.vehicle", f"{vid}: {to}"); db.flush()
    if to == "refused" and (f := getattr(money(), "vehicle_refused", None)): f(db, v, reason.strip()[:300])      # the opening amount goes back
    return v
def _save(db: Session, a: M.User, key: str, place: str, values: dict, what: str) -> dict:
    import re
    if not re.fullmatch(r"IN|[A-Z]{2}|[A-Z]{2}:[a-z0-9-]{1,80}", place): raise HTTPException(422, "Unknown place")
    kv_lock(db, NS, key); r = db.get(M.KV, (NS, key), populate_existing=True); v = dict(r.value) if r and isinstance(r.value, dict) else {}; row = {**(v.get(place) or {}), **values}; v[place] = {k: x for k, x in row.items() if x is not None}
    db.merge(M.KV(ns=NS, key=key, value=v)); audit(db, a.handle, what, f"{place}: {json.dumps(values)[:300]}"); db.flush(); return v
def set_area(db: Session, a: M.User, place: str, values: dict[str, bool | None]) -> dict:
    """{part: True, False, or None to take the own value away}. Opening a paid lift for a state needs its checked paper; all of India can't be opened for one."""
    if bad := set(values) - set(PARTS): raise HTTPException(422, f"Unknown part: {sorted(bad)[0]}")
    for s in L.VEHICLES:
        if values.get(SWITCH[s]) is True and (place == "IN" or not paper_ok(db, s, place[:2])): raise HTTPException(409, "A paid lift is opened state by state, after the state's permission paper is in and checked")
    return _save(db, a, AREA, place, values, "lift.area")
def set_prices(db: Session, a: M.User, place: str, service: str, v: dict | None) -> dict:
    """{start, least, most} in paise; None takes the own value away. Running orders keep the price they were made with."""
    if service not in L.SERVICES: raise HTTPException(422, "Unknown kind")
    if v is not None and (set(v) != {"start", "least", "most"} or any(isinstance(x, bool) or not isinstance(x, int) or not 0 <= x <= 1_000_000 for x in v.values()) or v["least"] > v["most"]): raise HTTPException(422, "Start, least and most: whole paise, the least not above the most")
    return _save(db, a, PRICES, place, {service: v}, "lift.prices")


# ---------------------------------------------------------------- somebody leaves
def erase(db: Session, uid: str) -> None:
    """What runs is cancelled and the other side told; the rows stay as a money record without places, doors, codes and words."""
    for i in list(db.scalars(select(O.id).where(or_(O.person_id == uid, O.driver_id == uid), O.state.not_in(L.OVER)).order_by(O.id))): move(db, locked(db, i), "cancelled", "A", "", "The account was closed")
    db.execute(update(O).where(O.person_id == uid).values(exact_enc=None, from_name="", to_name="", from_lat=None, from_lng=None, to_lat=None, to_lng=None, parcel={}, why=""), execution_options={"synchronize_session": False})
    db.execute(update(T).where(T.driver_id == uid, T.state.in_(("open", "going"))).values(state="cancelled")); db.execute(update(T).where(T.driver_id == uid).values(from_name="", to_name="", from_lat=0, from_lng=0, to_lat=0, to_lng=0, line=[], lat0=0, lat1=0, lng0=0, lng1=0))
    from .driver_stars import forget; forget(db, uid)      # the ready sentences of both sides
    db.execute(update(L.LiftStar).where(L.LiftStar.by_id == uid).values(words=""), execution_options={"synchronize_session": False})      # the star stays for the other side, their words do not
    db.execute(update(V).where(V.user_id == uid).values(state="ended", plate_enc=None, plate_hash=None, photos=[], name="", reason=""))
    db.execute(delete(M.KV).where(M.KV.ns.in_(("driver_hours", "driver_cash")), M.KV.key == uid))      # city_rides: the weekly hours; city_driver: no cash jobs
