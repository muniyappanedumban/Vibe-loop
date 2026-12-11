"""R164 members table, step 3: reads from conv_members behind features.membersTable (OFF = the JSON list, exactly as before).
See models_conv_members for the steps."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from . import models as M
from .models_conv_members import ConvMember
from .security import current_user

BASE["features"].setdefault("membersTable", False); META["membersTable"] = ("hush", "vibeloop9", "normal", [])
router = APIRouter()


def table_on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return feature(db, u, "membersTable") if u else False


def is_member(db: Session, c: M.Conv, u: M.User) -> bool:
    """get_conv: one primary-key lookup with the switch on, the JSON list without."""
    if not table_on(db, u): return u.id in (c.members or [])
    return db.get(ConvMember, (c.id, u.id)) is not None


@router.get("/conv/{cid}/members")
def members(cid: str, after: str = Query("", max_length=40), limit: int = Query(200, ge=1, le=500), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A chat's members, by id, a page at a time (for groups too big to send whole). Only with membersTable on."""
    if not table_on(db, u): raise HTTPException(403, "Not enabled")
    from .routes_chat import get_conv
    c = get_conv(db, cid, u)
    ids = list(db.scalars(select(ConvMember.user_id).where(ConvMember.conv_id == c.id, ConvMember.user_id > after).order_by(ConvMember.user_id).limit(limit + 1)))
    more = len(ids) > limit; ids = ids[:limit]; nxt = ids[-1] if more else None
    from .leaving import gone_for
    users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_(ids)))} if ids else {}
    ids = [i for i in ids if not gone_for(u, users.get(i))]      # who is suspended, erased or leaving isn't listed (the page cursor still moves past them)
    return {"items": ids, "next": nxt}
