"""R193 (c) 18+ block (owner approved 12 Dec). Switch features.adultBlock, OFF by default. No migration (vibeloop1): the mark is a KV row
(ns "adult_post", key = post id), set by the author or by staff. While the switch is ON, a post marked 18+ is never shown to anyone
who is not a known adult (adult.is_known_adult: a date of birth saying 18+, not marked teen); signed-out viewers count as not known.
There is no "show anyway". Feed (vibeloop7) and search (vibeloop9) call hidden_for(db, viewer, ids) once per page."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit

router = APIRouter()
NS = "adult_post"


def on(db: Session, viewer: M.User | None) -> bool:
    from .realtime import feature
    return bool(feature(db, viewer, "adultBlock"))


def is_adult(db: Session, post_id: str) -> bool:
    return db.get(M.KV, (NS, post_id)) is not None


def marked(db: Session, ids) -> set[str]:
    ids = [i for i in set(ids) if i]
    if not ids: return set()
    return set(db.scalars(select(M.KV.key).where(M.KV.ns == NS, M.KV.key.in_(ids))))


CATS = ("adult", "alcohol", "gambling", "violence", "dating")   # what a mark says; admin chooses which may be shown at all (safety.ageContentAllowed)


def _marks(db: Session, ids) -> dict[str, str]:
    ids = [i for i in set(ids) if i]
    if not ids: return {}
    return {k.key: (k.value or {}).get("cat", "adult") for k in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_(ids)))}


def hidden_for(db: Session, viewer: M.User | None, ids) -> set[str]:
    """The ids of this page that this viewer must not see. Empty while the switch is off.
    A category the admin doesn't allow is hidden from everyone; an allowed one from anyone younger than safety.ageContentMinAge
    (18–21) or without a known age."""
    if not on(db, viewer): return set()
    m = _marks(db, ids)
    if not m: return set()
    from .user_app import setting
    from .adult import birth_of
    from .routes_trust import age_of
    allowed = set(setting(db, "safety.ageContentAllowed", viewer) or [])
    least = int(setting(db, "safety.ageContentMinAge", viewer) or 18)
    b = birth_of(viewer); age = age_of(b) if b else None
    old_enough = age is not None and age >= max(18, least) and not ((viewer.profile or {}).get("teen") if viewer else True)
    return {pid for pid, cat in m.items() if cat not in allowed or not old_enough}


class MarkIn(BaseModel):
    on: bool
    cat: str = "adult"


@router.get("/posts/{pid}/adult")
def my_mark(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """For the author's Edit page: is my post marked, and did our team do it?"""
    p = db.get(M.Post, pid)
    if not on(db, u) or not p or p.author_id != u.id: raise HTTPException(404, "Not found")
    k = db.get(M.KV, (NS, pid)); v = (k.value or {}) if k else {}
    return {"adult": bool(k), "cat": v.get("cat", "adult") if k else None, "byTeam": v.get("by") == "staff"}


@router.put("/posts/{pid}/adult")
def mark(pid: str, b: MarkIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.get(M.Post, pid)
    if not p: raise HTTPException(404, "Not found")
    from .perms import user_perms
    staff = bool({"moderation.write", "*"} & user_perms(db, u)) or u.role == "owner"
    if p.author_id != u.id and not staff: raise HTTPException(403, "Only the author or our team can mark this")
    if not b.on and not staff and (k := db.get(M.KV, (NS, pid))) and (k.value or {}).get("by") == "staff":
        raise HTTPException(403, "Our team marked this 18+; ask us if you think that's wrong")
    if b.cat not in CATS: raise HTTPException(400, "Unknown kind of content")
    k = db.get(M.KV, (NS, pid))
    if b.on and k: k.value = {**(k.value or {}), "cat": b.cat}
    if b.on and not k: db.add(M.KV(ns=NS, key=pid, value={"by": "staff" if staff and p.author_id != u.id else "author", "at": M.now_ms(), "cat": b.cat}))
    elif not b.on and k: db.delete(k)
    audit(db, u.handle, "post.adult", f"{pid} {'on' if b.on else 'off'}"); db.commit()
    return {"id": pid, "adult": b.on, "cat": b.cat if b.on else None}
