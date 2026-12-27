"""Drivers of the shop (owner yes 16 Dec 2026, the shop page "Drivers"). features.shop and shopDrivers, both OFF. Extends: papers = the Trust vault (trust_docs), the place gate and the
"newest point only" rule = live_location, where somebody works = India's PIN codes (geo_india). Tables: models_shop_drivers (migration: vibeloop4).

  GET  /me/driver                       my state, papers, what is missing, my limits
  PUT  /me/driver                       {vehicle, works, pin, km, helper?}: while draft, refused or paused; open: only works, km and helper
  POST /me/driver/send                  all papers added -> waiting for staff
  POST /me/driver/online                {on}
  POST /me/driver/jobs                  {lat?, lng?}: my running jobs and the free ones near me. The point is used for this answer only: not kept, not logged
  GET  /me/driver/day?day=              trips, cash to hand over, hours, costs; POST /me/driver/cost {what, paise}
  POST /shop-jobs/{id}/take · /release  first one wins; release only before pick up
  POST /shop-jobs/{id}/step             {to, code?, cashPaise?}; PUT /shop-jobs/{id}/place {lat, lng}; POST /shop-jobs/{id}/late {minutes, why}
  POST /shop-jobs/{id}/nobody           {do: ring | neighbour | back}
  POST /me/driver/help                  {kind: accident | wrong, note, jobId?}: works without a plan and while paused. 112 is the phone's own call, never ours
  GET  /shop-jobs/of/{ref}              the buyer: steps, about when, the map while somebody is on the way, the code; PUT .../wishes; POST .../neighbour {yes}
  Staff: the desks Drivers and Drivers who need help (shop_drivers_desk.py)

Rules: no job before the final yes of staff, and only for the vehicle and work they allowed. A place is shared only during a job: the newest point, on the job's own row, gone the moment it ends.
A driver sees the street before taking it and the door only while the job runs; the buyer's phone number never. Nothing here takes or moves money: cash and pay are numbers for vibeloop5's part."""
import json, math, secrets
from datetime import datetime, timedelta, timezone
from typing import Literal
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session, object_session
from . import crypto_store as C, models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .leaving import gone_for
from .models_shop_drivers import LIVE, OVER, VEHICLES, WORKS, ShopDriver, ShopJob
from . import live_eta as LE, ring
from .ratelimit import write_limit
from .security import audit, current_user

for _k, _p in (("shop", []), ("shopDrivers", ["shop", "trustVault"]), ("shopLiveMap", ["shopDrivers"])):
    BASE["features"].setdefault(_k, False); META.setdefault(_k, ("glow", "vibeloop6" if _k != "shop" else "vibeloop4", "normal", _p))
router = APIRouter(tags=["shop-drivers"])
MIN, DAY, IST = 60_000, 86_400_000, timezone(timedelta(hours=5, minutes=30))
SPEED = {"two": 22, "three": 18, "four": 20, "truck": 16}      # km an hour in a town, for "about": always said as an estimate
IDS = ("aadhaar", "pan", "voter_id", "passport")
OK = ("accepted", "renewing")
NAMES = {"driving_licence": "Driving licence", "vehicle_papers": "Vehicle papers", "vehicle_insurance": "Insurance", "vehicle_photos": "Vehicle photos", "identity": "Proof of who they are", "bank": "Bank account or UPI"}
PAPERS = ("driving_licence", "vehicle_papers", "vehicle_insurance", "vehicle_photos", "identity", "bank")
DEFAULT = {"papers": list(PAPERS), "maxKm": 15, "atOnce": 3, "waitMinutes": 5, "rings": 2, "maxHours": 10, "offerSeconds": 30, "sameWayM": 1000, "addressDays": 7, "releasesDay": 5}
RANGE = {"maxKm": (1, 50), "atOnce": (1, 10), "waitMinutes": (1, 30), "rings": (1, 5), "maxHours": (1, 16), "offerSeconds": (10, 120), "sameWayM": (100, 5000), "addressDays": (1, 60), "releasesDay": (1, 50)}
MAY_WORK: list = []      # vibeloop5 adds f(db, uid) -> reason or None (plan ended, wallet not paid up). A running job is always finished
def _part(db: Session, j: ShopJob, old: str):
    from .shop_orders import on_job
    on_job(db, j, old)
BEFORE_PICK: list = []      # f(db, job, code) before the packet leaves the store: raises when the store's code is wrong (shop_order_times.py)
FIRST: list = []      # f(db, job ids) -> the ones staff put first (city_jobs)
FITS: list = []      # f(db, driver, job) -> False when the job isn't for this driver (city_zone: the kinds of vehicle of an area)
BEFORE_DROP: list = []      # f(db, job, driver) before "delivered": raises when a needed proof is missing (shop_parcel_more)
MORE: list = []      # f(job) -> dict for the driver whose job it is: order number, times, whether a code is asked
ON_STEP: list = [_part]  # f(db, job, old), in the same transaction: the order part follows its job
ON_DRIVER: list = []     # f(db, driver, action), in the same transaction: open, refuse, pause. Returns what staff should know, or nothing (shop_pay.on_driver: money back after a no)


# ---------------------------------------------------------------- the gates
def on(db: Session, u: M.User | None, key: str = "shopDrivers") -> bool:
    from .realtime import feature
    return feature(db, u, "shop") is True and feature(db, u, "shopDrivers") is True and (key == "shopDrivers" or feature(db, u, "shopLiveMap") is True)

def _quiet(db: Session, u: M.User) -> bool:
    from .driver_rules import quiet_now; return quiet_now(db, u)      # the person's own quiet hours (driver_rules.py, driverRules OFF): nothing is offered then
def _takes(db: Session, u: M.User, buyer_id: str | None) -> bool:
    from .driver_rules import takes; return takes(db, u, buyer_id)      # "only women may book me" (driverWomenOnly OFF): the buyer's own optional word
def _speaks(db: Session, u: M.User, uid: str) -> list[str] | None:
    from .driver_rules import spoken; return spoken(db, u, uid)      # the languages of the person who carries it, on the buyer's page

def _need(db: Session, u: M.User, join: bool = False):
    """join: one driver account for all work, so joining and being on duty also work where only lifts are on."""
    from .adult import need_adult
    if not on(db, u) and not (join and _lifts(db, u)): raise HTTPException(404, "Not available")
    need_adult(u, "Driving for the shop is for people aged 18 or over")

def _lifts(db: Session, u: M.User) -> bool:
    from .lift import on as lifts
    return lifts(db, u)
def carries(have: str, want: str | None) -> bool: return not want or have == want or have in ("four", "truck") and want == "three" or have == "truck" and want == "four"      # what fits an auto fits a car or van

def _places(db: Session, u: M.User) -> bool:
    from .location_gate import allowed
    return allowed(db, u)

def cfg(db: Session) -> dict:
    r = db.get(M.KV, ("shop", "drivers")); return {**DEFAULT, **(r.value if r and isinstance(r.value, dict) else {})}

def metres(a, b, c, d) -> int | None:
    if None in (a, b, c, d): return None
    r = math.radians; h = math.sin(r(c - a) / 2) ** 2 + math.cos(r(a)) * math.cos(r(c)) * math.sin(r(d - b) / 2) ** 2
    return round(12_742_000 * math.asin(math.sqrt(min(1.0, h))))

def about(m: int | None, vehicle: str | None) -> int | None:
    """Minutes by road, an estimate: the straight line and a third more."""
    return None if m is None else max(1, round(m * 1.35 / 1000 / SPEED.get(vehicle or "two", 20) * 60))


