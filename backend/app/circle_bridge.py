"""Circle Bridge (gap L1066, 130 list #11, vibeloop2): from Hush, invite several chosen chat friends into a Hood at once.
Not a second invite: each person goes through POST /towns/{tid}/invite's own rules (owner/admin only, blocks, suspended or deleted,
who-can-message, a chat notice with the code) one by one; a refusal for one person is reported, the others still go.
Only friends (a bridge from one's chats, not a way to reach strangers), never someone banned from the Hood, blocked by its owner or already in it. features.circleBridge, OFF.
  POST /towns/{tid}/invite-friends {to: [uid, ...] (1..20)} -> {invited: [...], refused: [{id, why}]}"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .security import current_user

BASE["features"].setdefault("circleBridge", False); META["circleBridge"] = ("hush", "vibeloop2", "normal", [])
router = APIRouter(tags=["circle-bridge"])
MAX = 20


class BridgeIn(BaseModel): to: list[str] = Field(min_length=1, max_length=MAX)


def _not_here(db: Session, t: M.Town, uid: str) -> str | None:
    """Not worth an invitation: banned from this Hood, blocked by its owner either way, or already in it (from our dropped L1066 version)."""
    from sqlalchemy import select
    from .v2common import blocked_between
    if db.get(M.TownBan, (t.id, uid)): return "Not possible"      # a ban isn't named to the inviter
    owner = db.scalar(select(M.TownMember.user_id).where(M.TownMember.town_id == t.id, M.TownMember.role == "owner").limit(1))
    if owner and owner != uid and blocked_between(db, owner, uid): return "Not possible"
    if db.get(M.TownMember, (t.id, uid)): return "Already in this Hood"
    return None


@router.post("/towns/{tid}/invite-friends")
def invite_friends(tid: str, b: BridgeIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .feature_center import may
    if not may(db, u, "circleBridge", "hush"): raise HTTPException(404, "Not available")
    from .routes_chat import InviteIn, invite, get_town, need_role
    from .v2common import are_friends
    t, mem = get_town(db, tid, u); from .group_perms import hood_may
    if not hood_may(db, t, mem, u, "invite"): need_role(mem, "owner", "admin")      # the rest is invite()'s to check
    from .ratelimit import enforce_write
    invited, refused = [], []
    for uid in dict.fromkeys(x[:40] for x in b.to if x != u.id):
        if not are_friends(db, u.id, uid): refused.append({"id": uid, "why": "Only friends"}); continue
        if (why := _not_here(db, t, uid)): refused.append({"id": uid, "why": why}); continue
        try:
            enforce_write("friend_request", u.id, "", db, u)      # the same write limit as one invitation, per person
            invite(tid, InviteIn(to=uid), u, db); invited.append(uid)
        except HTTPException as e:
            db.rollback(); refused.append({"id": uid, "why": e.detail if isinstance(e.detail, str) else "Not possible"})
            if e.status_code == 429: break
    return {"invited": invited, "refused": refused}
