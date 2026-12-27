"""Rental shops add their own vehicles (owner 14 Dec 2026, TRAVEL_14DEC item 12). features.shopVehicles, OFF, under the Business master.
Nothing shows to people until a staff member has checked the shop's rental licence and accepted the vehicle.

  GET/POST /org/vehicles, PATCH/DELETE /org/vehicles/{id}        the shop's own list                       owner/admin of a checked business
  GET  /travel/rentals?lat&lng&km&wheels&fuel&maxRent            accepted vehicles near a point, nearest first
  GET  /admin/shop-vehicles?state= , PUT /admin/shop-vehicles/{id} {ok, reason}                                                    staff

LoopVib takes no booking and no money: the person writes to the shop and pays there. The rent is what the shop typed; a price change needs no new
check, a change of the vehicle, the licence or the place does. The licence number is for the shop and staff only. The point in the question is used
for the answer and not stored. A shop that is closed, suspended or not checked any more disappears at once (asked on every read)."""
from datetime import date
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import BigInteger, Boolean, Float, ForeignKey, Index, Integer, JSON, String, func, select
from sqlalchemy.orm import Mapped, Session, column_property, mapped_column
from . import models as M, models_ads as A
from .config_resolver import BASE
from .db import Base, get_db
from .feature_registry import META
from .loopvib_business import MASTER
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

NAME = "shopVehicles"
BASE["features"].setdefault(NAME, False); META[NAME] = ("business", "vibeloop1", "normal", [MASTER, "businessPage"])
router = APIRouter(tags=["business"])
READ = perm("config"); WRITE = perm("config")
Fuel = Literal["petrol", "diesel", "electric", "cng"]
MOST, REACH = 100, 50.0      # vehicles one shop may list; the widest circle a person may ask for (km)


class ShopVehicle(Base):
    __tablename__ = "shop_vehicles"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("veh"))
    org_id: Mapped[str] = mapped_column(ForeignKey("advertisers.id", ondelete="CASCADE")); name: Mapped[str] = mapped_column(String(60))
    wheels: Mapped[int] = mapped_column(Integer); fuel: Mapped[str] = mapped_column(String(10)); seats: Mapped[int] = mapped_column(Integer, default=2)
    day_paise: Mapped[int] = mapped_column(BigInteger); hour_paise: Mapped[int | None] = mapped_column(BigInteger, nullable=True); deposit_paise: Mapped[int] = mapped_column(BigInteger, default=0)
    helmets: Mapped[bool] = mapped_column(Boolean, default=False); driver: Mapped[bool] = mapped_column(Boolean, default=False)
    picture: Mapped[str | None] = mapped_column(String(300), nullable=True); licence: Mapped[str] = mapped_column(String(40))
    area: Mapped[str] = mapped_column(String(120)); lat: Mapped[float] = mapped_column(Float); lng: Mapped[float] = mapped_column(Float)
    paused: Mapped[bool] = mapped_column(Boolean, default=False); state: Mapped[str] = mapped_column(String(8), default="new"); reason: Mapped[str] = mapped_column(String(200), default="")
    papers: Mapped[dict] = mapped_column(JSON, default=dict, server_default="{}"); terms: Mapped[str] = mapped_column(String(1500), default="", server_default="")      # rentalRecord (mobility.py): {rc: {number, until}}, and the shop's conditions
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms); decided_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    __table_args__ = (Index("ix_shop_vehicles_org", "org_id"), Index("ix_shop_vehicles_state_at", "state", "at"), Index("ix_shop_vehicles_place", "state", "lat", "lng"))


ShopVehicle.owner_id = column_property(select(A.Advertiser.owner_id).where(A.Advertiser.id == ShopVehicle.org_id).correlate_except(A.Advertiser).scalar_subquery(), deferred=True)      # whose it is (staff_security)


class Paper(BaseModel): number: str = Field(min_length=3, max_length=40); until: date
Papers = dict[Literal["rc", "insurance", "permit", "puc"], Paper]

class VehicleIn(BaseModel):
    papers: Papers = Field(default_factory=dict); terms: str = Field("", max_length=1500)
    name: str = Field(min_length=2, max_length=60); wheels: Literal[2, 3, 4]; fuel: Fuel; seats: int = Field(ge=1, le=20)
    dayPaise: int = Field(ge=100, le=10_000_000); hourPaise: int | None = Field(None, ge=100, le=2_000_000); depositPaise: int = Field(0, ge=0, le=20_000_000)
    helmets: bool = False; driver: bool = False; picture: str | None = Field(None, max_length=300); licence: str = Field(min_length=5, max_length=40)
    area: str = Field(min_length=3, max_length=120); lat: float = Field(ge=6, le=38); lng: float = Field(ge=68, le=98); paused: bool = False
