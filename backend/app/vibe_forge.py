"""VibeForge (R167-06, owner 5 Dec): several people create one Drop together. features.vibeForge, OFF by default.

The author invites people to a Drop as editors; they accept or say no; either side can end it any time. Editors may then do
what the author may do to that Drop's edit tools that ask may_edit() (vibeloop7's timeline routes in video_edit.py call it in
place of the author test: there is ONE versioning model there, PUT with the version read, 409 when someone saved since).
  GET    /posts/{pid}/forge                      the author's and accepted editors' view: who is invited, who edits
  POST   /posts/{pid}/forge/invite {userId}      author only; the person gets one notice; max 8 editors
  POST   /posts/{pid}/forge/accept               the invited person
  DELETE /posts/{pid}/forge/{uid}                the author removes, or the person leaves / says no (always allowed, also OFF)
  GET/PUT /me/forge {off}                        a person can turn invitations off for themselves (default: on)
Rules: both people need the switch on; never between people who blocked each other; an under-18 and an adult only as
friends (adult.may_meet); nobody who turned it off. KV ns "forge", key "<postId>:<editorId>" {status, by, at}: erased with
the editor (BY_PERSON) and with the Drop's author (BY_POST), given in the editor's download. "forge_off" key = user id."""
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

BASE["features"].setdefault("vibeForge", False)
META["vibeForge"] = ("glow", "vibeloop6", "normal", [])
router = APIRouter()
NS, OFF, MAX = "forge", "forge_off", 8


def _on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return bool(feature(db, u, "vibeForge"))


def turned_off(db: Session, uid: str) -> bool:
    r = db.get(M.KV, (OFF, uid)); return bool(r and (r.value or {}).get("off"))


def may_edit(db: Session, p: M.Post | None, u: M.User) -> bool:
    """The one test for "may this person change this Drop's edit": its author, or an editor who accepted, with the switch on
    for both, no block either way, and neither of them turned VibeForge off since."""
    if not p or p.hidden: return False
    if p.author_id == u.id: return True
    from .creator_team import may as team_may      # L1557: an editor on the creator's team (role checked now)
    if team_may(db, p.author_id, u, "posts.edit"): return True
    r = db.get(M.KV, (NS, f"{p.id}:{u.id}"))
    if not r or (r.value or {}).get("status") != "accepted": return False
    a = db.get(M.User, p.author_id)
    from .leaving import blocked_between
    from .adult import may_meet       # checked at every edit, not only at the invite: an under-18 and an adult must still be friends
    return bool(a) and _on(db, u) and _on(db, a) and not blocked_between(db, a.id, u.id) and not turned_off(db, u.id) and may_meet(db, a, u)


def _mine(db: Session, pid: str, u: M.User) -> M.Post:
    p = db.get(M.Post, pid[:40])
    if not p or p.hidden or p.author_id != u.id: raise HTTPException(404, "Post not found")
    return p


def _rows(db: Session, pid: str) -> list[M.KV]:
    return list(db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(pid + ":", autoescape=True))))


@router.get("/posts/{pid}/forge")
def team(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u): raise HTTPException(404, "Not available")
    p = db.get(M.Post, pid[:40])
    if not p or p.hidden: raise HTTPException(404, "Post not found")
    mine = db.get(M.KV, (NS, f"{p.id}:{u.id}"))
    if not may_edit(db, p, u) and not (mine and (mine.value or {}).get("status") in ("invited", "accepted")): raise HTTPException(404, "Post not found")
    out = []
    from .leaving import gone_for
    for r in _rows(db, p.id):
        x = db.get(M.User, r.key.split(":", 1)[1])
        if x and not gone_for(u, x): out.append({"userId": x.id, "handle": x.handle, "name": x.name, "status": (r.value or {}).get("status")})
    return {"author": p.author_id, "editors": out, "max": MAX}


class InviteIn(BaseModel):
    userId: str | None = Field(default=None, max_length=40); handle: str | None = Field(default=None, max_length=31)


@router.post("/posts/{pid}/forge/invite")
def invite(pid: str, b: InviteIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    if not _on(db, u): raise HTTPException(404, "Not available")
    p = _mine(db, pid, u)
    if b.userId: t = db.get(M.User, b.userId)
    elif b.handle:
        from .v2common import find_by_handle
        t = find_by_handle(db, b.handle.strip().lstrip("@"))
    else: t = None
    from .leaving import blocked_between, gone_for
    from .adult import may_meet
    nope = HTTPException(400, "You can't invite this person")
    if not t or t.id == u.id or t.suspended or gone_for(u, t): raise nope       # one plain refusal: who exists isn't told
    if blocked_between(db, u.id, t.id) or not may_meet(db, u, t) or turned_off(db, t.id) or not _on(db, t): raise nope
    r = db.get(M.KV, (NS, f"{p.id}:{t.id}"))
    if r and (r.value or {}).get("status") in ("invited", "accepted"): return {"status": r.value["status"]}
    if r and (r.value or {}).get("status") == "declined": raise nope          # they said no: not again on this Drop
    if sum(1 for x in _rows(db, p.id) if (x.value or {}).get("status") != "declined") >= MAX: raise HTTPException(409, f"Up to {MAX} editors")
    db.add(M.KV(ns=NS, key=f"{p.id}:{t.id}", value={"status": "invited", "by": u.id, "at": M.now_ms()}))
    db.add(M.Notice(user_id=t.id, kind="social", title=f"{u.name} invites you to create a Drop together"[:200], body="Open it to say yes or no.", route="PostDetail", params={"id": p.id, "forgeAsk": True}))
    db.commit(); return {"status": "invited"}


@router.post("/posts/{pid}/forge/accept")
def accept(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u): raise HTTPException(404, "Not available")
    r = db.get(M.KV, (NS, f"{pid[:40]}:{u.id}"))
    if not r or (r.value or {}).get("status") != "invited": raise HTTPException(404, "Invitation not found")
    r.value = {**r.value, "status": "accepted", "at": M.now_ms()}; db.commit(); return {"status": "accepted"}


@router.delete("/posts/{pid}/forge/{uid}")
def remove(pid: str, uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(M.KV, (NS, f"{pid[:40]}:{uid[:40]}")); p = db.get(M.Post, pid[:40])
    if not r or (u.id != uid and (not p or p.author_id != u.id)): raise HTTPException(404, "Not found")
    st = (r.value or {}).get("status")
    if u.id == uid:
        if st == "invited": r.value = {"status": "declined", "at": M.now_ms()}   # a no: the author can't ask again
        else: db.delete(r)          # leaving, or clearing their own "no"
    elif st == "declined": raise HTTPException(404, "Not found")    # only the invitee clears their "no"
    else: db.delete(r)
    db.commit(); return {"removed": True}       # works with the switch off too: leaving is never blocked


class OffIn(BaseModel): off: bool


@router.get("/me/forge")
def my_off(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return {"off": turned_off(db, u.id)}


@router.put("/me/forge")
def set_off(b: OffIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(M.KV, (OFF, u.id))
    if b.off:
        if r: r.value = {"off": True}
        else: db.add(M.KV(ns=OFF, key=u.id, value={"off": True}))
        for x in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.endswith(":" + u.id, autoescape=True))):     # turning it off ends what's open
            if (x.value or {}).get("status") in ("invited", "accepted"): db.delete(x)
    elif r: db.delete(r)
    db.commit(); return {"off": b.off}


def drop_post(db: Session, pid: str):
    for r in _rows(db, pid): db.delete(r)
