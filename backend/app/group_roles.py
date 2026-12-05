"""R164 group roles with permissions and automatic moderation (tab vibeloop9). Switches features.groupRoles and features.groupAutomod, both OFF.

Extends the one group model (routes_groups: owner / admins / members) and group_tools (keyword filter, mute, restrict, log); repeats neither.
Everything is kept in group_tools' kv ns "group_meta" (no migration):
  roles    {name: [perm, ...]}   up to 20 named roles a group's owner or admins define
  roleOf   {uid: name}           a member's role
  automod  {"links": bool, "floodPerMin": int, "hold": bool}
Owner and admins always have every permission. A member without a role has MEMBER_DEFAULT.
A role can take away post / media / links from a member, and can give a member the moderation permissions (mute, pin, delete, review).

Automod (plaintext messages only; an end-to-end encrypted group keeps its rules in the app):
  links       a message with a web link is refused, or held for review when hold is on
  floodPerMin more messages than this from one member in a minute are refused (counted in the shared rate limiter, so every server agrees)
  held messages wait in kv ns "groupHeld" (newest 200 per group) for an admin or a member with "review" to post or drop."""
import re
from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from . import models as M
from .security import current_user

from .feature_registry import META
BASE["features"].setdefault("groupRoles", False); META["groupRoles"] = ("hush", "vibeloop9", "normal", [])
BASE["features"].setdefault("groupAutomod", False); META["groupAutomod"] = ("hush", "vibeloop9", "normal", [])
router = APIRouter()

PERMS = ("post", "media", "links", "pin", "delete", "mute", "review", "invite")
MEMBER_DEFAULT = {"post", "media", "links", "invite"}
MAX_ROLES, MAX_HELD = 20, 200
LINK = re.compile(r"(https?://|www\.)\S+|\b[\w-]+\.(com|in|net|org|io|me|ly|xyz|app|co)\b", re.I)


def _tools(): from . import group_tools as T; return T
def _groups(): from . import routes_groups as RG; return RG


def _on(db: Session, u: M.User, key: str) -> bool:
    from .realtime import feature
    return feature(db, u, key)


def perms(c: M.Conv, uid: str, d: dict) -> set[str]:
    """What this member may do in this group (d = group_tools.meta)."""
    if _groups().role(c, uid) in ("owner", "admin"): return set(PERMS)
    name = (d.get("roleOf") or {}).get(uid)
    return set((d.get("roles") or {}).get(name, MEMBER_DEFAULT)) if name else set(MEMBER_DEFAULT)


def may(db: Session, c: M.Conv, u: M.User, perm: str) -> bool:
    """group_tools.admin asks this when a non-admin tries a moderation action: only with groupRoles on and a role that gives it."""
    if not _on(db, u, "groupRoles"): return False
    return perm in perms(c, u.id, _tools().meta(db, c.id))


def check(db: Session, c: M.Conv, u: M.User, text: str | None, encrypted: bool, d: dict, attachment: bool = False):
    """Called from group_tools.check_send for members (not owner/admins)."""
    if _on(db, u, "groupRoles") and d.get("roleOf", {}).get(u.id):
        p = perms(c, u.id, d)
        if "post" not in p: raise HTTPException(403, "Your role in this group can't post")
        if attachment and "media" not in p: raise HTTPException(403, "Your role in this group can't share photos or files")
        if text and not encrypted and "links" not in p and LINK.search(text): raise HTTPException(403, "Your role in this group can't share links")
    am = d.get("automod") or {}
    if not am or not _on(db, u, "groupAutomod"): return
    if (n := int(am.get("floodPerMin") or 0)) > 0:
        from .ratelimit import limiter
        if limiter.hit(f"gflood:{c.id}:{u.id}", n, 60): raise HTTPException(429, "Slow down: this group limits how fast one person can post")
    if am.get("links") and text and not encrypted and LINK.search(text):
        if am.get("hold"):
            _hold(db, c.id, u.id, text); db.commit()
            raise HTTPException(202, "Held for review: an admin of this group will look at it")
        raise HTTPException(403, "This group doesn't allow links")


def _held(db: Session, cid: str) -> list:
    r = db.get(M.KV, ("groupHeld", cid)); return list(r.value.get("items", [])) if r else []


def _hold(db: Session, cid: str, uid: str, text: str):
    items = _held(db, cid) + [{"id": M.nid("gh"), "by": uid, "text": text[:4000], "at": M.now_ms()}]
    db.merge(M.KV(ns="groupHeld", key=cid, value={"items": items[-MAX_HELD:]}))


