"""CAT10K M054.A09 "How is LoopVib for you?": 1 to 5 and a note, per app, asked at most every 13 weeks and never in somebody's first two. Switch: catalogue item M054.A09, per app.
An answer has no person, and both it and "this person was asked" keep only the WEEK: the same millisecond in both named whoever answered. Answers go after 26 weeks.
Rows of the released version (a time in milliseconds, a key without a week) are still read until then.
features.feedbackAnytime (OFF, 26 Dec UX gap 12): POST /feedback/anytime — the same 1 to 5 and a note, whenever the person wants to tell us, from Settings or Help.
It lands with the other answers (same rows, same week only, no person), at most ANY_MAX a week per person, and doesn't change when the survey asks next."""
import logging, secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import and_, delete, or_, select
from sqlalchemy.orm import Session
from . import catalog10k, models as M
from .db import SessionLocal, get_db
from .kvutil import kv_ms
from .perms import perm
from .security import current_user
from .config_resolver import BASE
from .feature_registry import META

BASE["features"].setdefault("feedbackAnytime", False); META["feedbackAnytime"] = ("core", "vibeloop8", "normal", [])
router = APIRouter(tags=["feedback"])
App = Literal["glow", "hush"]
NS, LAST, WEEK, EVERY, KEEP = "app_feedback", "app_feedback_last", 7 * 86_400_000, 13, 26
ANY, ANY_MAX = "app_feedback_any", 3      # per person: the week and how many were sent in it (no time, no words)
ITEM = catalog10k.item_id(54, 9, 1)

def nameless(note: str) -> str:
    """The note without what would name its writer or open their account: phone numbers, e-mail addresses, codes and passwords. The page promises "without your name"."""
    from .assistant import mask
    from .push import _scrub
    return mask(_scrub(note.strip()))[0].strip()

def week() -> int: return M.now_ms() // WEEK

def asked(db: Session, u: M.User, app: str) -> dict:
    r = db.get(M.KV, (LAST, f"{u.id}:{app}")); v = r.value if r and isinstance(r.value, dict) else {}
    if "at" in v: v = {"week": int(v["at"]) // WEEK, "gave": True}
    return v if week() - int(v.get("week", -EVERY)) < EVERY else {}

def when(r: M.KV) -> int: return int(r.key.split(":")[0]) if ":" in r.key else int(r.value.get("at", 0)) // WEEK

NEW = M.KV.key.contains(":", autoescape=True)      # keys begin with the week, so older ones sort first
def stale(): w = week() - KEEP; return or_(and_(NEW, M.KV.key < f"{w:05d}"), and_(~NEW, kv_ms("at") < w * WEEK))

def blur_old(db: Session) -> int:
    """At the start of the server: the released version kept the same millisecond in an answer and in "this person was asked", which named whoever answered. Both keep their week."""
    n = 0
    for r in db.scalars(select(M.KV).where(M.KV.ns.in_((NS, LAST)), kv_ms("at") % WEEK != 0).with_for_update(skip_locked=True)):
        r.value = {**r.value, "at": int(r.value["at"]) // WEEK * WEEK}; n += 1
    db.commit(); return n

def blur_at_start() -> None:
    try:
        with SessionLocal() as db: blur_old(db)
    except Exception as e: logging.getLogger("vibeloop").warning("old feedback times not rounded (%s)", type(e).__name__)      # the next start tries again

@router.get("/feedback/due")
def due(app: App = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return {"due": catalog10k.enabled(catalog10k.state(db), ITEM, app) and M.now_ms() - (u.created_at or 0) >= 2 * WEEK and not asked(db, u, app)}

class FeedbackIn(BaseModel):
    app: App = "glow"; score: int | None = Field(default=None, ge=1, le=5); note: str = Field(default="", max_length=600)      # no score: "not now"

@router.post("/feedback")
def give(b: FeedbackIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    catalog10k.require_on(db, ITEM, b.app)
    db.get(M.User, u.id, with_for_update=True)      # two taps at once are one answer
    if asked(db, u, b.app).get("gave"): raise HTTPException(409, "You already told us. Thank you")
    w = week(); db.merge(M.KV(ns=LAST, key=f"{u.id}:{b.app}", value={"week": w, "gave": b.score is not None}))
    if b.score is not None:
        db.execute(delete(M.KV).where(M.KV.ns == NS, stale()).execution_options(synchronize_session=False))
        db.add(M.KV(ns=NS, key=f"{w:05d}:{secrets.token_hex(8)}", value={"app": b.app, "score": b.score, "note": nameless(b.note)}))
    db.commit(); return {"ok": True}

class AnytimeIn(BaseModel):
    app: App = "glow"; score: int = Field(ge=1, le=5); note: str = Field(default="", max_length=600)

@router.post("/feedback/anytime")
def give_anytime(b: AnytimeIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "feedbackAnytime"): raise HTTPException(404, "Not available")
    db.get(M.User, u.id, with_for_update=True)      # two taps at once count as two, never past the limit
    w = week(); r = db.get(M.KV, (ANY, u.id)); v = r.value if r and isinstance(r.value, dict) and r.value.get("week") == w else {"week": w, "n": 0}
    if int(v.get("n", 0)) >= ANY_MAX: raise HTTPException(429, "Thank you, we have your notes for this week. Tell us more next week")
    db.merge(M.KV(ns=ANY, key=u.id, value={"week": w, "n": int(v.get("n", 0)) + 1}))
    db.execute(delete(M.KV).where(M.KV.ns == NS, stale()).execution_options(synchronize_session=False))
    db.add(M.KV(ns=NS, key=f"{w:05d}:{secrets.token_hex(8)}", value={"app": b.app, "score": b.score, "note": nameless(b.note), "anytime": True}))
    db.commit(); return {"ok": True, "left": ANY_MAX - int(v.get("n", 0)) - 1}

@router.get("/admin/feedback")
def summary(app: App | None = None, a: M.User = Depends(perm("analytics.read")), db: Session = Depends(get_db)):
    """The newest 5,000 answers, and at most as many of the released version. Notes come without a name."""
    q = select(M.KV).where(M.KV.ns == NS, ~stale()).order_by(M.KV.key.desc()).limit(5000)
    rows = sorted((r for x in (NEW, ~NEW) for r in db.scalars(q.where(x)) if not app or r.value["app"] == app), key=when, reverse=True); s = [r.value["score"] for r in rows]
    return {"count": len(s), "average": round(sum(s) / len(s), 2) if s else None, "byScore": {n: s.count(n) for n in range(1, 6)},
            "notes": [{"id": r.key, "app": r.value["app"], "score": r.value["score"], "note": r.value["note"], "at": when(r) * WEEK, "week": when(r) * WEEK} for r in rows if r.value.get("note")][:100]}