# ---------------------------------------------------------------- papers (Trust vault)
def papers(db: Session, uid: str, need: list[str]) -> list[dict]:
    from .trust_models import TrustDoc
    rows, old, out, now = {}, {}, [], M.now_ms()
    for d in db.scalars(select(TrustDoc).where(TrustDoc.user_id == uid).order_by(TrustDoc.at)):
        if d.status != "withdrawn": rows[d.kind] = d
        elif d.decided_at and not d.reason and (d.valid_until or 0) > now: old[d.kind] = d      # was accepted and still runs: it counts while its new one is being checked
    for k in need:
        if k == "bank":      # the payout details everybody who earns already has (payouts.py): bank or UPI, checked there
            from .payouts import CreatorKyc
            y = db.get(CreatorKyc, uid); st = {None: "missing", "verified": "accepted", "rejected": "again"}.get(y.status if y else None, "added")
            out.append({"id": None, "kind": k, "state": st, "until": None, "reason": (y.note or None) if y and st == "again" else None}); continue
        got = [rows[i] for i in IDS if i in rows] if k == "identity" else [rows[k]] if k in rows else []
        d = next((x for x in got if x.status == "accepted"), got[0] if got else None)
        state = "missing" if not d else "ended" if d.valid_until and d.valid_until <= now else "accepted" if d.status == "accepted" else "again" if d.status in ("refused", "reupload") else "added"
        if state == "added" and (o := old.get(d.kind)): out.append({"id": d.id, "kind": k, "state": "renewing", "until": o.valid_until, "reason": None}); continue
        out.append({"id": d.id if d else None, "kind": k, "state": state, "until": d.valid_until if d else None, "reason": (d.reason or None) if d and state == "again" else None})
    return out

def cannot(db: Session, d: ShopDriver, c: dict) -> str | None:
    """Why no new job may come now. A running one is always finished."""
    if d.state != "open": return {"paused": "Your work is paused", "blocked": "Your driver account is closed"}.get(d.state, "Staff have not said yes yet")
    bad = next((p for p in papers(db, d.user_id, c["papers"]) if p["state"] not in OK and not (p["kind"] == "bank" and p["state"] == "added")), None)      # a changed bank account is checked while they work
    if bad: return "A paper has ended. Add the new one." if bad["state"] == "ended" else "A paper needs to be checked again"
    return next((w for f in MAY_WORK if (w := f(db, d.user_id))), None)


# ---------------------------------------------------------------- joining
def _mine(db: Session, u: M.User, lock: bool = False) -> ShopDriver | None:
    return db.get(ShopDriver, u.id, with_for_update=True, populate_existing=True) if lock else db.get(ShopDriver, u.id)

def view(db: Session, d: ShopDriver | None, u: M.User) -> dict:
    c = cfg(db); ps = papers(db, u.id, c["papers"]); d = d or ShopDriver(user_id=u.id, state="draft", vehicle="two", works=[], allowed=[], pin="", town="", km=5, reason="", version=0)
    miss = [k for k, ok in (("works", d.works), ("pin", d.pin), ("helper", d.helper_enc)) if not ok] + [p["kind"] for p in ps if p["state"] in ("missing", "again", "ended")]
    return {"state": d.state, "vehicle": d.vehicle, "works": d.works or [], "allowed": d.allowed or [], "pin": d.pin, "town": d.town, "km": d.km, "helper": json.loads(C.decrypt(d.helper_enc)) if d.helper_enc else None,
            "ownOf": d.store_id, "online": d.on_since is not None, "onSince": d.on_since, "reason": d.reason or None, "sentAt": d.sent_at, "papers": ps, "missing": miss,
            "cannot": cannot(db, d, c) if d.state in ("open", "paused", "blocked") else None, "places": _places(db, u), "maxKm": c["maxKm"], "atOnce": c["atOnce"]}

class Helper(BaseModel): name: str = Field(min_length=2, max_length=60); phone: str = Field(pattern=r"^\+?\d{10,13}$")
class DriverIn(BaseModel):
    vehicle: Literal[VEHICLES] | None = None  # type: ignore[valid-type]
    works: list[Literal[WORKS]] | None = Field(default=None, max_length=4)  # type: ignore[valid-type]
    pin: str | None = Field(default=None, pattern=r"^[1-9]\d{5}$"); km: int | None = Field(default=None, ge=1, le=50); helper: Helper | None = None

@router.get("/me/driver")
def me(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, True); return view(db, _mine(db, u), u)

@router.put("/me/driver")
def save(b: DriverIn, u: M.User = Depends(write_limit("shop_driver")), db: Session = Depends(get_db)):
    from .geo_india import GeoDistrict, GeoPin
    _need(db, u, True); db.get(M.User, u.id, with_for_update=True); d = _mine(db, u, True)
    if not d: d = ShopDriver(user_id=u.id, state="draft", works=[], allowed=[], vehicle="two", pin="", town="", km=5, reason="", version=1); db.add(d)
    if d.state == "blocked": raise HTTPException(403, "Your driver account is closed")
    if d.state in ("waiting", "open", "paused") and (b.vehicle not in (None, d.vehicle) or b.pin not in (None, d.pin)):
        raise HTTPException(409, "Staff checked this vehicle and place. Ask LoopVib staff to change it.")
    if b.vehicle: d.vehicle = b.vehicle
    if b.works is not None: d.works = [w for w in WORKS if w in b.works]
    if b.km is not None: d.km = min(b.km, cfg(db)["maxKm"])
    if b.helper: d.helper_enc = C.encrypt(json.dumps(b.helper.model_dump()))
    if b.pin and b.pin != d.pin:
        p = db.get(GeoPin, b.pin)
        if not p: raise HTTPException(404, "We don't know this PIN code yet")
        t = db.get(GeoDistrict, p.district_id); d.pin, d.state_code, d.lat, d.lng = p.pin, p.state_code, p.lat, p.lng; d.town = ", ".join(x for x in (p.office, t.name if t else "") if x)[:80]
    d.version += 1; db.commit(); return view(db, d, u)

@router.post("/me/driver/send")
def send(u: M.User = Depends(write_limit("shop_driver")), db: Session = Depends(get_db)):
    _need(db, u, True); d = _mine(db, u, True)
    if not d or d.state not in ("draft", "refused"): raise HTTPException(409, "This was sent already")
    if (v := view(db, d, u))["missing"]: raise HTTPException(400, {"code": "missing", "missing": v["missing"], "message": "Something is still missing"})
    from .shop_guides import must_see
    from .staff_fields import missing
    must_see(db, u, "driver", "open")
    if why := missing(db, u, "driver"): raise HTTPException(409, why)      # a question staff added to this form (OFF)
    d.state, d.sent_at, d.reason, d.version = "waiting", M.now_ms(), "", d.version + 1; audit(db, u.handle, "shop.driver.send", u.id); db.commit(); return view(db, d, u)


# ---------------------------------------------------------------- on duty, and the hours
def _day(at: int | None = None) -> str: return datetime.fromtimestamp((at or M.now_ms()) / 1000, IST).strftime("%Y-%m-%d")
def _midnight(day: str) -> int: return int(datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=IST).timestamp() * 1000)

def _off(db: Session, d: ShopDriver, until: int | None = None):
    """Off duty: the minutes go to the days they were worked on."""
    a, z = d.on_since, until or M.now_ms(); d.on_since = None
    while a is not None and a < z:
        day = _day(a); end = min(z, _midnight(day) + DAY); r = kv_lock(db, "driverday", f"{d.user_id}:{day}"); r.value = {**r.value, "ms": (r.value.get("ms") or 0) + end - a}; a = end