def _staff(db: Session, cid: str, u: M.User, perm: str) -> M.Conv:
    RG = _groups(); c = RG.group(db, cid, u)
    if RG.role(c, u.id) not in ("owner", "admin") and not may(db, c, u, perm): raise HTTPException(403, "Only group admins can do that")
    return c


@router.put("/conv/{cid}/group/roles")
def put_roles(cid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """{"roles": {name: [perm]}, "roleOf": {uid: name|null}}: owner and admins only."""
    if not _on(db, u, "groupRoles"): raise HTTPException(403, "Group roles are turned off")
    RG = _groups(); c = RG.group(db, cid, u); RG.need_admin(c, u); T = _tools(); d = T.meta(db, cid)
    if "roles" in b:
        r = b["roles"]
        from .group_boost import extra
        most = MAX_ROLES + extra(db, c, "Roles")      # boost levels give more (admin settings)
        if not isinstance(r, dict) or len(r) > most: raise HTTPException(400, f"Up to {most} roles")
        clean = {}
        for name, ps in r.items():
            name = str(name).strip()[:24]
            if not name or not isinstance(ps, list) or any(p not in PERMS for p in ps): raise HTTPException(400, f"Permissions are: {', '.join(PERMS)}")
            clean[name] = sorted(set(ps))
        d["roles"] = clean
    if "roleOf" in b:
        if not isinstance(b["roleOf"], dict): raise HTTPException(400, "roleOf is {member: role}")
        ro = dict(d.get("roleOf") or {})
        for uid, name in b["roleOf"].items():
            if uid not in c.members or RG.role(c, uid) in ("owner", "admin"): raise HTTPException(400, "Roles are for members (owner and admins have every permission)")
            if name is None: ro.pop(uid, None)
            elif name not in (d.get("roles") or {}): raise HTTPException(400, f"No role called {name}")
            else: ro[uid] = name
        d["roleOf"] = ro
    d["roleOf"] = {k: v for k, v in (d.get("roleOf") or {}).items() if v in (d.get("roles") or {}) and k in c.members}
    T.log(db, d, u.id, "roles", detail=f"{len(d.get('roles') or {})} roles"); T.save(db, cid, d); db.commit()
    return {"roles": d.get("roles") or {}, "roleOf": d["roleOf"], "perms": list(PERMS)}


@router.get("/conv/{cid}/group/roles")
def get_roles(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    RG = _groups(); c = RG.group(db, cid, u); d = _tools().meta(db, cid)
    return {"on": _on(db, u, "groupRoles"), "roles": d.get("roles") or {}, "roleOf": d.get("roleOf") or {}, "perms": list(PERMS), "mine": sorted(perms(c, u.id, d))}


@router.put("/conv/{cid}/group/automod")
def put_automod(cid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """{"links": bool, "floodPerMin": 0-120, "hold": bool}: owner and admins only."""
    if not _on(db, u, "groupAutomod"): raise HTTPException(403, "Automatic moderation is turned off")
    RG = _groups(); c = RG.group(db, cid, u); RG.need_admin(c, u); T = _tools(); d = T.meta(db, cid)
    f = b.get("floodPerMin", 0)
    if not isinstance(f, int) or not 0 <= f <= 120: raise HTTPException(400, "floodPerMin 0-120")
    d["automod"] = {"links": bool(b.get("links")), "floodPerMin": f, "hold": bool(b.get("hold"))}
    T.log(db, d, u.id, "automod", detail=str(d["automod"])); T.save(db, cid, d); db.commit(); return d["automod"]


@router.get("/conv/{cid}/group/held")
def held(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _staff(db, cid, u, "review"); return {"items": _held(db, cid)[::-1]}


@router.post("/conv/{cid}/group/held/{hid}")
def decide(cid: str, hid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """{"post": true} posts it as its writer wrote it; {"post": false} drops it. Either way it leaves the queue."""
    c = _staff(db, cid, u, "review"); items = _held(db, cid); it = next((x for x in items if x["id"] == hid), None)
    if not it: raise HTTPException(404, "Not in the review queue")
    db.merge(M.KV(ns="groupHeld", key=cid, value={"items": [x for x in items if x["id"] != hid]}))
    T = _tools(); d = T.meta(db, cid); T.log(db, d, u.id, "held.post" if b.get("post") else "held.drop", it["by"]); T.save(db, cid, d)
    if b.get("post") and it["by"] in c.members:
        from .routes_chat import add_message, publish_msg
        writer = db.get(M.User, it["by"]); m = add_message(db, c, writer, "text", it["text"]); db.commit(); publish_msg(db, c, m)
        return {"posted": m.id}
    db.commit(); return {"dropped": hid}
