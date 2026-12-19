"""Lift, the driver's side (owner yes 16 Dec 2026; features.lift, OFF): the vehicles, the live place of a running order, the way that changed, and what the day shows. The rest of the driver's routes is in lift.py; contract: .coord/LIFT_API.md.

  GET  /lift/vehicles                        {items, kinds, works, prices: {service: {least, most}}, most, join}
  POST /lift/vehicles                        {key, kind, name, colour, plate, seats, helmets, photos, works, perKm, parcelKg}: a draft
  PUT  /lift/vehicles/{id}                   draft, refused: all; checked or paused: only works, perKm, helmets, parcelKg
  POST /lift/vehicles/{id}/send, /end        to the staff's check · taken off the list (history stays)
  PUT  /lift/orders/{id}/place {lat, lng}    the newest point only, while the order runs; {live: false} = the phone stops sending

The number plate is encrypted; the same plate can't be in two running accounts. Photos open only for the owner of the vehicle and the staff who check it. "The way changed" is only said for an own-way drop, whose line
the person saw before saying yes, and only after several points in a row: it tells, it never blames."""
import re
from typing import Literal
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from . import crypto_store as C, lift as F, live_eta as LE, models as M, models_lift as L, shop_drivers as D
from .db import get_db
from .hmac_keys import mac
from .ratelimit import write_limit
from .security import audit, current_user
from .shop_times import TIMES, rule

router = APIRouter(tags=["lift"]); WRITE = write_limit("lift"); V, O, T = L.LiftVehicle, L.LiftOrder, L.LiftTrip
SEATS = {"bike": 1, "auto": 3, "car": 6}; FITS = {"bike": ("bike", "way", "parcel"), "auto": ("auto", "way", "parcel"), "car": ("car", "way", "parcel")}; PLACE = "lift_vehicle"
TIMES.update({"liftVehicles": (3, 1, 10, "count", "Vehicles of one driver", "Lifts"), "liftPhotos": (2, 1, 4, "count", "Photos of a vehicle before it can be sent", "Lifts"), "liftOffM": (2000, 300, 20_000, "count", "Metres away from the shown way before the person is told", "Lifts")})
AWAY = 3      # so many points in a row, about a minute: a bad point of the phone isn't a changed way
PLATE = re.compile(r"[A-Z]{2}\d{1,2}[A-Z]{0,3}\d{3,4}|\d{2}BH\d{4}[A-Z]{1,2}")      # of a state, or the BH series


# ---------------------------------------------------------------- vehicles
def _plate(x: str) -> str: return re.sub(r"[^A-Z0-9]", "", x.upper())
def _home(db: Session, uid: str) -> tuple:
    d = db.get(D.ShopDriver, uid); return F.where(db, d.lat, d.lng) if d and d.lat is not None else (None, None)
def vehicle_json(db: Session, v: V) -> dict:
    from .shop_base import shown
    u = db.get(M.User, v.user_id); m = F.money()
    return {"id": v.id, "kind": v.kind, "name": v.name, "colour": v.colour, "plate": C.decrypt(v.plate_enc) if v.plate_enc else "", "seats": v.seats, "helmets": v.helmets, "photos": [{"url": x, "see": shown(db, u, x)} for x in v.photos or []], "works": v.works or [], "perKm": v.per_km, "parcelKg": v.parcel_kg,
            "state": v.state, "reason": v.reason or None, "sentAt": v.sent_at, "openedAt": v.opened_at, "why": m.driver_why(db, v.user_id, v) if m and v.state == "open" else None}
def _keep_photos(db: Session, u: M.User, v: V, urls: list[str]) -> None:
    """Number plates and front doors are on them: not for everybody who has the address."""
    from . import media_scope as MS
    from .shop_base import files
    new = files(db, u, urls, 4, v.photos or []); db.flush(); mids = {MS._mid(x) for x in new} - {None}; gone = MS._set_uses(db, PLACE, v.id, u.id, mids, MS.AUDIENCE); v.photos = new; db.flush(); MS.recompute(db, sorted(mids | (gone or set())))
def may_see(db: Session, me: M.User, vid: str) -> bool:
    """Its driver, and the staff who check drivers, only for their own places."""
    from . import shop_admin as SA
    from .perms import user_perms
    v = db.get(V, vid)
    if v is None or v.state == "ended": return False
    if v.user_id == me.id: return True
    d = db.get(D.ShopDriver, v.user_id); return "shop_drivers.read" in user_perms(db, me) and SA.where_of(db, me).covers(d.state_code if d else None, None)

class VehicleIn(BaseModel):
    key: str = Field("", max_length=80); kind: Literal[L.VEHICLES] | None = None; name: str | None = Field(None, max_length=60); colour: str | None = Field(None, max_length=30); plate: str | None = Field(None, max_length=16); seats: int | None = Field(None, ge=0, le=6)  # type: ignore[valid-type]
    helmets: int | None = Field(None, ge=0, le=4); photos: list[str] | None = Field(None, max_length=4); works: list[Literal[L.SERVICES]] | None = Field(None, max_length=8); perKm: int | None = Field(None, ge=0, le=1_000_000); parcelKg: int | None = Field(None, ge=0, le=1000)  # type: ignore[valid-type]
