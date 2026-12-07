"""Loop invite codes: the creator makes one, shows it, takes it back; one person redeems it, once, within its time. Nobody is put into a Loop: the one with the code joins.
To find the Loop only a hash of the code is kept (KV loopcode); the code itself stands in the Loop, for its creator. It travels in the body: an address is written into the access log, beside
who asked, and the code works for a day."""
import hashlib, secrets
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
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
    from .routes_loop_extras import lock_loop, why_not_join
    c = clean(code); k = db.get(M.KV, (NS, _key(c))) if len(c) == LENGTH else None
    l = db.get(M.Loop, (k.value or {}).get("loop")) if k else None
    if l and lock: lock_loop(db, l, u.id, l.owner_id)
    i = (l.invite or {}) if l else {}; why = why_not_join(db, l, u) if l else "gone"; mine = why == "member"
    ok = i.get("code") == c and (i.get("expiresAt") or 0) > M.now_ms() and (not i.get("used") or mine)
    if ok and why == "age": db.rollback(); from .adult import need_adult; from .routes_loop_extras import AGE; need_adult(u, AGE)
    ok = ok and why in (None, "member")
    if not ok: db.rollback(); raise HTTPException(404, NOT_VALID)
    return l

class CodeIn(BaseModel): code: str = Field(max_length=60)

@router.post("/loop-invites/look")
def preview(b: CodeIn, u: M.User = Depends(write_limit("ping")), db: Session = Depends(get_db)):
    """What joining means, before the person agrees. No draft, no members."""
    from .routes_loop_extras import _members, live_members
    l = _open(db, b.code, u); o = db.get(M.User, l.owner_id)
    return {"title": l.title, "by": {"id": o.id, "handle": o.handle, "name": o.name}, "members": len(live_members(l)), "joined": u.id in _members(l), "expiresAt": l.invite["expiresAt"]}

@router.post("/loop-invites/join")
def join(b: CodeIn, u: M.User = Depends(write_limit("ping")), db: Session = Depends(get_db)):
    from .routes_loop_extras import _members
    l = _open(db, b.code, u, lock=True)
    if u.id not in _members(l):
        from .routes_loop_extras import add_member; add_member(l, u)
        l.invite = {**l.invite, "used": True}; audit(db, u.handle, "loop.invite.join", l.id)
        db.add(M.Notice(user_id=l.owner_id, kind="system", title="Someone joined your Loop", body=f"{u.handle} used your invite", route="LoopDetail", params={"id": l.id}))
    db.commit(); return {"loopId": l.id, "joined": True}

@router.delete("/loops/{loop_id}/invite")
def cancel(loop_id: str, u: M.User = Depends(require("creator", "owner")), db: Session = Depends(get_db)):
    from .routes_loop_extras import lock_loop
    l = db.get(M.Loop, loop_id[:40])
    if not l or l.owner_id != u.id: raise HTTPException(404, "Loop not found")
    lock_loop(db, l)
    drop(db, l); l.invite = None; audit(db, u.handle, "loop.invite.cancel", l.id); db.commit(); return {"ok": True}
