"""L196 paid Hoods: an owner ties a Hood to one of their own membership tiers; joining then needs that membership.
Prices are the tier's, inside the admin's tier limits (routes_earn.limits_for). features.paidHoods OFF by default;
off = no gate and no setting. Stored in kv ns 'paid_hood' (no migration)."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from . import models_earn as E
from .security import current_user, audit

router = APIRouter()
NS = "paid_hood"

def _on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return feature(db, u, "paidHoods")

def tier_of(db: Session, tid: str) -> str | None:
    r = db.get(M.KV, (NS, tid)); return (r.value or {}).get("tierId") if r else None

def has_access(db: Session, t: M.Town, u: M.User, tier_id: str) -> bool:
    if u.id == t.owner_id: return True
    return db.scalar(select(E.Membership.id).where(E.Membership.member_id == u.id, E.Membership.tier_id == tier_id,
                     E.Membership.status.in_(("active", "cancelled")), E.Membership.renews_at > M.now_ms()).limit(1)) is not None

def join_gate(db: Session, t: M.Town, u: M.User) -> None:
    """Called from /towns/{tid}/join. 402 with the tier to join when the Hood is paid and the person isn't a member."""
    if not _on(db, u): return
    tier = tier_of(db, t.id)
    if not tier: return
    x = db.get(E.MembershipTier, tier)
    if not x or not x.active: return      # a tier taken off sale doesn't lock the Hood
    if not has_access(db, t, u, tier):
        raise HTTPException(402, {"message": f"This group is for {x.name} members", "tierId": x.id, "creatorId": x.creator_id, "price": x.price})

class PaidIn(BaseModel): tierId: str | None = Field(default=None, max_length=40)

@router.get("/towns/{tid}/paid")
def get_paid(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u): return {"on": False, "tier": None}
    t = db.get(M.Town, tid)
    if not t or t.suspended: raise HTTPException(404, "Group not found")
    x = db.get(E.MembershipTier, tier_of(db, tid) or "")
    return {"on": True, "tier": {"id": x.id, "name": x.name, "price": x.price, "access": has_access(db, t, u, x.id)} if x and x.active else None}

@router.put("/towns/{tid}/paid")
def set_paid(tid: str, b: PaidIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u): raise HTTPException(403, "Paid groups are switched off")
    t = db.get(M.Town, tid)
    if not t or t.suspended: raise HTTPException(404, "Group not found")
    if t.owner_id != u.id: raise HTTPException(403, "Only the owner of this group can do this")
    r = db.get(M.KV, (NS, tid))
    if b.tierId:
        x = db.get(E.MembershipTier, b.tierId)
        if not x or x.creator_id != u.id or not x.active: raise HTTPException(400, "Pick one of your own tiers that is on sale")
        if r: r.value = {"tierId": x.id}
        else: db.add(M.KV(ns=NS, key=tid, value={"tierId": x.id}))
    elif r: db.delete(r)
    audit(db, u.handle, "town.paid", f"{tid} tier={b.tierId or '-'}"); db.commit()   # members who joined before keep their place
    return get_paid(tid, u, db)
