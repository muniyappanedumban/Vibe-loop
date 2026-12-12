"""L1566 Glow-to-Hush bridge (features.commentToGroup, OFF): the author of a post turns one comment thread into a private Hush group.
  POST /posts/{pid}/comments/{cid}/to-group {title?}  -> the new group (as POST /conv)
Who: the post's author only. Members: the author of the comment and of its replies (held comments and people who left don't count),
at most limits.maxGroupSize. Somebody blocked with the author or with an earlier member, and an under-18 with an adult who isn't a
friend (adult.may_meet), is left out quietly, so the author learns of no block. Every rule of POST /conv holds: blocks, "only friends may message me", and a group request for anyone
who isn't a friend yet; so nobody is put in a chat they didn't agree to."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .ratelimit import write_limit

BASE["features"].setdefault("commentToGroup", False); META["commentToGroup"] = ("hush", "vibeloop9", "privacy", [])
router = APIRouter()


class ToGroupIn(BaseModel): title: str | None = Field(default=None, max_length=80)


@router.post("/posts/{pid}/comments/{cid}/to-group")
def to_group(pid: str, cid: str, b: ToGroupIn, u: M.User = Depends(write_limit("conv_create")), db: Session = Depends(get_db)):
    from .realtime import feature
    from .routes_chat import ConvIn, create_conv
    from .leaving import gone_for
    if not feature(db, u, "commentToGroup"): raise HTTPException(404, "Not available")
    p = db.get(M.Post, pid[:40])
    if not p or p.hidden or p.author_id != u.id: raise HTTPException(404, "Post not found")
    root = db.get(M.Comment, cid[:40])
    if not root or root.post_id != p.id or root.held: raise HTTPException(404, "Comment not found")
    rows = db.scalars(select(M.Comment.by).where(M.Comment.post_id == p.id, M.Comment.held == False,   # noqa: E712
                                                 or_(M.Comment.id == root.id, M.Comment.reply_to == root.id)).order_by(M.Comment.at)).all()
    people = [i for i in dict.fromkeys(rows) if i != u.id]
    people = [x for i in people if (x := db.get(M.User, i)) and not x.suspended and not gone_for(u, x)]
    from .adult import may_meet
    blocks = {(a, t) for a, t in db.execute(select(M.Edge.user_id, M.Edge.target).where(M.Edge.kind == "block", M.Edge.user_id.in_([u.id, *[x.id for x in people]]))).all()}
    apart = lambda a, b: (a.id, b.id) in blocks or (b.id, a.id) in blocks or not may_meet(db, a, b)      # noqa: E731
    kept: list[M.User] = []
    for x in people:      # in thread order; someone blocked with, or (an under-18 and an adult who aren't friends) someone already in, is left out quietly, never named
        if not apart(u, x) and not any(apart(k, x) for k in kept): kept.append(x)
    if not kept: raise HTTPException(409, "Nobody else in this thread can be added")
    people = [x.id for x in kept]
    return create_conv(ConvIn(members=people, title=b.title or None, module="hush"), u, db)


# ---------- L754 Creator Room: the creator opens one private Hush group with their accepted creator team (creator_team roles,
# re-checked now: switch, blocks, age). Uses POST /conv's own rules, like the comment thread above. features.creatorRooms (OFF);
# needs features.creatorTeams too. L755 project access = the team roles themselves (viewer / analyst / editor). ----------
BASE["features"].setdefault("creatorRooms", False); META["creatorRooms"] = ("hush", "vibeloop9", "social", [])


class RoomIn(BaseModel): title: str | None = Field(default=None, max_length=80)


@router.post("/me/team/room")
def creator_room(b: RoomIn, u: M.User = Depends(write_limit("conv_create")), db: Session = Depends(get_db)):
    from .realtime import feature
    from .routes_chat import ConvIn, create_conv
    from . import creator_team as CT
    if not feature(db, u, "creatorRooms") or not CT._on(db, u): raise HTTPException(404, "Not available")
    ids = [r.key.split(":", 1)[1] for r in CT._rows(db, u.id) if (r.value or {}).get("status") == "accepted"]
    people = [x.id for i in ids if (x := db.get(M.User, i)) and not x.suspended and CT.role_of(db, u.id, x)]
    if not people: raise HTTPException(409, "Nobody on your team has accepted yet")
    return create_conv(ConvIn(members=people, title=b.title or "Creator room", module="hush"), u, db)