CHECKED = ("kind", "name", "colour", "plate", "seats", "photos")      # staff looked at these: a change is a new vehicle
def _fill(db: Session, u: M.User, v: V, b: VehicleIn) -> None:
    got = b.model_fields_set - {"key"}
    if v.state in ("open", "paused") and got & set(CHECKED): raise HTTPException(409, "Staff checked this. For another vehicle or number, add a new one")
    if v.state == "waiting" and got: raise HTTPException(409, "Staff are looking at it now. Change it after their answer")
    for f, c in (("kind", "kind"), ("helmets", "helmets"), ("parcelKg", "parcel_kg")):
        if getattr(b, f) is not None: setattr(v, c, getattr(b, f))
    for f in ("name", "colour"):
        if getattr(b, f) is not None: setattr(v, f, getattr(b, f).strip())
    if b.seats is not None: v.seats = b.seats
    v.seats = min(v.seats if v.seats is not None else 1, SEATS[v.kind])
    if "perKm" in got: v.per_km = b.perKm
    if b.works is not None: v.works = [s for s in L.SERVICES if s in b.works]
    v.works = [s for s in v.works or [] if s in FITS[v.kind]]
    if b.plate is not None:
        p = _plate(b.plate)
        if p and not PLATE.fullmatch(p): raise HTTPException(422, "Type the number like on the plate, for example TN 30 AB 1234")
        v.plate_enc, v.plate_hash = (C.encrypt(p), mac("lift-plate", p.encode())) if p else (None, None)
def _own(db: Session, u: M.User, vid: str) -> V:
    v = db.get(V, vid, with_for_update=True, populate_existing=True)
    if not v or v.user_id != u.id or v.state == "ended": raise HTTPException(404, "Not found")
    return v
def _flush(db: Session) -> None:
    try: db.flush()
    except IntegrityError: db.rollback(); raise HTTPException(409, "This number plate is already with LoopVib. Is it yours? Ask in Help") from None

