"""Filters and extra columns of the admin People list (owner 14 Dec). Read by GET /admin/users; same permission and zone rules as that list.
The extra columns are read in one query each for the rows on the page, never one query per person."""
from fastapi import HTTPException
from sqlalchemy import exists, func, or_, select
from sqlalchemy.orm import Session
from . import models as M
from .india_states import codes

DAY = 86_400_000
STATUS = ("active", "suspended", "closing", "quiet30", "never", "reported")
KINDS = ("personal", "professional", "organisation")
PHONES = ("android", "ios", "none")
U = M.User


def narrow(s, state: str = "", status: str = "", kind: str = "", phone: str = "", paid: bool | None = None, plan: str = "", group: str = "", checked: bool | None = None, verified: bool | None = None):
    """The list's query with the chosen filters added. An unknown value is refused, so a typing mistake never looks like "nobody"."""
    for v, allowed, what in ((status, STATUS, "status"), (kind, KINDS, "kind"), (phone, PHONES, "phone")):
        if v and v not in allowed: raise HTTPException(400, f"{what}: one of {', '.join(allowed)}")
    now = M.now_ms()
    if state: s = s.where(U.state.in_(codes(state)))
    if status == "active": s = s.where(U.suspended.is_(False), U.last_seen_at >= now - 30 * DAY)
    elif status == "suspended": s = s.where(U.suspended.is_(True))
    elif status == "reported": s = s.where(reported())
    elif status == "closing": s = s.where(U.settings["deleteAt"].as_string().is_not(None))
    elif status == "quiet30": s = s.where(U.last_seen_at < now - 30 * DAY)
    elif status == "never": s = s.where(U.last_seen_at.is_(None))
    if kind:
        mode = select(M.KV.value["mode"].as_string()).where(M.KV.ns == "acct_mode", M.KV.key == U.id).scalar_subquery()
        s = s.where(mode == kind) if kind != "personal" else s.where(func.coalesce(mode, "general").not_in(("professional", "organisation")))
    if phone:
        has = lambda *w: exists().where(M.PushToken.user_id == U.id, *w)      # noqa: E731
        s = s.where(~has()) if phone == "none" else s.where(has(M.PushToken.platform == phone))
    if paid is not None:
        pays = exists().where(M.Subscription.user_id == U.id, M.Subscription.status == "active", M.Subscription.renews_at > now); s = s.where(pays if paid else ~pays)
    if plan: s = s.where(exists().where(M.Subscription.user_id == U.id, M.Subscription.status == "active", M.Subscription.renews_at > now, M.Subscription.plan_id == plan))
    if group: s = s.where(U.id.in_(_members(group)))
    if verified is not None: s = s.where(U.verified.is_(verified))
    if checked is not None: s = s.where(U.phone_verified.is_(checked))
    return s


def reported():
    """A report on the person, or on a post, a short video or a comment of theirs, still waits for a decision."""
    R = M.Report; open_ = select(R.target).where(R.status.in_(("open", "escalated")))
    return or_(U.id.in_(open_), ("user:" + U.id).in_(open_), *(U.id.in_(select(who).where(m.id.in_(open_))) for m, who in ((M.Post, M.Post.author_id), (M.Spark, M.Spark.author_id), (M.Comment, M.Comment.by))))


MEMBERS: dict = {}      # kind of group -> fn(id, or None for all) -> select(user ids). The owner of a kind (people_groups.py) adds it, so the list can show its people
def _members(key: str):
    from .people_groups import valid
    if not valid(key) or (kind := key.split(":", 1)[0]) not in MEMBERS: raise HTTPException(400, "group: one that this list knows")
    i = key.split(":", 1)[1]; return MEMBERS[kind](None if i == "*" else i)
def _businesses(i):
    from .models_ads import Advertiser as A
    return select(A.owner_id).where(A.id == i) if i else select(A.owner_id)
MEMBERS["creator"] = lambda i: select(M.User.id).where(M.User.role == "creator")
MEMBERS["business"] = _businesses


def extras(db: Session, users: list) -> dict[str, dict]:
    ids = [u.id for u in users] or [""]; phones: dict[str, set] = {}
    for uid, p in db.execute(select(M.PushToken.user_id, M.PushToken.platform).where(M.PushToken.user_id.in_(ids))): phones.setdefault(uid, set()).add(p)
    mode = dict(db.execute(select(M.KV.key, M.KV.value["mode"].as_string()).where(M.KV.ns == "acct_mode", M.KV.key.in_(ids))).all())
    plan = dict(db.execute(select(M.Subscription.user_id, func.max(M.Plan.name)).join(M.Plan, M.Plan.id == M.Subscription.plan_id)
                           .where(M.Subscription.user_id.in_(ids), M.Subscription.status == "active", M.Subscription.renews_at > M.now_ms()).group_by(M.Subscription.user_id)).all())
    from .staff_news import failed_tries
    S = M.AuthSession; last = dict(db.execute(select(S.user_id, func.max(S.created_at)).where(S.user_id.in_(ids)).group_by(S.user_id)).all()); bad = failed_tries(db, ids, M.now_ms() - 30 * DAY)
    return {u.id: {"verified": bool(u.verified), "lastSignInAt": last.get(u.id), "failed30": bad.get(u.id, 0), "state": u.state or None, "district": (u.profile or {}).get("district") or None, "kind": mode.get(u.id) if mode.get(u.id) in KINDS else "personal", "phones": sorted(phones.get(u.id, ())),
                   "phoneChecked": bool(u.phone_verified), "emailChecked": bool(u.email_verified), "plan": plan.get(u.id), "closing": bool((u.settings or {}).get("deleteAt"))} for u in users}
