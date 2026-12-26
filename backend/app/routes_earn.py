"""LoopVib Earn: creator monetization approval, gifts, creator memberships, tip/gift history.

Money always moves through provider payment links (test mode on staging). Gifts and memberships are created only when
the verified webhook marks the order paid (mark_paid → on_earn_paid); the ledger then books creator share and platform
commission from the commission rules (defaults gifts 80/20, memberships 85/15). Admin switches: KV earn/settings."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .leaving import gone_for
from .db import get_db
from . import models as M
from . import models_earn as E
from .security import current_user, audit
from .perms import perm

router = APIRouter()
from . import creator_desk as _CD  # noqa: E402  EM-02-019 creator desk
router.include_router(_CD.router)
FIN = perm("finance")
DAY = 86_400_000
PERIOD = 30 * DAY
EARN_DEFAULTS = {"gifts": True, "memberships": False, "requireApproval": True, "maxGiftSpendPerDay": 500000, "maxTiersPerCreator": 3,
                 "tierMin": 1000, "tierMax": 10_000_000}      # what a creator may charge a month, in paise (R132): a change waits for a second finance person
TIER_LIMITS = ("tierMin", "tierMax")


def earn_settings(db: Session) -> dict:
    r = db.get(M.KV, ("earn", "settings")); return {**EARN_DEFAULTS, **((r.value if r else None) or {})}

def money_on(db: Session, u: M.User):
    from .routes_money import gate
    gate(db, u, "money")

def can_earn(db: Session, creator: M.User, feature: str) -> bool:
    if not earn_settings(db)["requireApproval"]: return True
    m = db.get(E.CreatorMonetization, creator.id)
    return bool(m and m.status == "approved" and (m.features or {}).get(feature))

PAUSED = "pausedNew"      # in CreatorMonetization.features: staff stopped new members (R132 screen 58); applying again or a decision keeps it
def paused_new(m) -> bool: return bool(m and (m.features or {}).get(PAUSED))
def _kept(m) -> dict: return {PAUSED: True} if paused_new(m) else {}
def LIVE(): return (E.Membership.status.in_(("active", "cancelled")), E.Membership.renews_at > M.now_ms())

def _earn_on(db: Session, u: M.User):
    # Resolved for the person acting (the fan for a gift or a join): right for the global switch. If earn is ever set per
    # region or slab, a fan's layers decide, not the creator's (vibeloop5's note).
    from .realtime import section_on
    section_on(db, u, "earn")

def not_blocked(db: Session, a: str, b: str):
    from .v2common import blocked_between
    if blocked_between(db, a, b): raise HTTPException(404, "User not found")


# ---------- creator monetization ----------
class ApplyIn(BaseModel):
    features: list[Literal["tips", "gifts", "memberships"]] = Field(min_length=1)
    note: str = Field(default="", max_length=300)

@router.post("/me/earn/apply")
def apply(b: ApplyIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _earn_on(db, u)  # admin switch features.earn (owner 30 Nov): no new earning while off; own history, cancel and payouts stay open
    from .adult import need_adult; need_adult(u, "Monetization is for adults")
    from .monetize_eligibility import check as eligibility  # EM-13-115: admin-set criteria, each failing rule named
    el = eligibility(db, u)
    if not el["eligible"]: raise HTTPException(403, {"code": "not_eligible", "message": "You don't meet the earning criteria yet", "rules": [r for r in el["rules"] if not r["ok"]]})
    m = db.get(E.CreatorMonetization, u.id)
    if m and m.status == "suspended": raise HTTPException(403, "Monetization is suspended for your account")
    if not m: m = E.CreatorMonetization(creator_id=u.id); db.add(m)
    m.status, m.features, m.note, m.at = "pending", {**_kept(m), **{f: True for f in b.features}}, b.note.strip(), M.now_ms()
    audit(db, u.handle, "earn.apply", ",".join(b.features)); db.commit()
    return {"status": m.status, "features": m.features}

@router.get("/me/earn/status")
def earn_status(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    m = db.get(E.CreatorMonetization, u.id); s = earn_settings(db)
    from .adult import is_known_adult
    checks = {"adult": is_known_adult(u), "notSuspended": not u.suspended,
              "twoFactor": bool(u.totp_secret)}
    return {"status": m.status if m else "none", "features": {k: v for k, v in ((m.features if m else None) or {}).items() if k != PAUSED}, "pausedNew": paused_new(m), "note": m.note if m else "", "requireApproval": s["requireApproval"],
            "open": {k: s[k] for k in ("gifts", "memberships")},      # the admin's own settings: the app offers only what can be saved
            "checks": checks, "explain": "Monetization needs staff approval — it is never switched on automatically from follower counts."}

@router.get("/admin/earn/creators")
def admin_creators(status: str | None = None, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    q = select(E.CreatorMonetization).order_by(E.CreatorMonetization.at.desc()).limit(500)
    if status: q = q.where(E.CreatorMonetization.status == status)
    rows = db.scalars(q).all(); users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_([r.creator_id for r in rows] or [""])))}
    out = []; ids = [r.creator_id for r in rows] or [""]
    from .cache import cache; import hashlib
    fans = cache.get_or_set("earn:fans:" + hashlib.sha256(",".join(sorted(ids)).encode()).hexdigest()[:32], 600, lambda: dict(      # every follower of up to 500 creators: not again at each refresh
        db.execute(select(M.Edge.target, func.count()).where(M.Edge.kind == "follow", M.Edge.target.in_(ids)).group_by(M.Edge.target)).tuples().all()))
    members = dict(db.execute(select(E.Membership.creator_id, func.count()).where(E.Membership.creator_id.in_(ids), *LIVE()).group_by(E.Membership.creator_id)).all())
    for r in rows:
        u = users.get(r.creator_id); followers = fans.get(r.creator_id, 0)
        out.append({"creatorId": r.creator_id, "handle": u.handle if u else "", "status": r.status, "features": {k: v for k, v in (r.features or {}).items() if k != PAUSED}, "pausedNew": paused_new(r), "members": members.get(r.creator_id, 0), "note": r.note,
                    "reviewedBy": r.reviewed_by, "at": r.at, "followers": followers, "adult": bool(u and not (u.profile or {}).get("teen") and (u.profile or {}).get("birthDate")),
                    "twoFactor": bool(u and u.totp_secret), "accountAgeDays": int((M.now_ms() - (u.created_at or M.now_ms())) / DAY) if u and getattr(u, "created_at", None) else None})
    return out

@router.get("/admin/earn/members")
def members_total(a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """R132 screen 58: how many creators have members, how many memberships run, for how many creators new ones are paused."""
    def count():
        n, c = db.execute(select(func.count(), func.count(func.distinct(E.Membership.creator_id))).where(*LIVE())).one()
        return {"members": n, "creators": c, "paused": db.scalar(select(func.count()).select_from(E.CreatorMonetization).where(E.CreatorMonetization.features[PAUSED].as_boolean() == True)) or 0}  # noqa: E712
    from .cache import cache
    return cache.get_or_set("earn:totals", 60, count)      # a pause shows at once (pause_members)

class PauseIn(BaseModel): paused: bool; reason: str = Field(min_length=3, max_length=300)

@router.post("/admin/earn/creators/{cid}/members")
def pause_members(cid: str, b: PauseIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """No new members for this creator. Who is a member keeps it and can renew."""
    if cid == a.id: raise HTTPException(403, "Somebody else has to decide about your own memberships")
    if not db.get(M.User, cid): raise HTTPException(404, "Creator not found")
    m = db.get(E.CreatorMonetization, cid, with_for_update=True, populate_existing=True)
    if not m: m = E.CreatorMonetization(creator_id=cid, status="none", features={}); db.add(m)
    if paused_new(m) != b.paused:
        m.features = {**{k: v for k, v in (m.features or {}).items() if k != PAUSED}, **({PAUSED: True} if b.paused else {})}
        db.add(M.Notice(user_id=cid, kind="earning", title="New memberships are paused" if b.paused else "You can have new members again", body=b.reason, route="Earnings"))
        audit(db, a.handle, "earn.members_pause" if b.paused else "earn.members_open", f"{cid} {b.reason}")
    db.commit(); from .cache import cache; cache.delete("earn:totals"); return {"creatorId": cid, "pausedNew": b.paused}

class DecideIn(BaseModel):
    status: Literal["approved", "rejected", "suspended"]
    features: dict | None = None
    note: str = Field(default="", max_length=300)

@router.post("/admin/earn/creators/{cid}")
def decide(cid: str, b: DecideIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    m = db.get(E.CreatorMonetization, cid)
    if not m: raise HTTPException(404, "No application")
    if b.status == "approved" and (u := db.get(M.User, cid)) and (u.profile or {}).get("teen"): raise HTTPException(400, "Teens can't be monetized")
    m.status, m.note, m.reviewed_by = b.status, b.note, a.handle
    if b.features is not None: m.features = {**_kept(m), **{k: bool(v) for k, v in b.features.items() if k in ("tips", "gifts", "memberships")}}
    db.add(M.Notice(user_id=cid, kind="earning", title=f"Monetization {b.status}", body=b.note, route="Earnings"))
    audit(db, a.handle, f"earn.{b.status}", f"{cid} {m.features} {b.note}"); db.commit()
    return {"creatorId": cid, "status": m.status, "features": m.features}


# ---------- gifts ----------
def gift_json(g: E.GiftItem) -> dict: return {"id": g.id, "name": g.name, "icon": g.icon, "price": g.price, "animation": g.animation, "active": g.active, "sort": g.sort}

@router.get("/earn/gifts")
def catalog(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not earn_settings(db)["gifts"]: return []
    from .place_prices import price_at
    return [{**gift_json(g), "price": price_at(db, u, f"gift:{g.id}", g.price)} for g in db.scalars(select(E.GiftItem).where(E.GiftItem.active == True).order_by(E.GiftItem.sort, E.GiftItem.price))]  # noqa: E712

class SendGiftIn(BaseModel):
    to: str = Field(max_length=40); giftId: str = Field(max_length=40); postId: str | None = Field(default=None, max_length=40)
    message: str = Field(default="", max_length=140); provider: Literal["razorpay", "cashfree"] | None = None

@router.post("/earn/gifts/send")
def send_gift(b: SendGiftIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _earn_on(db, u)  # admin switch features.earn (owner 30 Nov): no new earning while off; own history, cancel and payouts stay open
    from .routes_money import create_order
    money_on(db, u); s = earn_settings(db)
    if not s["gifts"]: raise HTTPException(403, "Gifts are turned off")
    from .adult import need_adult; need_adult(u, "Gifts are for adults")
    to = db.get(M.User, b.to)
    if gone_for(u, to): raise HTTPException(404, "User not found")
    if to.id == u.id: raise HTTPException(400, "You can't gift yourself")
    not_blocked(db, u.id, to.id)
    if not can_earn(db, to, "gifts"): raise HTTPException(403, "This creator can't receive gifts yet")
    g = db.get(E.GiftItem, b.giftId)
    if not g or not g.active: raise HTTPException(404, "Gift not found")
    if b.postId:   # ONE LIST 1654, a gift on one post: only a post by the person gifted, that the sender can see (not someone else's, not hidden)
        from .routes_feed import can_see
        p = db.get(M.Post, b.postId)
        if not p or p.author_id != to.id or p.hidden or not can_see(db, p, u): raise HTTPException(404, "Post not found")
    import json
    note = json.dumps({"gift": g.id, "post": b.postId, "msg": b.message.strip()[:140]}, separators=(",", ":"))[:200]
    from .pay_orders import replay
    from .place_prices import price_at
    price = price_at(db, u, f"gift:{g.id}", g.price)      # what the list showed them
    if (same := replay(db, u, "gift", g.id, to.id, price, "INR", note)): return same  # before the daily limit, which already counts it
    since = M.now_ms() - DAY
    spent = db.scalar(select(func.coalesce(func.sum(M.Order.amount), 0)).where(M.Order.user_id == u.id, M.Order.kind == "gift", M.Order.at >= since, M.Order.status.in_(("created", "creating", "unknown", "paid")))) or 0
    if spent + price > s["maxGiftSpendPerDay"]: raise HTTPException(429, f"Daily gift limit is ₹{s['maxGiftSpendPerDay'] / 100:g}")
    return create_order(db, u, kind="gift", ref_id=g.id, creator_id=to.id, amount=price, currency="INR", provider=b.provider, description=f"{g.name} for {to.handle}", note=note)


# ---------- memberships ----------
def tier_json(t: E.MembershipTier, members: int | None = None) -> dict:
    d = {"id": t.id, "creatorId": t.creator_id, "name": t.name, "price": t.price, "perks": t.perks, "active": t.active}
    if members is not None: d["members"] = members
    return d

class TierIn(BaseModel):
    name: str = Field(min_length=2, max_length=40); price: int = Field(ge=1000, le=10_000_000); perks: list[str] = Field(default_factory=list, max_length=8)
    active: bool = True

@router.get("/me/earn/tiers")
def my_tiers(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    cnt = dict(db.execute(select(E.Membership.tier_id, func.count()).where(E.Membership.creator_id == u.id, E.Membership.status == "active").group_by(E.Membership.tier_id)).all())
    from .creator_income import terms
    return [{**tier_json(t, cnt.get(t.id, 0)), "terms": terms(db, u, t)} for t in db.scalars(select(E.MembershipTier).where(E.MembershipTier.creator_id == u.id).order_by(E.MembershipTier.price))]

def limits_for(db: Session, u: M.User, s: dict) -> dict:
    """What this creator may charge a month. R132 screen 58: the admin can set a narrower range for a profession (price book, member.<profession>); never wider than everybody's."""
    from .price_book import range_of
    from .trust import my_profession
    lo, hi = s["tierMin"], s["tierMax"]; p = my_profession(db, u.id); r = range_of(db, f"member.{p}") if p else None
    if r and max(lo, r["min"]) <= min(hi, r["max"]): lo, hi = max(lo, r["min"]), min(hi, r["max"])
    return {"tierMin": lo, "tierMax": hi}

