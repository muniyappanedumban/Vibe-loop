"""L731 Hype Circle (features.hypeCircle, OFF): a creator's NEW public Drops go by themselves into one private group the creator owns,
as the same post card a person shares by hand (routes_chat /bridge/share, post2chat). Nothing else is new: the group, its members, its
mute and leaving are the group's own. Rules:
  - the creator chooses the group, and must still own it (routes_groups.role) when a Drop is shared;
  - only Drops whose audience is public, live now (a scheduled Drop is shared when it goes live), never hidden;
  - only a known adult creator, and only into a group where EVERY member is a known adult (no Drop goes from or to a minor's
    private space; somebody of unknown age counts as not known);
  - at most DAILY shares a day per creator; past that, Drops simply aren't shared (posting never fails because of this).
  GET/PUT/DELETE /me/hype-circle {convId}"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .security import current_user

BASE["features"].setdefault("hypeCircle", False); META["hypeCircle"] = ("glow", "vibeloop4", "normal", ["post2chat"])
router = APIRouter()
NS, DAILY, DAY = "hypecircle", 5, 86_400_000


class CircleIn(BaseModel):
    convId: str = Field(min_length=1, max_length=40)


def _on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return feature(db, u, "hypeCircle") is True and feature(db, u, "post2chat") is True


def _group_ok(db: Session, c: M.Conv | None, u: M.User) -> bool:
    """The creator's own group where everybody has a confirmed age of 18+ (bg vibeloop2's read: somebody with no birth date may be
    under 18, and whether they count as adult is still the owner's question, so a feature that posts by itself takes the safe side)."""
    if not c or not c.group or u.id not in (c.members or []): return False
    from .routes_groups import role
    if role(c, u.id) != "owner": return False
    from .adult import is_known_adult
    people = [db.get(M.User, i) for i in c.members]
    return all(x is not None and is_known_adult(x) for x in people)


@router.get("/me/hype-circle")
def get_circle(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u): raise HTTPException(404, "Not available")
    r = db.get(M.KV, (NS, u.id)); v = (r.value or {}) if r else {}
    c = db.get(M.Conv, v.get("convId") or "")
    return {"convId": c.id if c and _group_ok(db, c, u) else None, "title": (c.title if c and _group_ok(db, c, u) else None), "perDay": DAILY}


@router.put("/me/hype-circle")
def set_circle(b: CircleIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u): raise HTTPException(404, "Not available")
    from .adult import is_known_adult
    if not is_known_adult(u): raise HTTPException(403, "A Hype Circle is for adults")
    c = db.get(M.Conv, b.convId[:40])
    if not _group_ok(db, c, u): raise HTTPException(404, "Pick a group you own where everybody has a confirmed age of 18+")
    db.merge(M.KV(ns=NS, key=u.id, value={"convId": c.id, "sent": []})); db.commit()
    return {"convId": c.id, "title": c.title, "perDay": DAILY}


@router.delete("/me/hype-circle")
def stop_circle(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(M.KV, (NS, u.id))      # stopping works with the switch off
    if r: db.delete(r); db.commit()
    return {"convId": None}


def after_post(db: Session, u: M.User | None, p: M.Post) -> bool:
    """Called where a Drop goes live (main.create_post, routes_schedule._opened). In a savepoint: it never stops the Drop."""
    if not u or p.audience != "public" or p.hidden or p.publish_at: return False
    sp = db.begin_nested()
    try:
        done = _share(db, u, p); sp.commit(); return done
    except Exception:
        sp.rollback()
        import logging; logging.getLogger(__name__).warning("hype circle skipped for %s", p.id, exc_info=True); return False


def _share(db: Session, u: M.User, p: M.Post) -> bool:
    if not _on(db, u): return False
    from .adult import is_known_adult
    if not is_known_adult(u): return False
    r = db.get(M.KV, (NS, u.id), with_for_update=True); v = dict(r.value or {}) if r else {}
    if not r: return False
    c = db.get(M.Conv, v.get("convId") or "")
    if not _group_ok(db, c, u): return False
    now = M.now_ms(); sent = [t for t in (v.get("sent") or []) if now - int(t) < DAY]
    if len(sent) >= DAILY: return False
    from .routes_chat import add_message
    from .serial import post_label
    m = add_message(db, c, u, "post", "", ref={"type": "post", "id": p.id, "title": post_label(p), "hue": p.hue, "hype": True})
    r.value = {**v, "sent": [*sent, now]}
    db.flush(); return True      # no live push from here: the Drop isn't committed yet; members see the card on their next load of the chat