class OnIn(BaseModel): on: bool
@router.post("/me/driver/online")
def online(b: OnIn, u: M.User = Depends(write_limit("shop_driver")), db: Session = Depends(get_db)):
    if b.on: _need(db, u, True)      # going off duty always works, also with the switch OFF
    d = _mine(db, u, True)
    if not d: raise HTTPException(404, "Not found")
    if b.on and d.on_since is None:
        if not _places(db, u): raise HTTPException(409, "Places aren't open on LoopVib yet, so no job can come")
        if why := cannot(db, d, cfg(db)): raise HTTPException(409, why)
        from .shop_guides import must_see
        must_see(db, u, "driver", "first")      # before the first job
        d.on_since = M.now_ms()
    elif not b.on and d.on_since is not None: _off(db, d)
    db.commit(); return {"online": d.on_since is not None, "onSince": d.on_since}


# ---------------------------------------------------------------- one driver, one kind of work at a time
SOON = 60 * MIN      # a job or a ride that begins within this time counts as now
def at_work(db: Session, uid: str, begin: int) -> bool:
    """A delivery that runs would still run when this ride begins. Asked by lift.busy; both sides hold the driver's row while they decide."""
    now = M.now_ms(); due = db.execute(select(ShopJob.due_at).where(ShopJob.driver_id == uid, ShopJob.state.in_(LIVE))).scalars().all()
    return any(begin < max(d or 0, now) + SOON for d in due)
def on_ride(db: Session, uids: list[str]) -> set[str]:
    """Who of these is on a ride, or has one that begins soon: no delivery is given or taken meanwhile. People on an own-way drop are different: deliveries on that way are allowed (multiStop)."""
    from .models_lift import HOLDS, LiftOrder as LO
    now = M.now_ms(); return set(db.scalars(select(LO.driver_id).where(LO.driver_id.in_(uids or [""]), LO.trip_id.is_(None), LO.state.in_(HOLDS), or_(LO.state.in_(("here", "riding")), (LO.begin_at < now + SOON) & (LO.end_at > now))).distinct()))


# ---------------------------------------------------------------- jobs
class Pt(BaseModel): lat: float = Field(ge=6, le=38, allow_inf_nan=False); lng: float = Field(ge=68, le=98, allow_inf_nan=False)      # India
class Near(BaseModel): at: Pt | None = None

def cash_at(j: ShopJob) -> str: return "picked" if j.work == "parcels" else "delivered"      # who sends a parcel pays when it is picked up
def cash_to(j: ShopJob) -> str: return "store" if any(s.get("cashTo") == "store" for s in j.steps or []) else "loopvib"      # shop_pay.on_job says so when the job is taken
def _counter(j: ShopJob) -> bool: return j.work == "parcels" and bool(j.to_enc) and json.loads(C.decrypt(j.to_enc)).get("counter") is True      # nobody at a courier's counter knows a code
def job_view(j: ShopJob, full: bool, frm: tuple | None = None, vehicle: str | None = None) -> dict:
    """What its driver sees. Before taking it (full=False): the area, never the name or the door."""
    trip = metres(j.from_lat, j.from_lng, j.to_lat, j.to_lng)
    if trip is not None and not full: trip = max(500, 500 * round(trip / 500))      # half kilometres: a few exact ones from known stores would point at the door. The pay was set when the job was made
    o = {"id": j.id, "work": j.work, "state": j.state, "from": j.from_name, "area": j.to_area, "trip": trip, "minutes": about(trip, vehicle), "away": metres(*frm, j.from_lat, j.from_lng) if frm else None,
         "packets": j.packets, "cashPaise": j.cash_paise, "payPaise": j.pay_paise, "dueAt": j.due_at, "cashAt": cash_at(j), "cashTo": cash_to(j)}
    if st := (j.steps or [{}])[0].get("street"):      # a short name and a number, never which homes
        from .shop_street import tag
        if db := object_session(j): o["street"] = tag(db, j.store_id, st)
    if full:
        to = json.loads(C.decrypt(j.to_enc)) if j.to_enc and j.state in LIVE else None; frm_ = to.pop("from", None) if to else None      # a parcel's sender lives there: sealed with the rest
        if j.state == "going_back": to = None      # on the way back nobody needs the other home any more
        o |= {"fromAddress": frm_ or j.from_addr, "fromAt": {"lat": j.from_lat, "lng": j.from_lng} if j.from_lat is not None else None, "to": to,
              "toAt": {"lat": j.to_lat, "lng": j.to_lng} if to and j.to_lat is not None else None, "home": {k: v for k, v in j.home.items() if k not in ("allowed", "photo")} if j.home else j.home, "steps": j.steps, "needsPhoto": needs_photo(j), "photoThere": bool((j.home or {}).get("photo")), "codeFree": bool((j.home or {}).get("allowed") or (j.home or {}).get("buyer"))}
        for f in MORE: o |= f(j)
    return o

def _step(db: Session, j: ShopJob, to: str, by: str, **more):
    old = j.state; now = M.now_ms(); j.state = to; j.steps = [*(j.steps or []), {"to": to, "at": now, "by": by, **more}]
    if old == "open": ring.stop(db, j.id)      # taken or cancelled: every phone stops
    if to in OVER: j.over_at, j.live = now, None      # the place goes with the job
    if to == "open": j.driver_id, j.live, j.home = None, None, None
    for f in ON_STEP: f(db, j, old)

def _tell(db: Session, uid: str | None, title: str, body: str, ref: str, route: str = "ShopTrack"):
    if uid: db.add(M.Notice(user_id=uid, kind="orders", title=title, body=body[:300], route=route, params={"id": ref}))

def make_job(db: Session, *, order_ref: str, work: str, from_name: str, from_addr: str, to_area: str, to: dict, from_at: tuple | None = None, to_at: tuple | None = None, from_pin: str = "", store_id: str | None = None,
             sender_id: str | None = None, buyer_id: str | None = None, own_only: bool = False, vehicle: str | None = None, packets: int = 1, cash_paise: int = 0, pay_paise: int | None = None, due_at: int | None = None, code: str | None = None, street: str | None = None) -> ShopJob:
    """vibeloop4's order part (or a parcel) needs a driver. The same order_ref (the part id) again gives the same job. code = the part's door code. The caller commits. to = {name, address, wishes}. street = the run of homes that share a delivery fee (shop_street.py), so the driver can take their jobs together."""
    if j := db.scalar(select(ShopJob).where(ShopJob.order_ref == order_ref)): return j
    if work not in WORKS or cash_paise < 0: raise ValueError("work or cash")
    a, b = from_at or (None, None), to_at or (None, None)
    j = ShopJob(order_ref=order_ref, work=work, from_name=from_name[:120], from_addr=from_addr[:300], from_pin=from_pin, from_lat=a[0], from_lng=a[1], to_area=to_area[:120], to_enc=C.encrypt(json.dumps(to)),
                to_lat=b[0], to_lng=b[1], store_id=store_id, sender_id=sender_id, buyer_id=buyer_id, own_only=own_only, vehicle=vehicle, packets=packets, cash_paise=cash_paise, pay_paise=pay_paise, due_at=due_at,
                code_enc=None if code == "" else C.encrypt(code or f"{secrets.randbelow(10_000):04d}"), steps=[{"to": "open", "at": M.now_ms(), "by": "shop", **({"code": False} if code == "" else {}), **({"street": street} if street else {})}])      # "": the admin's rule asks no code at the door
    db.add(j); db.flush()
    near = _free(db, j, 20)
    for uid in near: _tell(db, uid, "New delivery", f"{j.from_name} to {j.to_area}", j.id, "DriverWork")
    ring.start(db, j.id, near, "job", "DriverWork", {"id": j.id}, cfg(db)["offerSeconds"])
    return j

