"""RJI AI team seats (R192, audit row 11). features.rjiTeam OFF by default; needs the master features.rji.
The owner of a Business or Enterprise RJI AI plan shares it with people they invite. The number of seats is the "team" entitlement of the
owner's OWN tier (admin-set per tier: Business 5, Enterprise 500 by default). A seat is taken only when the invited person accepts: nobody is
put in a team without their own yes, and anyone can leave. A person holds one seat at a time. A seated member gets the owner's tier while the
owner's plan carries seats; when the plan ends or the member is removed, they fall back to their own tier at once. No money moves here.
  GET    /rji/team                    my seats, members, invitations to me, the team I am in
  POST   /rji/team/invite {handle}    owner invites        POST /rji/team/accept|decline {ownerId}     POST /rji/team/leave
  DELETE /rji/team/members/{uid}      owner removes a member or withdraws an invitation
Rows: KV rji "team:<ownerId>" {members:[{id,status,at}]} · "seat:<memberId>" {owner,at} · "teaminv:<userId>" {owners:[id]} (erased with the person)."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .security import audit, current_user

BASE["features"].setdefault("rjiTeam", False); META["rjiTeam"] = ("core", "vibeloop-rji", "low", ["rji"])
router = APIRouter(tags=["rji"])
NS = "rji"


def _doc(db: Session, key: str) -> dict:
    r = db.get(M.KV, (NS, key)); return dict((r.value if r else None) or {})

def _on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    from .rji_ai import on_for
    return on_for(db, u) and feature(db, u, "rjiTeam") is True

def seats_of(db: Session, owner: M.User) -> int:
    """Seats the owner's own plan carries (never a seat they hold in someone else's team)."""
    from .rji_ai import entitlements, user_admin
    from .rji_plans import own_tier
    if user_admin(db, owner.id).get("suspended"): return 0
    v = entitlements(db)["team"][own_tier(db, owner)[0]]
    return v if isinstance(v, int) and v > 0 else 0

def _members(db: Session, owner_id: str) -> list[dict]: return list(_doc(db, f"team:{owner_id}").get("members") or [])

def seat_tier(db: Session, u: M.User) -> str | None:
    """The tier a held seat gives right now, or None. Both sides must agree (the owner's list and the member's own row) and the seat must be
    inside the owner's seat count, oldest first, so a downgrade drops the newest seats, not all."""
    s = _doc(db, f"seat:{u.id}"); oid = s.get("owner")
    if not oid or not _on(db, u): return None
    owner = db.get(M.User, oid)
    if not owner: return None
    n = seats_of(db, owner)
    if not n: return None
    active = [m["id"] for m in sorted(_members(db, oid), key=lambda m: m.get("at") or 0) if m.get("status") == "active"][:n]
    if u.id not in active: return None
    from .rji_plans import own_tier
    return own_tier(db, owner)[0]

def _gate(db: Session, u: M.User):
    if not _on(db, u): raise HTTPException(404, "Not available")

def _who(db: Session, uid: str) -> dict:
    """Nobody who left, is leaving or is suspended is named here; the seat stays in the list, so it can be taken back."""
    from .leaving import gone_for
    x = db.get(M.User, uid); gone = gone_for(None, x)
    return {"id": uid, "handle": None if gone else x.handle, "name": "Account not available" if gone else x.name}


