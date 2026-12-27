"""Parcels of people and stores (owner 16 Dec; features.shop + shopParcels, OFF; closed in a place until the admin opens it).

  POST /shop/parcels/ways         the ways that reach the other place: own person of the store, LoopVib driver, courier companies and post. Nothing is kept
  POST /shop/parcels              book one. The same key again gives the same parcel
  GET  /shop/parcels, /{id}       only who sends it
  POST /shop/parcels/{id}/cancel  until it is picked up
  POST /shop/parcels/{id}/sent    handed over at a counter: the number on the slip
  POST /shop/parcels/{id}/got     it arrived (courier and post; a driver's parcel follows the code at the door)

A price is only said when the admin set one (a delivery fee for Quick, best with the group "parcels"). A courier's price is theirs: we link to it and say nothing. Without a price a LoopVib driver can't be booked.
The price is paid in cash at pick up; the driver hands it over to LoopVib and gets the pay the admin set. Coming back costs nothing more. Both addresses are sealed, shown only to the driver who has the job, and deleted some days after the end."""
import re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, shop_admin as SA, shop_base as B, shop_drivers as D, shop_money as SM
from .db import get_db
from .geo_india import GeoPin
from .kvutil import kv_lock
from .models_shop_drivers import ShopDriver, ShopJob
from .ratelimit import write_limit
from .security import current_user

router = APIRouter(tags=["shop-parcels"]); NS = "shopparcel"; WRITE = write_limit("shop")
B.NUMBERS.update({"parcelTwoKg": (10, 1, 50, "Parcels: most kilograms on a two-wheeler"), "parcelThreeKg": (50, 1, 500, "Parcels: most kilograms on a three-wheeler"), "parcelPostKg": (30, 1, 100, "Parcels: most kilograms by courier or post"), "parcelKm": (15, 1, 100, "Parcels: how far a LoopVib driver brings one, in km"),
                  "parcelFourKg": (750, 50, 2000, "Parcels XL: most kilograms in a small goods van"), "parcelTruckKg": (2000, 100, 10000, "Parcels XL: most kilograms in a mini truck"), "parcelOpen": (5, 1, 50, "Parcels: how many one person has on the way at once")})
SIZES = ("letter", "small", "medium", "large"); END = ("got", "back", "cancelled")
EXTRA: list = []      # f(db, u, g, size) -> paise added to a driver's price (shop_parcel_more: the admin's price per size)
CHECK: list = []      # f(db, u, g, book) before a parcel is booked: raises (shop_parcel_more: forbidden things, declared value)
SHOW: list = []       # f(db, value) -> dict merged into the sender's view
DESK_MORE: list = []  # f(db, admin, rid, action, reason, values) -> dict | None: more desk actions (shop_parcel_more: claims)
BOOKED: list = []     # f(db, u, g, book, value) -> dict merged into the parcel (shop_parcel_more: the pick-up code)

class Place(BaseModel): name: str = Field("", max_length=60); phone: str = Field("", pattern=r"^(\+?[0-9 ]{10,15})?$"); address: str = Field("", max_length=240); pin: str = Field(pattern=r"^[1-9]\d{5}$")
class Ask(BaseModel):
    frm: Place = Field(alias="from"); to: Place; size: Literal["letter", "small", "medium", "large"]; grams: int = Field(ge=1, le=10_000_000); fragile: bool = False; what: str = Field("", max_length=80); storeId: str | None = Field(None, max_length=40)
class Book(Ask):
    key: str = Field(pattern=r"^[a-z0-9]{12,32}$"); way: str = Field(min_length=1, max_length=60); pricePaise: int | None = Field(None, ge=0); valuePaise: int | None = Field(None, ge=0, le=10_000_000); pickUp: bool = False; counter: str = Field("", max_length=160); counterPin: str = Field("", pattern=r"^([1-9]\d{5})?$"); allowed: bool = False


