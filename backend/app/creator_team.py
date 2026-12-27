"""Creator team roles (gap L1557, 11 Dec): a creator gives other people a role on their account. features.creatorTeams, OFF by default.

Roles: viewer (sees the account's insights), analyst (viewer + exports the insights), editor (analyst + the creator's Drops' edit tools: the
same as a VibeForge editor through vibe_forge.may_edit, i.e. photos and the edit timeline, never the caption or the post itself). The creator stays the only owner; nobody on the team can post as them, see their messages,
touch money or change the team.
16 Dec (RAJI platform row M14): a fourth role, agency (creatorAgency, OFF): somebody who looks after several creators. It has no fixed rights: the creator ticks each one
(`can`), may change them or end it at any time, and money stays with the creator. GET /me/agency lists the creators I look after; GET /me/agency/{oid}/enquiries their brand
enquiries (without the brand's email), where the creator allowed it. A quotation an agency writes is only a draft (creator_deals).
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
BASE["features"].setdefault("creatorAgency", False)
META["creatorAgency"] = ("glow", "vibeloop3", "normal", ["creatorTeams"])
router = APIRouter()
NS, MAX = "creator_team", 10
Role = Literal["viewer", "analyst", "editor", "agency"]
PERMS: dict[str, frozenset[str]] = {
    "viewer": frozenset({"insights.read"}),
    "analyst": frozenset({"insights.read", "insights.export"}),
    "editor": frozenset({"insights.read", "insights.export", "posts.edit", "scripts.edit"}),   # scripts.edit: L1257 Script Together
}
AGENCY = ("insights.read", "insights.export", "posts.edit", "brands.read", "brands.quote")   # all an agency can ever be given
Can = Literal["insights.read", "insights.export", "posts.edit", "brands.read", "brands.quote"]


def _on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return bool(u) and bool(feature(db, u, "creatorTeams"))


def _agency_on(db: Session, *people: M.User) -> bool:
    from .realtime import feature
    return all(feature(db, x, "creatorAgency") is True for x in people)


def _can(b) -> list[str]:
    """The rights ticked for an agency, in one order. To export or to write a quotation one must also see."""
    if b.role != "agency": return []
    s = set(b.can); s |= {"insights.read"} if "insights.export" in s else set(); s |= {"brands.read"} if "brands.quote" in s else set()
    return [p for p in AGENCY if p in s]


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
    role = (r.value or {}).get("role")
    return None if role == "agency" and not _agency_on(db, c, u) else role


def may(db: Session, creator_id: str, u: M.User, perm: str) -> bool:
    """The one test: the creator always; a team member only for the permissions of their role."""
    if u.id == creator_id: return True
    role = role_of(db, creator_id, u)
    if role == "agency":
        r = db.get(M.KV, (NS, f"{creator_id}:{u.id}")); return perm in AGENCY and perm in (r.value.get("can") or [])
    return bool(role) and perm in PERMS.get(role, frozenset())


class InviteIn(BaseModel):
    userId: str | None = Field(default=None, max_length=40); handle: str | None = Field(default=None, max_length=40); role: Role; can: list[Can] = Field(default_factory=list, max_length=5)


class RoleIn(BaseModel):
    role: Role; can: list[Can] = Field(default_factory=list, max_length=5)


def _rows(db: Session, creator_id: str) -> list[M.KV]:
    return list(db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(creator_id + ":", autoescape=True))))


@router.get("/me/team")
def my_team(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u): raise HTTPException(404, "Not available")
    from .leaving import gone_for          # a person who is leaving, deactivated or suspended isn't named here
    def card(uid: str, r: M.KV):
        x = db.get(M.User, uid)
        if not x or gone_for(u, x): return None
        return {"id": uid, "handle": x.handle, "name": x.name, "role": r.value.get("role"), "status": r.value.get("status"), **({"can": r.value.get("can") or []} if r.value.get("role") == "agency" else {})}
    live = ("invited", "accepted")
    team = [c for r in _rows(db, u.id) if (r.value or {}).get("status") in live and (c := card(r.key.split(":", 1)[1], r))]
    on = [c for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.endswith(":" + u.id, autoescape=True)))
          if (r.value or {}).get("status") in live and (c := card(r.key.split(":", 1)[0], r))]
    return {"team": team, "on": on, "max": MAX, "agency": _agency_on(db, u)}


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
    if not t or t.id == u.id or gone_for(u, t) or not _on(db, t) or not _ok_pair(db, u, t) or (b.role == "agency" and not _agency_on(db, u, t)): raise nope   # one plain refusal
    r = db.get(M.KV, (NS, f"{u.id}:{t.id}"))
    if r and (r.value or {}).get("status") in ("invited", "accepted"): return {"status": r.value["status"], "role": r.value.get("role")}
    if r and (r.value or {}).get("status") == "declined": raise nope          # they said no: not again
    if sum(1 for x in _rows(db, u.id) if (x.value or {}).get("status") in ("invited", "accepted")) >= MAX: raise HTTPException(409, f"Up to {MAX} people")
    db.add(M.KV(ns=NS, key=f"{u.id}:{t.id}", value={"role": b.role, "status": "invited", "by": u.id, "at": M.now_ms(), **({"can": _can(b)} if b.role == "agency" else {})}))
    db.add(M.Notice(user_id=t.id, kind="social", title=(f"{u.name} asks you to look after their account as an agency" if b.role == "agency" else f"{u.name} invites you to their creator team as {b.role}")[:200], body="Open it to say yes or no.", route="CreatorTeam", params={"of": u.id}))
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
    if b.role == "agency":
        t = db.get(M.User, uid[:40])
        if not _agency_on(db, u) or (r.value.get("role") != "agency" and not (t and _agency_on(db, t))): raise HTTPException(400, "The agency role is not available")
    elif r.value.get("role") == "agency" and r.value.get("status") == "accepted": raise HTTPException(409, "End the agency first, then invite them to the team")   # they said yes to something else
    if r.value.get("status") == "accepted" and b.role == "agency" and r.value.get("role") != "agency": raise HTTPException(409, "Remove them first, then invite them as an agency")
    r.value = {**{k: v for k, v in r.value.items() if k != "can"}, "role": b.role, "at": M.now_ms(), **({"can": _can(b)} if b.role == "agency" else {})}; db.commit(); return {"role": b.role, "can": _can(b)}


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


# ---------------------------------------------------------------- the agency's own page (creatorAgency)
@router.get("/me/agency")
def my_creators(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The creators I look after, with only what each of them allowed."""
    if not _on(db, u) or not _agency_on(db, u): raise HTTPException(404, "Not available")
    from sqlalchemy import func
    from .leaving import gone_for
    since = M.now_ms() - 30 * 86_400_000; out = []
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.endswith(":" + u.id, autoescape=True))):
        c = db.get(M.User, r.key.split(":", 1)[0])
        if gone_for(u, c) or role_of(db, c.id, u) != "agency": continue
        x = {"id": c.id, "name": c.name, "handle": c.handle, "can": r.value.get("can") or []}
        if may(db, c.id, u, "insights.read"):
            n, v = db.execute(select(func.count(), func.sum(M.Post.views)).where(M.Post.author_id == c.id, M.Post.hidden == False, M.Post.publish_at.is_(None), M.Post.audience == "public", M.Post.at >= since)).one()  # noqa: E712
            x |= {"drops30": n, "views30": int(v or 0), "followers": db.scalar(select(func.count()).select_from(M.Edge).where(M.Edge.kind == "follow", M.Edge.target == c.id)) or 0}
        out.append(x)
    return {"creators": sorted(out, key=lambda x: x["name"].lower())}


