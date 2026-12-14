"""R164 Zap count (tab vibeloop6): how many Zaps a person has sent and received. features.snapScore (strict OFF).
Adults only: an under-18 has no score and sees none. Hidden unless the person chooses who may see it (settings.snapScoreWho:
nobody (default) / friends / everyone); blocked either way: not found. Counted from messages that exist (deleted ones don't count)."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import current_user

router = APIRouter(tags=["snap-score"])
WHO = ("nobody", "friends", "everyone")


def _on(db: Session, u: M.User):
    from .realtime import feature
    from .routes_trust import is_teen
    if not feature(db, u, "snapScore") or is_teen(u): raise HTTPException(404, "Not available")


def score(db: Session, uid: str) -> int:
    from .routes_chat import my_convs_all
    u = db.get(M.User, uid); conv_ids = [c.id for c in my_convs_all(db, u)] if u else []
    sent = db.scalar(select(func.count()).select_from(M.ChatMsg).where(M.ChatMsg.sender == uid, M.ChatMsg.kind == "snap", M.ChatMsg.deleted == False))  # noqa: E712
    got = db.scalar(select(func.count()).select_from(M.ChatMsg).where(M.ChatMsg.conv_id.in_(conv_ids or [""]), M.ChatMsg.sender != uid, M.ChatMsg.kind == "snap", M.ChatMsg.deleted == False))  # noqa: E712
    return int(sent or 0) + int(got or 0)


def may_see(db: Session, viewer: M.User, owner: M.User) -> bool:
    """Pure rules over the stored choice; the owner always sees their own."""
    from .routes_trust import is_teen
    from .v2common import are_friends, blocked_between
    if viewer.id == owner.id: return True
    if is_teen(owner) or blocked_between(db, viewer.id, owner.id): return False
    who = (owner.settings or {}).get("snapScoreWho", "nobody")
    return who == "everyone" or (who == "friends" and are_friends(db, viewer.id, owner.id))


@router.get("/users/{uid}/snap-score")
def get_score(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    o = db.get(M.User, uid)
    from .leaving import gone_for
    if not o or gone_for(u, o) or not may_see(db, u, o): raise HTTPException(404, "Not available")   # leaving, erased or suspended: as if not there
    return {"score": score(db, o.id), **({"who": (o.settings or {}).get("snapScoreWho", "nobody")} if o.id == u.id else {})}


class WhoIn(BaseModel): who: Literal["nobody", "friends", "everyone"]


@router.put("/me/snap-score")
def set_who(b: WhoIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .private_account import fresh_settings
    fresh_settings(db, u); u.settings = {**(u.settings or {}), "snapScoreWho": b.who}; db.commit()   # read anew under the row lock (settings_lock rule)
    return {"who": b.who}