# ---------------------------------------------------------------- the ways
def _pin(db: Session, pin: str) -> GeoPin:
    if g := db.get(GeoPin, pin): return g
    raise HTTPException(422, f"We don't know the PIN code {pin}")
def _open(db: Session, u: M.User, part: str, g: GeoPin) -> bool: return SA.on(db, u, part, state=g.state_code, district=g.district_id)
def _need(db: Session, u: M.User, g: GeoPin) -> None:
    if not _open(db, u, "shopParcels", g): raise HTTPException(404, "Parcels are not open here yet")
def _n(db: Session, name: str, g: GeoPin) -> int: return B.rule(db, name, place={"state": g.state_code, "district": g.district_id})

def _price(db: Session, u: M.User, g: GeoPin, metres: int, grams: int, size: str = "small") -> tuple[int | None, int]:
    """(what the sender pays, the GST inside)."""
    from .shop_pay import zone_at
    x = SM.line(B.fee_rules(db), "delivery", {"person": u.id, "state": g.state_code, "city": g.district_id, "pin": g.pin, "service": "quick", "category": "parcels", **zone_at(db, g.lat, g.lng)}, M.now_ms(), metres=metres, grams=grams)
    return (None, 0) if not x or x.get("notSet") else (x["gross"] + sum(f(db, u, g, size) for f in EXTRA), x["tax"])
def _vehicle(grams: int, size: str, two: int) -> str | None: return "three" if size == "large" or grams > two * 1000 else None
def _by_driver(db: Session, u: M.User, a: GeoPin, b: GeoPin, q: Ask, kind: str = "driver") -> dict:
    """One LoopVib driver (or a store's own person) from a to b. why = what stops it now."""
    km = B.km(a.lat, a.lng, b.lat, b.lng); own = kind == "own"; v = _vehicle(q.grams, q.size, _n(db, "parcelTwoKg", a)); heavy = _n(db, "parcelThreeKg", a)
    if q.grams > heavy * 1000 and _open(db, u, "parcelXL", a):      # micro to XL (owner 19 Dec): a van, then a mini truck, each up to the admin's kilograms
        v, heavy = ("four", _n(db, "parcelFourKg", a)) if q.grams <= _n(db, "parcelFourKg", a) * 1000 else ("truck", _n(db, "parcelTruckKg", a))
    most = _n(db, "parcelKm", a); price, tax = (0, 0) if own else _price(db, u, a, round((km or 0) * 1000), q.grams, q.size)
    free = D.free_drivers(db, a.lat, a.lng, a.pin, "parcels", q.storeId, own, v) if km is not None and km <= most and _open(db, u, "shopDrivers", a) else []; free = [x for x in free if x != u.id]
    why = "We can't measure the way" if km is None else "Too far for a driver" if km > most else f"Up to {heavy} kg" if q.grams > heavy * 1000 else "No price yet" if price is None else "Nobody is free now" if not free else None
    return {"id": kind, "name": "Own person" if own else "LoopVib driver", "free": len(free), "km": km, "days": None, "pricePaise": price, "page": None, "ready": why is None, "why": why, "vehicle": v, "tax": tax}

def ways(db: Session, u: M.User, q: Ask) -> list[dict]:
    from .shop_couriers import couriers
    a, b = _pin(db, q.frm.pin), _pin(db, q.to.pin); _need(db, u, a); out = []
    if q.storeId: B.store_of(db, u, q.storeId, "orders")
    if q.storeId and db.scalar(select(ShopDriver.user_id).where(ShopDriver.store_id == q.storeId, ShopDriver.state == "open").limit(1)): out.append(_by_driver(db, u, a, b, q, "own"))
    out.append(_by_driver(db, u, a, b, q)); heavy = q.grams > _n(db, "parcelPostKg", a) * 1000; same = a.state_code == b.state_code
    for c in couriers(db, a.state_code, a.district_id, q.storeId): out.append({"id": c["id"], "name": c["name"], "free": None, "km": None, "days": c["daysState"] if same else c["daysIndia"], "pricePaise": None, "page": None, "ready": not heavy, "why": f"Up to {_n(db, 'parcelPostKg', a)} kg" if heavy else None, "vehicle": None})
    return out
