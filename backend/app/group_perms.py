"""Who may do what in a Hush group and in a Hood (owner 14 Dec). It extends what is there; no new table and no second setting for the same thing.

Groups (features.groupPermissions, OFF): the two choices of routes_groups stay ("only admins post", "only admins add people"); with the switch on the
group's admins also pick people who may post or add while those are on, and whether view-once messages may be sent. Kept in the group's own "_g"
(posters, adders, noViewOnce). Switch off: only the admins post or add where the group says so, as before.
Hoods (features.hoodPermissions, OFF): everyone, the owner and admins, or picked members may post (channel messages, photos, files, polls), and may
invite others. KV "hoodcan" <tid> {post, invite}, "hoodmay" <tid>:<uid> {post, invite} (goes with the membership and with the account).
The person (features.groupAddChoice, OFF): settings.hush.whoCanAdd = everyone (as today) | friends | ask | nobody. "ask": they are in as a request they
accept or leave. "nobody": nobody adds them; they join by a link or code themselves. A choice once made is always kept to, switch on or off.

  GET /towns/{tid}/permissions               members: the rules, what I may do; owner and admins also see who was picked
  PUT /towns/{tid}/permissions {post, invite} owner and admins
  PUT /towns/{tid}/permissions/{uid} {post, invite} owner and admins: pick or unpick a member"""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .security import audit, current_user

for _k in ("groupPermissions", "hoodPermissions", "groupAddChoice"): BASE["features"].setdefault(_k, False); META[_k] = ("hush", "vibeloop4", "normal", [])
router = APIRouter(tags=["group-permissions"])
Rule = Literal["everyone", "admins", "chosen"]
RULES, MAY = "hoodcan", "hoodmay"
STAFF = ("owner", "admin")


def _on(db: Session, u: M.User, key: str) -> bool:
    from .realtime import feature
    return bool(feature(db, u, key))


# ---------- the person's own choice ----------
def _who(t: M.User) -> str:
    from .settings_registry import held
    return held(t, "settings.hush.whoCanAdd", ((t.settings or {}).get("hush") or {}).get("whoCanAdd") or "everyone")


def adding(db: Session, by: M.User, t: M.User) -> bool:
    """May `by` put `t` into a group, or invite them to a Hood? 403 when not. True: they come in as a request they accept or leave."""
    from .v2common import are_friends
    who = _who(t)
    if who == "nobody": raise HTTPException(403, f"{t.handle} joins groups by themselves. Send them the group's link or code")
    if who == "friends" and not are_friends(db, by.id, t.id): raise HTTPException(403, f"Only friends can add {t.handle} to a group")
    return who == "ask"


def wants_asking(t: M.User | None) -> bool:
    """Already in the group and being put in one of its rooms: anybody who isn't happy to be added by everyone is asked."""
    return bool(t) and _who(t) in ("ask", "nobody")


# ---------- Hoods ----------
def _rules(db: Session, tid: str) -> dict:
    r = db.get(M.KV, (RULES, tid)); v = r.value if r and isinstance(r.value, dict) else {}
    return {"post": v.get("post") if v.get("post") in ("admins", "chosen") else "everyone", "invite": v.get("invite") if v.get("invite") in ("everyone", "chosen") else "admins"}


def hood_may(db: Session, t: M.Town, mem: M.TownMember | None, u: M.User, what: str) -> bool:
    """what: post | invite. The owner and admins always may. With the switch off nobody is picked and members don't invite; a Hood that was closed
    to members' posts stays closed."""
    if not mem: return False
    if mem.role in STAFF: return True
    rule = _rules(db, t.id)[what]
    if what == "post" and rule == "everyone": return True
    if rule == "admins" or not _on(db, u, "hoodPermissions"): return False
    if rule == "everyone": return True
    r = db.get(M.KV, (MAY, f"{t.id}:{u.id}")); return bool(r and isinstance(r.value, dict) and r.value.get(what) is True)


def need_post(db: Session, t: M.Town, mem: M.TownMember | None, u: M.User) -> None:
    if not hood_may(db, t, mem, u, "post"): raise HTTPException(403, "Only the owner, admins and people they picked can post here")


def left(db: Session, tid: str, uid: str) -> None:
    """Left, removed or banned: what they were picked for goes too, so coming back is as a plain member."""
    db.execute(delete(M.KV).where(M.KV.ns == MAY, M.KV.key == f"{tid}:{uid}"))


def forget_town(db: Session, tid: str) -> None:
    db.execute(delete(M.KV).where(M.KV.ns == RULES, M.KV.key == tid))
    db.execute(delete(M.KV).where(M.KV.ns == MAY, M.KV.key.startswith(f"{tid}:", autoescape=True)))


def _show(db: Session, t: M.Town, mem: M.TownMember, u: M.User) -> dict:
    d = {"on": _on(db, u, "hoodPermissions"), **_rules(db, t.id), "canPost": hood_may(db, t, mem, u, "post"), "canInvite": hood_may(db, t, mem, u, "invite")}
    if mem.role in STAFF:
        rows = db.scalars(select(M.KV).where(M.KV.ns == MAY, M.KV.key.startswith(f"{t.id}:", autoescape=True)).limit(500)).all()
        d["picked"] = {r.key.split(":", 1)[1]: {"post": r.value.get("post") is True, "invite": r.value.get("invite") is True} for r in rows if isinstance(r.value, dict)}
    return d


@router.get("/towns/{tid}/permissions")
def hood_permissions(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .town_common import member
    t, mem = member(db, tid, u); return _show(db, t, mem, u)


class RulesIn(BaseModel): post: Rule | None = None; invite: Rule | None = None

@router.put("/towns/{tid}/permissions")
def set_hood_permissions(tid: str, b: RulesIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    from .town_common import staff
    t, mem = staff(db, tid, u); d = b.model_dump(exclude_none=True)
    if not _on(db, u, "hoodPermissions") and d != {"post": "everyone"}: raise HTTPException(403, "Not enabled")      # opening a Hood again always works
    r = kv_lock(db, RULES, t.id, {}); r.value = {**_rules(db, t.id), **d}
    audit(db, u.handle, "town.permissions", f"{t.id} " + " ".join(f"{k}={v}" for k, v in d.items())); db.commit(); return _show(db, t, mem, u)


class PickIn(BaseModel): post: bool | None = None; invite: bool | None = None

@router.put("/towns/{tid}/permissions/{uid}")
def pick(tid: str, uid: str, b: PickIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    from .town_common import staff
    t, mem = staff(db, tid, u); d = b.model_dump(exclude_none=True); uid = uid[:40]
    if any(d.values()) and not _on(db, u, "hoodPermissions"): raise HTTPException(403, "Not enabled")      # unpicking always works
    if not db.get(M.TownMember, (t.id, uid), with_for_update=True): raise HTTPException(404, "Not a member")
    key = f"{t.id}:{uid}"; r = kv_lock(db, MAY, key, {}); v = {**(r.value if isinstance(r.value, dict) else {}), **d}
    if v.get("post") or v.get("invite"): r.value = v
    else: db.delete(r)
    audit(db, u.handle, "town.pick", f"{key} " + " ".join(f"{k}={x}" for k, x in d.items())); db.commit(); return _show(db, t, mem, u)
