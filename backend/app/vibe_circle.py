"""R167.5 VibeCircle (owner, 5 Dec): my trusted circle, one list used everywhere a "close" audience exists. features.vibeCircle, OFF; who may use it
and a person's own off go through feature_center.may (switch, targeting, own choice). No second list: the circle IS my close friends
(friends.close), which Drops ("circle"), Moods ("close") and Blinks (close friends) already read.
  GET  /vibe-circle                 the people in it and where it counts
  PUT  /vibe-circle/{uid} {in}      put a friend in or take them out (friends only; at most CIRCLE_MAX)
  POST /vibe-circle/chat            one tap: a group chat with my circle (every rule of making a group; request gates as usual)"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .security import current_user

BASE["features"].setdefault("vibeCircle", False); META["vibeCircle"] = ("hush", "vibeloop2", "normal", [])
router = APIRouter(tags=["vibe-circle"])
CIRCLE_MAX = 150      # through this route; the older close-friends switches (PATCH /friends/{uid}) have no cap, so the Circle shows at most this many
USED_IN = ["Drops for your Circle", "Moods for close friends", "Blinks for close friends"]


def _on(db: Session, u: M.User):
    from .feature_center import may
    if not may(db, u, "vibeCircle"): raise HTTPException(404, "Not available")


def members(db: Session, u: M.User) -> list[M.User]:
    from .v2common import _not_blocked
    from .leaving import gone_for
    ids = list(db.scalars(select(M.Friend.friend_id).where(M.Friend.user_id == u.id, M.Friend.close == True, _not_blocked(M.Friend.friend_id, u.id))))  # noqa: E712
    return [x for x in db.scalars(select(M.User).where(M.User.id.in_(ids or [""])).order_by(M.User.id).limit(CIRCLE_MAX)) if not gone_for(u, x)]


@router.get("/vibe-circle")
def show(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .v2common import user_json
    from .leaving import gone_for      # members() asks too; asked here where the names are built
    return {"members": [user_json(x) for x in members(db, u) if not gone_for(u, x)], "max": CIRCLE_MAX, "usedIn": USED_IN}


class InIn(BaseModel): model_config = {"populate_by_name": True}; in_: bool = __import__("pydantic").Field(alias="in")


@router.put("/vibe-circle/{uid}")
def put(uid: str, b: InIn, u: M.User = Depends(__import__("app.ratelimit", fromlist=["write_limit"]).write_limit("ping")), db: Session = Depends(get_db)):
    _on(db, u)
    from .v2common import blocked_between
    f = db.get(M.Friend, (u.id, uid[:40]), with_for_update=True)
    if not f or blocked_between(db, u.id, uid): raise HTTPException(404, "Only friends can be in your Circle")
    if b.in_ and not f.close:
        db.get(M.User, u.id, with_for_update=True)      # two adds at once: the second waits and counts the first
        if (db.scalar(select(func.count()).select_from(M.Friend).where(M.Friend.user_id == u.id, M.Friend.close == True)) or 0) >= CIRCLE_MAX: raise HTTPException(409, f"Your Circle holds up to {CIRCLE_MAX} people")  # noqa: E712
    f.close = b.in_; db.commit(); return show(u, db)


@router.post("/vibe-circle/chat")
def chat(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    ids = [x.id for x in members(db, u)]
    if not ids: raise HTTPException(409, "Add people to your Circle first")
    from .user_app import setting
    if len(ids) + 1 > (mx := int(setting(db, "limits.maxGroupSize", u) or 0)): raise HTTPException(409, f"Your Circle is bigger than a group can be ({mx}). Make a group with some of them")
    from .ratelimit import enforce_write; enforce_write("conv_create", u.id, "", db, u)      # as making any group
    from .routes_chat import ConvIn, create_conv
    return create_conv(ConvIn(members=ids, title="My Circle"), u, db)