def cancel_job(db: Session, order_ref: str) -> str | None:
    """The order ended. Before pick up the job just ends; after it the goods go back. The caller commits; the new state comes back."""
    j = db.scalar(select(ShopJob).where(ShopJob.order_ref == order_ref).with_for_update())
    if not j or j.state in OVER: return j.state if j else None
    _step(db, j, "going_back" if j.state in ("picked", "at_door", "going_back") else "cancelled", "shop"); _tell(db, j.driver_id, "The order was cancelled", "Take it back to the store" if j.state == "going_back" else "You don't need to go", j.id, "DriverWork"); return j.state

def _fits(d: ShopDriver, j: ShopJob, frm: tuple | None) -> bool:
    if j.work not in (d.works or []) or j.work not in (d.allowed or []) or not carries(d.vehicle, j.vehicle): return False
    if FITS and (db := object_session(d)) and not all(f(db, d, j) for f in FITS): return False
    if d.store_id or j.own_only: return bool(d.store_id) and d.store_id == j.store_id      # a shop's own person brings only that shop's things
    m = metres(*(frm or (d.lat, d.lng)), j.from_lat, j.from_lng)
    return m <= d.km * 1000 if m is not None else bool(d.pin) and d.pin == j.from_pin

def free_drivers(db: Session, lat: float | None, lng: float | None, pin: str, work: str, store_id: str | None = None, own_only: bool = False, vehicle: str | None = None) -> list[str]:
    """The Quick rule: is somebody free for this store now?"""
    return _free(db, ShopJob(work=work, from_lat=lat, from_lng=lng, from_pin=pin, store_id=store_id, own_only=own_only, vehicle=vehicle))

def apart(db: Session, uids: list[str], others: list[str | None]) -> set[tuple[str, str]]:
    """(driver, other) where one of the two blocked the other. Such a job is never shown, never rings and can't be taken; nobody is told why."""
    a, b = [x for x in uids if x], [x for x in others if x]
    if not a or not b: return set()
    E = M.Edge; rows = db.execute(select(E.user_id, E.target).where(E.kind == "block", or_(E.user_id.in_(a) & E.target.in_(b), E.user_id.in_(b) & E.target.in_(a)))).all(); return {p for x, y in rows for p in ((x, y), (y, x))}

def _free(db: Session, j: ShopJob, most: int = 200) -> list[str]:
    """Who could take it now, the nearest work place first."""
    c = cfg(db); box = c["maxKm"] / 100
    q = select(ShopDriver).where(ShopDriver.on_since.isnot(None), ShopDriver.state == "open")
    if j.own_only: q = q.where(ShopDriver.store_id == j.store_id)
    else: q = q.where(or_(ShopDriver.store_id.is_(None), ShopDriver.store_id == j.store_id), or_(ShopDriver.pin == j.from_pin, ShopDriver.lat.between(j.from_lat - box, j.from_lat + box) & ShopDriver.lng.between(j.from_lng - box, j.from_lng + box)) if j.from_lat is not None else ShopDriver.pin == j.from_pin)
    ds = [d for d in db.scalars(q.limit(500)) if _fits(d, j, None)]; shut = {x for x, _ in apart(db, [d.user_id for d in ds], [j.buyer_id, j.sender_id])}; ds = [d for d in ds if d.user_id not in shut]; ds.sort(key=lambda d: metres(d.lat, d.lng, j.from_lat, j.from_lng) or 0)
    busy = dict(db.execute(select(ShopJob.driver_id, func.count()).where(ShopJob.driver_id.in_([d.user_id for d in ds] or [""]), ShopJob.state.in_(LIVE)).group_by(ShopJob.driver_id)).all())
    ride = on_ride(db, [d.user_id for d in ds])
    return [d.user_id for d in ds if busy.get(d.user_id, 0) < c["atOnce"] and d.user_id not in ride][:most]

def other_apps(db: Session, u: M.User) -> list[dict]:
    """Jobs of the owner's other apps for this person, when they joined them by hand: own_apps.py, switch ownApps. Their own servers decide who has a job."""
    try: from .own_apps import jobs_of
    except ImportError: return []
    return jobs_of(db, u, "driver", None)
OURS = ("accepted", "ready", "picked_up")      # states in which this person brings it

@router.post("/me/driver/jobs")
def jobs(b: Near, u: M.User = Depends(write_limit("shop_place")), db: Session = Depends(get_db)):
    d = _mine(db, u)
    if not d: raise HTTPException(404, "Not found")
    running = list(db.scalars(select(ShopJob).where(ShopJob.driver_id == u.id, ShopJob.state.in_(LIVE)).order_by(ShopJob.at)))      # a running job is finished also when a switch closes
    c = cfg(db); here = (b.at.lat, b.at.lng) if b.at and _places(db, u) else None; free = []; apps = other_apps(db, u); bring = len(running) + sum(x["state"] in OURS for x in apps)
    if on(db, u) and d.on_since is not None and bring < c["atOnce"] and not cannot(db, d, c) and not on_ride(db, [u.id]) and not _quiet(db, u):
        cen = here or ((d.lat, d.lng) if d.lat is not None else None); box = d.km / 100
        q = select(ShopJob).where(ShopJob.state == "open", ShopJob.work.in_([w for w in d.works if w in d.allowed] or [""]))
        if d.store_id: q = q.where(ShopJob.store_id == d.store_id)
        else: q = q.where(ShopJob.own_only.is_(False), or_(ShopJob.from_pin == d.pin, ShopJob.from_lat.between(cen[0] - box, cen[0] + box) & ShopJob.from_lng.between(cen[1] - box, cen[1] + box)) if cen else ShopJob.from_pin == d.pin)
        js = list(db.scalars(q.order_by(ShopJob.at).limit(100))); shut = {y for _, y in apart(db, [u.id], [x for j in js for x in (j.buyer_id, j.sender_id)])}
        for j in js:
            if u.id in (j.buyer_id, j.sender_id) or shut & {j.buyer_id, j.sender_id} or not _fits(d, j, here) or not _takes(db, u, j.buyer_id): continue
            near = [m for r in running if (m := metres(r.to_lat, r.to_lng, j.to_lat, j.to_lng)) is not None]
            free.append({**job_view(j, False, cen, d.vehicle), "sameWay": bool(near) and min(near) <= c["sameWayM"]})
        fs = {i for f in FIRST for i in f(db, [x["id"] for x in free])}; [x.update(first=True) for x in free if x["id"] in fs]
        free.sort(key=lambda x: (x["id"] not in fs, not x["sameWay"], x["away"] if x["away"] is not None else 10**9)); free = free[:20]
    return {"online": d.on_since is not None, "running": [job_view(j, True, here, d.vehicle) for j in running], "free": free, "apps": [x for x in apps if x["state"] in OURS or d.on_since is not None and bring < c["atOnce"]], "offerSeconds": c["offerSeconds"], "atOnce": c["atOnce"], "waitMinutes": c["waitMinutes"], "rings": c["rings"]}

def _job(db: Session, jid: str, u: M.User) -> ShopJob:
    j = db.scalar(select(ShopJob).where(ShopJob.id == jid, ShopJob.driver_id == u.id).with_for_update().execution_options(populate_existing=True))
    if not j: raise HTTPException(404, "Not found")
    return j

