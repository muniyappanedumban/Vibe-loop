"""EM-02-019 · Creator desk: one staff view per creator, built from what each module already records (no new tables).

  GET /admin/creators?q=&sort=followers|recent|reports&limit=     creators (accounts that have posted), with key signals
  GET /admin/creators/{id}                                       360° view: profile, audience, content, money, safety
Read-only (users.read). Actions stay where they are audited today — monetization (Earn), payout holds (Books),
suspension (Members), reports (Speak Up) — and the view links to them. Money figures come from the ledger (finance.read
needed to see them; others get null)."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .perms import perm, user_perms

router = APIRouter()
READ = perm("users.read")
DAY = 86_400_000


def _followers(db: Session, ids: list[str]) -> dict:
    return dict(db.execute(select(M.Edge.target, func.count()).where(M.Edge.kind == "follow", M.Edge.target.in_(ids or [""])).group_by(M.Edge.target)).all())

def _reports(db: Session, ids: list[str]) -> dict:
    return dict(db.execute(select(M.Ticket.target_id, func.count()).where(M.Ticket.target_type == "user", M.Ticket.target_id.in_(ids or [""]),
                                                                     M.Ticket.status.not_in(("actioned", "closed"))).group_by(M.Ticket.target_id)).all())

@router.get("/admin/creators")
def list_creators(q: str | None = Query(None, max_length=60), sort: str = Query("followers", pattern="^(followers|recent|reports)$"),
                  limit: int = Query(50, ge=1, le=200), a: M.User = Depends(READ), db: Session = Depends(get_db)):
    since = M.now_ms() - 30 * DAY
    by, E_, T = {"followers": M.Edge.target, "recent": M.Post.author_id, "reports": M.Ticket.target_id}[sort], M.Edge, M.Ticket      # the number the list is sorted by, counted before it is cut
    of = {"followers": (E_.kind == "follow",), "recent": (M.Post.at >= since,), "reports": (T.target_type == "user", T.status.not_in(("actioned", "closed")))}[sort]
    top = select(by.label("who"), func.count().label("n")).where(*of).group_by(by).subquery()
    uq = select(M.User).outerjoin(top, top.c.who == M.User.id).where(M.User.id.in_(select(M.Post.author_id).distinct()))
    if q: uq = uq.where(M.User.handle.icontains(q, autoescape=True) | M.User.name.icontains(q, autoescape=True))
    users = db.scalars(uq.order_by(func.coalesce(top.c.n, 0).desc(), M.User.id).limit(limit)).all(); ids = [u.id for u in users]
    recent = dict(db.execute(select(M.Post.author_id, func.count()).where(M.Post.at >= since, M.Post.author_id.in_(ids or [""])).group_by(M.Post.author_id)).all())
    fol, rep = _followers(db, ids), _reports(db, ids)
    from . import models_earn as E
    mon = {m.creator_id: m.status for m in db.scalars(select(E.CreatorMonetization).where(E.CreatorMonetization.creator_id.in_(ids or [""])))}
    return [{"id": u.id, "handle": u.handle, "name": u.name, "verified": u.verified, "suspended": u.suspended, "followers": fol.get(u.id, 0),
             "posts30d": recent.get(u.id, 0), "openReports": rep.get(u.id, 0), "monetization": mon.get(u.id)} for u in users]

@router.get("/admin/creators/{uid}")
def creator(uid: str, a: M.User = Depends(READ), db: Session = Depends(get_db)):
    u = db.get(M.User, uid)
    if not u: raise HTTPException(404, "User not found")
    now = M.now_ms(); since = now - 30 * DAY
    from . import models_earn as E
    posts = db.scalar(select(func.count()).select_from(M.Post).where(M.Post.author_id == uid)) or 0
    posts30 = db.scalar(select(func.count()).select_from(M.Post).where(M.Post.author_id == uid, M.Post.at >= since)) or 0
    hidden = db.scalar(select(func.count()).select_from(M.Post).where(M.Post.author_id == uid, M.Post.hidden.is_(True))) or 0
    reacts = db.scalar(select(func.count()).select_from(M.PostReaction).join(M.Post, M.Post.id == M.PostReaction.post_id).where(M.Post.author_id == uid, M.Post.at >= since)) or 0
    mon = db.get(E.CreatorMonetization, uid)
    tiers = db.scalar(select(func.count()).select_from(E.MembershipTier).where(E.MembershipTier.creator_id == uid, E.MembershipTier.active.is_(True))) or 0
    members = db.scalar(select(func.count()).select_from(E.Membership).where(E.Membership.creator_id == uid, E.Membership.status == "active", E.Membership.renews_at > now)) or 0
    money = None
    if a.role == "owner" or "finance.read" in user_perms(db, a):
        from . import ledger as L
        hold = db.get(L.PayoutHold, uid)
        money = {"balances": L.balances(db, uid), "payoutHold": {"reason": hold.reason, "by": hold.by} if hold else None,
                 "pendingPayouts": db.scalar(select(func.count()).select_from(M.Payout).where(M.Payout.creator_id == uid, M.Payout.status.in_(("pending_review", "approved")))) or 0}
    rep_open = _reports(db, [uid]).get(uid, 0)
    rep_all = db.scalar(select(func.count()).select_from(M.Ticket).where(M.Ticket.target_type == "user", M.Ticket.target_id == uid)) or 0
    return {"profile": {"id": u.id, "handle": u.handle, "name": u.name, "verified": u.verified, "suspended": u.suspended, "role": u.role,
                        "twoFactor": bool(u.totp_secret), "joinedAt": u.created_at, "teen": bool((u.profile or {}).get("teen"))},
            "audience": {"followers": _followers(db, [uid]).get(uid, 0), "following": db.scalar(select(func.count()).select_from(M.Edge).where(M.Edge.kind == "follow", M.Edge.user_id == uid)) or 0},
            "content": {"posts": posts, "posts30d": posts30, "removed": hidden, "reactions30d": reacts},
            "earn": {"monetization": mon.status if mon else None, "features": mon.features if mon else None, "activeTiers": tiers, "activeMembers": members},
            "money": money, "safety": {"openReports": rep_open, "reportsAllTime": rep_all},
            "actions": {"monetization": "Admin → Finance → Earn", "payoutHold": "Admin → Books", "suspend": "Admin → Members", "reports": "Admin → Speak Up"}}
