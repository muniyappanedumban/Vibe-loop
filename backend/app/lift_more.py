"""Lift, three more parts (vibeloop6, 19 Dec; each OFF, admin numbers in the Orders desk "Numbers"):
  liftSplit      POST /lift/orders/{oid}/split {people: [user ids], up to 3}: the person shares the fare; each sees their part.
                 Nothing is collected here: each pays the driver their own part the usual way.
  liftIncentive  GET /lift/incentive: a driver's progress to the admin's target (trips in so many days) and the amount shown.
                 Shown only; LoopVib pays it by its own steps, never by this code.
  liftRest       a driver who drove more than the admin's minutes today can't say yes to a new lift until tomorrow (IST).
  liftNoShow     the wait timer at the pick up (gap part 7): order_json "wait" gives when the driver arrived, the free minutes (admin),
                 the waiting price after them (admin, shown only, never charged here) and when "Nobody came" opens (liftWaitMin)."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import lift as F, models as M, models_lift as L, shop_base as B
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .security import current_user

router = APIRouter(tags=["lift-more"]); NS = "lift_split"; IST = 19_800_000
PARTS = {"liftSplit": ("Split the fare", "Up to three friends share a lift; each sees their part and pays the driver."),
         "liftIncentive": ("Driver targets", "A driver sees how many trips are left to reach the target and the amount set by LoopVib."),
         "liftRest": ("Rest for drivers", "After the most driving time in a day, a driver takes no new lift until the next day."),
         "liftNoShow": ("Wait timer", "At the pick up both see the free waiting minutes, the waiting price after them and when the driver may leave.")}
for _k, (_n, _l) in PARTS.items(): F.PARTS.setdefault(_k, (_n, _l)); BASE["features"].setdefault(_k, False); META.setdefault(_k, ("core", "vibeloop6", "normal", [F.MASTER]))
F.RULES.add("liftRest")
B.NUMBERS.update({"liftDriveMinDay": (600, 120, 960, "Lift: the most minutes a driver drives in a day (Rest for drivers)"),
                  "liftTargetTrips": (0, 0, 500, "Lift: trips for the driver target (0: no target)"), "liftTargetDays": (7, 1, 31, "Lift: days the driver target counts"),
                  "liftTargetRupees": (0, 0, 100_000, "Lift: amount shown for reaching the driver target, in rupees"),
                  "liftFreeWaitMin": (3, 0, 30, "Lift: free waiting minutes at the pick up (Wait timer)"), "liftWaitPaiseMin": (0, 0, 10_000, "Lift: waiting price for a minute after the free ones, in paise, shown only (Wait timer)")})

def _day_start(now: int) -> int: return (now + IST) // F.DAY * F.DAY - IST
def driven_min(db: Session, uid: str, now: int) -> int:
    """Minutes of lifts this driver finished or is on, since midnight IST."""
    O = L.LiftOrder; rows = db.execute(select(O.begin_at, O.end_at).where(O.driver_id == uid, O.state.in_(("riding", "done")), O.begin_at >= _day_start(now))).all()
    return sum(max(0, min(e or now, now) - b) for b, e in rows) // F.MIN
def rest_check(db: Session, o, u: M.User) -> None:
    if F.on(db, u, "liftRest") and driven_min(db, u.id, M.now_ms()) >= B.setting(db, "liftDriveMinDay"):
        raise HTTPException(409, "You drove the most for today. Rest now; new lifts again tomorrow")
F.BEFORE_YES.append(rest_check)

def split_json(db: Session, o, me: M.User) -> dict:
    r = db.get(M.KV, (NS, o.id)); ppl = (r.value or {}).get("people") if r else None
    if not ppl or not F.on(db, me, "liftSplit") or me.id not in (o.person_id, o.driver_id, *ppl): return {}
    n = len(ppl) + 1; price = o.price or o.offer
    return {"split": {"n": n, "each": -(-price // n) if price else None, "names": [(db.get(M.User, x).name or "").split(" ")[0] for x in ppl if db.get(M.User, x)]}}
F.EXTRA.append(split_json)

def wait_json(db: Session, o, me: M.User) -> dict:
    if o.state != "here" or not F.on(db, me, "liftNoShow"): return {}
    from .lift_times import start_of
    since = max(start_of(o), o.state_at); free = B.setting(db, "liftFreeWaitMin")
    leave = since + F.rule(db, "liftWaitMin", place={"state": o.state_code, "district": o.district}) * F.MIN
    per = B.setting(db, "liftWaitPaiseMin"); paid = max(0, (M.now_ms() - since - free * F.MIN) // F.MIN)
    return {"wait": {"since": since, "freeUntil": since + free * F.MIN, "leaveAt": leave, "perMin": per, "owed": paid * per if per else 0}}
F.EXTRA.append(wait_json)

class SplitIn(BaseModel): people: list[str] = Field(max_length=3)
@router.post("/lift/orders/{oid}/split")
def split(oid: str, b: SplitIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not F.on(db, u, "liftSplit"): raise HTTPException(404, "Not available")
    o = F._of(db, u, oid, "person")
    if o.service == "parcel" or o.state in ("done", "cancelled", "not_there"): raise HTTPException(409, "This lift can't be shared now")
    def _whom(x: str) -> str:      # an id, or an @ID the person typed
        if x.startswith("@") or not db.get(M.User, x): r = db.scalar(select(M.User.id).where(func.lower(M.User.handle).in_([x.lower(), x.lower().lstrip("@"), "@" + x.lower().lstrip("@")]))); return r or x
        return x
    ppl = list(dict.fromkeys(y for y in (_whom(x.strip()) for x in b.people if x.strip()) if y != u.id))
    from .leaving import gone_for
    from .v2common import blocked_between
    if any((p := db.get(M.User, x)) is None or gone_for(u, p) or blocked_between(db, u.id, x) for x in ppl): raise HTTPException(422, "Choose people you know, no more than the seats")      # the same words: nobody learns of a block
    if any(not db.get(M.User, x) for x in ppl) or len(ppl) + 1 > max(2, o.seats): raise HTTPException(422, "Choose people you know, no more than the seats")
    r = kv_lock(db, NS, o.id, {}); r.value = {"people": ppl}
    for x in ppl: F.tell(db, x, f"{F._first(u)} shares a lift with you", f"{o.number}: your part is shown in the lift", o.id)
    out = F.order_json(db, o, u); db.commit(); return out

@router.get("/lift/incentive")
def incentive(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    trips, days = B.setting(db, "liftTargetTrips"), B.setting(db, "liftTargetDays")
    if not F.on(db, u, "liftIncentive") or not trips: return {"on": False}
    O = L.LiftOrder; since = _day_start(M.now_ms()) - (days - 1) * F.DAY
    done = db.scalar(select(func.count()).select_from(O).where(O.driver_id == u.id, O.state == "done", O.begin_at >= since)) or 0
    return {"on": True, "trips": trips, "done": min(done, trips), "days": days, "since": since, "rupees": B.setting(db, "liftTargetRupees"), "reached": done >= trips}

def share_view(db: Session, ride_id: str, uid: str) -> dict | None:
    """For "My ride home" links (vibeloop10, trackLinks): only the rider gets it. No phone, plate or door. The driver's place
    only while the ride runs and only when fresh (map_guard stops fake or old places before they are kept)."""
    o = db.get(L.LiftOrder, ride_id)
    if not o or o.person_id != uid: return None
    v = db.get(L.LiftVehicle, o.vehicle_id) if o.vehicle_id else None; now = M.now_ms(); p = o.live or {}
    from .map_guard import B as _B      # mapGuardStaleSec lives in B.NUMBERS
    fresh = p.get("at") and now - p["at"] <= _B.setting(db, "mapGuardStaleSec") * 1000
    return {"state": o.state, "steps": [{"to": s["to"], "at": s["at"]} for s in o.steps or []],
            "driverFirstName": F._first(db.get(M.User, o.driver_id)) if o.driver_id else None,
            "vehicle": {"kind": v.kind, "name": v.name, "colour": v.colour} if v else None,
            "place": {"lat": p["lat"], "lng": p["lng"], "at": p["at"]} if o.state in ("here", "riding") and fresh else None}
