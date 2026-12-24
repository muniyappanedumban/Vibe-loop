"""Finance staff take back or give back somebody's access to a file in the creator store, after misuse such as passing the file on (R114 port of paid_files.py, 7a0fdc288, without its tables).
Never the creator: what was paid for isn't taken back by the seller, and a refund is a separate decision. The buyer is told why.
What was paid for needs a second finance person (makerchecker), who sees the order and the amount; a free item and giving back don't. features.storeRevoke, OFF: 404 for taking back; what was taken
back stays so, and can be given back, also when the switch goes OFF. Kept in product_revocations (paid_files.py), as what a creator takes back."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE, resolve
from .db import get_db
from .feature_registry import META
from .paid_files import ProductRevocation, revoked
from .perms import perm
from .security import audit

router = APIRouter(tags=["store"])
BASE["features"].setdefault("storeRevoke", False); META["storeRevoke"] = ("money", "vibeloop2", "normal", ["store"])

def on(db: Session) -> bool:
    from .turn_on import is_on
    return is_on(resolve(db, None), "storeRevoke")

class RevokeIn(BaseModel): productId: str = Field(max_length=39); userId: str = Field(max_length=40); revoked: bool; reason: str = Field(min_length=5, max_length=300)

def paid_order(db: Session, uid: str, pid: str) -> M.Order | None:
    return db.scalar(select(M.Order).where(M.Order.user_id == uid, M.Order.kind == "product", M.Order.ref_id == pid, M.Order.status == "paid").order_by(M.Order.at.desc()).limit(1))

def _apply(db: Session, p: dict, a: M.User) -> dict:
    """Everything is looked at again here: a second person may approve days later."""
    from .routes_store import owns
    back = not p["revoked"]
    if not back and not on(db): raise HTTPException(404, "Not found")
    item, who = db.get(M.Product, p["productId"]), db.get(M.User, p["userId"])
    if not item or not who or (who.settings or {}).get("deletedAt"): raise HTTPException(404, "Not found")
    if a.id in (item.creator_id, who.id): raise HTTPException(403, "Somebody else has to decide this")
    if who.id == item.creator_id: raise HTTPException(400, "The creator always keeps access")
    was = revoked(db, who.id, item.id)
    if not back and not was and not owns(db, who, item): raise HTTPException(409, "This person doesn't have this item")
    if p.get("ask") and not back and not was and (o := paid_order(db, who.id, item.id)):      # paid for: never on one person's word
        from . import makerchecker as MC
        pay = {k: p[k] for k in ("productId", "userId", "revoked", "reason")} | {"orderId": o.id, "amount": o.amount, "currency": o.currency}
        if (r := MC.gate(db, a, "policy", "store_access", pay, o.amount, f"take back “{item.title[:80]}” (order {o.id}, {o.amount / 100:.2f} {o.currency}, no refund): {p['reason'][:120]}", always=True)): return r
    r = db.get(ProductRevocation, (item.id, who.id))
    if was and not back and r.by != a.handle: r.by, r.reason = a.handle, p["reason"]; audit(db, a.handle, "store.access", f"{item.id} {who.id} taken over"); db.commit()      # the creator's own removal: now only staff undo it
    if was == p["revoked"]: return {"productId": item.id, "userId": who.id, "revoked": was}
    if back: db.delete(r)
    else: db.add(ProductRevocation(product_id=item.id, user_id=who.id, by=a.handle, reason=p["reason"]))
    db.add(M.Notice(user_id=who.id, kind="system", title="Access given back" if back else "Access removed", body=f"“{item.title}”: {p['reason']}" + ("" if back else " If you think this is wrong, contact Support.")))
    audit(db, a.handle, "store.access", f"{item.id} {who.id} revoked={p['revoked']}"); db.commit(); return {"productId": item.id, "userId": who.id, "revoked": p["revoked"]}

@router.put("/admin/store/access")
def put_access(b: RevokeIn, a: M.User = Depends(perm("finance")), db: Session = Depends(get_db)):
    return _apply(db, {**b.model_dump(), "reason": b.reason.strip(), "ask": True}, a)

def _register():
    from . import makerchecker as MC
    MC.register("store_access")(lambda db, p, ap: _apply(db, p, ap))
_register()