def best(l: list[dict]) -> str | None:
    """Today before another day, then the lowest price we know, then the fewest days. A price we don't know is never called cheap."""
    ok = [w for w in l if w["ready"]]; now = [w for w in ok if w["pricePaise"] is not None]; later = [w for w in ok if w["days"]]
    return min(now, key=lambda w: w["pricePaise"])["id"] if now else min(later, key=lambda w: (w["days"][1], w["days"][0]))["id"] if later else None

@router.post("/shop/parcels/ways")
def see(q: Ask, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    l = ways(db, u, q); a = _pin(db, q.frm.pin)
    return {"ways": [{k: v for k, v in w.items() if k not in ("vehicle", "tax")} for w in l], "best": best(l), "toCounter": _carry(db, u, a, a, q)}
def _carry(db: Session, u: M.User, a: GeoPin, c: GeoPin, q: Ask) -> dict:
    """A LoopVib driver takes it to their counter."""
    w = _by_driver(db, u, a, c, q); return {k: w[k] for k in ("ready", "why", "pricePaise")}


# ---------------------------------------------------------------- one parcel
def _mine(db: Session, u: M.User, pid: str, lock: bool = False) -> M.KV:
    k = f"{u.id}:{pid}"; r = db.get(M.KV, (NS, k))
    if not r: raise HTTPException(404, "Not found")
    return kv_lock(db, NS, k) if lock else r
def job_of(db: Session, pid: str) -> ShopJob | None: return db.scalar(select(ShopJob).where(ShopJob.order_ref == pid))
def view(db: Session, r: M.KV) -> dict:
    v = r.value; pid = r.key.split(":", 1)[1]; b = B.unseal(v["body"]) if v.get("body") else {}; j = job_of(db, pid)
    return {"id": pid, "at": v["at"], "state": v["state"], "way": v["way"], "name": v["name"], "courier": v["courier"], "size": v["size"], "grams": v["grams"], "fragile": v["fragile"], "what": b.get("what", ""), "from": b.get("from"), "to": b.get("to"), "counter": b.get("counter") or None,
            "pricePaise": v["price"], "number": b.get("number"), "page": b.get("page"), "sentAt": v.get("sentAt"), "days": v.get("days"), "steps": [{"to": s["to"], "at": s["at"]} for s in v["steps"]], "job": {"state": j.state} if j else None,
            "canCancel": v["state"] == "booked" and (not j or j.state in ("open", "taken")), "canSend": v["courier"] and v["state"] in ("booked", "counter", "sent"), "canGot": v["courier"] and v["state"] == "sent", "canAgain": v["state"] in END and bool(b), **{k: x for f in SHOW for k, x in f(db, v).items()}}
def _to(v: dict, to: str) -> dict: return {**v, "state": to, "steps": [*v["steps"], {"to": to, "at": M.now_ms()}], **({"overAt": M.now_ms()} if to in END else {})}

@router.post("/shop/parcels")
def book(b: Book, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    pid = f"pc{b.key}"; r = kv_lock(db, NS, f"{u.id}:{pid}")
    if r.value.get("state"): return view(db, r)      # the same tap again
    if not b.allowed: raise HTTPException(422, "Say first that nothing forbidden is inside")
    for p, who in ((b.frm, "From"), (b.to, "To")):
        if len(p.name.strip()) < 2 or len(p.address.strip()) < 5 or len(re.sub(r"\D", "", p.phone)) < 10: raise HTTPException(422, f"{who}: name, phone and address")
    if not b.what.strip(): raise HTTPException(422, "Write what is inside")
    a = _pin(db, b.frm.pin)
    for f in CHECK: f(db, u, a, b)
    db.execute(select(M.User.id).where(M.User.id == u.id).with_for_update())      # two bookings at once count together
    run = sum(1 for v in db.scalars(select(M.KV.value).where(M.KV.ns == NS, M.KV.key.startswith(u.id + ":", autoescape=True))) if v.get("state") and v["state"] not in END)
    if run >= _n(db, "parcelOpen", a): raise HTTPException(409, f"You have {run} on the way. Wait until one has arrived")
    w = next((x for x in ways(db, u, b) if x["id"] == b.way), None); courier = b.way not in ("own", "driver"); price = None; job = None; tax = 0
    if not w: raise HTTPException(409, "This way isn't open now. Look at the ways again")
    if not w["ready"]: raise HTTPException(409, w["why"])
    if not courier or b.pickUp:
        c = a
        if courier:
            if len(b.counter.strip()) < 5 or not b.counterPin: raise HTTPException(422, "Write the address and PIN code of their counter")
            c = _pin(db, b.counterPin); w2 = _by_driver(db, u, a, c, b)
            if not w2["ready"]: raise HTTPException(409, w2["why"])
        else: w2 = w; c = _pin(db, b.to.pin)
        price, tax = w2["pricePaise"], w2["tax"]
        if price != b.pricePaise: raise HTTPException(409, "The price has changed. Look at the ways again")
        from .shop_pay import driver_pay, zone_at
        pay = None if b.way == "own" else driver_pay(db, where={"state": a.state_code, "city": a.district_id, "pin": a.pin, "category": "parcels", "service": "quick", **zone_at(db, a.lat, a.lng)}, km=w2["km"], grams=b.grams, goods=price or 0)
        job = dict(order_ref=pid, pay_paise=pay, work="parcels", from_name=f"Parcel, {a.office}", from_addr="", from_pin=a.pin, from_at=(a.lat, a.lng), to_area=f"{c.office} {c.pin}", to_at=(c.lat, c.lng), store_id=b.storeId if b.way == "own" else None, own_only=b.way == "own", vehicle=w2["vehicle"], sender_id=u.id, buyer_id=u.id, cash_paise=price or 0,
                   to={"name": w["name"] if courier else b.to.name.strip(), "address": b.counter.strip() if courier else f"{b.to.address.strip()}, {b.to.pin}, {b.to.phone}", "from": f"{b.frm.name.strip()}, {b.frm.address.strip()}, {b.frm.pin}, {b.frm.phone}", "wishes": {"call": True}, "counter": courier, "note": ", ".join(x for x in (b.what.strip(), f"{b.grams / 1000:g} kg", "can break" if b.fragile else "") if x)})
    body = {"from": b.frm.model_dump(), "to": b.to.model_dump(), "what": b.what.strip(), "counter": b.counter.strip() if courier else "", "storeId": b.storeId}; now = M.now_ms()
    r.value = {"state": "booked", "at": now, "way": b.way, "name": w["name"], "courier": courier, "size": b.size, "grams": b.grams, "fragile": b.fragile, "price": price, "tax": tax, "days": w["days"], "place": [a.state_code, a.district_id], "steps": [{"to": "booked", "at": now}], "body": B.seal(body)}
    for f in BOOKED: r.value = {**r.value, **f(db, u, a, b, r.value)}
    db.flush()
    if job: D.make_job(db, **job)
    out = view(db, r); db.commit(); return out

@router.get("/shop/parcels")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Old ones stay readable when the part is closed; a new one needs it open."""
    from .realtime import feature
    rows = [r for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(u.id + ":", autoescape=True))) if r.value.get("state")]
    ok = feature(db, u, "shop") is True and feature(db, u, "shopParcels") is True
    if not ok and not rows: raise HTTPException(404, "Not found")
    rows.sort(key=lambda r: -r.value["at"]); return {"items": [view(db, r) for r in rows[:50]], "canBook": ok}
@router.get("/shop/parcels/{pid}")
def one(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return view(db, _mine(db, u, pid))

@router.post("/shop/parcels/{pid}/cancel")
def cancel(pid: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    r = _mine(db, u, pid); j = db.scalar(select(ShopJob).where(ShopJob.order_ref == pid).with_for_update().execution_options(populate_existing=True)); r = kv_lock(db, NS, r.key)
    if r.value["state"] == "cancelled": return view(db, r)
    if r.value["state"] != "booked" or j and j.state not in ("open", "taken", "cancelled"): raise HTTPException(409, "It is on the way already")
    if j and j.state != "cancelled": D.cancel_job(db, pid)
    if r.value["state"] != "cancelled": r.value = _to(r.value, "cancelled")
    db.flush(); out = view(db, r); db.commit(); return out

class Slip(BaseModel): number: str = Field(min_length=4, max_length=40)
@router.post("/shop/parcels/{pid}/sent")
def sent(pid: str, b: Slip, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    from .shop_couriers import couriers, number_ok, page_of
    r = _mine(db, u, pid, True); v = r.value; n = re.sub(r"\s", "", b.number).upper()
    if not v["courier"] or v["state"] not in ("booked", "counter", "sent"): raise HTTPException(409, "This can't be done now")
    j = job_of(db, pid)
    if j and j.state in ("open", "picked", "at_door", "going_back", "taken"): raise HTTPException(409, "The driver still has the job")
    c = next((x for x in couriers(db, *v["place"], B.unseal(v["body"]).get("storeId")) if x["id"] == v["way"]), None)
    if c and not number_ok(c, n): raise HTTPException(422, f"That doesn't look like a number of {v['name']}. Look at the slip again")
    body = {**B.unseal(v["body"]), "number": n, "page": page_of(c, n) if c else None}; r.value = {**(v if v["state"] == "sent" else {**_to(v, "sent"), "sentAt": M.now_ms()}), "body": B.seal(body)}; db.flush(); out = view(db, r); db.commit(); return out
@router.post("/shop/parcels/{pid}/got")
def got(pid: str, u: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    r = _mine(db, u, pid, True)
    if r.value["state"] != "got":
        if not r.value["courier"] or r.value["state"] != "sent": raise HTTPException(409, "This can't be done now")
        r.value = _to(r.value, "got"); db.flush()
    out = view(db, r); db.commit(); return out

def on_step(db: Session, j: ShopJob, old: str) -> None:
    """The parcel follows its driver, in the same transaction."""
    if j.work != "parcels" or not j.buyer_id or not db.get(M.KV, (NS, f"{j.buyer_id}:{j.order_ref}")): return
    r = kv_lock(db, NS, f"{j.buyer_id}:{j.order_ref}"); v = r.value; to = {"picked": "way", "delivered": "counter" if v["courier"] else "got", "came_back": "back", "cancelled": "cancelled", "taken": "booked", "open": "booked"}.get(j.state)
    if j.state == "picked" and j.cash_paise:      # the driver has our money now: it is written down here, once, and goes when the cash comes in
        from .shop_pay import post
        t = v.get("tax") or 0; post(db, "shop_parcel", [("receivable", None, j.cash_paise), ("revenue_commission", None, t - j.cash_paise), ("tax_payable", None, -t)], f"shopparcel:{j.order_ref}", j.order_ref)
    if to and to != v["state"] and v["state"] not in END: r.value = _to(v, to); db.flush()
if on_step not in D.ON_STEP: D.ON_STEP.append(on_step)

def sweep(db: Session) -> int:
    """Names, phones and addresses go some days after the end (the admin's addressDays, as for every job). What, when and the price stay."""
    n = 0; old = M.now_ms() - D.cfg(db)["addressDays"] * D.DAY
    for k in [r.key for r in db.scalars(select(M.KV).where(M.KV.ns == NS)) if r.value.get("body") and r.value.get("overAt", old + 1) <= old]: r = kv_lock(db, NS, k); r.value = {**r.value, "body": None}; n += 1
    db.commit(); return n


# ---------------------------------------------------------------- the desk: never a name, phone or door
STATES = {"booked": "Booked", "way": "On the way", "counter": "At the counter", "sent": "Sent", "got": "Arrived", "back": "Came back", "cancelled": "Cancelled"}
def _rows(db: Session) -> list[M.KV]: return [r for r in db.scalars(select(M.KV).where(M.KV.ns == NS)) if r.value.get("state")]
@SA.desk("parcels", "Parcels", area="shop_drivers", group="Delivery people", part="shopParcels", busy=lambda db: any(r.value["state"] not in END for r in _rows(db)))
def desk(db: Session, a: M.User, q: SA.Ask) -> dict:
    over = q.tab == "over"; off = int(q.after) if q.after.isdigit() else 0; s = q.q.strip().lower()
    rows = [r for r in _rows(db) if (r.value["state"] in END) == over and q.where.covers(*r.value["place"]) and (not q.state or r.value["place"][0] == q.state) and (not q.district or r.value["place"][1] == q.district) and (not s or s in r.key.split(":", 1)[1].lower() or s in r.value["name"].lower())]
    rows.sort(key=lambda r: -r.value["at"]); names = {p: (SA._names(db, p) or {}).get("name", p) for p in {r.value["place"][1] for r in rows[off:off + q.limit]}}
    return {"tabs": [{"key": "on", "name": "On the way"}, {"key": "over", "name": "Over"}], "head": ["Number", "State", "By", "From", "Weight", "Price", "Booked"],
            "rows": [{"id": r.key, "cells": [r.key[-8:].upper(), STATES[(v := r.value)["state"]], v["name"], names[v["place"][1]], f"{v['grams'] / 1000:g} kg", {"paise": v["price"]} if v["price"] is not None else "Their price", {"at": v["at"]}]} for r in rows[off:off + q.limit]], "next": str(off + q.limit) if len(rows) > off + q.limit else None}
@SA.one("parcels")
def desk_one(db: Session, a: M.User, rid: str) -> dict | None:
    r = db.get(M.KV, (NS, rid)); v = r.value if r else None
    if not v or not v.get("state"): return None
    j = job_of(db, rid.split(":", 1)[1]); stop = v["state"] == "booked" and (not j or j.state in ("open", "taken"))
    return {"title": f"Parcel {rid[-8:].upper()}", "tags": [STATES[v["state"]]], "place": {"state": v["place"][0], "district": v["place"][1]}, "facts": [["By", "", v["name"]], ["Size", "can break" if v["fragile"] else "", f"{v['size'].capitalize()}, {v['grams'] / 1000:g} kg"], ["Driver", "", {"open": "Nobody yet"}.get(j.state, j.state.replace("_", " ").capitalize()) if j else "None"]],
            "table": {"head": ["Step", "When"], "rows": [{"id": str(i), "cells": [STATES[s["to"]], {"at": s["at"]}]} for i, s in enumerate(v["steps"])]}, "actions": ([{"key": "cancel", "name": "Cancel it"}] if stop else []) + ([{"key": "claim_yes", "name": f"Claim: yes ({v['claim']['what']})", "values": [{"key": "paise", "name": "Amount in paise", "most": v["claim"].get("upToPaise") or 0}]}, {"key": "claim_no", "name": "Claim: no"}] if (v.get("claim") or {}).get("state") == "open" else [])}
@SA.act("parcels")
def desk_do(db: Session, a: M.User, rid: str, action: str, reason: str, values: dict) -> dict:
    for f in DESK_MORE:
        if (x := f(db, a, rid, action, reason, values)) is not None: return x
    uid, pid = rid.split(":", 1); j = db.scalar(select(ShopJob).where(ShopJob.order_ref == pid).with_for_update().execution_options(populate_existing=True)); r = kv_lock(db, NS, rid)
    if action != "cancel" or r.value.get("state") != "booked" or j and j.state not in ("open", "taken"): raise HTTPException(409, "Not possible now")
    if j: D.cancel_job(db, pid)
    if r.value["state"] != "cancelled": r.value = _to(r.value, "cancelled")
    B.tell(db, uid, "Your parcel was cancelled", reason[:200], "ShopParcel", pid); return {"said": "Cancelled"}