@router.post("/shop-jobs/{jid}/take")
def take(jid: str, u: M.User = Depends(write_limit("shop_driver")), db: Session = Depends(get_db)):
    _need(db, u); d = _mine(db, u, True); c = cfg(db)      # the driver first: two taps at once count together
    if not d or d.on_since is None: raise HTTPException(409, "Go online first")
    if why := cannot(db, d, c): raise HTTPException(409, why)
    j = db.scalar(select(ShopJob).where(ShopJob.id == jid).with_for_update().execution_options(populate_existing=True))
    if j and j.driver_id == u.id and j.state in LIVE: return job_view(j, True, None, d.vehicle)      # the same tap again
    if not j or j.state != "open" or u.id in (j.buyer_id, j.sender_id) or (d.store_id != j.store_id if d.store_id or j.own_only else False) or j.work not in d.allowed or not carries(d.vehicle, j.vehicle) or apart(db, [u.id], [j.buyer_id, j.sender_id]) or not all(f(db, d, j) for f in FITS):
        raise HTTPException(409, "Somebody else has this one")
    if on_ride(db, [u.id]): raise HTTPException(409, "You have a ride now. Finish it first")
    if db.scalar(select(func.count()).select_from(ShopJob).where(ShopJob.driver_id == u.id, ShopJob.state.in_(LIVE))) + sum(x["state"] in OURS for x in other_apps(db, u)) >= c["atOnce"]: raise HTTPException(409, f"You can bring {c['atOnce']} at once")
    j.driver_id = u.id; _step(db, j, "taken", "driver"); _tell(db, j.buyer_id, f"{u.name.split(' ')[0]} will bring your order", j.from_name, j.order_ref); db.commit(); return job_view(j, True, None, d.vehicle)

@router.post("/shop-jobs/{jid}/release")
def release(jid: str, u: M.User = Depends(write_limit("shop_driver")), db: Session = Depends(get_db)):
    j = _job(db, jid, u)
    if j.state != "taken": raise HTTPException(409, "You have the packet already")
    r = kv_lock(db, "driverday", f"{u.id}:{_day()}"); n = r.value.get("gave") or 0; most = cfg(db)["releasesDay"]      # taking a job shows the address: it can't be done all day long
    if n >= most: raise HTTPException(409, f"You gave back {n} {'job' if n == 1 else 'jobs'} today, more isn't possible. Our team can take this one back: open Safety here, choose \"Something feels wrong\" and write why")
    r.value = {**r.value, "gave": n + 1}; _step(db, j, "open", "driver"); db.commit(); return {"ok": True}

def needs_photo(j: ShopJob) -> bool:
    """No code is asked at this door (the admin's rule when it was ordered, or a courier's counter): a photo is the proof."""
    return _counter(j) or bool(j.steps) and j.steps[0].get("code") is False
def proof_of(db: Session, j: ShopJob, driver: str) -> str | None:
    """What proves this hand-over without the buyer's code: buyer, neighbour, photo, staff. None: nothing yet."""
    h = j.home or {}
    if (h.get("allowed") or {}).get("by"): return "staff"
    if h.get("buyer"): return "buyer"
    if h.get("neighbour") == "yes": return "neighbour"
    if not needs_photo(j): return None
    from . import models_shop as S
    return "photo" if h.get("photo") or db.scalar(select(S.ShopProof.id).where(S.ShopProof.part_id == j.order_ref, S.ShopProof.step == "delivered", S.ShopProof.by_id == driver).limit(1)) else None

NEXT = {"taken": ("picked",), "picked": ("at_door",), "at_door": ("delivered",), "going_back": ("came_back",)}
class StepIn(BaseModel):
    to: Literal["picked", "at_door", "delivered", "came_back"]; code: str | None = Field(default=None, pattern=r"^\d{4}$"); cashPaise: int | None = Field(default=None, ge=0)

@router.post("/shop-jobs/{jid}/step")
def step(jid: str, b: StepIn, u: M.User = Depends(write_limit("shop_driver")), db: Session = Depends(get_db)):
    j = _job(db, jid, u)
    if j.state == b.to: return job_view(j, True)      # the same tap again
    if b.to not in NEXT.get(j.state, ()): raise HTTPException(409, "This step isn't next")
    if b.to == cash_at(j):
        if j.cash_paise and b.cashPaise != j.cash_paise: raise HTTPException(400, "Take the whole amount first")
    if b.to == "picked":
        for f in BEFORE_PICK: f(db, j, b.code)
    if b.to == "delivered":
        how = proof_of(db, j, u.id); yes = how is not None or needs_photo(j)      # said yes to a neighbour, the buyer has it, a photo where no code is asked, or our staff allowed it
        if j.tries >= 5 and not yes: raise HTTPException(409, "Too many wrong codes. Ask LoopVib staff.")
        if not yes and (not b.code or not secrets.compare_digest(b.code, C.decrypt(j.code_enc) or "")):
            j.tries += 1; db.commit(); raise HTTPException(400, "That is not the code")
        from . import models_shop as S, shop_base as B
        part = db.get(S.ShopOrderPart, j.order_ref)      # proof of delivery (owner 19 Dec): the admin may need the door photo (shop_proof) besides the code
        st = db.get(S.ShopStore, part.store_id) if part is not None else None
        opened = part is not None and bool(j.to_enc) and (json.loads(C.decrypt(j.to_enc)).get("wishes") or {}).get("openBox") is True and B.on(db, db.get(M.User, j.buyer_id), "shopOpenBox", st)      # open-box delivery: opened and shown at the door, on a photo
        if part is not None and (B.rule(db, "doorPhoto", st) == 1 and B.on(db, u, "shopDoorPhoto", st) or opened) \
                and not db.scalar(select(S.ShopProof.id).where(S.ShopProof.part_id == part.id, S.ShopProof.step == "delivered", S.ShopProof.by_id == u.id).limit(1)):
            raise HTTPException(422, "Open the box with the buyer and take a photo first" if opened else "Take a photo of the hand-over first")
        for f in BEFORE_DROP: f(db, j, u)
        if yes and how is None: raise HTTPException(422, "Take a photo of the hand-over first")      # no code is asked here, so the photo is the proof
    if b.to == cash_at(j): j.cash_taken = j.cash_paise or None
    from .risk_more import far
    m = far(db, j, M.now_ms()) if b.to == "delivered" else None      # read before the place goes with the job
    _step(db, j, b.to, "driver", **({"proof": how or "code"} if b.to == "delivered" else {}))
    if m is not None: j.steps = [*j.steps[:-1], {**j.steps[-1], "farM": m}]
    say = {"picked": ("On the way", f"{u.name.split(' ')[0]} has your order"), "at_door": ("At the door", "They say the delivery code to the driver") if j.work == "parcels" else ("At your door", "Have your delivery code ready"), "delivered": ("Delivered", j.from_name), "came_back": ("Back with you" if j.work == "parcels" else "Back at the store", j.from_name)}[b.to]
    from .models_shop import ShopOrderPart; part = db.get(ShopOrderPart, j.order_ref)
    if not part or part.state != {"picked": "picked_up"}.get(b.to, b.to): _tell(db, j.buyer_id, *say, j.order_ref)      # an order that followed its job (shop_orders.on_job) has told the buyer itself, with its number and the admin's words
    if b.to == "came_back" and j.sender_id != j.buyer_id: _tell(db, j.sender_id, "An order came back", j.to_area, j.order_ref)
    db.commit(); return job_view(j, True)

