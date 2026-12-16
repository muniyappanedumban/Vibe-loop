"""R90 (vibeloop8) credits wallet: POINTS, not money (R78: no wallet or money movement until the legal check under India's 2025 gaming law).
features.credits, OFF by default (404 while OFF). Credits are earned or granted only: never bought, never cashed out, never turned into
rupees, and nothing here touches ledger/journal/payments (tests/test_jobs_credits_schema.py). Every write goes through need_credits.
  GET  /me/credits                         balance + last 50 entries
  POST /admin/credits/grant {userId, amount, reason}   staff with perm("ops"); +1..10000, or a correction down to 0 (never below)
spend() is for in-app uses later (none yet): the balance is checked under the person's users-row lock in the same transaction."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .config_resolver import BASE
BASE["features"].setdefault("credits", False)   # OFF until an admin turns it on
from .perms import perm
from .security import current_user, audit

router = APIRouter(tags=["credits"])


def need_credits(db: Session, u: M.User | None):
    from .realtime import feature
    if not feature(db, u, "credits"): raise HTTPException(404, "Not available")


def balance(db: Session, uid: str) -> int:
    return int(db.scalar(select(func.coalesce(func.sum(M.CreditEntry.delta), 0)).where(M.CreditEntry.user_id == uid)) or 0)


def entries(db: Session, start: int, end: int, most: int):
    """The entries of a time, oldest first, for the finance file. Read only."""
    C = M.CreditEntry; return db.scalars(select(C).where(C.at >= start, C.at < end).order_by(C.at, C.id).limit(most))


def _add(db: Session, who: M.User, delta: int, reason: str, ref: str | None, by: str) -> int:
    """The one writer. Locks the person's users row, so two writes can't both pass the >= 0 check."""
    need_credits(db, who)
    db.get(M.User, who.id, with_for_update=True, populate_existing=True)
    now = balance(db, who.id)
    if now + delta < 0: raise HTTPException(409, "Not enough credits")
    from .user_app import setting
    cap = int(setting(db, "limits.creditsMaxBalance", who) or 100_000)
    if delta > 0 and now + delta > cap: raise HTTPException(409, f"That would go over the most credits one person can hold ({cap})")
    db.add(M.CreditEntry(user_id=who.id, delta=delta, reason=reason[:40], ref=(ref or None) and ref[:60], by=by[:40]))
    return now + delta


def _may_receive(who: M.User):
    """Grant policy (vibeloop1, 4 Dec): only to a known adult (18+), active, not restricted account; never to a restricted, suspended,
    leaving or erased one. Corrections downwards stay possible. Erasure removes the entries (users FK sweep). Earn paths: none, OFF."""
    from .adult import is_known_adult
    from .leaving import gone_for
    from .routes_trust import restricted
    if gone_for(None, who): raise HTTPException(409, "This account can't receive credits")
    if restricted(who): raise HTTPException(409, "This account is limited right now and can't receive credits")
    if not is_known_adult(who): raise HTTPException(409, "Credits go only to accounts with a confirmed age of 18 or more")


def spend(db: Session, u: M.User, amount: int, reason: str, ref: str | None = None) -> int:
    if amount <= 0: raise HTTPException(400, "Amount must be positive")
    need_credits(db, u)
    return _add(db, u, -amount, reason, ref, "self")


@router.get("/me/credits")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need_credits(db, u)
    rows = db.scalars(select(M.CreditEntry).where(M.CreditEntry.user_id == u.id).order_by(M.CreditEntry.at.desc(), M.CreditEntry.id.desc()).limit(50)).all()
    return {"balance": balance(db, u.id), "isMoney": False,
            "items": [{"id": r.id, "delta": r.delta, "reason": r.reason, "ref": r.ref, "at": r.at} for r in rows]}


class GrantIn(BaseModel):
    userId: str = Field(min_length=1, max_length=40); amount: int = Field(ge=-10000, le=10000); reason: str = Field(min_length=3, max_length=40)
    requestId: str = Field(min_length=8, max_length=60, pattern=r"^[A-Za-z0-9_-]+$")   # one grant per click: the same id again returns the first result


@router.post("/admin/credits/grant")
def grant(b: GrantIn, a: M.User = Depends(perm("ops")), db: Session = Depends(get_db)):
    if b.amount == 0: raise HTTPException(400, "Amount can't be 0")
    if b.userId == a.id: raise HTTPException(403, "You can't grant credits to yourself")      # vibeloop5 MED
    ref = f"grant:{b.requestId}"
    if db.scalar(select(M.CreditEntry.id).where(M.CreditEntry.user_id == b.userId, M.CreditEntry.ref == ref)):
        return {"userId": b.userId, "balance": balance(db, b.userId), "repeat": True}           # a double click credits once
    who = db.get(M.User, b.userId)
    if not who: raise HTTPException(404, "User not found")
    need_credits(db, who)
    if b.amount > 0: _may_receive(who)
    from . import makerchecker as MC
    if (g := MC.gate(db, a, "grant", "credits.grant", b.model_dump(), abs(b.amount), f"points {who.handle} {b.amount:+d} {b.reason}")): return g
    bal = _add(db, who, b.amount, b.reason, ref, a.id)
    audit(db, a.handle, "credits.grant", f"{who.id} {b.amount:+d} {b.reason}"); db.commit()
    return {"userId": who.id, "balance": bal}


from . import makerchecker as _MC  # noqa: E402
_MC.register("credits.grant")(lambda db, p, ap: grant(GrantIn(**p), ap, db))
