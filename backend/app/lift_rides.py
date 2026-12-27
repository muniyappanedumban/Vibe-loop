"""Lift, what Rapido and Uber have that Lift lacked (vibeloop6, 19 Dec evening; each OFF, open per place like every Lift part):
  liftSurge    busy hours: the admin sets hours (IST) and an extra percent (cap liftSurgeMost); in them a driver may ask up to that much
               more than the usual most. GET /lift/busy shows it to the person before booking. Nothing is charged by this code.
  liftHourly   hour packages (rentals): the admin lists {service, hours, km, price}; POST /lift/orders/{oid}/package puts one on a request
               that is still asking, as its offer. The driver sees the hours and km.
  liftStops    up to liftStopsMost extra stops on the way, while asking or booked. Only the chosen driver sees the points.
  liftForOther book for somebody else: their first name is shown to the driver; the person passes the code on themselves.
Admin: GET/PUT /admin/lift/rides {busy: [{from, to, pct}], packages: [...]}"""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import lift as F, models as M, shop_base as B
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["lift-rides"]); NS, CONF = "lift_rides", "config"; IST = 19_800_000
PARTS = {"liftSurge": ("Busy hours", "In busy hours set by LoopVib a driver may ask a little more; you see it before you book."),
         "liftHourly": ("Hour packages", "Book a driver for some hours and kilometres at one price."),
         "liftStops": ("Extra stops", "Add a stop or two on the way."),
         "liftForOther": ("Book for someone", "Book a lift for a friend or family member; you pass the code on.")}
for _k, (_n, _l) in PARTS.items(): F.PARTS.setdefault(_k, (_n, _l)); BASE["features"].setdefault(_k, False); META.setdefault(_k, ("core", "vibeloop6", "normal", [F.MASTER]))
B.NUMBERS.update({"liftPrioStarM": (0, 0, 2000, "Lift: one star above 3 counts as so many metres nearer when drivers are asked (0 = nearest first only)"), "liftPrioLeast": (5, 1, 100, "Lift: stars count only for a driver with at least so many")})
B.NUMBERS.update({"liftSurgeMost": (30, 0, 100, "Lift: the most extra percent in busy hours"), "liftStopsMost": (2, 1, 3, "Lift: extra stops on one lift")})

def conf(db: Session) -> dict: r = db.get(M.KV, (NS, CONF)); return dict(r.value or {}) if r else {}
def busy_pct(db: Session, now: int | None = None) -> int:
    h = ((now or M.now_ms()) + IST) // F.HOUR % 24; cap = B.setting(db, "liftSurgeMost")
    def _in(x: dict) -> bool: return x["from"] <= h < x["to"] if x["from"] < x["to"] else (h >= x["from"] or h < x["to"])      # 22 to 2 goes past midnight
    return min(cap, max([int(x.get("pct", 0)) for x in conf(db).get("busy") or [] if _in(x)] or [0]))
