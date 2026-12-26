"""Three small lists a growing business asks for (module 60, 17 Dec 2026). Each has its own switch, all OFF:
  bizSuppliers   who we buy from: name, person, phone, e-mail, GSTIN, what they bring
  bizPlaces      our places in ONE list, whatever they are: branch, warehouse, franchise, office; with what is kept there and what runs low
  bizEvents      an event of a business (an update of the kind "event", routes_business_buzz.py) gets a start, a place and "I am coming"
Suppliers and places are seen by the owner and the admins of that business only: never by customers, other businesses or in a public page. A business with a store that keeps suppliers
(shop_supply.py, shopSuppliers) has one list for both: then the store's stock people see it too.
A phone number and an e-mail address are kept encrypted. Nothing here orders, pays or moves the stock of the shop (shop_stock.py does that).
Of an event the business sees HOW MANY are coming, never who.

  GET /org/suppliers   PUT /org/suppliers {id?, ...}   DELETE /org/suppliers/{id}      the same for /org/places
  PUT /companies/{oid}/updates/{id}/coming {yes}
KV, no migration: bizsupply/<org>:<id>, bizplace/<org>:<id> = {owner, ...}; bizcoming/<update>:<person> = {at}."""
import re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import insert_once, kv_put
from .security import audit, current_user

for _k in ("bizSuppliers", "bizPlaces"): BASE["features"].setdefault(_k, False); META[_k] = ("business", "vibeloop10", "normal", ["loopvibBusiness"])
BASE["features"].setdefault("bizEvents", False); META["bizEvents"] = ("business", "vibeloop10", "normal", ["businessBuzz"])
router = APIRouter(tags=["business"])
SUP, PLACE, COMING, MOST = "bizsupply", "bizplace", "bizcoming", {"bizsupply": 200, "bizplace": 100}
GSTIN = re.compile(r"\d{2}[A-Z]{5}\d{4}[A-Z][A-Z0-9]Z[A-Z0-9]")
SECRET = ("phone", "email")


class Line(BaseModel): name: str = Field(min_length=1, max_length=60); qty: int = Field(ge=0, le=10_000_000); unit: str = Field(default="", max_length=12); low: int = Field(default=0, ge=0, le=10_000_000)

class SupplierIn(BaseModel):
    id: str | None = Field(default=None, pattern=r"^[a-z0-9_]{4,24}$"); name: str = Field(min_length=2, max_length=80); person: str = Field(default="", max_length=60)
    phone: str = Field(default="", max_length=20); email: str = Field(default="", max_length=120); gstin: str = Field(default="", max_length=15); brings: str = Field(default="", max_length=200); note: str = Field(default="", max_length=300)

class PlaceIn(BaseModel):
    id: str | None = Field(default=None, pattern=r"^[a-z0-9_]{4,24}$"); kind: Literal["branch", "warehouse", "franchise", "office"]; name: str = Field(min_length=2, max_length=80)
    address: str = Field(default="", max_length=200); pin: str = Field(default="", max_length=6); person: str = Field(default="", max_length=60); phone: str = Field(default="", max_length=20)
    open: bool = True; note: str = Field(default="", max_length=300); stock: list[Line] = Field(default_factory=list, max_length=200)

class ComingIn(BaseModel): yes: bool


def _org(db: Session, u: M.User, switch: str, write: bool = False):
    from .realtime import feature
    from .routes_org import _need, my_org
    if not feature(db, u, "loopvibBusiness") or not feature(db, u, switch): raise HTTPException(404, "Not available")
    adv, _, role = my_org(db, u, write=write); _need(role); return adv


def _out(r: M.KV) -> dict:
    from .crypto_store import decrypt
    v = {k: x for k, x in r.value.items() if k != "owner"}
    for k in SECRET:
        if v.get(k): v[k] = decrypt(v[k]) or ""
    if "stock" in v: v["low"] = [x["name"] for x in v["stock"] if x["low"] and x["qty"] <= x["low"]]
    return v