@router.get("/me/agency/{oid}/enquiries")
def creator_enquiries(oid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    c = db.get(M.User, oid[:40])
    if not c or role_of(db, c.id, u) != "agency" or not may(db, c.id, u, "brands.read") or not feature(db, c, "brandEnquiries"): raise HTTPException(404, "Not found")
    from .creator_deals import agency_enquiries, quotes_on
    return {"items": agency_enquiries(db, c), "mayQuote": may(db, c.id, u, "brands.quote") and quotes_on(db, c) and quotes_on(db, u)}


# ---------------------------------------------------------------- staff: the agency links (27 Dec). A plain list and a way to end one; nothing else is decided here.
from .perms import perm
from .security import audit


def _card(x: M.User | None, i: str) -> dict: return {"id": i, "handle": x.handle if x else None, "name": x.name if x else "(gone)"}      # staff see the two sides of a link; no rule of a stranger applies here


def _link(db: Session, r: M.KV) -> dict:
    cid, aid = r.key.split(":", 1); c, a = db.get(M.User, cid), db.get(M.User, aid); v = r.value or {}
    return {"creator": _card(c, cid), "agency": _card(a, aid), "status": v.get("status"), "can": v.get("can") or [], "at": v.get("at"), "live": bool(c and a and role_of(db, cid, a) == "agency")}


@router.get("/admin/agency-links")
def agency_links(q: str | None = None, a: M.User = Depends(perm("campaigns.read")), db: Session = Depends(get_db)):
    """Every agency link, invited or accepted; live = it works right now (switches on, nobody blocked or suspended). q narrows by handle or name."""
    rows = [_link(db, r) for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["role"].as_string() == "agency").order_by(M.KV.key).limit(1000)) if (r.value or {}).get("status") in ("invited", "accepted")]
    if q:
        w = q.strip().lstrip("@").lower()
        rows = [x for x in rows if any(w in str(p.get(k) or "").lower() for p in (x["creator"], x["agency"]) for k in ("handle", "name", "id"))]
    return {"items": rows, "total": len(rows)}


class EndLinkIn(BaseModel): reason: str = Field(min_length=5, max_length=300)


@router.post("/admin/agency-links/{cid}/{aid}/end")
def end_agency_link(cid: str, aid: str, b: EndLinkIn, a: M.User = Depends(perm("campaigns.write")), db: Session = Depends(get_db)):
    """Staff end one link. Both sides are told, with the reason; the line goes into the audit log. The creator may invite the agency again."""
    r = db.get(M.KV, (NS, f"{cid[:40]}:{aid[:40]}"))
    if not r or (r.value or {}).get("role") != "agency": raise HTTPException(404, "Link not found")
    why = b.reason.strip(); db.delete(r)
    for uid, text in ((cid[:40], "LoopVib ended your agency link"), (aid[:40], "LoopVib ended an agency link of yours")):
        if db.get(M.User, uid): db.add(M.Notice(user_id=uid, kind="social", title=text, body=why[:300], route="CreatorTeam"))
    audit(db, a.handle, "agency_link.end", f"{cid[:40]}:{aid[:40]} {why}"[:300]); db.commit(); return {"ended": True}