class VehicleEdit(BaseModel):
    papers: Papers | None = None; terms: str | None = Field(None, max_length=1500)
    name: str | None = Field(None, min_length=2, max_length=60); wheels: Literal[2, 3, 4] | None = None; fuel: Fuel | None = None; seats: int | None = Field(None, ge=1, le=20)
    dayPaise: int | None = Field(None, ge=100, le=10_000_000); hourPaise: int | None = Field(None, ge=100, le=2_000_000); depositPaise: int | None = Field(None, ge=0, le=20_000_000)
    helmets: bool | None = None; driver: bool | None = None; picture: str | None = Field(None, max_length=300); licence: str | None = Field(None, min_length=5, max_length=40)
    area: str | None = Field(None, min_length=3, max_length=120); lat: float | None = Field(None, ge=6, le=38); lng: float | None = Field(None, ge=68, le=98); paused: bool | None = None
class DecideIn(BaseModel): ok: bool; reason: str = Field("", max_length=200); seen: int | None = None      # "at" of the row staff looked at

COL = {"papers": "papers", "terms": "terms", "name": "name", "wheels": "wheels", "fuel": "fuel", "seats": "seats", "dayPaise": "day_paise", "hourPaise": "hour_paise", "depositPaise": "deposit_paise", "helmets": "helmets", "driver": "driver",
       "picture": "picture", "licence": "licence", "area": "area", "lat": "lat", "lng": "lng", "paused": "paused"}
CHECKED = ("papers", "terms", "name", "wheels", "fuel", "seats", "picture", "licence", "area", "lat", "lng")      # changed = staff look again
EMPTY_OK = ("hourPaise", "picture")                                                          # these may be taken away with null


def _on(db: Session, u: M.User):
    from .realtime import feature
    if feature(db, u, NAME) is not True: raise HTTPException(404, "Not available")

def checked(db: Session, adv: A.Advertiser | None) -> bool:
    """Staff checked this business's papers, and it isn't closed (the same check the Verified badge stands on)."""
    from .business_page import CLOSED
    from .routes_org import _org
    return bool(adv) and adv.status not in CLOSED and _org(db, adv.id)["verification"].get("status") == "verified"

def _shop(db: Session, u: M.User) -> A.Advertiser:
    _on(db, u)
    from .business_more import _mine
    adv = _mine(db, u)
    if not checked(db, adv): raise HTTPException(403, "Your business must be checked by our staff first")
    return adv

def public(v: ShopVehicle) -> dict:
    return {"id": v.id, "name": v.name, "wheels": v.wheels, "fuel": v.fuel, "seats": v.seats, "dayPaise": v.day_paise, "hourPaise": v.hour_paise, "depositPaise": v.deposit_paise,
            "helmets": v.helmets, "driver": v.driver, "picture": v.picture, "area": v.area, "lat": v.lat, "lng": v.lng}
def own(v: ShopVehicle) -> dict: return {**public(v), "papers": v.papers or {}, "terms": v.terms, "licence": v.licence, "paused": v.paused, "state": v.state, "reason": v.reason}

def _clean(f: dict) -> dict:
    if f.get("papers"): f["papers"] = {k: {"number": " ".join(p["number"].split()), "until": p["until"].isoformat() if hasattr(p["until"], "isoformat") else p["until"]} for k, p in f["papers"].items()}
    if f.get("terms"):
        from .routes_meetings import check_words
        f["terms"] = f["terms"].strip(); check_words(loose=(f["terms"],))
    for k in ("name", "licence", "area"):
        if f.get(k) is not None:
            f[k] = " ".join(f[k].split())
            if len(f[k]) < (5 if k == "licence" else 3 if k == "area" else 2): raise HTTPException(422, "Fill in the name, the licence number and the area")
    for k in ("lat", "lng"):
        if f.get(k) is not None: f[k] = round(f[k], 5)
    return f


@router.get("/org/vehicles")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    adv = _shop(db, u)
    from .mobility import RECORD, lacking, on, rules      # which papers are still needed (rentalRecord, OFF)
    rec = on(db, None, RECORD)
    return {"most": MOST, "record": {"on": rec, "papers": rules(db)["papers"] if rec else []}, "items": [{**own(v), "lacking": lacking(db, v) if rec else []} for v in db.scalars(select(ShopVehicle).where(ShopVehicle.org_id == adv.id).order_by(ShopVehicle.at.desc()))]}