@router.put("/shop-jobs/{jid}/place")
def place(jid: str, b: Pt, after: BackgroundTasks, u: M.User = Depends(write_limit("shop_place")), db: Session = Depends(get_db)):
    """The driver's phone while a job runs. Over, or a gate closed since: the point goes and the phone stops."""
    j = _job(db, jid, u); ok = j.state in LIVE and on(db, u, "shopLiveMap") and _places(db, u)
    j.live = LE.keep(j.live, {"lat": round(b.lat, 5), "lng": round(b.lng, 5), "at": M.now_ms()}) if ok else None
    if ok and j.state in GOAL and LE.due(j.live, GOAL[j.state]) and LE.on(db, u):
        d = db.get(ShopDriver, u.id); after.add_task(LE.work_out, ShopJob, j.id, GOAL[j.state], goal(j), d.vehicle if d else "two")
    db.commit(); return {"live": ok}

GOAL = {"taken": "store", "picked": "home", "going_back": "store"}      # where they are going now
def goal(j: ShopJob) -> tuple: return (j.to_lat, j.to_lng) if GOAL.get(j.state) == "home" else (j.from_lat, j.from_lng)
def way(db: Session, j: ShopJob, vehicle: str | None) -> dict:
    """How far and how long to where they are going now: by road when our road server said it, else the straight guess."""
    if j.live and M.now_ms() - j.live["at"] > LE.FRESH: return {"to": GOAL.get(j.state), "metres": None, "minutes": None, "byRoad": False}      # the phone is silent: an old place is shown with its time, never as "3 minutes"
    to = GOAL.get(j.state); left = metres(j.live["lat"], j.live["lng"], *goal(j)) if to and j.live else None; m = LE.minutes(j.live, to, M.now_ms()) if to else None
    return {"to": to if left is not None else None, "metres": left, "minutes": m if m is not None else about(left, vehicle), "byRoad": m is not None}
def seen_by_store(db: Session, j: ShopJob, u: M.User) -> dict | None:
    """Who is coming for the packet. The place only until it is handed over; after that only the buyer sees it."""
    w = db.get(M.User, j.driver_id) if j.driver_id and j.state in ("taken", "going_back") else None; d = db.get(ShopDriver, w.id) if w else None
    if not w or gone_for(u, w) or not on(db, u, "shopLiveMap"): return None
    from .map_shapes import map_tiles
    live = j.live if j.live and on(db, w, "shopLiveMap") and _places(db, w) else None; x = way(db, j, d.vehicle if d else None) if live else {"to": None, "metres": None, "minutes": None, "byRoad": False}
    return {"name": w.name.split(" ")[0], "vehicle": d.vehicle if d else None, "back": j.state == "going_back", **x, "live": LE.shown(live), "map": map_tiles(db) if live else None, "store": {"lat": j.from_lat, "lng": j.from_lng} if live and j.from_lat is not None else None}

class LateIn(BaseModel): minutes: int = Field(ge=5, le=180); why: Literal["rain", "traffic", "store", "vehicle", "other"]
WHY = {"rain": "Rain on the way", "traffic": "Heavy traffic", "store": "The store is still packing", "vehicle": "Trouble with the vehicle", "other": "Something came up"}
@router.post("/shop-jobs/{jid}/late")
def late(jid: str, b: LateIn, u: M.User = Depends(write_limit("shop_driver")), db: Session = Depends(get_db)):
    j = _job(db, jid, u)
    if j.state not in ("taken", "picked"): raise HTTPException(409, "Not now")
    j.due_at = M.now_ms() + b.minutes * MIN; j.steps = [*j.steps, {"to": "late", "at": M.now_ms(), "by": "driver", "why": b.why}]
    _tell(db, j.buyer_id, "Running late", f"{WHY[b.why]}. New time: {datetime.fromtimestamp(j.due_at / 1000, IST):%H:%M}", j.order_ref); db.commit(); return job_view(j, True)

# vibeloop8 UX (shopFailReasons, OFF): why it couldn't be delivered. Nobody at home keeps its rings and waiting; the other reasons take it back at once. Store and buyer read the reason.
BASE["features"].setdefault("shopFailReasons", False); META.setdefault("shopFailReasons", ("glow", "vibeloop8", "normal", ["shopDrivers"]))
FAIL = {"nobody": "Nobody was at home", "address": "The address could not be found", "refused": "The buyer did not take it", "unsafe": "It was not safe to deliver", "other": "Something else"}
def fail_words(h: dict | None) -> str | None:
    """The reason as both sides read it, with the driver's few words when they gave some."""
    f = (h or {}).get("fail") or {}; return ". ".join(x for x in (FAIL.get(f.get("why") or ""), f.get("note") or "") if x) or None

class NobodyIn(BaseModel): do: Literal["ring", "neighbour", "back"]; why: Literal["nobody", "address", "refused", "unsafe", "other"] | None = None; note: str = Field("", max_length=200)
@router.post("/shop-jobs/{jid}/nobody")
def nobody(jid: str, b: NobodyIn, u: M.User = Depends(write_limit("shop_driver")), db: Session = Depends(get_db)):
    """Nobody at home: tell the buyer again, ask about a neighbour, and only then, after the waiting time, back to the store."""
    j = _job(db, jid, u); c = cfg(db); h = dict(j.home or {}); now = M.now_ms()
    if j.state != "at_door": raise HTTPException(409, "You are not at the door yet")
    if b.do == "back" and b.why and b.why != "nobody":      # shopFailReasons: the address, a refusal, danger or something else; no waiting
        from .realtime import feature
        if feature(db, u, "shopFailReasons") is not True: raise HTTPException(404, "Not available")
        if b.why == "other" and len(b.note.strip()) < 3: raise HTTPException(422, "Say in a few words what happened")
        h["fail"] = {"why": b.why, "note": " ".join(b.note.split())[:200], "at": now}; j.home = h
        _step(db, j, "going_back", "driver"); _tell(db, j.buyer_id, "Your order goes back to the store", fail_words(h) or "", j.order_ref); db.commit(); return job_view(j, True)
    if b.do == "ring":
        if now - h.get("rangAt", 0) < 30_000: raise HTTPException(409, "Wait a moment before you ring again")
        h |= {"rings": h.get("rings", 0) + 1, "rangAt": now, "waitUntil": h.get("waitUntil") or now + c["waitMinutes"] * MIN}
        _tell(db, j.buyer_id, "Your driver is at the door", "Nobody answers. Please come, or say if a neighbour may take it.", j.order_ref)
    elif b.do == "neighbour":
        if j.cash_paise: raise HTTPException(409, "There is cash to collect, so it can't stay with a neighbour")
        if h.get("neighbour") is None: h["neighbour"] = "asked"; _tell(db, j.buyer_id, "Leave it with a neighbour?", "Your driver asks. Answer yes or no.", j.order_ref)
    else:
        if h.get("rings", 0) < c["rings"] or now < h.get("waitUntil", now + 1): raise HTTPException(409, f"First ring {c['rings']} times and wait {c['waitMinutes']} minutes")
        if b.why == "nobody": h["fail"] = {"why": "nobody", "note": "", "at": now}
        _step(db, j, "going_back", "driver"); _tell(db, j.buyer_id, "Your order goes back to the store", "Nobody was at home", j.order_ref)
    j.home = h; db.commit(); return job_view(j, True)