@router.get("/rji/team")
def my_team(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    from .leaving import gone_for
    from .rji_plans import own_tier
    n = seats_of(db, u); ms = _members(db, u.id); seat = _doc(db, f"seat:{u.id}"); st = seat_tier(db, u)
    return {"ownTier": own_tier(db, u)[0], "seats": n, "used": len(ms), "members": [{**_who(db, m["id"]), "status": m["status"], "at": m["at"]} for m in ms],
            "invites": [_who(db, o) for o in _doc(db, f"teaminv:{u.id}").get("owners") or [] if not gone_for(u, db.get(M.User, o))],
            "memberOf": ({**_who(db, seat["owner"]), "tier": st, "active": st is not None} if seat.get("owner") else None),
            "note": "Team seats come with RJI AI Business and Enterprise. A person joins only when they accept, and can leave at any time."}


class InviteIn(BaseModel): handle: str = Field(min_length=1, max_length=40)
class OwnerIn(BaseModel): ownerId: str = Field(min_length=1, max_length=64)

@router.post("/rji/team/invite")
def invite(b: InviteIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); n = seats_of(db, u)
    if not n: raise HTTPException(403, "Team seats come with RJI AI Business. Your plan has none.")
    h = b.handle.strip().lstrip("@").lower(); t = db.scalars(select(M.User).where(M.User.handle.in_((h, "@" + h)))).first()
    if not t or t.id == u.id: raise HTTPException(404, "No such person")
    row = kv_lock(db, NS, f"team:{u.id}", {}); ms = list((row.value or {}).get("members") or [])
    if any(m["id"] == t.id for m in ms): raise HTTPException(409, "Already invited")
    if len(ms) >= n: raise HTTPException(409, f"All {n} seats are used. Remove someone first.")
    ms.append({"id": t.id, "status": "invited", "at": M.now_ms()}); row.value = {"members": ms}
    inv = kv_lock(db, NS, f"teaminv:{t.id}", {}); owners = [o for o in (inv.value or {}).get("owners") or [] if o != u.id][-19:] + [u.id]; inv.value = {"owners": owners}
    audit(db, u.id, "rji.team.invite", t.id); db.commit()
    return {"ok": True, "used": len(ms), "seats": n}

def _drop_invite(db: Session, uid: str, owner_id: str):
    inv = kv_lock(db, NS, f"teaminv:{uid}", {}); inv.value = {"owners": [o for o in (inv.value or {}).get("owners") or [] if o != owner_id]}

@router.post("/rji/team/accept")
def accept(b: OwnerIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    if _doc(db, f"seat:{u.id}").get("owner"): raise HTTPException(409, "You already hold a seat. Leave that team first.")
    row = kv_lock(db, NS, f"team:{b.ownerId}", {}); ms = list((row.value or {}).get("members") or [])
    if not any(x["id"] == u.id and x["status"] == "invited" for x in ms): raise HTTPException(404, "No invitation from them")
    row.value = {"members": [{**x, "status": "active", "at": M.now_ms()} if x["id"] == u.id else dict(x) for x in ms]}   # new dicts: a change made in place is not saved
    seat = kv_lock(db, NS, f"seat:{u.id}", {}); seat.value = {"owner": b.ownerId, "at": M.now_ms()}
    _drop_invite(db, u.id, b.ownerId); audit(db, u.id, "rji.team.accept", b.ownerId); db.commit()
    return {"ok": True, "tier": seat_tier(db, u)}

def _remove(db: Session, owner_id: str, uid: str) -> bool:
    row = kv_lock(db, NS, f"team:{owner_id}", {}); ms = list((row.value or {}).get("members") or []); keep = [x for x in ms if x["id"] != uid]
    row.value = {"members": keep}
    seat = db.get(M.KV, (NS, f"seat:{uid}"))
    if seat and (seat.value or {}).get("owner") == owner_id: db.delete(seat)
    _drop_invite(db, uid, owner_id)
    return len(keep) != len(ms)

@router.post("/rji/team/decline")
def decline(b: OwnerIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); _remove(db, b.ownerId, u.id); audit(db, u.id, "rji.team.decline", b.ownerId); db.commit(); return {"ok": True}

@router.post("/rji/team/leave")
def leave(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Leaving works even while the switch is off: a person can always take themselves out."""
    oid = _doc(db, f"seat:{u.id}").get("owner")
    if not oid: raise HTTPException(404, "You are not in a team")
    _remove(db, oid, u.id); audit(db, u.id, "rji.team.leave", oid); db.commit(); return {"ok": True}

@router.delete("/rji/team/members/{uid}")
def remove(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    if not _remove(db, u.id, uid): raise HTTPException(404, "Not in your team")
    audit(db, u.id, "rji.team.remove", uid); db.commit(); return {"ok": True}