@router.post("/org/vehicles")
def add(b: VehicleIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    adv = _shop(db, u)
    from .routes_org import lock
    lock(db, adv.id)      # two sends at once can't pass the limit together
    if db.scalar(select(func.count()).select_from(ShopVehicle).where(ShopVehicle.org_id == adv.id)) >= MOST: raise HTTPException(409, f"A shop can list up to {MOST} vehicles")
    f = _clean(b.model_dump())
    from .business_page import _picture
    f["picture"] = _picture(db, f["picture"], None, u)
    v = ShopVehicle(org_id=adv.id, **{COL[k]: x for k, x in f.items()}); db.add(v); db.commit(); return own(v)

def _own(db: Session, vid: str, adv: A.Advertiser) -> ShopVehicle:
    v = db.scalar(select(ShopVehicle).where(ShopVehicle.id == vid).with_for_update())
    if not v or v.org_id != adv.id: raise HTTPException(404, "Vehicle not found")
    return v

@router.patch("/org/vehicles/{vid}")
def edit(vid: str, b: VehicleEdit, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    v = _own(db, vid, _shop(db, u)); f = _clean({k: x for k, x in b.model_dump(exclude_unset=True).items() if x is not None or k in EMPTY_OK})
    if "picture" in f:
        from .business_page import _picture
        f["picture"] = _picture(db, f["picture"], v.picture, u)
    changed = {k for k, x in f.items() if getattr(v, COL[k]) != x}
    for k in changed: setattr(v, COL[k], f[k])
    if changed & set(CHECKED) or (changed and v.state == "refused"): v.state, v.reason, v.decided_at, v.at = "new", "", None, M.now_ms()
    db.commit(); return own(v)

@router.delete("/org/vehicles/{vid}")
def drop(vid: str, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    from .mobility import _close_asked, held
    v = _own(db, vid, _shop(db, u))
    if held(db, v.id): raise HTTPException(409, "Somebody has this vehicle or it is promised. Hide it, and remove it afterwards")
    _close_asked(db, v.id, "This is no longer offered"); db.delete(v); db.commit(); return {"ok": True}


@router.get("/travel/rentals")
def rentals(lat: float = Query(ge=-90, le=90), lng: float = Query(ge=-180, le=180), km: float = Query(25, gt=0, le=REACH), wheels: int | None = Query(None, ge=2, le=4), fuel: Fuel | None = None,
            maxRent: int | None = Query(None, ge=100, le=10_000_000), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    import math
    from . import business_page as BP
    from .travel import km as far
    dlat = km / 111.0; dlng = km / (111.0 * max(0.1, math.cos(math.radians(lat)))); V = ShopVehicle
    q = select(V, A.Advertiser).join(A.Advertiser, A.Advertiser.id == V.org_id).where(V.state == "ok", V.paused.is_(False), V.lat.between(lat - dlat, lat + dlat), V.lng.between(lng - dlng, lng + dlng))
    if wheels: q = q.where(V.wheels == wheels)
    if fuel: q = q.where(V.fuel == fuel)
    if maxRent: q = q.where(V.day_paise <= maxRent)
    near = sorted(((far(lat, lng, v.lat, v.lng), v, adv) for v, adv in db.execute(q.order_by(func.abs(V.lat - lat) + func.abs(V.lng - lng), V.id).limit(400))), key=lambda x: (x[0], x[1].id))
    from .mobility import ASK, RECORD, lacking, on
    rec = on(db, None, RECORD); pages: dict = {}; out = []
    for d, v, adv in near:
        if d > km or rec and lacking(db, v): continue      # a paper has ended: not offered
        if adv.id not in pages: pages[adv.id] = BP.visible(db, adv, u) if checked(db, adv) else None
        p = pages[adv.id]
        if p is None: continue
        out.append({**public(v), "km": round(d, 1), "shop": {"id": adv.id, "name": adv.business_name, "message": bool((p.get("buttons") or {}).get("message")) and adv.owner_id != u.id}})
        if len(out) == 60: break
    return {"items": out, "canAsk": on(db, u, ASK), "note": "The shop sets the rent. You pay at the shop: LoopVib takes no booking money. Carry your driving licence."}


@router.get("/admin/shop-vehicles")
def desk(state: Literal["new", "ok", "refused"] = "new", a: M.User = Depends(READ), db: Session = Depends(get_db)):
    V = ShopVehicle; rows = db.execute(select(V, A.Advertiser).join(A.Advertiser, A.Advertiser.id == V.org_id).where(V.state == state).order_by(V.at).limit(100)).all()
    return {"items": [{**own(v), "at": v.at, "shop": adv.business_name, "shopChecked": checked(db, adv)} for v, adv in rows],
            "waiting": db.scalar(select(func.count()).select_from(V).where(V.state == "new"))}

@router.put("/admin/shop-vehicles/{vid}")
def decide(vid: str, b: DecideIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """Accept, refuse, or take an accepted one down again. A refusal says why: the shop reads it."""
    v = db.scalar(select(ShopVehicle).where(ShopVehicle.id == vid).with_for_update())
    if not v or v.state == ("ok" if b.ok else "refused"): raise HTTPException(404, "No such vehicle waiting")
    if b.seen is not None and b.seen != v.at: raise HTTPException(409, "The shop changed it. Look again, then decide")
    adv = db.get(A.Advertiser, v.org_id); why = " ".join(b.reason.split())
    if adv and adv.owner_id == a.id: raise HTTPException(403, "Another staff member must check your own shop")
    if b.ok and not checked(db, adv): raise HTTPException(409, "Check the business first")
    if not b.ok and len(why) < 5: raise HTTPException(422, "Say why, so the shop can correct it")
    v.state, v.reason, v.decided_at = ("ok", "", M.now_ms()) if b.ok else ("refused", why, M.now_ms())
    audit(db, a.handle, "shop.vehicle", f"{v.id} {v.name[:40]}: {'accepted' if b.ok else 'refused'}"); db.commit(); return own(v)