@router.get("/lift/vehicles")
def vehicles(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    F.need(db, u); place = _home(db, u.id); d = db.get(D.ShopDriver, u.id); open_ = [s for s in L.SERVICES if F.allow(db, u, s, *place) is None]
    return {"items": [vehicle_json(db, v) for v in db.scalars(select(V).where(V.user_id == u.id, V.state != "ended").order_by(V.at))], "kinds": [{"key": k, "seats": SEATS[k], "works": [s for s in FITS[k] if F.on(db, u, F.SWITCH[s])]} for k in L.VEHICLES], "open": open_,
            "prices": {s: {"least": x["least"], "most": x["most"]} for s in L.SERVICES if (x := F.limits(db, s, *place))}, "most": rule(db, "liftVehicles"), "photosLeast": rule(db, "liftPhotos"), "join": d.state if d else "draft", "rides": bool(d and "rides" in (d.allowed or []))}
@router.post("/lift/vehicles")
def add(b: VehicleIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    F.need(db, u)
    if not b.kind or len(b.key) < 8: raise HTTPException(422, "Choose the kind of vehicle")
    db.get(M.User, u.id, with_for_update=True); vid = "lve" + mac("lift-vehicle-key", f"{u.id}:{b.key}".encode(), 24)      # the same tap twice: the same vehicle
    if v := db.get(V, vid):
        if v.user_id == u.id and v.state != "ended": return vehicle_json(db, v)
        raise HTTPException(409, "Start again")
    if (db.scalar(select(func.count()).select_from(V).where(V.user_id == u.id, V.state != "ended")) or 0) >= rule(db, "liftVehicles"): raise HTTPException(409, "You have the most vehicles one person can have")
    v = V(id=vid, user_id=u.id, kind=b.kind, name="", colour="", seats=SEATS[b.kind] if b.kind != "car" else 3, works=list(FITS[b.kind]), photos=[], helmets=0, parcel_kg=0, reason="", state="draft"); _fill(db, u, v, b); db.add(v); _flush(db)
    if b.photos is not None: _keep_photos(db, u, v, b.photos)
    out = vehicle_json(db, v); db.commit(); return out
@router.put("/lift/vehicles/{vid}")
def change(vid: str, b: VehicleIn, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    F.need(db, u); v = _own(db, u, vid); _fill(db, u, v, b); _flush(db)
    if b.photos is not None: _keep_photos(db, u, v, b.photos)
    out = vehicle_json(db, v); db.commit(); return out
@router.post("/lift/vehicles/{vid}/send")
def send(vid: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    F.need(db, u); v = _own(db, u, vid)
    if v.state == "waiting": return vehicle_json(db, v)
    if v.state not in ("draft", "refused"): raise HTTPException(409, "This was checked already")
    n = rule(db, "liftPhotos"); miss = [k for k, ok in (("name", len(v.name) > 1), ("colour", len(v.colour) > 1), ("plate", v.plate_hash), ("photos", len(v.photos or []) >= n), ("works", v.works), ("helmets", v.kind != "bike" or "bike" not in v.works or v.helmets >= 2)) if not ok]
    if miss: raise HTTPException(422, {"code": "missing", "missing": miss, "message": "Something is still missing"})
    v.state, v.sent_at, v.reason = "waiting", M.now_ms(), ""; audit(db, u.handle, "lift.vehicle.send", v.id); out = vehicle_json(db, v); db.commit(); return out
@router.post("/lift/vehicles/{vid}/end")
def end(vid: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """Also while the switch is off: somebody can always take a vehicle away. What is running is finished first."""
    v = _own(db, u, vid)
    if db.scalar(select(O.id).where(O.vehicle_id == v.id, O.state.in_(L.HOLDS)).limit(1)) or db.scalar(select(T.id).where(T.vehicle_id == v.id, T.state.in_(("open", "going"))).limit(1)): raise HTTPException(409, "Finish what is running with it first")
    _keep_photos(db, u, v, []); v.state, v.plate_enc, v.plate_hash = "ended", None, None; audit(db, u.handle, "lift.vehicle.end", v.id); db.commit(); return {"ok": True}


# ---------------------------------------------------------------- the live place
def off_way(line: list, lat: float, lng: float, near: int) -> bool: return len(line or []) > 2 and F.along(line, lat, lng, near) is None      # two points are only a straight guess, never a way somebody was shown
class At(BaseModel): lat: float = Field(ge=6, le=38, allow_inf_nan=False); lng: float = Field(ge=68, le=98, allow_inf_nan=False); mock: bool = False; fixAt: int | None = Field(None, ge=0)      # the phone says: a fake place app, and when the fix was taken
@router.put("/lift/orders/{oid}/place")
def place(oid: str, b: At, after: BackgroundTasks, u: M.User = Depends(write_limit("shop_place")), db: Session = Depends(get_db)):
    """The driver's phone, from an hour before the beginning until the end. The old point is overwritten; the end of the order takes the last one away (lift.move)."""
    from .lift_times import first_point
    o = F._of(db, u, oid, "driver"); now = M.now_ms()
    for f in F.PLACE_GUARD: f(db, u, b.mock, b.fixAt)      # vibeloop6 (map_guard)
    if o.state not in ("booked", "here", "riding") or o.begin_at > now + F.HOUR or not D._places(db, u): o.live = None; db.commit(); return {"live": False}
    was = o.live or {}; far = 0; told = was.get("turned")
    if o.state == "riding" and o.trip_id and (t := db.get(T, o.trip_id)):
        far = (was.get("off") or 0) + 1 if off_way(t.line, b.lat, b.lng, rule(db, "liftOffM", place={"state": o.state_code, "district": o.district})) else 0
        if far >= AWAY and not told: told = now; F.tell(db, o.person_id, "The way changed", "Your driver takes another way than the one shown. Look at the map, or press Help in danger", o.id); F.tell(db, u.id, "You left the shown way", "The person was told. A block on the road? Tell them in the chat", o.id, "LiftWork")
    o.live = {"lat": round(b.lat, 5), "lng": round(b.lng, 5), "at": now, **({"off": far} if far else {}), **({"turned": told} if told else {})}; o.live = LE.keep(was, o.live); to = "end" if o.state == "riding" else "start"; first_point(o, now)
    if o.state != "here" and LE.due(o.live, to) and LE.on(db, u): after.add_task(LE.work_out, O, o.id, to, (o.to_lat, o.to_lng) if to == "end" else (o.from_lat, o.from_lng), o.service)
    db.commit(); return {"live": True, "turned": told}


# ---------------------------------------------------------------- my driver day
def of_day(db: Session, uid: str, a: int, z: int) -> dict | None:
    """Lifts and parcels that ended on this day. The fare was paid to the driver; the fee is LoopVib's, once. None: none, so the page shows nothing about it."""
    rows = list(db.scalars(select(O).where(O.driver_id == uid, O.state == "done", O.state_at >= a, O.state_at < z).order_by(O.state_at).limit(300)))
    if not rows: return None
    return {"lifts": sum(o.service != "parcel" for o in rows), "parcels": sum(o.service == "parcel" for o in rows), "km": sum(o.km for o in rows), "pricePaise": sum(o.price or 0 for o in rows), "feePaise": sum(o.driver_fee or 0 for o in rows),
            "items": [{"id": o.id, "number": o.number, "service": o.service, "from": o.from_name, "to": o.to_name, "km": o.km, "pricePaise": o.price, "feePaise": o.driver_fee, "at": o.state_at} for o in rows]}
