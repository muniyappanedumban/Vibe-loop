"""A buyer's own GST details on their receipts (PAYMENTS_GAPS §13.2). features.buyerGstin, OFF.
  GET/PUT/DELETE /me/billing-details {name, gstin, address}      used for payments made from then on; an old document never changes
The number decides the place of supply (its first two digits), as it does for advertisers. The name and address are kept with each document."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import audit, current_user

router = APIRouter(tags=["money"]); NS = "buyergst"; DOC = "gstbuyer"

def _on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return feature(db, u, "buyerGstin") is True

def of(db: Session, uid: str | None) -> dict | None:
    """What goes on this buyer's next document, or None."""
    u = db.get(M.User, uid) if uid else None; r = db.get(M.KV, (NS, uid)) if u and _on(db, u) else None
    return dict(r.value) if r else None

def kept(db: Session, ref: str) -> dict | None: r = db.get(M.KV, (DOC, ref[:80])); return dict(r.value) if r else None

class BillIn(BaseModel):
    name: str = Field(min_length=2, max_length=120); gstin: str = Field(min_length=15, max_length=15); address: str = Field(min_length=5, max_length=300)

@router.get("/me/billing-details")
def get_mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(M.KV, (NS, u.id)); return {"on": _on(db, u), "details": r.value if r else None}

@router.put("/me/billing-details")
def put_mine(b: BillIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_org import gstin_ok
    if not _on(db, u): raise HTTPException(404, "Not available")
    g = b.gstin.strip().upper()
    if not gstin_ok(g): raise HTTPException(400, "That GSTIN isn't right. Check each letter and number with your GST paper")
    db.merge(M.KV(ns=NS, key=u.id, value={"name": b.name.strip(), "gstin": g, "address": b.address.strip()})); audit(db, u.handle, "billing.details", "saved"); db.commit(); return get_mine(u, db)

@router.delete("/me/billing-details")
def drop_mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if (r := db.get(M.KV, (NS, u.id))): db.delete(r); audit(db, u.handle, "billing.details", "removed"); db.commit()
    return get_mine(u, db)