def _rows(db: Session, ns: str, oid: str) -> list[dict]:
    from .shop_supply import of_business      # the suppliers of a business with a store are in the store's list (27 Dec): one list for both
    return sorted([*(_out(r) for r in db.scalars(select(M.KV).where(M.KV.ns == ns, M.KV.key.startswith(oid + ":", autoescape=True)))), *(of_business(db, oid) if ns == SUP else [])], key=lambda v: (v["name"].lower(), v["id"]))


def _phone(s: str) -> str:
    d = re.sub(r"[\s()-]", "", s)
    if d and not re.fullmatch(r"(\+91|0)?[1-9]\d{9}", d): raise HTTPException(422, "Enter a phone number in India with 10 digits")
    return d


def _save(db: Session, u: M.User, ns: str, adv, b: BaseModel) -> dict:
    from .crypto_store import encrypt
    v = {k: " ".join(x.split()) if isinstance(x, str) else x for k, x in b.model_dump().items()}; v["phone"] = _phone(v["phone"])
    if len(v["name"]) < 2: raise HTTPException(422, "Give it a name")
    if v.get("email") and not re.fullmatch(r"[^@\s]{1,64}@[^@\s.]+(\.[^@\s.]+)+", v["email"]): raise HTTPException(422, "This e-mail address isn't complete")
    if v.get("gstin"):
        v["gstin"] = v["gstin"].upper()
        if not GSTIN.fullmatch(v["gstin"]): raise HTTPException(422, "A GSTIN has 15 letters and digits, for example 33ABCDE1234F1Z5")
    if v.get("pin") and not re.fullmatch(r"[1-9]\d{5}", v["pin"]): raise HTTPException(422, "A PIN code has 6 digits")
    if "stock" in v and len({x["name"].lower() for x in v["stock"]}) < len(v["stock"]): raise HTTPException(422, "Two lines have the same name. Put them together")
    if ns == SUP and (v["id"] or len(_rows(db, ns, adv.id)) < MOST[ns]):
        from .shop_supply import save_business
        if i := save_business(db, adv.id, v): audit(db, u.handle, f"org.{ns}", f"{adv.id} {i}"); db.commit(); return {"id": i, "items": _rows(db, ns, adv.id)}
    if v["id"]:
        if not db.get(M.KV, (ns, f"{adv.id}:{v['id']}")): raise HTTPException(404, "Not in your list any more")
    else:
        if (db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == ns, M.KV.key.startswith(adv.id + ":", autoescape=True))) or 0) >= MOST[ns]: raise HTTPException(409, f"The list holds {MOST[ns]} entries")
        v["id"] = M.nid("bx").lower().replace("-", "_")[:24]
    for k in SECRET:
        if v.get(k): v[k] = encrypt(v[k])
    kv_put(db, ns, f"{adv.id}:{v['id']}", {**v, "owner": adv.owner_id}); audit(db, u.handle, f"org.{ns}", f"{adv.id} {v['id']}"); db.commit()
    return {"id": v["id"], "items": _rows(db, ns, adv.id)}


def _delete(db: Session, u: M.User, ns: str, adv, iid: str) -> dict:
    r = db.get(M.KV, (ns, f"{adv.id}:{iid}"))
    from .shop_supply import drop_business
    if r or (ns == SUP and drop_business(db, adv.id, iid)):
        if r: db.delete(r)
        audit(db, u.handle, f"org.{ns}_deleted", f"{adv.id} {iid}"); db.commit()
    return {"items": _rows(db, ns, adv.id)}


