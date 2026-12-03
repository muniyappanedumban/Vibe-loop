"""R138 A: a 5-character public ID per account (features.short_id, OFF; search by it: features.short_id_search, OFF).
Alphabet without look-alikes (no 0 O 1 I L), at least one letter and one digit, from the OS CSPRNG, never an offensive word, never reused
(retired_short_ids). Business and advertiser accounts share the pool (an advertiser shows its owner's ID). Given at account creation while
the switch is on; older accounts get one from an admin-run, idempotent, batched backfill."""
import secrets
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import BigInteger, String, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column
from . import models as M
from .db import Base, get_db
from .perms import perm
from .security import audit

router = APIRouter(tags=["short_id"])
ALPHA = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
LETTERS, DIGITS = set("ABCDEFGHJKMNPQRSTUVWXYZ"), set("23456789")
BAD = ("ASS", "FUK", "FUC", "SEX", "XXX", "KKK", "NAZ", "SHT", "CNT", "DCK", "PNS", "RND", "BHN", "CHT", "MKC", "BSD", "GND", "LND", "HRM")   # word fragments
ADM = perm("users")


class RetiredShortId(Base):
    __tablename__ = "retired_short_ids"
    short_id: Mapped[str] = mapped_column(String(5), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(40)); reason: Mapped[str] = mapped_column(String(300)); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


def well_formed(s: str) -> bool:
    return len(s) == 5 and set(s) <= set(ALPHA) and bool(set(s) & LETTERS) and bool(set(s) & DIGITS) and not any(b in s for b in BAD)


def norm(q: str) -> str | None:
    s = "".join((q or "").split()).upper()
    return s if well_formed(s) else None


def _candidate() -> str:
    while True:
        s = "".join(secrets.choice(ALPHA) for _ in range(5))
        if well_formed(s): return s


def on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return feature(db, u, "short_id") is True


def shown(u: M.User) -> str | None:
    """The ID as others and the person see it: only while features.short_id is ON (the ID itself is kept, so it comes back the same)."""
    from sqlalchemy.orm import object_session
    sid = getattr(u, "short_id", None); db = object_session(u) if sid else None
    return sid if db is not None and on(db, None) else None


def search_on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return feature(db, u, "short_id_search") is True


def assign(db: Session, u: M.User) -> str | None:
    """Gives u an ID if it has none (in a savepoint: a collision just tries again). Caller commits."""
    if u.short_id: return u.short_id
    for _ in range(20):
        s = _candidate()
        if db.get(RetiredShortId, s) or db.scalar(select(M.User.id).where(M.User.short_id == s)): continue
        try:
            with db.begin_nested(): u.short_id = s; db.flush()
            return s
        except IntegrityError: u.short_id = None
    raise RuntimeError("no short id after 20 tries")


def on_new_account(db: Session, u: M.User):
    if on(db, u): assign(db, u)


def find(db: Session, q: str) -> M.User | None:
    s = norm(q)
    return db.scalar(select(M.User).where(M.User.short_id == s)) if s else None


@router.post("/admin/short-ids/backfill")
def backfill(batch: int = 500, a: M.User = Depends(ADM), db: Session = Depends(get_db)):
    if not on(db, a): raise HTTPException(404, "Not found")
    ids = list(db.scalars(select(M.User.id).where(M.User.short_id.is_(None)).order_by(M.User.id).limit(min(max(batch, 1), 2000))))
    for uid in ids:
        u = db.get(M.User, uid, with_for_update=True)
        if u and not u.short_id: assign(db, u)
    audit(db, a.handle, "short_id.backfill", str(len(ids))); db.commit()
    left = db.scalar(select(M.User.id).where(M.User.short_id.is_(None)).limit(1)) is not None
    return {"given": len(ids), "more": left}


@router.get("/admin/users/by-short-id/{sid}")
def by_id(sid: str, a: M.User = Depends(ADM), db: Session = Depends(get_db)):
    u = find(db, sid)
    if not u: raise HTTPException(404, "No account has this ID")
    audit(db, a.handle, "short_id.lookup", u.id); db.commit()
    return {"id": u.id, "handle": u.handle, "name": u.name, "shortId": u.short_id}


class ReissueIn(BaseModel): reason: str = Field(min_length=10, max_length=300)

@router.post("/admin/users/{uid}/short-id/reissue")
def reissue(uid: str, b: ReissueIn, a: M.User = Depends(ADM), db: Session = Depends(get_db)):
    """Only for an ID that reads as an offensive word. A request by one admin, done by a second; the old ID is retired for ever."""
    if not on(db, a): raise HTTPException(404, "Not found")
    u = db.get(M.User, uid, with_for_update=True)
    if not u or not u.short_id: raise HTTPException(404, "No ID to reissue")
    k = db.get(M.KV, ("short_id_reissue", uid), with_for_update=True)
    if not k:
        db.add(M.KV(ns="short_id_reissue", key=uid, value={"by": a.id, "reason": b.reason, "at": M.now_ms()}))
        audit(db, a.handle, "short_id.reissue_asked", f"{uid} {b.reason[:120]}"); db.commit()
        return {"waitsForSecond": True}
    if k.value.get("by") == a.id: raise HTTPException(403, "A second admin must confirm it")
    old = u.short_id; db.add(RetiredShortId(short_id=old, user_id=uid, reason=k.value.get("reason", "")[:300])); u.short_id = None; db.flush()
    new = assign(db, u); db.delete(k)
    audit(db, a.handle, "short_id.reissued", f"{uid} {old}->{new}"); db.commit()
    return {"shortId": new}
