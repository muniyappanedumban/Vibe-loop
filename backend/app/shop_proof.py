"""Photos of an order, from packing to the door (owner's yes, 16 Dec: shop page "Proof"). Extends the chat orders of biz_tools. features.orderProof, OFF.
  GET  /biz-orders/{oid}/proof           the buyer and the shop of that order: every step with its time and photos
  POST /biz-orders/{oid}/proof           the shop: before | packed (and pickup | delivered when it brings the order itself). "packed" also tells the buyer in their chat
  POST /biz-orders/{oid}/proof/answer    the buyer: is this right? Until the order is done
  POST /shop-jobs/{jid}/photo            a delivery person, for an order of the shop: the packet when taking it, or at the door. Wanted, never forced
A photo is the sender's own, taken for this order (uploaded after it was placed) and never one that is public. Only the two of them open it.
orderProofMust (OFF): an order can't be marked ready before it has its "packed" photos. A driver's part adds its steps through add_step()."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["business-chat"])
BASE["features"].setdefault("orderProof", False); META["orderProof"] = ("chat", "vibeloop7", "normal", [])      # chat orders and orders of the shop, each behind its own switch
BASE["features"].setdefault("orderProofMust", False); META["orderProofMust"] = ("chat", "vibeloop7", "normal", ["orderProof"])
STAGES = ("before", "packed", "pickup", "delivered")
CHECKS = {"before": ("product", "number", "undamaged"), "packed": ("inside", "sealed", "label")}      # each is ticked by the person, none is assumed
MOST_STEPS = 12      # photos taken again are added, never written over


def _open(db: Session, u: M.User, oid: str, lock: bool = False):
    from .kvutil import kv_lock
    from .leaving import gone_for
    from .realtime import feature
    from .v2common import blocked_between
    r = db.get(M.KV, ("bizorder", oid)) if feature(db, u, "orderProof") else None
    if not r or u.id not in (r.value["shop"], r.value["buyer"]) or r.value.get("kind", "order") != "order": raise HTTPException(404, "Order not found")
    if lock:
        r = kv_lock(db, "bizorder", oid); other = db.get(M.User, r.value["buyer"] if u.id == r.value["shop"] else r.value["shop"] or "")
        if other is None or blocked_between(db, u.id, other.id) or gone_for(u, other): raise HTTPException(404, "Order not found")
    return r


def _photos(db: Session, u: M.User, v: dict, urls: list[str]) -> list[str]:
    from .routes_media import NAME_RE
    out = []
    for x in dict.fromkeys(urls):
        n = NAME_RE.match(x[7:]) if x.startswith("/media/") else None; f = db.get(M.MediaFile, n[1]) if n else None
        if not f or f.owner_id != u.id or f.kind != "image" or f.view_once: raise HTTPException(400, "Add a photo of your own")
        if f.public or f.at < v["at"]: raise HTTPException(409, "Take a new photo for this order")
        if f.scan_status == "blocked": raise HTTPException(400, "This photo can't be used")
        out.append(x)
    used = set(v.get("attachments") or [])
    if used & set(out): raise HTTPException(409, "Take a new photo for this step")
    return out


def packed(v: dict) -> bool: return any(s["stage"] == "packed" for s in v.get("proof") or [])


def add_step(db: Session, r: M.KV, u: M.User, stage: str, photos: list[str], checks: list[str] = ()) -> dict:
    """One step with its photos, on the locked order row. The caller says who may, and commits."""
    v = dict(r.value); steps = v.get("proof") or []
    if len(steps) >= MOST_STEPS: raise HTTPException(409, "This order has all the photos it can hold")
    pics = _photos(db, u, v, photos); v["proof"] = [*steps, {"stage": stage, "at": M.now_ms(), "by": u.id, "photos": pics, "checks": list(checks)}]
    v["attachments"] = [*(v.get("attachments") or []), *pics]      # media_publish looks here: these files never go public
    if stage == "packed": v.pop("proofAnswer", None)      # packed again: the buyer is asked again
    r.value = v; return v


def view(db: Session, v: dict, me: str) -> dict:
    from .routes_media import signed_attachment
    def pic(x):
        f = db.get(M.MediaFile, x[7:].split(".")[0]); return signed_attachment({"url": x})["url"] if f and (f.scan_status == "clean" or (f.owner_id == me and f.scan_status != "blocked")) else None
    shop = me == v["shop"]; done = v["status"] in ("done", "cancelled"); steps = v.get("proof") or []; have = {s["stage"] for s in steps}
    nxt = [s for s in STAGES if s == "before" or (s == "packed" and "before" in have) or (s in ("pickup", "delivered") and "packed" in have)] if shop and v["status"] in ("accepted", "ready") and len(steps) < MOST_STEPS else []
    return {"orderId": v["id"], "role": "shop" if shop else "buyer", "status": v["status"], "steps": [{"stage": s["stage"], "at": s["at"], "checks": s["checks"], "photos": [pic(x) for x in s["photos"]]} for s in steps],
            "answer": v.get("proofAnswer"), "canAdd": nxt, "checks": {k: list(c) for k, c in CHECKS.items()}, "canAnswer": not shop and "packed" in have and not done}


@router.get("/biz-orders/{oid}/proof")
def get_proof(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return view(db, _open(db, u, oid).value, u.id)


def _say(db: Session, v: dict, u: M.User, text: str):
    from .routes_chat import add_message, publish_msg
    c = db.get(M.Conv, v["conv"]) if v.get("conv") else None
    m = add_message(db, c, u, "text", text, meta={"auto": "order"}, ref={"order": {"id": v["id"], "status": v["status"], "total": v["total"], "currency": "INR", "proof": True}}) if c and u.id in c.members else None
    db.commit()
    if m: publish_msg(db, c, m)


class StepIn(BaseModel):
    stage: Literal["before", "packed", "pickup", "delivered"]
    photos: list[str] = Field(min_length=1, max_length=4)
    checks: list[str] = Field(default=[], max_length=5)


@router.post("/biz-orders/{oid}/proof")
def put_step(oid: str, b: StepIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    r = _open(db, u, oid, lock=True); v = r.value
    if u.id != v["shop"]: raise HTTPException(403, "Only the shop adds these photos")
    if v["status"] not in ("accepted", "ready"): raise HTTPException(409, "Accept the order first" if v["status"] == "new" else f"This order is {v['status']}")
    if b.stage not in view(db, v, u.id)["canAdd"]: raise HTTPException(409, "Check and photograph the order before packing first" if b.stage == "packed" else "Pack the order first")
    if set(b.checks) != set(CHECKS.get(b.stage, ())): raise HTTPException(400, "Check every point first")
    v = add_step(db, r, u, b.stage, b.photos, b.checks); audit(db, u.handle, f"shop.proof.{b.stage}", oid)
    if b.stage == "packed": _say(db, v, u, "Your order is packed. Please look at the photos: is this right?")
    elif b.stage == "delivered": _say(db, v, u, "Your order is delivered. The photo is with the order.")
    else: db.commit()
    return view(db, v, u.id)


class AnswerIn(BaseModel): right: bool; text: str = Field(default="", max_length=300)


@router.post("/biz-orders/{oid}/proof/answer")
def answer(oid: str, b: AnswerIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    from .routes_meetings import check_words
    r = _open(db, u, oid, lock=True); v = dict(r.value); text = b.text.strip()
    if u.id != v["buyer"]: raise HTTPException(403, "Only the buyer answers this")
    if not view(db, v, u.id)["canAnswer"]: raise HTTPException(409, "There is nothing to answer now")
    if not b.right and not text: raise HTTPException(400, "Write what is not right")
    if text: check_words(loose=(text,))
    if (v.get("proofAnswer") or {}).get("right") == b.right and (v["proofAnswer"].get("text") or "") == text: return view(db, v, u.id)      # tapped twice: said once
    v["proofAnswer"] = {"right": b.right, "text": text, "at": M.now_ms()}; r.value = v; audit(db, u.handle, "shop.proof.answer", f"{oid} {'right' if b.right else 'not right'}")
    _say(db, v, u, "The photos are right. Thank you!" if b.right else f"This is not right: {text}"); return view(db, v, u.id)


# ---------- an order of the shop: the store's own photos come with its steps (routes_shop_store); these are the delivery person's ----------
class JobPhotoIn(BaseModel): photo: str = Field(min_length=8, max_length=200)

@router.post("/shop-jobs/{jid}/photo")
def job_photo(jid: str, b: JobPhotoIn, u: M.User = Depends(write_limit("shop_driver")), db: Session = Depends(get_db)):
    from . import models_shop as S
    from .models_shop_drivers import ShopJob
    from .realtime import feature
    from .shop_orders import proof
    j = db.get(ShopJob, jid[:40], with_for_update=True)
    from .shop_drivers import needs_photo
    must = bool(j) and j.driver_id == u.id and j.state == "at_door" and needs_photo(j); part = db.get(S.ShopOrderPart, j.order_ref) if j else None      # no code is asked at this door: then the photo is the proof, whatever the switch says
    if not j or j.driver_id != u.id or not must and not (feature(db, u, "orderProof") and part): raise HTTPException(404, "Not found")
    if not part:      # a parcel at a courier's counter: the photo stays with its job
        from .shop_base import private_files
        if (j.home or {}).get("photo") != b.photo: private_files(db, u, _photos(db, u, {"at": j.at}, [b.photo]), 1, j.order_ref); j.home = {**(j.home or {}), "photo": b.photo}; audit(db, u.handle, "shop.proof.delivered", j.order_ref)
        db.commit(); return {"ok": True, "step": "delivered"}
    step = {"taken": "picked_up", "picked": "picked_up", "at_door": "delivered"}.get(j.state)
    if not step: raise HTTPException(409, "Not now")
    had = db.query(S.ShopProof).filter(S.ShopProof.part_id == j.order_ref, S.ShopProof.by_id == u.id).all()
    if b.photo not in {x.media_url for x in had}:      # the same tap again
        if len(had) >= MOST_STEPS: raise HTTPException(409, "This order has all the photos it can hold")
        proof(db, j.order_ref, step, _photos(db, u, {"at": j.at}, [b.photo]), u); audit(db, u.handle, f"shop.proof.{step}", j.order_ref)
    db.commit(); return {"ok": True, "step": step}
