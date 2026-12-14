"""R167-09 VibeEcho (tab vibeloop7): Echoes (routes_social2: 10-second voice reactions on a Drop) that answer each other, as chains.
A reply IS an ordinary Echo, made by routes_social2.add_echo (same upload, length, 3-per-Drop and notice rules, features.echoes); this module only keeps
which Echo it answers: KV echochain "<parent echo>:<reply echo>:<who replied>" {} (down, by key prefix) and echoparent "<reply echo>"
{parent, by} (up, by key); both erased with the person who replied and in their download.
features.vibeEcho (admin, strict OFF, targeting) and the person's own off (feature_center.may) on every call. Nobody answers somebody they may not
meet (adult.may_meet) or is blocked either way; a chain never shows such a person's Echo, nor anyone suspended, erased or leaving."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .routes_social2 import EchoIn
from .security import current_user

router = APIRouter(tags=["vibeEcho"])
KEY, NS, UP = "vibeEcho", "echochain", "echoparent"


def _gate(db: Session, u: M.User) -> None:
    from .feature_center import may
    if not may(db, u, KEY): raise HTTPException(404, "Not available")


def _shown(db: Session, me: M.User, by: str) -> bool:
    from .adult import may_meet
    from .leaving import blocked_between
    return by == me.id or (not blocked_between(db, me.id, by) and may_meet(db, me, db.get(M.User, by)))


def _echo(db: Session, me: M.User, eid: str) -> M.Echo:
    from .routes_feed import viewable_post
    e = db.get(M.Echo, eid)
    if e is None or not _shown(db, me, e.by): raise HTTPException(404, "Echo not found")
    viewable_post(db, e.post_id, me); return e


@router.post("/echoes/{eid}/replies")
def reply(eid: str, b: EchoIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); parent = _echo(db, u, eid)
    from .routes_social2 import add_echo
    out = add_echo(parent.post_id, b, u, db)      # commits the Echo with every rule of an Echo
    db.add(M.KV(ns=NS, key=f"{parent.id}:{out['id']}:{u.id}", value={})); db.add(M.KV(ns=UP, key=out["id"], value={"parent": parent.id, "by": u.id})); db.commit()
    return {**out, "replyTo": parent.id}


@router.get("/echoes/{eid}/chain")
def chain(eid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The Echoes it answers (oldest first) and the replies under it, each as routes_social2 shows an Echo."""
    _gate(db, u); e = _echo(db, u, eid)
    from .routes_social2 import _echo_json
    up, cur, seen = [], e.id, {e.id}
    while len(up) < 20:
        k = db.get(M.KV, (UP, cur)); pid = (k.value or {}).get("parent") if k and isinstance(k.value, dict) else None
        p = db.get(M.Echo, pid) if pid else None
        if p is None or p.id in seen or not _shown(db, u, p.by): break
        seen.add(p.id); up.append(p); cur = p.id
    kids = [db.get(M.Echo, k.split(":")[1]) for k in db.scalars(select(M.KV.key).where(M.KV.ns == NS, M.KV.key.startswith(f"{e.id}:", autoescape=True)).limit(100))]
    from .leaving import Leaving
    lv = Leaving(db, u.id).load([x.by for x in [e, *up, *kids] if x is not None])      # who is leaving, asked once about the people in hand
    if e.by in lv: raise HTTPException(404, "Echo not found")
    ok = lambda x: x is not None and x.by not in lv and _shown(db, u, x.by)      # _shown: blocks, and leaving.blocked_between's suspended or erased
    return {"echo": _echo_json(db, e, u), "answers": [_echo_json(db, p, u) for p in reversed(up) if ok(p)],
            "replies": [_echo_json(db, k, u) for k in sorted((k for k in kids if ok(k)), key=lambda k: k.at)]}

