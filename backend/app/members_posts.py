"""R105 members-only posts (vibeloop2; design from the old #315/#331, rebuilt on this code). Two levels, as the owner asked:
  admin   features.membersPosts (OFF; with its glow side) AND Earn on (features.earn) AND the Earn setting "memberships";
  creator Earn-approved for memberships AND at least one active tier.
A post with audience "members" is seen by its author always, and otherwise only while both levels hold for its creator, by someone with a
paid-up membership (active, or cancelled but not yet ended) whose tier is at least the post's minTier (by price). Everyone else: as if it
weren't there (404, left out of lists). Its media are "audience" files (media_scope): opened only through viewer links, re-asked per viewer.
minTier lives in KV ("membersPost", <post id>), erased with the post (erase_extra BY_POST). Money stays OFF until the legal/CA checks."""
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M

NS = "membersPost"


def admin_on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    from .routes_earn import earn_settings
    return bool(feature(db, u, "membersPosts") and feature(db, u, "membersPosts", "glow") and feature(db, u, "earn") and earn_settings(db)["memberships"])


def creator_on(db: Session, c: M.User | None) -> bool:
    from .routes_earn import can_earn, E
    return bool(c and can_earn(db, c, "memberships") and db.scalar(select(E.MembershipTier.id).where(E.MembershipTier.creator_id == c.id, E.MembershipTier.active == True).limit(1)))  # noqa: E712


def check_create(db: Session, u: M.User, min_tier: str | None) -> dict:
    """For a new or edited members post: both levels, and minTier one of the creator's own active tiers."""
    from .routes_earn import E
    if not admin_on(db, u): raise HTTPException(403, "Members-only posts aren't available")
    if not creator_on(db, u): raise HTTPException(403, "Turn on memberships in VibeLoop Earn and add an active tier first")
    if min_tier:
        t = db.get(E.MembershipTier, min_tier)
        if not t or t.creator_id != u.id or not t.active: raise HTTPException(400, "Pick one of your active tiers")
    return {"minTier": min_tier} if min_tier else {}


def remember(db: Session, p: M.Post, meta: dict | None):
    r = db.get(M.KV, (NS, p.id))
    if p.audience == "members":
        if r: r.value = meta or {}
        else: db.add(M.KV(ns=NS, key=p.id, value=meta or {}))
    elif r: db.delete(r)


def may_see(db: Session, p: M.Post, me: M.User) -> bool:
    from .routes_earn import E
    if p.author_id == me.id: return True
    c = db.get(M.User, p.author_id)
    if not (admin_on(db, me) and creator_on(db, c)): return False
    r = db.get(M.KV, (NS, p.id)); need = (r.value or {}).get("minTier") if r else None
    rows = db.execute(select(E.Membership.tier_id).where(E.Membership.member_id == me.id, E.Membership.creator_id == p.author_id,
                                                         E.Membership.status.in_(("active", "cancelled")), E.Membership.renews_at > M.now_ms())).all()
    if not rows: return False
    if not need: return True
    t_need = db.get(E.MembershipTier, need)
    if not t_need: return True                                   # the tier was removed: any membership counts
    have = [db.get(E.MembershipTier, tid) for (tid,) in rows]
    return any(t and t.price >= t_need.price for t in have)


def member_posts(db: Session, creator_id: str) -> int:
    return db.scalar(select(__import__("sqlalchemy").func.count()).select_from(M.Post).where(M.Post.author_id == creator_id, M.Post.audience == "members",
                                                                                             M.Post.hidden == False, M.Post.publish_at.is_(None))) or 0  # noqa: E712
