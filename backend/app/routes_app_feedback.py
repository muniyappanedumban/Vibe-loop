""""How is VibeLoop for you?": 1 to 5 and a note, asked at most every 13 weeks and never in somebody's first two (R114 port of 7a0fdc288; features.appFeedback, OFF).
An answer has no person, and both it and "this person was asked" keep only the WEEK: the old version kept the same millisecond in both, which named whoever answered. Answers go after 26 weeks."""
import secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .realtime import feature
from .security import current_user

router = APIRouter(tags=["feedback"])
BASE["features"].setdefault("appFeedback", False); META["appFeedback"] = ("core", "vibeloop2", "normal", [])
NS, LAST, WEEK, EVERY, KEEP = "app_feedback", "app_feedback_last", 7 * 86_400_000, 13, 26

def week() -> int: return M.now_ms() // WEEK
def old(w: int) -> str: return f"{w - KEEP:05d}"      # keys begin with the week, so older ones sort first

def asked(db: Session, u: M.User) -> dict:
    r = db.get(M.KV, (LAST, u.id)); v = r.value if r and isinstance(r.value, dict) else {}
    return v if week() - int(v.get("week", -EVERY)) < EVERY else {}

@router.get("/feedback/due")
def due(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return {"due": bool(feature(db, u, "appFeedback")) and M.now_ms() - (u.created_at or 0) >= 2 * WEEK and not asked(db, u)}

class FeedbackIn(BaseModel):
    app: Literal["glow", "hush"] = "glow"; score: int | None = Field(default=None, ge=1, le=5); note: str = Field(default="", max_length=600)      # no score: "not now"

@router.post("/feedback")
def give(b: FeedbackIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not feature(db, u, "appFeedback"): raise HTTPException(404, "Not available")
    db.get(M.User, u.id, with_for_update=True)      # two taps at once are one answer
    was = asked(db, u)
    if was.get("gave"): raise HTTPException(409, "You already told us. Thank you")
    w = week(); db.merge(M.KV(ns=LAST, key=u.id, value={"week": w, "gave": b.score is not None}))
    if b.score is not None:
        db.add(M.KV(ns=NS, key=f"{w:05d}:{secrets.token_hex(8)}", value={"app": b.app, "score": b.score, "note": b.note.strip()}))
        db.execute(delete(M.KV).where(M.KV.ns == NS, M.KV.key < old(w)).execution_options(synchronize_session=False))
    db.commit(); return {"ok": True}

@router.get("/admin/feedback")
def summary(app: Literal["glow", "hush"] | None = None, a: M.User = Depends(perm("analytics.read")), db: Session = Depends(get_db)):
    """The newest 5,000 answers. Notes come without a name."""
    rows = [r for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key >= old(week())).order_by(M.KV.key.desc()).limit(5000)) if not app or r.value["app"] == app]
    s = [r.value["score"] for r in rows]
    return {"count": len(s), "average": round(sum(s) / len(s), 2) if s else None, "byScore": {n: s.count(n) for n in range(1, 6)},
            "notes": [{**r.value, "week": int(r.key[:5]) * WEEK} for r in rows if r.value["note"]][:100]}
