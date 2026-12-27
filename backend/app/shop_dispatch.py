"""Dispatch desk (owner 19 Dec, gap part 5, vibeloop10). features.dispatchPlus OFF (needs shop, shopDrivers); OFF = 404.
Extends shop_drivers: the same free-driver rule (_free: papers, work, vehicle, distance, blocks, how many at once) decides who may get a job.
  GET  /admin/shop/dispatch                      open and running jobs, each with its nearest free drivers; open jobs of one store going the same way, as batches
  POST /admin/shop/dispatch/{jid}/assign         {driverId, reason}   an open job to one free driver
  POST /admin/shop/dispatch/{jid}/reassign       {reason, driverId?}  a taken job (packet still at the store) back to open, or straight to another driver
  POST /admin/shop/dispatch/batch                {jobIds, driverId, reason}  open jobs of one store to one driver, up to the admin's "at once"
A driver who turned dispatchPlus off for themselves only takes jobs they choose: the desk can't give them one. Staff: shop_drivers.read / .write, only for the jobs of their own places; every action audited.
The desk shows the area, never the door's address, the buyer's name or the code.
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, models_shop as MS, ring, shop_admin as SA, shop_drivers as S
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .models_shop_drivers import LIVE, ShopDriver, ShopJob
from .perms import perm
from .security import audit

BASE["features"].setdefault("dispatchPlus", False); META["dispatchPlus"] = ("shop", "vibeloop10", "medium", ["shop", "shopDrivers"])
router = APIRouter(tags=["shop-drivers"])
HELP = "Give an open delivery to the nearest free driver, move a job that has not left the store to someone else, or send several orders of one store going the same way with one driver."

def _gate(db: Session, a: M.User):
    from .realtime import feature
    if not (S.on(db, None) and feature(db, None, "dispatchPlus") is True): raise HTTPException(404, "Not available")
    return feature(db, a, "rji") is True

def _here(db: Session, a: M.User, js: list[ShopJob]) -> list[ShopJob]:
    """The jobs that begin in this person's places: the store's own place, or the PIN code where it is fetched. Staff for all of India: every job."""
    from .geo_india import GeoPin
    w = SA.where_of(db, a)
    if w.all: return js
    at = {i: (st, di) for i, st, di in db.execute(select(MS.ShopStore.id, MS.ShopStore.state_code, MS.ShopStore.district).where(MS.ShopStore.id.in_({j.store_id for j in js if j.store_id})))}
    pins = {p: (st, di) for p, st, di in db.execute(select(GeoPin.pin, GeoPin.state_code, GeoPin.district_id).where(GeoPin.pin.in_({j.from_pin for j in js if j.from_pin})))}
    return [j for j in js if w.covers(*(at.get(j.store_id) or pins.get(j.from_pin) or (None, None)))]

def _takes(db: Session, uid: str) -> bool:
    from .realtime import feature
    u = db.get(M.User, uid); return bool(u) and not u.suspended and feature(db, u, "dispatchPlus") is True      # the driver's own switch

def _near(db: Session, j: ShopJob, most: int = 5) -> list[dict]:
    out = []
    for uid in S._free(db, j, most):
        d, u = db.get(ShopDriver, uid), db.get(M.User, uid); m = S.metres(d.lat, d.lng, j.from_lat, j.from_lng)
        out.append({"id": uid, "name": u.name.split(" ")[0] if u else "", "vehicle": d.vehicle, "away": m, "minutes": S.about(m, d.vehicle), "takesDesk": _takes(db, uid)})
    return out

def _batches(db: Session, js: list[ShopJob], way: int) -> list[list[str]]:
    out, used = [], set()
    for j in js:
        if j.id in used or j.state != "open": continue
        g = [x for x in js if x.state == "open" and x.id not in used and x.store_id == j.store_id and x.work == j.work and (m := S.metres(j.to_lat, j.to_lng, x.to_lat, x.to_lng)) is not None and m <= way]
        if len(g) > 1: used |= {x.id for x in g}; out.append([x.id for x in g])
    return out

@router.get("/admin/shop/dispatch")
def desk(a: M.User = Depends(perm("shop_drivers.read")), db: Session = Depends(get_db)):
    raji = _gate(db, a); js = _here(db, a, list(db.scalars(select(ShopJob).where(ShopJob.state.in_(("open", *LIVE))).order_by(ShopJob.at).limit(200 if SA.where_of(db, a).all else 5000))))[:200]
    rows = [{**S.job_view(j, False), "store": j.store_id, "driver": j.driver_id, "near": _near(db, j) if j.state == "open" else []} for j in js]
    return {"rows": rows, "batches": _batches(db, js, S.cfg(db)["sameWayM"]), "atOnce": S.cfg(db)["atOnce"], "help": HELP if raji else None}

class AssignIn(BaseModel): driverId: str = Field(min_length=1, max_length=64); reason: str = Field(min_length=3, max_length=300)
class ReIn(BaseModel): reason: str = Field(min_length=3, max_length=300); driverId: str = Field("", max_length=64)
class BatchIn(BaseModel): jobIds: list[str] = Field(min_length=2, max_length=10); driverId: str = Field(min_length=1, max_length=64); reason: str = Field(min_length=3, max_length=300)

def _lock(db: Session, jid: str, a: M.User) -> ShopJob:
    j = db.scalar(select(ShopJob).where(ShopJob.id == jid).with_for_update().execution_options(populate_existing=True))
    if not j or not _here(db, a, [j]): raise HTTPException(404, "Not found")      # the same answer for "not there" and "not in your places"
    return j

def _give(db: Session, j: ShopJob, uid: str, room: int | None = None):
    if j.state != "open": raise HTTPException(409, "This job is not open any more")
    if not _takes(db, uid): raise HTTPException(409, "This driver takes only jobs they choose")
    db.scalar(select(ShopDriver.user_id).where(ShopDriver.user_id == uid).with_for_update())      # the same row as the driver's own tap and as a ride
    if uid not in S._free(db, j, 500): raise HTTPException(409, "This driver can't take this job now")      # papers, work, vehicle, distance, blocks, at once
    j.driver_id = uid; S._step(db, j, "taken", "admin")
    S._tell(db, uid, "A delivery for you", f"{j.from_name} to {j.to_area}", j.id, "DriverWork")
    u = db.get(M.User, uid); S._tell(db, j.buyer_id, f"{u.name.split(' ')[0]} will bring your order", j.from_name, j.order_ref)

@router.post("/admin/shop/dispatch/{jid}/assign")
def assign(jid: str, b: AssignIn, a: M.User = Depends(perm("shop_drivers.write")), db: Session = Depends(get_db)):
    _gate(db, a); db.get(M.User, b.driverId, with_for_update=True); j = _lock(db, jid, a); _give(db, j, b.driverId)
    audit(db, a.id, "dispatch.assign", f"{jid} to {b.driverId}: {b.reason}"); db.commit(); return {"ok": True, "state": j.state}

@router.post("/admin/shop/dispatch/{jid}/reassign")
def reassign(jid: str, b: ReIn, a: M.User = Depends(perm("shop_drivers.write")), db: Session = Depends(get_db)):
    _gate(db, a)
    if b.driverId: db.get(M.User, b.driverId, with_for_update=True)
    j = _lock(db, jid, a)
    if j.state != "taken": raise HTTPException(409, "Only a job whose packet is still at the store can move")
    old = j.driver_id; S._step(db, j, "open", "admin"); S._tell(db, old, "A delivery moved", f"{j.from_name}: the shop team gave it to someone else", j.id, "DriverWork")
    if b.driverId and b.driverId != old: _give(db, j, b.driverId)
    else:
        near = S._free(db, j, 20); near = [x for x in near if x != old]
        for uid in near: S._tell(db, uid, "New delivery", f"{j.from_name} to {j.to_area}", j.id, "DriverWork")
        ring.start(db, j.id, near, "job", "DriverWork", {"id": j.id}, S.cfg(db)["offerSeconds"])
    audit(db, a.id, "dispatch.reassign", f"{jid} from {old} to {b.driverId or 'open'}: {b.reason}"); db.commit(); return {"ok": True, "state": j.state}

@router.post("/admin/shop/dispatch/batch")
def batch(b: BatchIn, a: M.User = Depends(perm("shop_drivers.write")), db: Session = Depends(get_db)):
    _gate(db, a); db.get(M.User, b.driverId, with_for_update=True); ids = list(dict.fromkeys(b.jobIds))
    js = [_lock(db, x, a) for x in sorted(ids)]
    if len({(j.store_id, j.work) for j in js}) != 1: raise HTTPException(409, "A batch is one store's jobs of one kind")
    for j in js: _give(db, j, b.driverId)      # _free counts the ones given just now: past "at once" the next one is refused and nothing is kept
    audit(db, a.id, "dispatch.batch", f"{','.join(ids)} to {b.driverId}: {b.reason}"); db.commit(); return {"ok": True, "jobs": ids}
