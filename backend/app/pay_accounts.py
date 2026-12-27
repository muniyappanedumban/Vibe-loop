"""The company's own UPI IDs (owner, 26 Dec 2026: "multiple upi set and selection, also qr, with default"). Same switch as pay_direct: payDirectUpi (OFF).
One default; the payer may choose another active one before sending the UTR. The default is mirrored to KV money/direct, which every older reader uses.
Kept: KV money/upis {items: [{id, upiId, payee, label, on}], def}; KV order_upi/<order> {upiId, payee}: the ID that payer was shown, so a later change never moves an open payment.
While payConfigGuard is on nothing changes here: the approval form (pay_config) does it.

  GET    /admin/money/upis                 finance.read
  POST   /admin/money/upis                 {upiId, payee, label?, makeDefault?}     finance write, audited, like all below
  PUT    /admin/money/upis/{id}            {upiId?, payee?, label?, on?}
  POST   /admin/money/upis/{id}/default
  POST   /admin/money/upis/{id}/remove     orders keep the ID they were shown
  POST   /me/orders/{oid}/upi-account      {id}: the payer of an open order without a UTR chooses another ID"""
import secrets
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .kvutil import kv_lock
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["money"]); SHOWN, MOST = "order_upi", 20


def book(db: Session, v: dict | None = None) -> dict:
    """The list as it is now. The approval form and older versions write only money/direct: what it says is then the default."""
    from .pay_direct import _kv
    v = _kv(db, "upis") if v is None else v; items = [dict(x) for x in v.get("items") or []]; d = _kv(db, "direct"); now = d.get("upiId") or ""
    if now:
        x = next((x for x in items if x["upiId"].lower() == now.lower()), None)
        if not x: x = {"id": "main" if not any(i["id"] == "main" for i in items) else "u" + secrets.token_hex(4), "upiId": now, "payee": "", "label": "", "on": True}; items.insert(0, x)
        x.update(on=True, payee=d.get("payee") or x["payee"]); dft = x["id"]
    else: dft = None
    return {"items": items, "def": dft}

def active(db: Session) -> list[dict]:
    b = book(db); return sorted((x for x in b["items"] if x["on"]), key=lambda x: x["id"] != b["def"])

def view(db: Session) -> dict:
    from .pay_config import on
    from .pay_direct import seller
    b = book(db); return {"seller": seller(db), "items": [{**x, "default": x["id"] == b["def"]} for x in b["items"]], "guarded": on(db), "most": MOST}

def _change(db: Session, a: M.User, what: str, f) -> dict:
    """f changes the list in place. A default that was removed or switched off passes to the next active ID; with none left nobody pays this way."""
    from .kvutil import kv_put
    from .pay_config import on
    from .pay_direct import _kv
    if on(db): raise HTTPException(409, {"code": "guarded", "message": "Business payment details change through the approval form"})
    r = kv_lock(db, "money", "upis", {}); b = book(db, dict(r.value or {})); f(b)
    act = [x for x in b["items"] if x["on"]]; d = next((x for x in act if x["id"] == b["def"]), act[0] if act else None); b["def"] = d["id"] if d else None; r.value = b
    kv_put(db, "money", "direct", {**_kv(db, "direct"), "upiId": d["upiId"] if d else "", "payee": d["payee"] if d else "", "qr": ""})
    audit(db, a.handle, "pay.upi", f"{what}; default {d['upiId'] if d else 'none'}"[:300]); db.commit(); return view(db)

def _one(b: dict, i: str) -> dict:
    x = next((x for x in b["items"] if x["id"] == i), None)
    if not x: raise HTTPException(404, "This UPI ID isn't in the list any more")
    return x

def _good(b: dict, upi: str, but: str | None = None) -> str:
    from .pay_direct import VPA
    upi = upi.strip()
    if not VPA.match(upi): raise HTTPException(422, "That isn't a UPI ID (name@bank)")
    if any(x["upiId"].lower() == upi.lower() and x["id"] != but for x in b["items"]): raise HTTPException(409, "This UPI ID is in the list already")
    return upi

class AddIn(BaseModel): upiId: str = Field(max_length=256); payee: str = Field(min_length=1, max_length=50); label: str = Field("", max_length=40); makeDefault: bool = False; on: bool = True      # on: one that was off comes back off (Undo)
class EditIn(BaseModel): upiId: str | None = Field(None, max_length=256); payee: str | None = Field(None, min_length=1, max_length=50); label: str | None = Field(None, max_length=40); on: bool | None = None

@router.get("/admin/money/upis")
def upis(a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)): return view(db)

@router.post("/admin/money/upis")
def add(b: AddIn, a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    def f(k):
        if len(k["items"]) >= MOST: raise HTTPException(409, f"Up to {MOST} UPI IDs. Remove one first")
        x = {"id": "u" + secrets.token_hex(4), "upiId": _good(k, b.upiId), "payee": b.payee.strip(), "label": b.label.strip(), "on": b.on or b.makeDefault}; k["items"].append(x)
        if b.makeDefault or not k["def"] and b.on: k["def"] = x["id"]
    return _change(db, a, f"added {b.upiId.strip()}", f)

@router.put("/admin/money/upis/{i}")
def edit(i: str, b: EditIn, a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    def f(k):
        x = _one(k, i)
        if b.upiId is not None: x["upiId"] = _good(k, b.upiId, i)
        x.update({n: v.strip() for n, v in (("payee", b.payee), ("label", b.label)) if v is not None})
        if b.on is not None: x["on"] = b.on
    return _change(db, a, f"changed {i}: {b.model_dump(exclude_none=True)}", f)

@router.post("/admin/money/upis/{i}/default")
def make_default(i: str, a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    def f(k): _one(k, i)["on"] = True; k["def"] = i
    return _change(db, a, f"default {i}", f)

@router.post("/admin/money/upis/{i}/remove")
def remove(i: str, a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    def f(k): k["items"].remove(_one(k, i))
    return _change(db, a, f"removed {i}", f)


# ---------------------------------------------------------------- the payer's side
def show(db: Session, oid: str, x: dict) -> None: db.merge(M.KV(ns=SHOWN, key=oid, value={"upiId": x["upiId"], "payee": x["payee"]}))

def of(db: Session, oid: str) -> dict | None:
    """The ID this payer was shown; the default for an order from before this list."""
    r = db.get(M.KV, (SHOWN, oid)); return dict(r.value) if r and r.value else next(iter(active(db)), None)

class PickIn(BaseModel): id: str = Field(max_length=20)

@router.post("/me/orders/{oid}/upi-account")
def pick(oid: str, b: PickIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .pay_direct import NS, PROVIDER, intent
    from .routes_my_orders import own
    o = own(db, u, oid)
    if o.provider != PROVIDER: raise HTTPException(404, "Not found")
    x = next((x for x in active(db) if x["id"] == b.id), None)
    if not x: raise HTTPException(409, {"code": "gone", "message": "This UPI ID isn't used any more. Choose another"})
    r = kv_lock(db, NS, oid, {})      # the same lock as sending the UTR: never changed after money was reported
    if o.status != "created" or (r.value or {}).get("utr"): raise HTTPException(409, {"code": "not_open", "message": "This payment can't be changed now"})
    show(db, oid, x); db.commit(); return intent(db, o)
