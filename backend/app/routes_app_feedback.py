"""CAT10K M054.A09 feedback prompt: "How is VibeLoop for you?" — a 1–5 score and an optional note, at most once every
90 days per person per app. Answers are kept 180 days (kv ns="app_feedback"); staff see the average and notes without
names. Guarded by catalog10k item M054.A09 (pattern 1) per app."""
import secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M, catalog10k
from .db import get_db
from .perms import perm
from .security import current_user

router = APIRouter(tags=["feedback"])
NS, EVERY_MS, KEEP_MS = "app_feedback", 90 * 86_400_000, 180 * 86_400_000
ITEM = catalog10k.item_id(54, 9, 1)

def _last(db: Session, uid: str, app: str) -> M.KV | None: return db.get(M.KV, ("app_feedback_last", f"{uid}:{app}"))

@router.get("/feedback/due")
def due(app: Literal["glow", "hush"] = Query("glow"), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not catalog10k.enabled(catalog10k.state(db), ITEM, app): return {"due": False}
    age_days = (M.now_ms() - (u.created_at or 0)) / 86_400_000   # never ask in someone's first two weeks
    last = _last(db, u.id, app)
    return {"due": age_days >= 14 and (not last or M.now_ms() - int(last.value.get("at", 0)) > EVERY_MS)}

class FeedbackIn(BaseModel):
    app: Literal["glow", "hush"] = "glow"
    score: int | None = Field(default=None, ge=1, le=5)   # None = "not now" (still resets the 90-day timer)
    note: str = Field(default="", max_length=600)

@router.post("/feedback")
def give(b: FeedbackIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    catalog10k.require_on(db, ITEM, b.app)
    now = M.now_ms(); last = _last(db, u.id, b.app)
    if last and now - int(last.value.get("at", 0)) < 60_000: raise HTTPException(429, "Already received — thank you")
    db.merge(M.KV(ns="app_feedback_last", key=f"{u.id}:{b.app}", value={"at": now}))
    if b.score is not None: db.add(M.KV(ns=NS, key=secrets.token_hex(8), value={"app": b.app, "score": b.score, "note": b.note.strip(), "at": now}))
    db.commit(); return {"ok": True}

@router.get("/admin/feedback")
def admin_summary(app: Literal["glow", "hush"] | None = None, a: M.User = Depends(perm("analytics")), db: Session = Depends(get_db)):
    now = M.now_ms(); rows = [r for r in db.scalars(select(M.KV).where(M.KV.ns == NS)) if now - r.value.get("at", 0) < KEEP_MS and (not app or r.value.get("app") == app)]
    scores = [r.value["score"] for r in rows]
    return {"count": len(rows), "average": round(sum(scores) / len(scores), 2) if scores else None, "byScore": {s: scores.count(s) for s in range(1, 6)},
            "notes": [{"app": r.value["app"], "score": r.value["score"], "note": r.value["note"], "at": r.value["at"]} for r in sorted(rows, key=lambda r: -r.value["at"]) if r.value.get("note")][:100]}
