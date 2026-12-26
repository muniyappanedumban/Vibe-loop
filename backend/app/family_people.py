"""A family of people (owner's module 46, 17 Dec). features.familyPeople, OFF. Not routes_app_family: that is the list of our own apps.

Every member keeps an account, ID, profile and status of their own. The main person asks a friend, the other says yes first; anyone leaves at any time, also with the switch off.
Nobody sees anything of another member unless that member shares it, one thing at a time, and only to this family. Never messages, calls, places, sign-in data or numbers: SHOWS is the whole list.
  GET    /family                      my family, or who asked me; what I share and what others share with me
  PUT    /family/asks {handle, rel}   the main person asks a friend
  POST   /family/{owner}/answer {yes}     DELETE /family/{uid}   the main person takes somebody off, or a member leaves (uid: the main person)
  PUT    /family/share {item, on}         my own choice, one thing at a time, for the family I am in ({share: [...]}, the whole list, is for older apps)
  PUT    /family/{uid}/rel {rel}          the main person writes what somebody is to them
  GET|PUT /admin/family {shares, reason}  what may be shared at all; counts, no names
  GET    /admin/users/{uid}/family        for one person: in a family or not, how many, on hold. PUT {hold, reason}: the family is shut until it is lifted; DELETE ?reason= : staff take the person out
Places in one plan stay where they are (plan_extras: the seats of a plan, My plan). Money parts come from vibeloop5: SHOWS[key] = fn.
KV "family": {owner} = {at, hold, why, share}, {owner}:{member} = {state asked|yes, rel, share, at}. Each goes with its person (erase_extra.BY_PERSON)."""
from typing import Callable, Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, StrictBool
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["family"]); NS = "family"
BASE["features"].setdefault("familyPeople", False); META["familyPeople"] = ("core", "vibeloop6", "normal", [])
RELS = ("partner", "parent", "child", "brother_sister", "grandparent", "other")


def _plan(db: Session, p: M.User) -> dict | None:
    from .routes_subs import current_sub, entitled
    s = current_sub(db, p.id); plan = db.get(M.Plan, s.plan_id) if s and entitled(s) else None
    return {"name": plan.name, "until": s.renews_at} if plan else None

# key -> what is shown of a member to the family. A short dict, or None when there is nothing. Another file adds its own here; without one it can't be chosen.
SHOWS: dict[str, Callable[[Session, M.User], dict | None]] = {"plan": _plan}


def _on(db: Session, u: M.User | None) -> bool:
    from .feature_center import may
    return may(db, u, "familyPeople")
def _need(db: Session, u: M.User) -> None:
    if not _on(db, u): raise HTTPException(404, "Not available")
def _cfg(db: Session) -> list[str]:
    r = db.get(M.KV, ("appcfg", "familyPeople")); v = (r.value or {}).get("shares") if r else None
    return [k for k in SHOWS if v is None or k in v]
def _most(db: Session) -> int:
    from .user_app import setting
    return int(setting(db, "limits.familyPeople"))
def _here(db: Session, a: M.User, b: M.User | None) -> bool:
    """Neither blocked, suspended nor leaving. Not "still friends": who unfollows a parent hasn't left the family."""
    from .leaving import gone_for
    from .v2common import blocked_between
    return bool(b and not b.suspended and not gone_for(a, b) and not blocked_between(db, a.id, b.id))
def _members(db: Session, owner: str) -> list[M.KV]:
    return list(db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(f"{owner}:", autoescape=True)).order_by(M.KV.key).limit(200)))
def _of(db: Session, uid: str) -> list[M.KV]:
    return list(db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.endswith(f":{uid}", autoescape=True)).order_by(M.KV.key).limit(100)))
def home(db: Session, uid: str) -> str | None:
    """The main person of the family this person is in (their own ID when it is theirs), or None."""
    if r := next((r for r in _of(db, uid) if r.value.get("state") == "yes"), None): return r.key.split(":")[0]
    return uid if _members(db, uid) else None
def _lock(db: Session, *uids: str) -> None:
    for uid in sorted(set(uids)): db.execute(select(M.User.id).where(M.User.id == uid).with_for_update())      # one family for one person, also with two taps at once
def _tell(db: Session, to: str, title: str, body: str) -> None: db.add(M.Notice(user_id=to, kind="account", title=title[:120], body=body, route="FamilyPeople", params={}))


