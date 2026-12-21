"""R44 item 2: public groups. OFF by default (features.publicGroups). Groups stay private unless their owner or an admin makes one public.

- PUT  /conv/{cid}/visibility {visibility: private|public, category?}  owner/admin; public needs the switch
- GET  /groups/discover?q=&category=&cursor=                           public groups only (no member list, no message): title, purpose,
                                                                         category, size; never a group whose owner is gone or leaving, nor one
                                                                         you're banned from, nor one with somebody blocked either way inside
- POST /groups/{cid}/join                                               public: in at once, or a join request when the group asks approval
- PUT  /conv/{cid}/bans/{uid} {reason}   DELETE /conv/{cid}/bans/{uid}   owner/admin: removed and kept out (no re-add, no request, no join)
- GET  /conv/{cid}/bans                                                 owner/admin
Moderation and reports are the group's existing ones (reports to admins, Speak Up "group" target). Categories are a fixed list."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .config_resolver import BASE
from .security import current_user

router = APIRouter()
BASE["features"].setdefault("publicGroups", False)
BASE["features"].setdefault("groupsNearMe", False)   # 21 Dec (vibeloop8): a public group may name its state and city; discover filters by them, OFF
CATEGORIES = ("friends", "study", "work", "neighbourhood", "hobbies", "sports", "music", "faith", "parents", "health", "local_business", "other")


def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "publicGroups"): raise HTTPException(403, "Public groups aren't available right now")


def banned(db: Session, cid: str, uid: str) -> bool: return db.get(M.GroupBan, (cid, uid)) is not None


class VisIn(BaseModel):
    visibility: Literal["private", "public"]; category: Literal[CATEGORIES] | None = None  # type: ignore[valid-type]
    state: str | None = Field(None, pattern=r"^[A-Za-z]{2}$"); city: str | None = Field(None, min_length=2, max_length=40)


def _near_on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return feature(db, u, "groupsNearMe") is True


def _city(x: str | None) -> str | None: return " ".join(x.split()).lower() if x and x.strip() else None


@router.put("/conv/{cid}/visibility")
def set_visibility(cid: str, b: VisIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_groups import group, need_admin, out, changed
    c = group(db, cid, u); need_admin(c, u)
    if b.visibility == "public":
        _on(db, u)
        if (c.state or {}).get("_g", {}).get("parent"): raise HTTPException(400, "A room can't be public; its group can")
    c.visibility, c.category = b.visibility, (b.category if b.visibility == "public" else None)
    if (b.state or b.city) and b.visibility == "public":
        if not _near_on(db, u): raise HTTPException(403, "Groups near me aren't available right now")
        st = {k: dict(v) for k, v in (c.state or {}).items()}; st.setdefault("_g", {})["place"] = {"state": (b.state or "").upper() or None, "city": _city(b.city)}; c.state = st
    changed(db, c, u, f"{u.name} made the group {'public' if b.visibility == 'public' else 'private'}")
    return out(db, c, u)


@router.get("/groups/discover")
def discover(q: str = Query("", max_length=60), state: str | None = Query(None, pattern=r"^[A-Za-z]{2}$"), city: str | None = Query(None, max_length=40), category: Literal[CATEGORIES] | None = None, before: int | None = Query(None, ge=0),  # type: ignore[valid-type]
             limit: int = Query(30, ge=1, le=50), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .routes_groups import settings
    s = select(M.Conv).where(M.Conv.group == True, M.Conv.visibility == "public", M.Conv.id.not_in(select(M.GroupBan.conv_id).where(M.GroupBan.user_id == u.id)))  # noqa: E712
    if category: s = s.where(M.Conv.category == category)
    if q.strip(): s = s.where(func.lower(M.Conv.title).like(f"%{q.strip().lower()}%"))
    if before is not None: s = s.where(M.Conv.at < before)
    if state or city:
        if not _near_on(db, u): raise HTTPException(403, "Groups near me aren't available right now")
        if state: s = s.where(M.Conv.state["_g"]["place"]["state"].as_string() == state.upper())
        if _city(city): s = s.where(M.Conv.state["_g"]["place"]["city"].as_string() == _city(city))
    out = []
    convs = list(db.scalars(s.order_by(M.Conv.at.desc()).limit(limit * 2)))
    from .leaving import Leaving, Blocked
    people = {settings(c)["owner"] for c in convs} | {m for c in convs for m in c.members}
    lv, blocked = Leaving(db).load(people), Blocked(db, u.id).load(people)
    away = lambda i: i in blocked or i in lv   # noqa: E731
    for c in convs:
        g = settings(c)
        if g.get("closedAt") or away(g["owner"]) or any(away(m) for m in c.members): continue
        out.append({"id": c.id, "title": c.title, "purpose": g.get("purpose", ""), "category": c.category, "size": len(c.members),
                    "member": u.id in c.members, "approval": bool(g.get("approval")), "at": c.at, "place": ((c.state or {}).get("_g") or {}).get("place")})
        if len(out) >= limit: break
    return {"items": out, "next": out[-1]["at"] if len(out) == limit else None}


@router.post("/groups/{cid}/join")
def join(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .routes_groups import settings, save, changed, out
    from .v2common import blocked_between
    from .user_app import setting as ua_setting
    c = db.get(M.Conv, cid)
    if not c or not c.group or c.visibility != "public" or banned(db, cid, u.id): raise HTTPException(404, "Group not found")
    g = settings(c)
    from .routes_groups import closed
    if closed(c): raise HTTPException(409, "This group has been wrapped up")          # sweep 4: past its end time too
    if u.id in c.members: raise HTTPException(409, "Already a member")
    if any(blocked_between(db, u.id, m) for m in c.members): raise HTTPException(404, "Group not found")
    from .routes_groups import may_join
    if not may_join(db, c, u.id): raise HTTPException(404, "Group not found")
    if len(c.members) + 1 > ua_setting(db, "limits.maxGroupSize", u): raise HTTPException(409, "This group is full")
    from .join_alerts import came
    if g.get("approval"):
        full = {**((c.state or {}).get("_g") or {}), **g}; reqs = [r for r in full.get("requests") or [] if r.get("uid") != u.id]
        full["requests"] = [*reqs, {"uid": u.id, "at": M.now_ms()}][-500:]; save(c, full); came(db, c, u); db.commit()
        return {"requested": True}
    st = {k: dict(v) for k, v in (c.state or {}).items()}; st[u.id] = {}; c.state = st; c.members = [*c.members, u.id]
    came(db, c, u); changed(db, c, u, f"{u.name} joined"); return out(db, c, u)


class BanIn(BaseModel): reason: str = Field(default="", max_length=200)


@router.put("/conv/{cid}/bans/{uid}")
def ban(cid: str, uid: str, b: BanIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_groups import group, need_admin, role, _drop, changed, settings, save
    c = group(db, cid, u); need_admin(c, u)
    r = role(c, uid)
    if uid == u.id: raise HTTPException(400, "You can't ban yourself")
    if r == "owner" or (r == "admin" and role(c, u.id) != "owner"): raise HTTPException(403, "Only the owner can ban an admin, and nobody the owner")
    db.merge(M.GroupBan(conv_id=c.id, user_id=uid, by=u.id, reason=b.reason.strip()))
    full = {**((c.state or {}).get("_g") or {}), **settings(c)}
    if any(x.get("uid") == uid for x in full.get("requests") or []): full["requests"] = [x for x in full["requests"] if x.get("uid") != uid]; save(c, full)
    if uid in c.members:
        _drop(c, uid)
        from .realtime import publish
        publish([uid], {"type": "conv.removed", "convId": c.id})
    changed(db, c, u, f"{u.name} removed a member"); return {"banned": True}


@router.delete("/conv/{cid}/bans/{uid}")
def unban(cid: str, uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_groups import group, need_admin
    c = group(db, cid, u); need_admin(c, u)
    r = db.get(M.GroupBan, (cid, uid))
    if not r: raise HTTPException(404, "Not banned")
    from .routes_groups import role
    rank = {"member": 0, "admin": 1, "owner": 2}
    if rank.get(role(c, r.by), 0) > rank.get(role(c, u.id), 0): raise HTTPException(403, "Only someone ranked at least as high as who banned them can lift it")   # sweep 4
    db.delete(r); db.commit(); return {"banned": False}


@router.get("/conv/{cid}/bans")
def bans(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_groups import group, need_admin
    c = group(db, cid, u); need_admin(c, u)
    rows = list(db.scalars(select(M.GroupBan).where(M.GroupBan.conv_id == cid).order_by(M.GroupBan.at.desc()).limit(500)))
    names = {x.id: x.name for x in db.scalars(select(M.User).where(M.User.id.in_([b.user_id for b in rows] or [""])))}
    return [{"userId": b.user_id, "name": names.get(b.user_id) or "Someone", "reason": b.reason, "at": b.at} for b in rows]