def raise_most(db: Session, service: str, state, district, v: dict) -> dict:
    if not F.open_at(db, "liftSurge", state, district) or not (p := busy_pct(db)): return v
    return {**v, "most": v["most"] * (100 + p) // 100, "busy": p}
F.LIMITS.append(raise_most)

def _note(db: Session, oid: str) -> dict: r = db.get(M.KV, (NS, oid)); return dict(r.value or {}) if r else {}
def _put(db: Session, oid: str, **kw) -> None: r = kv_lock(db, NS, oid, {}); r.value = {**(r.value or {}), **kw}
def rides_json(db: Session, o, me: M.User) -> dict:
    n = _note(db, o.id); out = {}
    if o.state in F.L.OVER and me.id != o.person_id: n = {k: x for k, x in n.items() if k == "package"}      # over: the driver keeps no places and no names
    if n.get("package") and F.on(db, me, "liftHourly"): out["package"] = n["package"]
    if n.get("stops") and F.on(db, me, "liftStops"):
        door = me.id == o.person_id or me.id == o.driver_id
        out["stops"] = [{"name": s["name"], **({"lat": s["lat"], "lng": s["lng"]} if door else {})} for s in n["stops"]]
    if n.get("forName") and F.on(db, me, "liftForOther"): out["forName"] = n["forName"]
    return out
F.EXTRA.append(rides_json)

def _open(db: Session, u: M.User, oid: str, part: str, states=("asking", "booked")):
    if not F.on(db, u, part): raise HTTPException(404, "Not available")
    o = F._of(db, u, oid, "person")
    if o.service == "parcel": raise HTTPException(409, "Not for parcels")
    if not F.open_at(db, part, o.state_code, o.district): raise HTTPException(409, "Not available here")
    if o.state not in states: raise HTTPException(409, "This can't be changed now")
    return o

@router.get("/lift/busy")
def busy(lat: float = Query(ge=6, le=38), lng: float = Query(ge=68, le=98), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The place is used for the answer and not kept."""
    st, di = F.where(db, lat, lng)
    if not F.on(db, u, "liftSurge") or not F.open_at(db, "liftSurge", st, di): return {"pct": 0}
    from . import feature_center as FC
    now = M.now_ms(); return {"pct": busy_pct(db, now), **({"next": [busy_pct(db, now + i * F.HOUR) for i in range(13)]} if FC.may(db, u, "fareWave") else {})}      # live engine: this hour and the twelve that come
@router.get("/lift/packages")
def packages(lat: float = Query(ge=6, le=38), lng: float = Query(ge=68, le=98), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    st, di = F.where(db, lat, lng)
    if not F.on(db, u, "liftHourly") or not F.open_at(db, "liftHourly", st, di): return {"packages": []}
    return {"packages": [p for p in conf(db).get("packages") or [] if F.allow(db, u, p["service"], st, di) is None]}

class PackIn(BaseModel): i: int = Field(ge=0, le=50)
@router.post("/lift/orders/{oid}/package")
def package(oid: str, b: PackIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    o = _open(db, u, oid, "liftHourly", ("asking",)); ps = conf(db).get("packages") or []
    if b.i >= len(ps) or ps[b.i]["service"] != o.service: raise HTTPException(422, "Choose a package for this kind of lift")
    p = ps[b.i]; o.offer = p["price"]; _put(db, o.id, package={"hours": p["hours"], "km": p["km"], "price": p["price"]}); out = F.order_json(db, o, u); db.commit(); return out
class StopIn(BaseModel): name: str = Field(min_length=1, max_length=120); lat: float = Field(ge=6, le=38); lng: float = Field(ge=68, le=98)
@router.post("/lift/orders/{oid}/stops")
def stop(oid: str, b: StopIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    o = _open(db, u, oid, "liftStops"); n = _note(db, o.id); ss = list(n.get("stops") or [])
    if len(ss) >= B.setting(db, "liftStopsMost"): raise HTTPException(409, "No more stops on this lift")
    ss.append({"name": b.name.strip(), "lat": round(b.lat, 5), "lng": round(b.lng, 5)}); _put(db, o.id, stops=ss)
    if o.driver_id: F.tell(db, o.driver_id, "A stop was added", f"{o.number}: {b.name.strip()}", o.id, "LiftWork")
    out = F.order_json(db, o, u); db.commit(); return out
class ForIn(BaseModel): name: str = Field("", max_length=40)
@router.post("/lift/orders/{oid}/for")
def for_other(oid: str, b: ForIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    o = _open(db, u, oid, "liftForOther"); _put(db, o.id, forName=b.name.strip().split(" ")[0] if b.name.strip() else None); out = F.order_json(db, o, u); db.commit(); return out

class Busy(BaseModel): from_: int = Field(alias="from", ge=0, le=23); to: int = Field(ge=0, le=24); pct: int = Field(ge=0, le=100)
class Pack(BaseModel): service: str = Field(max_length=10); hours: int = Field(ge=1, le=24); km: int = Field(ge=1, le=500); price: int = Field(ge=100, le=10_000_000)
class ConfIn(BaseModel): busy: list[Busy] = Field([], max_length=24); packages: list[Pack] = Field([], max_length=50)
@router.get("/admin/lift/rides")
def get_conf(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)): return conf(db)
@router.put("/admin/lift/rides")
def put_conf(b: ConfIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    r = kv_lock(db, NS, CONF, {}); r.value = {"busy": [{"from": x.from_, "to": x.to, "pct": x.pct} for x in b.busy], "packages": [x.model_dump() for x in b.packages]}
    audit(db, a.handle, "lift.rides.config", f"{len(b.busy)}/{len(b.packages)}"); db.commit(); return conf(db)


# ---- liftPriority (20 Dec, AUDIT20 D-02): the admin's weight for stars. Distance stays first; a driver with good stars moves up by the admin's metres. ----
F.RULES |= {"liftSurge", "liftPriority"}
F.PARTS.setdefault("liftPriority", ("Driver order", "Drivers with good stars are asked a little sooner; the admin sets how much."))
BASE["features"].setdefault("liftPriority", False); META.setdefault("liftPriority", ("core", "vibeloop6", "normal", [F.MASTER]))
def priority(db: Session, rows: list) -> list:
    """Admin level only (a person's own switch can't move other drivers). Each row's reason is kept as metres."""
    from sqlalchemy import func, select
    from .realtime import feature
    from .models_lift import LiftStar as S
    w = B.setting(db, "liftPrioStarM")
    if not rows or not w or feature(db, None, "liftPriority") is not True: return rows
    ids = [d.user_id for _, d, _ in rows]; least = B.setting(db, "liftPrioLeast")
    avg = {u: (float(a), n) for u, a, n in db.execute(select(S.about_id, func.avg(S.stars), func.count()).where(S.about_id.in_(ids)).group_by(S.about_id))}
    def score(r):
        a, n = avg.get(r[1].user_id, (3.0, 0))
        return r[0] - (w * (a - 3) if n >= least else 0)
    return sorted(rows, key=score)
F.ORDER.append(priority)