def shown(db: Session, u: M.User) -> dict:
    ok = _cfg(db); oid = home(db, u.id); asks = []
    for r in _of(db, u.id):
        p = db.get(M.User, r.key.split(":")[0])
        if r.value.get("state") == "asked" and _here(db, u, p): asks.append({"id": p.id, "name": p.name or p.handle, "handle": p.handle, "rel": r.value.get("rel")})
    out = {"asks": asks, "family": None, "canShare": ok, "most": _most(db), "rels": list(RELS)}
    if not oid: return out
    top = db.get(M.KV, (NS, oid)); t = (top.value if top else None) or {}; held = bool(t.get("hold")); rows = []
    for uid, v in [(oid, {"state": "yes", "rel": None, "share": t.get("share")}), *((r.key.split(":")[1], r.value) for r in _members(db, oid))]:
        p = db.get(M.User, uid)
        if uid != u.id and not _here(db, u, p): continue
        if v.get("state") != "yes" and u.id != oid: continue      # whom the main person asked is between the two until the yes
        share = [k for k in v.get("share") or [] if k in ok]
        rows.append({"id": uid, "name": p.name or p.handle, "handle": p.handle, "main": uid == oid, "me": uid == u.id, "state": v.get("state"), "rel": v.get("rel"), "share": share if uid == u.id else [],
                     "shows": {} if held or uid == u.id or v.get("state") != "yes" or not _on(db, p) else {k: x for k in share if (x := SHOWS[k](db, p)) is not None}})
    return {**out, "family": {"main": oid, "mine": oid == u.id, "hold": held, "members": rows}}


@router.get("/family")
def get_family(u: M.User = Depends(current_user), db: Session = Depends(get_db)): _need(db, u); return shown(db, u)


