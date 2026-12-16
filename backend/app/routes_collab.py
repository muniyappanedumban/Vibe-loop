"""EM-13-111 Collaboration requests. Tagging @someone as a Drop's collaborator used to show their name straight away with
no consent; now they get a request and the label appears only after they accept (decline removes it). The state is a KV
row "collab"/<post id> {partner, status: pending|accepted|declined}; posts from before this change have no row and stay
as they were. GET /me/collab-requests (pending for me), POST /collab-requests/{post_id} {accept}."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session
from .leaving import gone_for
from .db import get_db
from . import models as M
from .kvutil import kv_by
from .security import current_user

router = APIRouter()


def ask(db: Session, p: M.Post, u: M.User):
    t = db.scalar(select(M.User).where(M.User.handle == ('@' + (p.collab or '').lstrip('@')).lower()))
    if not t: return
    if t.id == u.id: raise HTTPException(400, "You can't collab with yourself")
    from .v2common import blocked_between
    if blocked_between(db, u.id, t.id): raise HTTPException(404, 'Collab partner @ID not found')
    db.add(M.KV(ns="collab", key=p.id, value={"partner": t.id, "status": "pending", "by": u.id, "at": M.now_ms()}))
    from .social_notify import activity
    activity(db, t.id, u, "collab", "wants you as a collaborator on a post", "CollabRequests", {"id": p.id}, p.text or "")


@router.get("/me/collab-requests")
def my_requests(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    # stays open when the section is off: a request names them once accepted, so they must see it to decline (only accepting is switched)
    rows = [r for r in db.scalars(select(M.KV).where(*kv_by("collab", "partner", u.id))) if r.value.get("status") == "pending"]
    out = []
    for r in rows[:100]:
        p = db.get(M.Post, r.key); a = db.get(M.User, r.value.get("by"))
        if p and not p.hidden and p.audience not in ("quiet", "chosen") and not gone_for(u, a):      # "Only me": nobody else is asked
            out.append({"postId": p.id, "text": __import__("app.serial", fromlist=["post_label"]).post_label(p, 200), "at": r.value.get("at"), "from": {"id": a.id, "name": a.name, "handle": a.handle}})
    return out


class DecideIn(BaseModel): accept: bool

@router.post("/collab-requests/{pid}")
def decide(pid: str, b: DecideIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if b.accept: from .realtime import section_on; section_on(db, u, "collabRequests")      # declining always works
    r = db.get(M.KV, ("collab", pid))
    if not r or (r.value or {}).get("partner") != u.id: raise HTTPException(404, "Request not found")
    r.value = {**r.value, "status": "accepted" if b.accept else "declined", "decidedAt": M.now_ms()}
    if not b.accept:
        p = db.get(M.Post, pid)
        if p: p.collab = None
    db.commit(); return {"status": r.value["status"]}


# R163 (owner, 4 Dec): the "Tagged" tab of a profile, OFF (features.taggedTab). Tagged = named on somebody else's Drop as its collaborator, and accepted.
# Each Drop is asked as the feed asks it (can_see, blocks, hidden, scheduled), so a private author's Drop shows only to their followers. Taking oneself off is
# POST /collab-requests/{post id} {accept: false}, which removes the name from the Drop.
from fastapi import Query  # noqa: E402
from .config_resolver import BASE  # noqa: E402
from .feature_registry import META  # noqa: E402
BASE["features"].setdefault("taggedTab", False); META["taggedTab"] = ("glow", "vibeloop2", "normal", [])
TAGGED_PAGE = 30


@router.get("/users/{uid}/tagged")
def tagged(uid: str, cursor: int = Query(0, ge=0, le=10_000), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import section_on; section_on(db, u, "taggedTab")
    from .leaving import Blocked, hidden_from
    from .routes_feed import can_see
    from .serial import posts_json
    t = u if uid == "me" else db.get(M.User, uid[:40])
    if not t or t.suspended or (t.id != u.id and (t.id in Blocked(db, u.id) or hidden_from(u, t))): raise HTTPException(404, "User not found")
    from .profile_parts import parts
    if t.id != u.id and not parts(t)["together"]: return {"items": [], "nextCursor": None}      # their own choice
    ids = [r.key for r in db.scalars(select(M.KV).where(*kv_by("collab", "partner", t.id))) if (r.value or {}).get("status") == "accepted"]
    posts = db.scalars(select(M.Post).where(M.Post.id.in_(ids or [""]), M.Post.hidden == False, M.Post.publish_at.is_(None), M.Post.collab.is_not(None))  # noqa: E712
                       .order_by(M.Post.at.desc(), M.Post.id.desc()).offset(cursor).limit(TAGGED_PAGE + 1)).all()
    more = len(posts) > TAGGED_PAGE; posts = posts[:TAGGED_PAGE]
    blocked = Blocked(db, u.id).load({p.author_id for p in posts})
    shown = [p for p in posts if (p.author_id == u.id or p.author_id not in blocked) and can_see(db, p, u)]
    return {"items": posts_json(db, shown, u), "nextCursor": cursor + TAGGED_PAGE if more else None}