def tier_price(db: Session, u: M.User, s: dict, price: int) -> None:
    x = limits_for(db, u, s)
    if not x["tierMin"] <= price <= x["tierMax"]: raise HTTPException(400, f"A membership costs ₹{x['tierMin'] / 100:g} to ₹{x['tierMax'] / 100:g} a month")

@router.get("/earn/tier-limits")
def tier_limits(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return limits_for(db, u, earn_settings(db))

@router.post("/me/earn/tiers")
def create_tier(b: TierIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _earn_on(db, u)  # admin switch features.earn (owner 30 Nov): no new earning while off; own history, cancel and payouts stay open
    s = earn_settings(db)
    if not s["memberships"]: raise HTTPException(403, "Memberships are turned off")
    if not can_earn(db, u, "memberships"): raise HTTPException(403, "Apply for memberships in LoopVib Earn first")
    from .trust import start_activity; start_activity(db, u, "paid_communities")
    if (db.scalar(select(func.count()).select_from(E.MembershipTier).where(E.MembershipTier.creator_id == u.id, E.MembershipTier.active == True)) or 0) >= s["maxTiersPerCreator"]:  # noqa: E712
        raise HTTPException(409, f"At most {s['maxTiersPerCreator']} active tiers")
    tier_price(db, u, s, b.price)
    t = E.MembershipTier(creator_id=u.id, name=b.name.strip(), price=b.price, perks=[p.strip()[:80] for p in b.perks if p.strip()], active=b.active)
    db.add(t); audit(db, u.handle, "tier.create", f"{t.name} {t.price}"); db.commit(); return tier_json(t)

@router.put("/me/earn/tiers/{tid}")
def edit_tier(tid: str, b: TierIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t = db.get(E.MembershipTier, tid)
    if not t or t.creator_id != u.id: raise HTTPException(404, "Tier not found")
    s = earn_settings(db)
    if not s["memberships"]: raise HTTPException(403, "Memberships are turned off")
    if not can_earn(db, u, "memberships"): raise HTTPException(403, "Apply for memberships in LoopVib Earn first")
    if b.active and not t.active and (db.scalar(select(func.count()).select_from(E.MembershipTier).where(E.MembershipTier.creator_id == u.id, E.MembershipTier.active == True)) or 0) >= s["maxTiersPerCreator"]:  # noqa: E712
        raise HTTPException(409, f"At most {s['maxTiersPerCreator']} active tiers")   # re-activating can't get round the cap
    if b.price != t.price or (b.active and not t.active): tier_price(db, u, s, b.price)      # an older price outside the limits stays until it is changed or put on sale again
    before = f"{t.name} {t.price} {'on' if t.active else 'off'}"
    t.name, t.perks, t.active = b.name.strip(), [p.strip()[:80] for p in b.perks if p.strip()], b.active
    t.price = b.price  # existing members keep paying what they joined at until they renew
    audit(db, u.handle, "tier.edit", f"{t.id}: {before} -> {t.name} {t.price} {'on' if t.active else 'off'}"); db.commit(); return tier_json(t)

@router.get("/creators/{cid}/tiers")
def creator_tiers(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = db.get(M.User, cid)
    if gone_for(u, c) or not earn_settings(db)["memberships"] or not can_earn(db, c, "memberships"): return []
    mine = {m.tier_id for m in db.scalars(select(E.Membership).where(E.Membership.member_id == u.id, E.Membership.creator_id == cid, E.Membership.status.in_(("active", "cancelled")),
                                                                     E.Membership.renews_at > M.now_ms()))}
    if not mine and paused_new(db.get(E.CreatorMonetization, cid)): return []
    from .members_posts import admin_on, member_posts
    n = member_posts(db, cid) if admin_on(db, u) else 0          # R105: how many members-only Drops a membership opens ("Join to see")
    from .creator_income import terms
    return [{**tier_json(t), "terms": terms(db, u, t), "joined": t.id in mine, "memberPosts": n} for t in db.scalars(select(E.MembershipTier).where(E.MembershipTier.creator_id == cid, E.MembershipTier.active == True).order_by(E.MembershipTier.price))]  # noqa: E712

class JoinIn(BaseModel): tierId: str = Field(max_length=40); days: Literal[30, 90, 365] = 30; amount: int | None = Field(default=None, ge=0); provider: Literal["razorpay", "cashfree"] | None = None

def open_tier(db: Session, u: M.User, tid: str, member: M.User) -> tuple[E.MembershipTier, M.User]:
    """The tier and its creator when `member` may have it now, paid by u."""
    if not earn_settings(db)["memberships"]: raise HTTPException(403, "Memberships are turned off")
    t = db.get(E.MembershipTier, tid)
    if not t or not t.active: raise HTTPException(404, "Tier not found")
    if t.creator_id == u.id: raise HTTPException(400, "You can't join your own membership")
    c = db.get(M.User, t.creator_id)
    if gone_for(u, c) or not can_earn(db, c, "memberships"): raise HTTPException(403, "This creator isn't taking members right now")
    not_blocked(db, u.id, c.id)
    if paused_new(db.get(E.CreatorMonetization, c.id)) and not is_member(db, member.id, c.id): raise HTTPException(403, "This creator isn't taking members right now")
    return t, c

@router.post("/earn/memberships/join")
def join(b: JoinIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Join, or renew an existing membership of the same tier (pay again for the next 30 days, 3 months or a year)."""
    _earn_on(db, u)  # admin switch features.earn (owner 30 Nov): no new earning while off; own history, cancel and payouts stay open
    from .routes_money import create_order
    from . import creator_income as CI
    money_on(db, u); t, c = open_tier(db, u, b.tierId, u); p = CI.price_of(db, u, t, b.days, b.amount)
    return create_order(db, u, kind="membership", ref_id=t.id, creator_id=t.creator_id, amount=p, currency="INR", provider=b.provider, description=f"{t.name} membership · {c.handle}", note=CI.note(b.days))

def advance_memberships(db: Session, where):
    now = M.now_ms()
    for m in db.scalars(select(E.Membership).where(where, E.Membership.status.in_(("active", "cancelled")), E.Membership.renews_at <= now)): m.status = "expired"
    db.flush()

@router.get("/me/memberships")
def my_memberships(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    advance_memberships(db, E.Membership.member_id == u.id); db.commit()
    rows = db.scalars(select(E.Membership).where(E.Membership.member_id == u.id).order_by(E.Membership.at.desc()).limit(100)).all()
    tiers = {t.id: t for t in db.scalars(select(E.MembershipTier).where(E.MembershipTier.id.in_([m.tier_id for m in rows] or [""])))}
    return [{"id": m.id, "creatorId": m.creator_id, "tier": tier_json(tiers[m.tier_id]) if m.tier_id in tiers else None, "status": m.status, "renewsAt": m.renews_at} for m in rows]

@router.post("/me/memberships/{mid}/cancel")
def cancel_membership(mid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    m = db.get(E.Membership, mid)
    if not m or m.member_id != u.id: raise HTTPException(404, "Membership not found")
    if m.status != "active": raise HTTPException(409, f"Membership is {m.status}")
    m.status = "cancelled"; db.commit()  # access continues until renewsAt; no auto-renewal exists anyway
    return {"id": m.id, "status": m.status, "renewsAt": m.renews_at}

@router.get("/me/earn/members")
def my_members(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    advance_memberships(db, E.Membership.creator_id == u.id); db.commit()
    rows = db.execute(select(E.Membership, M.User.handle).join(M.User, M.User.id == E.Membership.member_id).where(E.Membership.creator_id == u.id, E.Membership.status.in_(("active", "cancelled")))
                      .order_by(E.Membership.at.desc()).limit(500)).all()
    return [{"memberId": m.member_id, "handle": h, "tierId": m.tier_id, "status": m.status, "renewsAt": m.renews_at, "since": m.at} for m, h in rows]

def is_member(db: Session, member_id: str, creator_id: str) -> bool:
    return db.scalar(select(E.Membership.id).where(E.Membership.member_id == member_id, E.Membership.creator_id == creator_id,
                                                   E.Membership.status.in_(("active", "cancelled")), E.Membership.renews_at > M.now_ms())) is not None


def _one_at_a_time(db: Session, o: M.Order) -> None:
    """Two payments, or a payment and a refund, for the same membership take turns (the order is locked before this, everywhere)."""
    from .creator_income import member_of
    from sqlalchemy import text
    db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"), {"k": f"membership:{member_of(o)}:{o.ref_id}"})

def on_membership_back(db: Session, o: M.Order) -> None:
    """Money of this order went back (refund or lost dispute). A payment counts until all of it has gone back, whichever way; the membership lasts as long as each that still counts paid for (30 days, 3 months or a year), whoever paid."""
    if o.kind != "membership": return
    from .creator_income import given_to, member_of, of
    from .ledger import LedgerEntry as L
    who = member_of(o)
    _one_at_a_time(db, o); db.flush(); now = M.now_ms(); end = 0
    orders = db.execute(select(M.Order.id, M.Order.amount, M.Order.status, M.Order.paid_at, M.Order.note, M.Order.user_id).where((M.Order.user_id == who) | given_to(who), M.Order.kind == "membership", M.Order.ref_id == o.ref_id,
                                                                                      M.Order.status.in_(("paid", "refunded", "chargeback")), M.Order.paid_at != None).order_by(M.Order.paid_at)).all()  # noqa: E711
    orders = [x for x in orders if member_of(x) == who]      # not what this person gave to others
    back = dict(db.execute(select(L.order_id, -func.sum(L.gross)).where(L.order_id.in_([x.id for x in orders]), L.account == "platform", L.kind == "refund").group_by(L.order_id)).all())
    for x in orders:
        if x.status != "refunded" and (back.get(x.id) or 0) < x.amount: end = max(end, x.paid_at) + of(x.note)["days"] * DAY
    for m in db.scalars(select(E.Membership).where(E.Membership.member_id == who, E.Membership.tier_id == o.ref_id, E.Membership.status.in_(("active", "cancelled"))).execution_options(populate_existing=True)):
        m.renews_at = min(m.renews_at, max(end, now))
        if m.renews_at <= now: m.status = "expired"


# ---------- webhook hook ----------
def on_earn_paid(db: Session, o: M.Order):
    """Called from mark_paid after the ledger booking. Idempotent per order."""
    import json
    if o.kind == "gift":
        if db.scalar(select(E.Gift.id).where(E.Gift.order_id == o.id)): return
        try: meta = json.loads(o.note or "{}")
        except ValueError: meta = {}
        g = E.Gift(order_id=o.id, gift_id=o.ref_id, from_id=o.user_id, to_id=o.creator_id, post_id=meta.get("post"), message=meta.get("msg", ""), amount=o.amount)
        db.add(g); item = db.get(E.GiftItem, o.ref_id); sender = db.get(M.User, o.user_id)
        db.add(M.Notice(user_id=o.creator_id, kind="gift", title=f"{sender.handle if sender else 'Someone'} sent you {item.name if item else 'a gift'}",
                        body=g.message, route="Earnings", params={"giftId": o.ref_id, "animation": item.animation if item else "pop"}))
    elif o.kind == "membership":
        from .creator_income import of
        v = of(o.note); who = v.get("to") or o.user_id; time = v["days"] * DAY
        _one_at_a_time(db, o)
        if db.scalar(select(E.Membership.id).where(E.Membership.order_id == o.id)): return
        cur = db.scalar(select(E.Membership).where(E.Membership.member_id == who, E.Membership.tier_id == o.ref_id).order_by(E.Membership.at.desc()).limit(1).execution_options(populate_existing=True))
        now = o.paid_at or M.now_ms()
        more = bool(cur and cur.status in ("active", "cancelled") and cur.renews_at > now)
        if more:
            cur.renews_at += time; cur.status = "active"; cur.order_id = o.id
        else:
            db.add(E.Membership(tier_id=o.ref_id, creator_id=o.creator_id, member_id=who, renews_at=now + time, order_id=o.id))
        member = db.get(M.User, who)
        if who != o.user_id:
            giver = db.get(M.User, o.user_id); c = db.get(M.User, o.creator_id)
            if not member or member.suspended:
                from .pay_orders import alert
                alert(db, o, "a membership was given to somebody who has left: refund it")
            else: db.add(M.Notice(user_id=who, kind="gift", title=f"{giver.handle if giver else 'Someone'} gave you a membership of {c.handle if c else 'a creator'}", body=v.get("msg") or "", route="Memberships"))
        db.add(M.Notice(user_id=o.creator_id, kind="earning", title=f"{member.handle if member else 'Someone'} {'renewed' if more else 'joined'} your membership", route="Earnings"))


# ---------- history ----------
@router.get("/me/gifts")
def my_gifts(direction: Literal["sent", "received"] = "received", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    col = E.Gift.from_id if direction == "sent" else E.Gift.to_id
    rows = db.scalars(select(E.Gift).where(col == u.id).order_by(E.Gift.at.desc()).limit(200)).all()
    items = {g.id: g for g in db.scalars(select(E.GiftItem).where(E.GiftItem.id.in_([r.gift_id for r in rows] or [""])))}
    return [{"id": r.id, "gift": gift_json(items[r.gift_id]) if r.gift_id in items else None, "from": r.from_id, "to": r.to_id, "postId": r.post_id,
             "message": r.message, "amount": r.amount, "at": r.at} for r in rows]

@router.get("/me/tips")
def my_tips(direction: Literal["sent", "received"] = "received", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    col = M.Order.user_id if direction == "sent" else M.Order.creator_id
    rows = db.scalars(select(M.Order).where(col == u.id, M.Order.kind == "tip", M.Order.status.in_(("paid", "refunded"))).order_by(M.Order.paid_at.desc()).limit(200)).all()
    return [{"orderId": o.id, "from": o.user_id, "to": o.creator_id, "amount": o.amount, "note": o.note, "status": o.status, "at": o.paid_at} for o in rows]


# ---------- admin ----------
@router.get("/admin/earn/settings")
def get_settings(a: M.User = Depends(FIN), db: Session = Depends(get_db)): return earn_settings(db)

def check_limits(s: dict) -> dict:
    lo, hi = s["tierMin"], s["tierMax"]
    if any(type(x) is not int for x in (lo, hi)) or not 1000 <= lo <= hi <= 10_000_000: raise HTTPException(400, "Price limits are in paise: ₹10 to ₹1,00,000, the lowest first")
    return {"tierMin": lo, "tierMax": hi}

def set_limits(db: Session, p: dict, by: M.User) -> dict:
    """Onto the settings as they are now: whatever else changed while this waited stays."""
    from .kvutil import kv_lock
    r = kv_lock(db, "earn", "settings"); r.value = {**(r.value or {}), **check_limits(p)}
    audit(db, by.handle, "earn.tier_limits", f"{p['tierMin']}-{p['tierMax']}"); db.commit(); return earn_settings(db)

from . import makerchecker as _MC  # noqa: E402
_MC.register("earn.tierLimits")(set_limits)

@router.put("/admin/earn/settings")
def put_settings(b: dict, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    s = earn_settings(db)
    if set(b) & set(TIER_LIMITS):
        if set(b) - set(TIER_LIMITS): raise HTTPException(400, "Change the price limits on their own: they wait for a second person")
        new = check_limits({**s, **b}); from . import makerchecker as MC
        if (r := MC.gate(db, a, "fee", "earn.tierLimits", new, summary=f"Membership price limits: ₹{new['tierMin'] / 100:g} to ₹{new['tierMax'] / 100:g}", always=True)): return r
        return set_limits(db, new, a)
    for k, v in b.items():
        if k in ("gifts", "memberships", "requireApproval"):
            if not isinstance(v, bool): raise HTTPException(400, f"{k} must be true/false")
        elif k == "maxGiftSpendPerDay":
            if not isinstance(v, int) or not 1000 <= v <= 100_000_000: raise HTTPException(400, "maxGiftSpendPerDay is in paise (₹10–₹10,00,000)")
        elif k == "maxTiersPerCreator":
            if not isinstance(v, int) or not 1 <= v <= 10: raise HTTPException(400, "maxTiersPerCreator must be 1–10")
        else: raise HTTPException(400, f"Unknown setting: {k}")
        s[k] = v
    now = earn_settings(db)
    if now["requireApproval"] and not s["requireApproval"]:
        from . import makerchecker as MC
        if (r := MC.gate(db, a, "policy", "earn.settings", b, 0, "Creators may earn without approval")): return r
    db.merge(M.KV(ns="earn", key="settings", value=s)); audit(db, a.handle, "earn.settings", str(s)); db.commit(); return s

_MC.register("earn.settings")(lambda db, p, ap: put_settings(p, ap, db))

class GiftItemIn(BaseModel):
    name: str = Field(min_length=1, max_length=40); icon: str = Field(min_length=1, max_length=16); price: int = Field(ge=100, le=10_000_000)
    animation: Literal["pop", "rain", "spin", "burst", "glow"] = "pop"; active: bool = True; sort: int = Field(default=0, ge=0, le=1000)

@router.get("/admin/earn/gifts")
def admin_gifts(a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    return [gift_json(g) for g in db.scalars(select(E.GiftItem).order_by(E.GiftItem.sort, E.GiftItem.price))]

@router.post("/admin/earn/gifts")
def add_gift(b: GiftItemIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    g = E.GiftItem(name=b.name.strip(), icon=b.icon, price=b.price, animation=b.animation, active=b.active, sort=b.sort)
    db.add(g); audit(db, a.handle, "gift.create", f"{g.name} {g.price}"); db.commit(); return gift_json(g)

@router.put("/admin/earn/gifts/{gid}")
def edit_gift(gid: str, b: GiftItemIn, a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    g = db.get(E.GiftItem, gid)
    if not g: raise HTTPException(404, "Gift not found")
    g.name, g.icon, g.price, g.animation, g.active, g.sort = b.name.strip(), b.icon, b.price, b.animation, b.active, b.sort
    audit(db, a.handle, "gift.edit", f"{gid} {b.price} active={b.active}"); db.commit(); return gift_json(g)

@router.post("/admin/earn/gifts/defaults")
def default_gifts(a: M.User = Depends(FIN), db: Session = Depends(get_db)):
    """Starter catalog (prices editable) — only when the catalog is empty."""
    if db.scalar(select(func.count()).select_from(E.GiftItem)): raise HTTPException(409, "Catalog already has gifts")
    rows = [("Chai", "7", 1000, "pop"), ("Spark", "42", 2500, "burst"), ("Glow Heart", "118", 5000, "glow"), ("Rocket", "203", 10000, "spin"), ("Star Shower", "311", 50000, "rain")]
    for i, (n, ic, p, an) in enumerate(rows): db.add(E.GiftItem(name=n, icon=ic, price=p, animation=an, sort=i))
    audit(db, a.handle, "gift.defaults", str(len(rows))); db.commit(); return admin_gifts(a, db)
