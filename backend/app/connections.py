"""R172 Friends & Connections (owner approved the preview, 5 Dec). features.connectionsCenter, OFF by default.
What already existed is reused (friends and requests: routes_identity; follows and follow requests: routes_v6 and follow_lists;
contact matching: contact_match; nearby: Orbit, admin-only; blocks). Added here, no new tables:
  GET    /me/connections                 counts for the Connections screen's tabs (own data only)
  POST   /me/friend-requests/{rid}/cancel the sender takes back a pending friend request (always allowed: taking back is never blocked)
  DELETE /me/followers/{uid}             remove someone who follows you (they are not told; they can follow again unless blocked)
  GET    /users/{uid}/mutual             friends you both have, as far as you may see them (leaving rule, blocks)
Friend requests, follows and nearby stay three separate things: nothing here turns one into another."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import and_, delete, func, select
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .feature_registry import META
from .db import get_db
from . import models as M
from .security import current_user

BASE["features"].setdefault("connectionsCenter", False)
META["connectionsCenter"] = ("core", "vibeloop6", "normal", [])
router = APIRouter()


def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "connectionsCenter"): raise HTTPException(404, "Not available")


@router.get("/me/connections")
def counts(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .v2common import friends_of
    n = lambda q: int(db.scalar(q) or 0)  # noqa: E731
    return {"friends": len(friends_of(db, u.id)),
            "requests": n(select(func.count()).select_from(M.FriendRequest).where(M.FriendRequest.to_id == u.id, M.FriendRequest.status == "pending")),
            "sent": n(select(func.count()).select_from(M.FriendRequest).where(M.FriendRequest.from_id == u.id, M.FriendRequest.status == "pending")),
            "followers": n(select(func.count()).select_from(M.Edge).where(M.Edge.kind == "follow", M.Edge.target == u.id)),
            "following": n(select(func.count()).select_from(M.Edge).where(M.Edge.kind == "follow", M.Edge.user_id == u.id)),
            "followRequests": n(select(func.count()).select_from(M.FollowRequest).where(M.FollowRequest.to_id == u.id, M.FollowRequest.status == "pending")),
            "blocked": n(select(func.count()).select_from(M.Edge).where(M.Edge.kind == "block", M.Edge.user_id == u.id))}


@router.post("/me/friend-requests/{rid}/cancel")   # not under /friends/requests/{rid}/{action}: that route (routes_identity) is matched first
def cancel(rid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(M.FriendRequest, rid[:40])
    if not r or r.from_id != u.id: raise HTTPException(404, "Request not found")
    if r.status != "pending": raise HTTPException(409, "Request already handled")
    from .profile_parts import drop_words; drop_words(db, r)
    r.status = "cancelled"; db.commit(); return {"ok": True, "status": r.status}


@router.delete("/me/followers/{uid}")
def remove_follower(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    n = db.execute(delete(M.Edge).where(and_(M.Edge.user_id == uid[:40], M.Edge.kind == "follow", M.Edge.target == u.id))).rowcount
    if not n: raise HTTPException(404, "Not a follower")
    db.commit(); return {"ok": True}


@router.get("/users/{uid}/mutual")
def mutual(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .v2common import friends_of, blocked_between
    from .leaving import gone_for
    from .v2common import user_json
    t = db.get(M.User, uid[:40])
    if not t or t.id == u.id or gone_for(u, t) or blocked_between(db, u.id, t.id): raise HTTPException(404, "Not found")
    both = set(friends_of(db, u.id)) & set(friends_of(db, t.id))
    from .leaving import Away
    away = Away(db, u.id).load(both)                                    # leaving or blocked either way
    sus = set(db.scalars(select(M.User.id).where(M.User.id.in_(both or {""}), M.User.suspended == True))) if both else set()   # noqa: E712
    ids = sorted(i for i in both if i not in away and i not in sus)       # the same rules as the profile's shared-friends count
    from .private_account import is_private
    from .v2common import are_friends
    follower = db.get(M.Edge, (u.id, "follow", t.id)) is not None
    if is_private(t) and not (are_friends(db, u.id, t.id) or follower):
        return {"count": len(ids), "items": []}                          # a private person's friends are not named to strangers: the count only, as the profile shows
    from .adult import may_meet
    people = [x for x in (db.scalars(select(M.User).where(M.User.id.in_(ids[:40]))) if ids else []) if may_meet(db, u, x)][:20]   # never names an under-18 to an adult outside friends
    return {"count": len(ids), "items": [user_json(x) for x in people]}


# ---- Admin: Connections desk (counts and fast senders only; never anyone's contacts, messages or location) ----
from .perms import perm


@router.get("/admin/connections")
def admin_desk(days: int = 1, a: M.User = Depends(perm("moderation.read")), db: Session = Depends(get_db)):
    days = max(1, min(int(days), 30)); since = M.now_ms() - days * 86_400_000
    fr = dict(db.execute(select(M.FriendRequest.status, func.count()).where(M.FriendRequest.at >= since).group_by(M.FriendRequest.status)).all())
    fl = dict(db.execute(select(M.FollowRequest.status, func.count()).where(M.FollowRequest.at >= since).group_by(M.FollowRequest.status)).all())
    follows = int(db.scalar(select(func.count()).select_from(M.Edge).where(M.Edge.kind == "follow", M.Edge.at >= since)) or 0)
    fast = db.execute(select(M.FriendRequest.from_id, func.count().label("n")).where(M.FriendRequest.at >= since).group_by(M.FriendRequest.from_id)
                      .having(func.count() >= 30).order_by(func.count().desc()).limit(20)).all()   # many requests fast: for a moderator to look at
    people = {x.id: x.handle for x in db.scalars(select(M.User).where(M.User.id.in_([r[0] for r in fast])))} if fast else {}
    from .security import audit
    audit(db, a.handle, "connections.desk", f"{days}d"); db.commit()
    return {"days": days, "friendRequests": fr, "followRequests": fl, "newFollows": follows,
            "fastSenders": [{"userId": i, "handle": people.get(i), "requests": int(n)} for i, n in fast]}
