"""Owner decision 5 (12 Dec): physical goods ordered from a shop in the chat can be delivered (features.shopShipping, OFF: 404).

Builds on the chat orders in biz_tools (KV "bizorder"); the order's own status (new → accepted → ready → done) is unchanged. Delivery
is a separate part of the order:
  PUT  /biz-orders/{oid}/address   buyer, while the order is new or accepted: name, phone, address ending with the 6-digit PIN
  POST /biz-orders/{oid}/shipped   shop, once the order is accepted or ready: courier and tracking number
  POST /biz-orders/{oid}/received  buyer, after it was shipped: says it arrived
  GET  /biz-orders/{oid}/delivery  either side
Seller KYC: a shop can mark an order shipped only after one of its business proofs (PAN, GSTIN, Udyam or business registration) was
accepted in Trust (trust.TrustDoc). Each step is a chat message. No courier is called and nothing is charged here."""
import re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .india_types import INAddress
from .security import current_user, audit
from .ratelimit import write_limit

router = APIRouter()
KYC_KINDS = ("pan", "gstin", "udyam", "business_reg")
DEFAULTS = {"kycRequired": True, "kycKinds": list(KYC_KINDS), "couriers": [], "addressChangeUntil": "accepted"}


def settings(db: Session) -> dict:
    r = db.get(M.KV, ("shop", "shipping")); return {**DEFAULTS, **((r.value if r else None) or {})}


def _on(db: Session, u: M.User):
    from .realtime import feature
    if feature(db, u, "shopShipping") is not True: raise HTTPException(404, "Not available")


def seller_kyc(db: Session, uid: str) -> bool:
    from .trust_models import TrustDoc
    st = settings(db)
    if not st["kycRequired"]: return True
    return bool(db.scalar(select(TrustDoc.id).where(TrustDoc.user_id == uid, TrustDoc.kind.in_(st["kycKinds"] or KYC_KINDS), TrustDoc.status == "accepted").limit(1)))


def _order(db: Session, u: M.User, oid: str):
    from .kvutil import kv_lock
    r0 = db.get(M.KV, ("bizorder", oid))
    if not r0 or u.id not in (r0.value["shop"], r0.value["buyer"]): raise HTTPException(404, "Order not found")
    if r0.value.get("kind") == "booking": raise HTTPException(409, "A booking has nothing to deliver")
    return kv_lock(db, "bizorder", oid)


def _say(db: Session, v: dict, u: M.User, text: str):
    from .routes_chat import add_message, publish_msg
    c = db.get(M.Conv, v["conv"])
    if c and u.id in c.members:
        m = add_message(db, c, u, "text", text[:500], meta={"auto": "delivery"}, ref={"order": {"id": v["id"], "status": v["status"], "delivery": (v.get("delivery") or {}).get("state")}})
        db.commit(); publish_msg(db, c, m)
    else: db.commit()


def view(v: dict, me: str) -> dict:
    d = dict(v.get("delivery") or {})
    if me != v["buyer"] and me != v["shop"]: return {}
    if me == v["shop"] and (d.get("state") == "received" or v.get("status") in ("done", "cancelled")): return {k: x for k, x in d.items() if k not in ("name", "phone", "address")}      # only while the order needs it
    return d


class AddressIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    phone: str = Field(pattern=r"^(\+91)?[6-9]\d{9}$")
    address: INAddress = Field(min_length=10)