# ---------------------------------------------------------------- the day, and trouble
@router.get("/me/driver/day")
def day(day: str = Query("", pattern=r"^(\d{4}-\d{2}-\d{2})?$"), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    d = _mine(db, u)
    if not d: raise HTTPException(404, "Not found")
    day = day or _day()
    try: a = _midnight(day)
    except ValueError: raise HTTPException(400, "Use a real day")
    js = list(db.scalars(select(ShopJob).where(ShopJob.driver_id == u.id, ShopJob.over_at >= a, ShopJob.over_at < a + DAY).order_by(ShopJob.over_at).limit(300)))
    vals = {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == "driverday", M.KV.key.in_([f"{u.id}:{_day(a + MIN - i * DAY)}" for i in range(7)])))}
    v = vals.get(f"{u.id}:{day}") or {}; run = M.now_ms() - d.on_since if d.on_since and day == _day() else 0
    pay = [j.pay_paise for j in js]
    from .driver_day import more
    from .lift_drive import of_day
    total = sum(p or 0 for p in pay) if pay and None not in pay else None
    return {"day": day, "trips": {w: n for w in WORKS if (n := sum(j.work == w for j in js))}, "cashPaise": sum(j.cash_taken or 0 for j in js if cash_to(j) != "store"), "cashStore": sum(j.cash_taken or 0 for j in js if cash_to(j) == "store"), "payPaise": sum(p or 0 for p in pay) if pay and None not in pay else None,
            "back": sum(j.state == "came_back" for j in js), "minutes": ((v.get("ms") or 0) + run) // MIN, "weekMinutes": (sum((x.get("ms") or 0) for x in vals.values()) + run) // MIN, "costs": v.get("costs") or [],
            "jobs": [{"id": j.id, "work": j.work, "from": j.from_name, "area": j.to_area, "state": j.state, "at": j.over_at, "cashPaise": j.cash_taken or 0} for j in js], "more": more(db, u, d, v, total, day == _day()), "lift": of_day(db, u.id, a, a + DAY)}