class AskIn(BaseModel): handle: str = Field(min_length=2, max_length=60); rel: Literal[RELS] = "other"  # type: ignore[valid-type]
@router.put("/family/asks")
def ask(b: AskIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    """One answer for "no such person", "not your friend" and "in another family": nothing is learnt by guessing names."""
    from .adult import is_known_adult
    from .v2common import are_friends
    _need(db, u)
    if not is_known_adult(u): raise HTTPException(403, "A family is started by somebody aged 18 or over")
    t = db.scalar(select(M.User).where(M.User.handle == ("@" + b.handle.strip().lstrip("@")).lower()))
    if not t or t.id == u.id or not _here(db, u, t) or not are_friends(db, u.id, t.id) or not _on(db, t): raise HTTPException(404, "Choose one of your friends")
    _lock(db, u.id, t.id); oid = home(db, u.id)
    if oid not in (None, u.id): raise HTTPException(409, "You are in another family. Leave it first")
    if db.get(M.KV, (NS, f"{u.id}:{t.id}")): db.commit(); return shown(db, u)
    top = kv_lock(db, NS, u.id); v = dict(top.value or {})
    if v.get("hold"): raise HTTPException(409, "Your family is on hold. Write to Help")
    if len(_members(db, u.id)) + 1 >= _most(db): raise HTTPException(409, "Your family is full. Take somebody off first")
    top.value = {"at": M.now_ms(), **v}
    db.add(M.KV(ns=NS, key=f"{u.id}:{t.id}", value={"state": "asked", "rel": b.rel, "share": [], "at": M.now_ms()}))
    _tell(db, t.id, f"{u.name or u.handle} asks you into their family", "Say yes or no. They see nothing of you unless you share it, and you can leave any time.")
    audit(db, u.handle, "family.ask", t.id); db.commit(); return shown(db, u)


class YesIn(BaseModel): yes: StrictBool
@router.post("/family/{uid}/answer")
def answer(uid: str, b: YesIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """No always works. Yes: not for somebody who has a family; under 18 only with the parent's or guardian's consent, as everything else."""
    _lock(db, u.id, uid[:40]); r = db.get(M.KV, (NS, f"{uid[:40]}:{u.id}"), with_for_update=True, populate_existing=True)
    if not b.yes:
        if r and r.value.get("state") == "asked": db.delete(r)
        db.commit(); return {"state": None}
    _need(db, u)
    from .routes_trust import consent_block
    consent_block(db, u); o = db.get(M.User, uid[:40])
    if not r or not _here(db, u, o): raise HTTPException(404, "Nothing to answer")
    if r.value.get("state") == "yes": db.commit(); return shown(db, u)
    if home(db, u.id): raise HTTPException(409, "You are in a family already. Leave it first")
    r.value = {**r.value, "state": "yes", "at": M.now_ms()}; _tell(db, o.id, f"{u.name or u.handle} is in your family now", ""); db.commit(); return shown(db, u)


class ShareIn(BaseModel): item: str | None = Field(None, max_length=20); on: StrictBool | None = None; share: list[str] | None = Field(None, max_length=20)
@router.put("/family/share")
def share(b: ShareIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """One thing on or off; the rest stays as it is here, whatever the app remembers. Taking something back always works; only adding needs the switch."""
    if (b.item is None or b.on is None) == (b.share is None): raise HTTPException(422, "Say what to share, and on or off")
    oid = home(db, u.id)
    if not oid: raise HTTPException(404, "You are in no family")
    r = kv_lock(db, NS, oid if oid == u.id else f"{oid}:{u.id}"); v = dict(r.value or {}); had = set(v.get("share") or []); want = set(b.share) if b.share is not None else had | {b.item} if b.on else had - {b.item}
    if want - had:
        _need(db, u)
        if want - had - set(_cfg(db)): raise HTTPException(404, "This can't be shared")
    r.value = {**v, "share": sorted(want)}; db.commit(); return shown(db, u)


class RelIn(BaseModel): rel: Literal[RELS]  # type: ignore[valid-type]
@router.put("/family/{uid}/rel")
def set_rel(uid: str, b: RelIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); r = db.get(M.KV, (NS, f"{u.id}:{uid[:40]}"), with_for_update=True, populate_existing=True)
    if not r: raise HTTPException(404, "Not in your family")
    r.value = {**r.value, "rel": b.rel}; db.commit(); return shown(db, u)


def _end(db: Session, owner: str, member: str) -> bool:
    r = db.get(M.KV, (NS, f"{owner}:{member}"), with_for_update=True, populate_existing=True)
    if r: db.delete(r); db.flush()
    if not _members(db, owner) and (t := db.get(M.KV, (NS, owner))) and not (t.value or {}).get("hold"): db.delete(t)      # nobody left: no family
    return bool(r)

@router.delete("/family/{uid}")
def leave(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Either side, at any time, also with the switch off. What was shared is gone at once."""
    _lock(db, u.id, uid[:40]); mine, theirs = _end(db, u.id, uid[:40]), _end(db, uid[:40], u.id)
    if theirs: _tell(db, uid[:40], f"{u.name or u.handle} left your family", "")
    elif mine: _tell(db, uid[:40], "You are not in the family any more", "What you shared there is gone.")
    db.commit(); return {"ok": True}


# ---------------------------------------------------------------- staff
class CfgIn(BaseModel): shares: list[str] = Field(max_length=20); reason: str = Field(min_length=5, max_length=300)
@router.get("/admin/family")
def admin_family(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)):
    top = select(func.count()).select_from(M.KV).where(M.KV.ns == NS); st = M.KV.value["state"].as_string()
    return {"can": list(SHOWS), "shares": _cfg(db), "most": _most(db), "families": db.scalar(select(func.count(func.distinct(func.split_part(M.KV.key, ":", 1)))).where(M.KV.ns == NS, st == "yes")),
            "members": db.scalar(top.where(st == "yes")), "waiting": db.scalar(top.where(st == "asked")), "onHold": db.scalar(top.where(M.KV.value["hold"].as_boolean().is_(True)))}
@router.put("/admin/family")
def put_admin_family(b: CfgIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    if x := set(b.shares) - set(SHOWS): raise HTTPException(422, f"Not something a family can share: {sorted(x)[0][:40]}")
    from .kvutil import kv_put
    kv_put(db, "appcfg", "familyPeople", {"shares": sorted(set(b.shares))}); audit(db, a.handle, "family.rules", f"{sorted(set(b.shares))}: {b.reason}"[:300]); db.commit(); return admin_family(a, db)

def _user(db: Session, uid: str) -> M.User:
    if not (p := db.get(M.User, uid[:40])): raise HTTPException(404, "Not found")
    return p
@router.get("/admin/users/{uid}/family")
def admin_one(uid: str, a: M.User = Depends(perm("users")), db: Session = Depends(get_db)):
    """How it stands, for help with an account. Not who the others are, and not what is shared."""
    p = _user(db, uid); oid = home(db, p.id); t = (db.get(M.KV, (NS, oid or p.id)) or M.KV(value={})).value or {}
    return {"inFamily": bool(oid), "main": oid == p.id, "people": 1 + sum(r.value.get("state") == "yes" for r in _members(db, oid)) if oid else 0, "hold": bool(t.get("hold")), "why": t.get("why") or ""}
class HoldIn(BaseModel): hold: StrictBool; reason: str = Field(min_length=5, max_length=300)
@router.put("/admin/users/{uid}/family")
def admin_hold(uid: str, b: HoldIn, a: M.User = Depends(perm("users")), db: Session = Depends(get_db)):
    """On hold nothing of anybody is shown and nobody is asked; everyone can still leave."""
    p = _user(db, uid); oid = home(db, p.id)
    if not oid: raise HTTPException(404, "This person is in no family")
    r = kv_lock(db, NS, oid); r.value = {**{k: v for k, v in (r.value or {}).items() if k not in ("hold", "why")}, **({"hold": True, "why": b.reason} if b.hold else {})}
    audit(db, a.handle, "family.hold" if b.hold else "family.free", f"{p.id}: {b.reason}"[:300]); db.commit(); return admin_one(uid, a, db)
@router.delete("/admin/users/{uid}/family")
def admin_out(uid: str, reason: str = Query(min_length=5, max_length=300), a: M.User = Depends(perm("users")), db: Session = Depends(get_db)):
    p = _user(db, uid); oid = home(db, p.id)
    if not oid or oid == p.id: raise HTTPException(409, "Only a member can be taken out; a main person's family can be put on hold")
    _lock(db, oid, p.id); _end(db, oid, p.id); _tell(db, p.id, "You are not in the family any more", "Our team took you out. What you shared there is gone."); audit(db, a.handle, "family.out", f"{p.id}: {reason}"[:300]); db.commit(); return {"ok": True}