@router.put("/biz-orders/{oid}/address")
def set_address(oid: str, b: AddressIn, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    _on(db, u); r = _order(db, u, oid); v = dict(r.value)
    if u.id != v["buyer"]: raise HTTPException(403, "Only the buyer adds the delivery address")
    if v["status"] not in (("new",) if settings(db)["addressChangeUntil"] == "new" else ("new", "accepted")) or (v.get("delivery") or {}).get("state") in ("shipped", "received"): raise HTTPException(409, "It's too late to change the address")
    v["delivery"] = {"state": "address", "name": b.name.strip(), "phone": b.phone, "address": b.address, "at": M.now_ms()}; r.value = v
    audit(db, u.handle, "shop.delivery.address", oid); db.commit(); return view(v, u.id)


class ShippedIn(BaseModel):
    courier: str = Field(min_length=2, max_length=60)
    tracking: str = Field(min_length=4, max_length=40)


@router.post("/biz-orders/{oid}/shipped")
def shipped(oid: str, b: ShippedIn, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    _on(db, u); r = _order(db, u, oid); v = dict(r.value)
    if u.id != v["shop"]: raise HTTPException(403, "Only the shop marks an order shipped")
    if not seller_kyc(db, u.id): raise HTTPException(403, "Verify your business first: add your PAN, GSTIN or Udyam in Trust")
    d = dict(v.get("delivery") or {})
    if d.get("state") != "address": raise HTTPException(409, "The buyer hasn't added a delivery address yet" if not d else "Already shipped")
    if v["status"] not in ("accepted", "ready"): raise HTTPException(409, f"This order is {v['status']}: accept it first")
    if not re.fullmatch(r"[A-Za-z0-9-]{4,40}", b.tracking.strip()): raise HTTPException(400, "Tracking numbers are letters, digits and dashes")
    cs = settings(db)["couriers"]
    if cs and b.courier.strip() not in cs: raise HTTPException(400, "Choose one of the couriers the admin allows: " + ", ".join(cs))
    d.update(state="shipped", courier=b.courier.strip(), tracking=b.tracking.strip(), shippedAt=M.now_ms()); v["delivery"] = d; r.value = v
    audit(db, u.handle, "shop.delivery.shipped", oid); _say(db, v, u, f"Shipped with {d['courier']} · tracking {d['tracking']}")
    return view(v, u.id)


@router.post("/biz-orders/{oid}/received")
def received(oid: str, u: M.User = Depends(write_limit("shop")), db: Session = Depends(get_db)):
    _on(db, u); r = _order(db, u, oid); v = dict(r.value)
    if u.id != v["buyer"]: raise HTTPException(403, "Only the buyer says it arrived")
    d = dict(v.get("delivery") or {})
    if d.get("state") != "shipped": raise HTTPException(409, "It hasn't been shipped yet")
    d.update(state="received", receivedAt=M.now_ms()); v["delivery"] = d; r.value = v
    audit(db, u.handle, "shop.delivery.received", oid); _say(db, v, u, "Received. Thank you!")
    return view(v, u.id)


@router.get("/biz-orders/{oid}/delivery")
def delivery(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    r = db.get(M.KV, ("bizorder", oid))
    if not r or u.id not in (r.value["shop"], r.value["buyer"]): raise HTTPException(404, "Order not found")
    return {**view(r.value, u.id), "sellerVerified": seller_kyc(db, r.value["shop"]), "couriers": settings(db)["couriers"]}


class SettingsIn(BaseModel):
    kycRequired: bool = True
    kycKinds: list[str] = Field(default_factory=lambda: list(KYC_KINDS), max_length=4)
    couriers: list[str] = Field(default_factory=list, max_length=30)
    addressChangeUntil: str = Field(default="accepted", pattern=r"^(new|accepted)$")


from .perms import perm  # noqa: E402
OPS = perm("config")


@router.get("/admin/shop-shipping/settings")
def get_settings(a: M.User = Depends(OPS), db: Session = Depends(get_db)): return {**settings(db), "kinds": list(KYC_KINDS)}


@router.put("/admin/shop-shipping/settings")
def put_settings(b: SettingsIn, a: M.User = Depends(OPS), db: Session = Depends(get_db)):
    """Owner decision 5: seller KYC rules and shipping options, the admin's."""
    if any(k not in KYC_KINDS for k in b.kycKinds): raise HTTPException(400, "Proofs: " + ", ".join(KYC_KINDS))
    if b.kycRequired and not b.kycKinds: raise HTTPException(400, "Pick at least one proof, or turn the check off")
    val = {**b.model_dump(), "couriers": [c.strip()[:60] for c in b.couriers if c.strip()]}
    r = db.get(M.KV, ("shop", "shipping"))
    if r: r.value = val
    else: db.add(M.KV(ns="shop", key="shipping", value=val))
    audit(db, a.handle, "shop.shipping.settings", str(val)[:300]); db.commit(); return {**settings(db), "kinds": list(KYC_KINDS)}