@router.get("/me/driver/day/file")
def day_file(day: str = Query("", pattern=r"^(\d{4}-\d{2}-\d{2})?$"), format: Literal["pdf", "xlsx", "png"] = "pdf", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The same day as a paper for the person who delivered: one line for each job, the cash and the pay. No buyer's name or door is on it."""
    from .shop_papers import rupees
    from .shop_pay import file_of
    d = globals()["day"](day, u, db); js = {j.id: j for j in db.scalars(select(ShopJob).where(ShopJob.id.in_([x["id"] for x in d["jobs"]])))}; t = lambda at: datetime.fromtimestamp(at / 1000, IST).strftime("%H:%M")      # noqa: E731
    rows = [[t(x["at"]), x["from"], x["area"], {"delivered": "Delivered", "came_back": "Came back", "cancelled": "Cancelled"}.get(x["state"], x["state"]), rupees(x["cashPaise"]), rupees(js[x["id"]].pay_paise) if x["id"] in js else ""] for x in d["jobs"]]
    return file_of({"title": f"My deliveries, {d['day']}", "header": ["When", "From", "To", "How it ended", "Cash taken", "Pay"], "rows": rows, "total": ["Total", "", "", "", rupees(d["cashPaise"]), rupees(d["payPaise"])],
                    "below": [x for x in (f"At work: {d['minutes']} minutes", f"Own costs: {rupees(sum(c.get('paise') or 0 for c in d['costs']))}" if d["costs"] else "", "A pay that isn't settled yet stays empty.") if x]}, format, f"deliveries-{d['day']}")

class CostIn(BaseModel): what: Literal["fuel", "repair", "other"]; paise: int = Field(gt=0, le=10_000_000)
@router.post("/me/driver/cost")
def cost(b: CostIn, u: M.User = Depends(write_limit("shop_driver")), db: Session = Depends(get_db)):
    _need(db, u)
    if not _mine(db, u): raise HTTPException(404, "Not found")
    r = kv_lock(db, "driverday", f"{u.id}:{_day()}"); cs = r.value.get("costs") or []
    if len(cs) >= 30: raise HTTPException(409, "That is enough for one day")
    r.value = {**r.value, "costs": [*cs, {"what": b.what, "paise": b.paise, "at": M.now_ms()}]}; db.commit(); return {"costs": r.value["costs"]}

class HelpIn(BaseModel): kind: Literal["accident", "wrong"]; note: str = Field(default="", max_length=500); jobId: str | None = Field(default=None, max_length=40)
@router.post("/me/driver/help")
def need_help(b: HelpIn, u: M.User = Depends(write_limit("shop_driver")), db: Session = Depends(get_db)):
    """Also with a paused account or an ended plan, and with the switch closed since: whoever is a driver can always ask."""
    if not _mine(db, u, True): raise HTTPException(404, "Not found")      # locked: two taps come one after the other
    j = db.get(ShopJob, b.jobId) if b.jobId else None; j = j if j and j.driver_id == u.id else None
    calls = db.scalars(select(M.KV).where(M.KV.ns == "driverhelp", M.KV.key.startswith(f"{u.id}:", autoescape=True))).all(); hour = sum(M.now_ms() - x.value["at"] < 3_600_000 for x in calls)
    for x in calls:      # the same call for help again: one row, one notice to each
        if not x.value.get("done") and x.value["kind"] == b.kind and x.value.get("job") == (j.id if j else None) and M.now_ms() - x.value["at"] < 120_000:
            if (n := b.note.strip()) and n != x.value.get("note"): x.value = {**x.value, "note": n}
            db.commit(); return {"id": x.key}
    key = f"{u.id}:{secrets.token_hex(6)}"; db.add(M.KV(ns="driverhelp", key=key, value={"kind": b.kind, "note": b.note.strip(), "job": j.id if j else None, "at": M.now_ms(), "done": None}))
    from .perms import staff_with
    staff = [x.id for x in staff_with(db, "shop_drivers.write", "support.write")]
    for i in staff:
        db.add(M.Notice(user_id=i, kind="safety", title="A driver needs help", body="Accident" if b.kind == "accident" else "Something feels wrong", route="Notifications"))
    audit(db, u.handle, f"shop.driver.help.{b.kind}", key); db.commit()
    from .help_now import LOUD_PER_HOUR, tell_staff
    tell_staff(staff, "A driver needs help", "Open Shop, Drivers, in the admin", hour < LOUD_PER_HOUR)      # the sixth in an hour is an ordinary push; the notice always comes
    return {"id": key}


# ---------------------------------------------------------------- the buyer
def _of(db: Session, ref: str, u: M.User, lock: bool = False) -> ShopJob:
    q = select(ShopJob).where(ShopJob.order_ref == ref, ShopJob.buyer_id == u.id)
    j = db.scalar(q.with_for_update().execution_options(populate_existing=True) if lock else q)
    if not j: raise HTTPException(404, "Not found")
    return j

class Wishes(BaseModel): leave: bool = False; noBell: bool = False; call: bool = False; noBag: bool = False; openBox: bool = False; landmark: str = Field(default="", max_length=120)

@router.get("/shop-jobs/of/{ref}")
def track(ref: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    j = _of(db, ref, u); w = db.get(M.User, j.driver_id) if j.driver_id else None; d = db.get(ShopDriver, j.driver_id) if j.driver_id else None; moving = j.state in ("taken", "picked", "at_door")
    spot = j.live if moving and j.live and w and on(db, w, "shopLiveMap") and on(db, u, "shopLiveMap") and _places(db, w) and _places(db, u) else None
    go = way(db, j, d.vehicle if d else None) if spot else {"to": None, "metres": None, "minutes": None, "byRoad": False}
    from .map_shapes import map_tiles
    return {"ref": ref, "state": j.state, "from": j.from_name, "steps": [{k: s.get(k) for k in ("to", "at", "why")} for s in j.steps], "driver": {"name": w.name.split(" ")[0], "vehicle": d.vehicle if d else None, "speaks": _speaks(db, u, w.id)} if w and moving else None,
            "dueAt": j.due_at, "late": bool(j.due_at) and moving and M.now_ms() > j.due_at, **go, "live": LE.shown(spot), "store": {"lat": j.from_lat, "lng": j.from_lng} if spot and j.state == "taken" and j.from_lat is not None else None, "map": map_tiles(db) if spot else None,
            "home": {"lat": j.to_lat, "lng": j.to_lng} if spot and j.to_lat is not None else None, "code": C.decrypt(j.code_enc) if j.code_enc and j.state in ("picked", "at_door") else None,
            "cashPaise": j.cash_paise, "wishes": (json.loads(C.decrypt(j.to_enc)).get("wishes") or {}) if j.to_enc and j.state not in OVER else None, "neighbour": (j.home or {}).get("neighbour"), "got": bool((j.home or {}).get("buyer"))}

@router.put("/shop-jobs/of/{ref}/wishes")
def wishes(ref: str, b: Wishes, u: M.User = Depends(write_limit("shop_driver")), db: Session = Depends(get_db)):
    j = _of(db, ref, u, True)
    if b.openBox:
        from . import models_shop as S, shop_base as B
        p = db.get(S.ShopOrderPart, j.order_ref)
        if not p or not B.on(db, u, "shopOpenBox", db.get(S.ShopStore, p.store_id)): raise HTTPException(404, "Open-box delivery is not available")
    if j.state not in ("open", "taken", "picked") or not j.to_enc: raise HTTPException(409, "It is too late to change this")
    j.to_enc = C.encrypt(json.dumps({**json.loads(C.decrypt(j.to_enc)), "wishes": b.model_dump()})); db.commit(); return b.model_dump()

class YesNo(BaseModel): yes: bool
@router.post("/shop-jobs/of/{ref}/neighbour")
def neighbour(ref: str, b: YesNo, u: M.User = Depends(write_limit("shop_driver")), db: Session = Depends(get_db)):
    j = _of(db, ref, u, True)
    if j.state != "at_door" or (j.home or {}).get("neighbour") != "asked": raise HTTPException(409, "Nobody asks this now")
    j.home = {**j.home, "neighbour": "yes" if b.yes else "no"}; _tell(db, j.driver_id, "The buyer said yes" if b.yes else "The buyer said no", "A neighbour may take it" if b.yes else "Don't leave it with a neighbour", j.id, "DriverWork")
    db.commit(); return {"neighbour": j.home["neighbour"]}


# ---------------------------------------------------------------- staff (the desks: shop_drivers_desk.py)
def check_settings(b: dict) -> dict:
    if set(b) - set(DEFAULT): raise HTTPException(400, "Unknown setting")
    for k, v in b.items():
        if k == "papers":
            if not isinstance(v, list) or set(v) - set(PAPERS) or "driving_licence" not in v: raise HTTPException(400, "A driving licence is always needed")
        elif isinstance(v, bool) or not isinstance(v, int) or not RANGE[k][0] <= v <= RANGE[k][1]: raise HTTPException(400, f"{k}: {RANGE[k][0]} to {RANGE[k][1]}")
    return b

CAN = {"open": ("waiting", "paused", "blocked"), "refuse": ("waiting",), "pause": ("open",)}
def stop_work(db: Session, d: ShopDriver) -> None:
    """For shop_cases when two people block somebody: off duty, jobs not picked up yet are free for others, a packet already with them runs to its end. No commit, no notice."""
    if d.on_since is not None: _off(db, d)
    for j in db.scalars(select(ShopJob).where(ShopJob.driver_id == d.user_id, ShopJob.state == "taken").with_for_update().execution_options(populate_existing=True)): _step(db, j, "open", "staff")
    db.flush()

def decide(db: Session, a: M.User, uid: str, action: str, reason: str) -> str:
    """A person's decision, always, with a reason. The final yes needs every paper accepted in the papers desk first. Returns what staff should know about the money, or nothing. The caller commits."""
    d = db.get(ShopDriver, uid, with_for_update=True, populate_existing=True)
    if not d: raise HTTPException(404, "Not found")
    if a.id == uid: raise HTTPException(403, "Somebody else must decide this one")
    if d.state not in CAN[action]: raise HTTPException(409, "Not possible now")
    from . import paper_log as PL
    if action == "open":
        PL.may_finish(db, a)
        try: from .shop_cases import stopped      # vibeloop9: what two people decided, one can't undo
        except ImportError: stopped = None
        if stopped and stopped(db, "driver", uid): raise HTTPException(409, "Two people of our staff stopped this account. Only they can open it again, under Warnings")
        if bad := [p["kind"] for p in papers(db, uid, cfg(db)["papers"]) if p["state"] not in OK]: raise HTTPException(409, "Accept every paper first: " + ", ".join(NAMES[k] for k in bad))
        d.allowed = [w for w in WORKS if w in (d.allowed or d.works)] or list(d.works)
    d.state = {"open": "open", "refuse": "refused", "pause": "paused"}[action]; d.reason = "" if action == "open" else reason[:300]; d.decided_at = M.now_ms(); d.version += 1
    PL.add(db, a, "driver", "final", uid, {"open": "yes", "refuse": "no", "pause": "paused"}[action], ref=uid, kind="driver", reason=d.reason, remark=reason)
    if d.state != "open" and d.on_since is not None: _off(db, d)
    title = {"open": "You can drive with LoopVib", "refuse": "Not accepted yet", "pause": "Your work is paused"}[action]
    db.add(M.Notice(user_id=uid, kind="account", title=title, body=d.reason or "Go online when you want to work.", route="DriverWork"))
    return ". ".join(x for f in ON_DRIVER if (x := f(db, d, action)))


# ---------------------------------------------------------------- the clock
def sweep(db: Session) -> dict:
    """Too long on duty: off. A job that is over: the address and the code go after the days the admin set. A paper ends in 30 days: one notice."""
    from .trust_models import TrustDoc
    now = M.now_ms(); c = cfg(db); n = {"off": 0, "addresses": 0, "papers": 0}
    for uid in list(db.scalars(select(ShopDriver.user_id).where(ShopDriver.on_since < now - c["maxHours"] * 60 * MIN))):
        d = db.get(ShopDriver, uid, with_for_update=True, populate_existing=True)
        if d and d.on_since and d.on_since < now - c["maxHours"] * 60 * MIN:
            _off(db, d); db.add(M.Notice(user_id=uid, kind="account", title="Time to rest", body=f"You were on duty for {c['maxHours']} hours, so we switched you off.", route="DriverWork")); n["off"] += 1
    n["addresses"] = db.execute(update(ShopJob).where(ShopJob.over_at < now - c["addressDays"] * DAY, ShopJob.to_enc.isnot(None)).values(to_enc=None, code_enc=None, live=None, to_lat=None, to_lng=None)).rowcount
    for t, uid in db.execute(select(TrustDoc, ShopDriver.user_id).join(ShopDriver, ShopDriver.user_id == TrustDoc.user_id).where(ShopDriver.state == "open", TrustDoc.status == "accepted", TrustDoc.valid_until.between(now, now + 30 * DAY))).all():
        r = kv_lock(db, "driverpaper", f"{uid}:{t.id}")
        if r.value.get("told"): continue
        r.value = {"told": now}; db.add(M.Notice(user_id=uid, kind="account", title="A paper ends soon", body=f"Ends on {datetime.fromtimestamp(t.valid_until / 1000, IST):%d %B %Y}. Add the new one before that day.", route="DriverJoin")); n["papers"] += 1
    db.commit(); return n

