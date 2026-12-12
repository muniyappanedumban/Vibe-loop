"""Creator team roles (gap L1557, 11 Dec): a creator gives other people a role on their account. features.creatorTeams, OFF by default.

Roles: viewer (sees the account's insights), analyst (viewer + exports the insights), editor (analyst + the creator's Drops' edit tools: the
same as a VibeForge editor through vibe_forge.may_edit, i.e. photos and the edit timeline, never the caption or the post itself). The creator stays the only owner; nobody on the team can post as them, see their messages,
touch money or change the team.
  GET    /me/team                         the creator's team, and the accounts I'm on
  POST   /me/team/invite {userId|handle, role}   the creator; the person gets one notice; max 10 people
  POST   /me/team/of/{oid}/accept         the invited person
  PATCH  /me/team/{uid} {role}            the creator changes a role
  DELETE /me/team/{uid}                   the creator removes someone (also OFF)
  DELETE /me/team/of/{oid}                the person leaves, or says no (also OFF: leaving is never blocked)
Rules: both people need the switch on; never between people who blocked each other; an under-18 and an adult only as friends
(adult.may_meet), checked again at every use. KV ns "creator_team", key "<creatorId>:<memberId>" {role, status, by, at}: erased with
either person (erase_extra BY_PERSON), in both people's download (export_kv)."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .feature_registry import META
from .db import get_db
from . import models as M
from .security import current_user
from .ratelimit import write_limit

BASE["features"].setdefault("creatorTeams", False)
META["creatorTeams"] = ("glow", "vibeloop6", "normal", [])
router = APIRouter()
NS, MAX = "creator_team", 10
Role = Literal["viewer", "analyst", "editor"]
PERMS: dict[str, frozenset[str]] = {
    "viewer": frozenset({"insights.read"}),
    "analyst": frozenset({"insights.read", "insights.export"}),
    "editor": frozenset({"insights.read", "insights.export", "posts.edit", "scripts.edit"}),   # scripts.edit: L1257 Script Together
}


def _on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return bool(u) and bool(feature(db, u, "creatorTeams"))


def _ok_pair(db: Session, a: M.User, b: M.User) -> bool:
    from .leaving import blocked_between
    from .adult import may_meet
    return not b.suspended and not blocked_between(db, a.id, b.id) and may_meet(db, a, b)


def role_of(db: Session, creator_id: str, u: M.User) -> str | None:
    """The accepted role this person has on that creator's account, re-checked now (switch, blocks, age); None if none."""
    r = db.get(M.KV, (NS, f"{creator_id}:{u.id}"))
    if not r or (r.value or {}).get("status") != "accepted": return None
    c = db.get(M.User, creator_id)
    if not c or not _on(db, c) or not _on(db, u) or not _ok_pair(db, c, u): return None
    return (r.value or {}).get("role")


def may(db: Session, creator_id: str, u: M.User, perm: str) -> bool:
    """The one test: the creator always; a team member only for the permissions of their role."""
    if u.id == creator_id: return True
    role = role_of(db, creator_id, u)
    return bool(role) and perm in PERMS.get(role, frozenset())


class InviteIn(BaseModel):
    userId: str | None = Field(default=None, max_length=40); handle: str | None = Field(default=None, max_length=40); role: Role


class RoleIn(BaseModel):
    role: Role


def _rows(db: Session, creator_id: str) -> list[M.KV]:
    return list(db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(creator_id + ":", autoescape=True))))


@router.get("/me/team")
def my_team(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u): raise HTTPException(404, "Not available")
    from .leaving import gone_for          # a person who is leaving, deactivated or suspended isn't named here
    def card(uid: str, r: M.KV):
        x = db.get(M.User, uid)
        if not x or gone_for(u, x): return None
        return {"id": uid, "handle": x.handle, "name": x.name, "role": r.value.get("role"), "status": r.value.get("status")}
    live = ("invited", "accepted")
    team = [c for r in _rows(db, u.id) if (r.value or {}).get("status") in live and (c := card(r.key.split(":", 1)[1], r))]
    on = [c for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.endswith(":" + u.id, autoescape=True)))
          if (r.value or {}).get("status") in live and (c := card(r.key.split(":", 1)[0], r))]
    return {"team": team, "on": on, "max": MAX}


@router.post("/me/team/invite")
def invite(b: InviteIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    if not _on(db, u): raise HTTPException(404, "Not available")
    if b.userId: t = db.get(M.User, b.userId)
    elif b.handle:
        from .v2common import find_by_handle
        t = find_by_handle(db, b.handle.strip().lstrip("@"))
    else: t = None
    from .leaving import gone_for
    nope = HTTPException(400, "You can't add this person")
    if not t or t.id == u.id or gone_for(u, t) or not _on(db, t) or not _ok_pair(db, u, t): raise nope   # one plain refusal
    r = db.get(M.KV, (NS, f"{u.id}:{t.id}"))
    if r and (r.value or {}).get("status") in ("invited", "accepted"): return {"status": r.value["status"], "role": r.value.get("role")}
    if r and (r.value or {}).get("status") == "declined": raise nope          # they said no: not again
    if sum(1 for x in _rows(db, u.id) if (x.value or {}).get("status") in ("invited", "accepted")) >= MAX: raise HTTPException(409, f"Up to {MAX} people")
    db.add(M.KV(ns=NS, key=f"{u.id}:{t.id}", value={"role": b.role, "status": "invited", "by": u.id, "at": M.now_ms()}))
    db.add(M.Notice(user_id=t.id, kind="social", title=f"{u.name} invites you to their creator team as {b.role}"[:200], body="Open it to say yes or no.", route="CreatorTeam", params={"of": u.id}))
    db.commit(); return {"status": "invited", "role": b.role}


@router.post("/me/team/of/{oid}/accept")
def accept(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u): raise HTTPException(404, "Not available")
    r = db.get(M.KV, (NS, f"{oid[:40]}:{u.id}"))
    if not r or (r.value or {}).get("status") != "invited": raise HTTPException(404, "Invitation not found")
    c = db.get(M.User, oid[:40])
    if not c or not _on(db, c) or not _ok_pair(db, c, u): raise HTTPException(404, "Invitation not found")   # blocked or switched off since: never stored as accepted
    r.value = {**r.value, "status": "accepted", "at": M.now_ms()}; db.commit(); return {"status": "accepted", "role": r.value.get("role")}


@router.patch("/me/team/{uid}")
def set_role(uid: str, b: RoleIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u): raise HTTPException(404, "Not available")
    r = db.get(M.KV, (NS, f"{u.id}:{uid[:40]}"))
    if not r or (r.value or {}).get("status") not in ("invited", "accepted"): raise HTTPException(404, "Not found")
    r.value = {**r.value, "role": b.role, "at": M.now_ms()}; db.commit(); return {"role": b.role}


@router.delete("/me/team/{uid}")
def remove(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(M.KV, (NS, f"{u.id}:{uid[:40]}"))
    if not r or (r.value or {}).get("status") == "declined": raise HTTPException(404, "Not found")     # only the invitee clears a "no"
    db.delete(r); db.commit(); return {"removed": True}       # works with the switch off too


@router.delete("/me/team/of/{oid}")
def leave(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(M.KV, (NS, f"{oid[:40]}:{u.id}"))
    if not r: raise HTTPException(404, "Not found")
    if (r.value or {}).get("status") == "invited": r.value = {**r.value, "status": "declined", "at": M.now_ms()}    # a no: not asked again
    else: db.delete(r)          # leaving, or clearing their own "no"
    db.commit(); return {"left": True}       # leaving is never blocked
