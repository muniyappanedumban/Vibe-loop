"""Loop invite codes: the creator makes one, shows it, takes it back; one person redeems it, once, within its time. Nobody is put into a Loop: the one with the code joins.
The code is kept only as a hash beside the Loop's id (KV loopcode); the creator sees it in their own Loop."""
import hashlib, secrets
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .ratelimit import write_limit
from .security import audit, current_user, require

router = APIRouter()
ALPHABET, LENGTH, TTL_MS, NS = "23456789ABCDEFGHJKMNPQRSTVWXYZ", 10, 86_400_000, "loopcode"
NOT_VALID = "This invite isn't valid any more. Ask for a new one."

def _key(code: str) -> str: return hashlib.sha256(code.encode()).hexdigest()[:40]
def clean(code: str) -> str: return "".join(c for c in code.upper() if c in ALPHABET)[:40]
def drop(db: Session, l: M.Loop) -> None:
    if (l.invite or {}).get("code") and (k := db.get(M.KV, (NS, _key(l.invite["code"])))): db.delete(k)

def make(db: Session, l: M.Loop) -> dict:
    """A new one; the one before it stops working."""
    if l.status != "testing": raise HTTPException(409, "This Loop isn't taking members")
    drop(db, l); code = "".join(secrets.choice(ALPHABET) for _ in range(LENGTH))
    l.invite = {"code": code, "expiresAt": M.now_ms() + TTL_MS, "used": False}
    db.add(M.KV(ns=NS, key=_key(code), value={"loop": l.id})); return l.invite

def _open(db: Session, code: str, u: M.User, lock: bool = False) -> M.Loop:
    """The Loop this code opens for this person. One answer for every reason, so that nobody learns who blocked whom or which codes exist."""
    from .adult import is_minor
    from .routes_loop_extras import prune_gifts
    from .v2common import blocked_between
    c = clean(code); k = db.get(M.KV, (NS, _key(c))) if len(c) == LENGTH else None
    l = db.get(M.Loop, (k.value or {}).get("loop"), with_for_update=True, populate_existing=True) if k and lock else db.get(M.Loop, (k.value or {}).get("loop")) if k else None
    i = (l.invite or {}) if l else {}; o = db.get(M.User, l.owner_id) if l else None
    if l: prune_gifts(db, l)
    mine = l is not None and u.id in [m["id"] for m in l.members or []]
    ok = l is not None and i.get("code") == c and (i.get("expiresAt") or 0) > M.now_ms() and (not i.get("used") or mine) and l.status == "testing" and o is not None and not o.suspended and not (o.settings or {}).get("deletedAt") \
        and u.id != l.owner_id and not blocked_between(db, u.id, l.owner_id) and not is_minor(u) and (mine or len(l.members or []) < l.size_limit)
    if not ok: db.rollback(); raise HTTPException(404, NOT_VALID)
    return l

@router.get("/loop-invites/{code}")
def preview(code: str, u: M.User = Depends(write_limit("ping")), db: Session = Depends(get_db)):
    """What joining means, before the person agrees. No draft, no members."""
    l = _open(db, code[:60], u); o = db.get(M.User, l.owner_id)
    return {"title": l.title, "by": {"id": o.id, "handle": o.handle, "name": o.name}, "members": len(l.members or []), "joined": u.id in [m["id"] for m in l.members or []], "expiresAt": l.invite["expiresAt"]}

@router.post("/loop-invites/{code}")
def join(code: str, u: M.User = Depends(write_limit("ping")), db: Session = Depends(get_db)):
    l = _open(db, code[:60], u, lock=True)
    if u.id not in [m["id"] for m in l.members or []]:
        l.members = [*(l.members or []), {"id": u.id, "name": u.name, "hue": u.hue, "joinedAt": M.now_ms()}]
        l.invite = {**l.invite, "used": True}; audit(db, u.handle, "loop.invite.join", l.id)
        db.add(M.Notice(user_id=l.owner_id, kind="system", title="Someone joined your Loop", body=f"{u.handle} used your invite", route="LoopDetail", params={"id": l.id}))
    db.commit(); return {"loopId": l.id, "joined": True}

@router.delete("/loops/{loop_id}/invite")
def cancel(loop_id: str, u: M.User = Depends(require("creator", "owner")), db: Session = Depends(get_db)):
    l = db.get(M.Loop, loop_id[:40], with_for_update=True, populate_existing=True)
    if not l or l.owner_id != u.id: raise HTTPException(404, "Loop not found")
    drop(db, l); l.invite = None; audit(db, u.handle, "loop.invite.cancel", l.id); db.commit(); return {"ok": True}