@router.get("/org/suppliers")
def suppliers(u: M.User = Depends(current_user), db: Session = Depends(get_db)): return {"items": _rows(db, SUP, _org(db, u, "bizSuppliers").id)}
@router.put("/org/suppliers")
def put_supplier(b: SupplierIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _save(db, u, SUP, _org(db, u, "bizSuppliers", True), b)
@router.delete("/org/suppliers/{iid}")
def del_supplier(iid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _delete(db, u, SUP, _org(db, u, "bizSuppliers", True), iid)
@router.get("/org/places")
def places(u: M.User = Depends(current_user), db: Session = Depends(get_db)): return {"items": _rows(db, PLACE, _org(db, u, "bizPlaces").id)}
@router.put("/org/places")
def put_place(b: PlaceIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _save(db, u, PLACE, _org(db, u, "bizPlaces", True), b)
@router.delete("/org/places/{iid}")
def del_place(iid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _delete(db, u, PLACE, _org(db, u, "bizPlaces", True), iid)


# ---------------- events (the update itself is made, shown, reported and removed in routes_business_buzz.py)
def event_parts(db: Session, u: M.User, kind: str, start: int | None, place: str | None, until: int | None) -> dict:
    """What a new update of the kind "event" keeps besides its words. Switched off: nothing, as before."""
    from .realtime import feature
    if kind != "event" or not (start or place) or not feature(db, u, "bizEvents"): return {}
    if not start or not M.now_ms() < start <= (until or 0): raise HTTPException(400, "The start is from now on and before the last day")
    from .job_board import _clean
    _clean(place); return {"startAt": start, "place": " ".join((place or "").split()) or None}


def add_coming(db: Session, u: M.User | None, items: list[dict], rows: list[dict]) -> list[dict]:
    """Start, place, how many are coming and whether I am: two queries for the whole list."""
    from .realtime import feature
    ids = [v["id"] for v in rows if v.get("startAt")]
    if not ids or u is None or not feature(db, u, "bizEvents"): return items
    part = func.split_part(M.KV.key, ":", 1)
    n = dict(db.execute(select(part, func.count()).where(M.KV.ns == COMING, part.in_(ids)).group_by(part)).all())
    me = set(db.scalars(select(part).where(M.KV.ns == COMING, M.KV.key.in_([f"{i}:{u.id}" for i in ids]))))
    by = {v["id"]: v for v in rows}
    return [{**x, "startAt": v["startAt"], "place": v.get("place"), "coming": n.get(x["id"], 0), "iAmComing": x["id"] in me} if (v := by.get(x["id"])) and v.get("startAt") else x for x in items]


@router.put("/companies/{oid}/updates/{bid}/coming")
def coming(oid: str, bid: str, b: ComingIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import business_site as B, routes_business_buzz as Z
    from .realtime import feature
    from .routes_trust import assert_not_restricted
    Z._on(db, u)
    if not feature(db, u, "bizEvents"): raise HTTPException(404, "Not available")
    B.one(db, u, oid); r = db.get(M.KV, (Z.NS, f"{oid}:{bid}")); v = (r.value if r else None) or {}
    if not v.get("startAt") or not Z._live(v): raise HTTPException(404, "This event is over")
    if b.yes: assert_not_restricted(u); insert_once(db, M.KV, ns=COMING, key=f"{bid}:{u.id}", value={"at": M.now_ms()})
    else: db.execute(delete(M.KV).where(M.KV.ns == COMING, M.KV.key == f"{bid}:{u.id}").execution_options(synchronize_session=False))
    db.commit(); return add_coming(db, u, [{"id": bid}], [v])[0]


def forget_gone(db: Session) -> int:
    """Hourly: the answers to events that are gone (deleted, removed, older than 90 days)."""
    from .routes_business_buzz import NS
    part = func.split_part(M.KV.key, ":", 1); have = select(func.split_part(M.KV.key, ":", 2)).where(M.KV.ns == NS).scalar_subquery()
    n = db.execute(delete(M.KV).where(M.KV.ns == COMING, part.not_in(have)).execution_options(synchronize_session=False)).rowcount; db.commit(); return n
