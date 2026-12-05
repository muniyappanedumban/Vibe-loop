"""R164 community boosts and nicknames (tab vibeloop9). Switches features.groupBoost and features.groupNicknames, both OFF.

Boost: a member who holds the entitlement "community_boost" boosts ONE group. The entitlement comes only through the one entitlement check
(entitlements.has): a plan whose features include community_boost (price and period are the plan's, set by the admin; paid through the
existing plans and payments code, which is OFF, so nothing is charged), a one-time grant, or the admin making it free. When the plan ends
the boost stops counting by itself (it is asked again on every read). Levels and perks are admin settings (user_app SETTINGS):
  limits.boostLevel1 / 2 / 3   boosters needed for level 1, 2, 3            (2, 7, 14)
  limits.boostTopicsPerLevel   extra topics a level gives (group_threads)  (25)
  limits.boostRolesPerLevel    extra roles a level gives (group_roles)     (5)
Nickname: what a member is called in one group (kv "groupNick", key "<cid>:<uid>"), up to 32 characters; shown only to that group's members."""
from fastapi import APIRouter, Body, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from . import models as M
from .security import current_user

BASE["features"].setdefault("groupBoost", False); META["groupBoost"] = ("hush", "vibeloop9", "normal", [])
BASE["features"].setdefault("groupNicknames", False); META["groupNicknames"] = ("hush", "vibeloop9", "normal", [])
router = APIRouter()
KEY, NS, OF, NICK, MAX_COUNTED = "community_boost", "groupBoost", "groupBoostOf", "groupNick", 500


def _on(db: Session, u: M.User | None, k: str) -> bool:
    if u is None:
        from .config_resolver import resolve
        return resolve(db, None)["features"].get(k) is True
    from .realtime import feature
    return feature(db, u, k)


def _boosters(db: Session, cid: str) -> dict:
    r = db.get(M.KV, (NS, cid)); return dict((r.value if r else None) or {})


def level(db: Session, c: M.Conv) -> dict:
    """How many members boost the group now (their entitlement asked again) and the level that gives."""
    from .entitlements import has
    from .user_app import limit
    if not _on(db, None, "groupBoost"): return {"boosts": 0, "level": 0}
    ids = [i for i in list(_boosters(db, c.id))[:MAX_COUNTED] if i in (c.members or [])]
    users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_(ids)))} if ids else {}
    n = sum(1 for i in ids if (x := users.get(i)) and has(db, x, KEY))
    steps = [limit(db, f"limits.boostLevel{k}", d, 1, 10_000) for k, d in ((1, 2), (2, 7), (3, 14))]
    return {"boosts": n, "level": sum(1 for s in steps if n >= s), "next": next((s for s in steps if n < s), None)}


def extra(db: Session, c: M.Conv, what: str) -> int:
    """group_threads / group_roles: how many more topics or roles this group's level allows."""
    lv = level(db, c)["level"]
    if not lv: return 0
    from .user_app import limit
    return lv * limit(db, f"limits.boost{what}PerLevel", {"Topics": 25, "Roles": 5}[what], 0, 1000)


@router.get("/conv/{cid}/boost")
def get_boost(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_groups import group
    from .entitlements import has
    c = group(db, cid, u); of = db.get(M.KV, (OF, u.id))
    return {"on": _on(db, u, "groupBoost"), **level(db, c), "mine": bool(of and of.value.get("cid") == c.id), "canBoost": _on(db, u, "groupBoost") and has(db, u, KEY)}


@router.post("/conv/{cid}/boost")
def boost(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Boost this group. A person boosts one group at a time: boosting another moves it."""
    if not _on(db, u, "groupBoost"): raise HTTPException(403, "Boosts are turned off")
    from .routes_groups import group
    from .entitlements import has
    c = group(db, cid, u)
    if not has(db, u, KEY): raise HTTPException(402, "Boosting needs a plan with community boost")
    db.get(M.KV, (OF, u.id), with_for_update=True)
    if (of := db.get(M.KV, (OF, u.id))) and (old := of.value.get("cid")) and old != c.id:
        b = _boosters(db, old); b.pop(u.id, None); db.merge(M.KV(ns=NS, key=old, value=b))
    b = _boosters(db, c.id); b[u.id] = M.now_ms(); db.merge(M.KV(ns=NS, key=c.id, value=b)); db.merge(M.KV(ns=OF, key=u.id, value={"cid": c.id, "uid": u.id}))
    db.commit(); return level(db, c)


@router.delete("/conv/{cid}/boost")
def unboost(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_groups import group
    c = group(db, cid, u); b = _boosters(db, c.id)
    if b.pop(u.id, None) is not None: db.merge(M.KV(ns=NS, key=c.id, value=b))
    if (of := db.get(M.KV, (OF, u.id))) and of.value.get("cid") == c.id: db.delete(of)
    db.commit(); return level(db, c)


@router.put("/conv/{cid}/nickname")
def put_nick(cid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """{"nickname": str|null}: what I'm called in this group."""
    if not _on(db, u, "groupNicknames"): raise HTTPException(403, "Nicknames are turned off")
    from .routes_groups import group
    c = group(db, cid, u); v = b.get("nickname")
    if v is None:
        if (r := db.get(M.KV, (NICK, f"{c.id}:{u.id}"))): db.delete(r)
        db.commit(); return {"nickname": None}
    v = " ".join(str(v).split())
    if not 1 <= len(v) <= 32: raise HTTPException(400, "A nickname is 1-32 characters")
    from .routes_trust import check_message
    check_message(db, u, c, v)      # the same word rules as a message
    db.merge(M.KV(ns=NICK, key=f"{c.id}:{u.id}", value={"n": v, "uid": u.id, "at": M.now_ms()})); db.commit(); return {"nickname": v}


@router.get("/conv/{cid}/nicknames")
def nicks(cid: str, ids: str = Query("", max_length=4100), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """ids=a,b,c (up to 100 members): their nicknames in this group. Only for members."""
    if not _on(db, u, "groupNicknames"): return {"items": {}}
    from .routes_groups import group
    c = group(db, cid, u); want = [i for i in ids.split(",") if i and i in (c.members or [])][:100]
    rows = db.scalars(select(M.KV).where(M.KV.ns == NICK, M.KV.key.in_([f"{c.id}:{i}" for i in want]))) if want else []
    return {"items": {r.key.split(":", 1)[1]: r.value["n"] for r in rows}}
