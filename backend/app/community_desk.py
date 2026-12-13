"""EM-02-020 · Community (Hood) management for staff, beyond suspend/unsuspend (routes_identity /admin/towns).

  GET  /admin/towns/{id}                     detail: owner, moderators, member count, pending join requests, rules,
                                             open reports against the Hood, recent staff actions on it
  PUT  /admin/towns/{id}/rules {rules}       staff edit of the house rules (e.g. a court order or safety issue), audited
  POST /admin/towns/{id}/members/{uid}/remove {reason}   remove a member (never the owner); they're told why
  POST /admin/towns/{id}/transfer {userId, reason}       hand ownership to an existing member (owner left / abuse); old
                                             owner becomes a member; both are notified
Moderation perm for changes, security/moderation read for the detail. Every change is audited. Hood messages are not
shown here — staff see only what a report contains."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import audit
from .perms import perm

router = APIRouter()
MOD = perm("moderation")


def _town(db: Session, tid: str) -> M.Town:
    t = db.get(M.Town, tid)
    if not t: raise HTTPException(404, "Hood not found")
    return t

def _notice(db: Session, uid: str, title: str, body: str):
    db.add(M.Notice(user_id=uid, kind="system", title=title, body=body[:300], route="Towns"))

@router.get("/admin/towns/{tid}")
def detail(tid: str, a: M.User = Depends(perm("moderation.read")), db: Session = Depends(get_db)):
    t = _town(db, tid); owner = db.get(M.User, t.owner_id)
    roles = dict(db.execute(select(M.TownMember.role, func.count()).where(M.TownMember.town_id == tid).group_by(M.TownMember.role)).all())
    mods = [x.handle for x in db.scalars(select(M.User).join(M.TownMember, M.TownMember.user_id == M.User.id)
                                          .where(M.TownMember.town_id == tid, M.TownMember.role.in_(("mod", "moderator", "admin"))).limit(50))]
    pending = db.scalar(select(func.count()).select_from(M.TownJoinRequest).where(M.TownJoinRequest.town_id == tid)) or 0
    reps = db.scalars(select(M.Ticket).where(M.Ticket.target_type == "hood", M.Ticket.target_id == tid).order_by(M.Ticket.at.desc()).limit(20)).all()
    acts = db.scalars(select(M.Audit).where(M.Audit.detail.like(f"%{tid}%"), M.Audit.action.like("town.%")).order_by(M.Audit.at.desc()).limit(20)).all()
    return {"id": t.id, "name": t.name, "about": t.about, "open": t.open, "approval": t.approval, "suspended": t.suspended, "rules": t.rules,
            "owner": {"id": t.owner_id, "handle": owner.handle if owner else None}, "members": sum(roles.values()), "byRole": roles, "moderators": mods,
            "pendingJoinRequests": pending, "reports": [{"code": r.code, "category": r.category, "status": r.status, "at": r.at} for r in reps],
            "openReports": sum(1 for r in reps if r.status not in ("actioned", "closed")),
            "staffActions": [{"action": x.action, "by": x.actor, "at": x.at} for x in acts]}

class RulesIn(BaseModel): rules: str = Field(default="", max_length=4000); reason: str = Field(min_length=5, max_length=300)

@router.put("/admin/towns/{tid}/rules")
def set_rules(tid: str, b: RulesIn, a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    from .routes_pages import safe_md
    t = _town(db, tid); safe_md(b.rules)
    t.rules = b.rules.strip() or None
    _notice(db, t.owner_id, f"House rules updated: {t.name}", f"The LoopVib team changed your local group's rules. Reason: {b.reason}")
    audit(db, a.handle, "town.rules", f"{tid} {b.reason}"[:300]); db.commit(); return detail(tid, a, db)

class ReasonIn(BaseModel): reason: str = Field(min_length=5, max_length=300)

@router.post("/admin/towns/{tid}/members/{uid}/remove")
def remove_member(tid: str, uid: str, b: ReasonIn, a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    db.get(M.Town, tid, with_for_update=True)          # before any member is read: not while the Hood is being handed over
    t = _town(db, tid)
    if uid == t.owner_id: raise HTTPException(400, "Transfer ownership first — the owner can't be removed")
    m = db.get(M.TownMember, (tid, uid))
    if not m: raise HTTPException(404, "Not a member")
    db.delete(m); _notice(db, uid, f"Removed from {t.name}", f"The LoopVib team removed you from this local group. Reason: {b.reason}")
    audit(db, a.handle, "town.member_remove", f"{tid} {uid} {b.reason}"[:300]); db.commit(); return {"ok": True}

class TransferIn(BaseModel): userId: str = Field(max_length=40); reason: str = Field(min_length=5, max_length=300)

@router.post("/admin/towns/{tid}/transfer")
def transfer(tid: str, b: TransferIn, a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    db.get(M.Town, tid, with_for_update=True)          # before any member is read: not while the Hood is being handed over
    t = _town(db, tid)
    if b.userId == t.owner_id: raise HTTPException(400, "Already the owner")
    m = db.get(M.TownMember, (tid, b.userId)); new = db.get(M.User, b.userId)
    if not m or not new or new.suspended: raise HTTPException(400, "The new owner must be an active member of the Hood")
    old = t.owner_id; t.owner_id = b.userId; m.role = "owner"
    om = db.get(M.TownMember, (tid, old))
    if om: om.role = "member"
    _notice(db, b.userId, f"You now own {t.name}", f"The LoopVib team made you the owner. Reason: {b.reason}")
    _notice(db, old, f"Ownership of {t.name} moved", f"The LoopVib team transferred ownership. Reason: {b.reason}")
    audit(db, a.handle, "town.transfer", f"{tid} {old} -> {b.userId} {b.reason}"[:300]); db.commit(); return detail(tid, a, db)
