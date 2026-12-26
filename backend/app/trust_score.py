"""R72 slice 4: the person's own trust score (features.trustScore, OFF until the owner decides; built with the recommended answer).
Seen only by the person themselves: never by others, never in ranking, never sent to advertisers.
Out of 100: account age up to 40 (a full year), verification up to 30 (phone 15, email 15), standing up to 30
(10 off for each removal by moderation in the last year: staff take-downs, kept even if the author deletes the post later, or posts
hidden by moderation, whichever is more; 0 while suspended or restricted)."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .security import current_user

BASE["features"].setdefault("trustScore", False); META["trustScore"] = ("core", "vibeloop4", "normal", [])
router = APIRouter()
YEAR = 365 * 86_400_000


def score(db: Session, u: M.User) -> dict: return scores(db, [u])[u.id]


def scores(db: Session, people: list[M.User]) -> dict[str, dict]:
    """score() for many people in three questions, however many they are (one by one, a first feed asked 2,400: vibeloop2, 26 Dec)."""
    from .db import among
    from .removed_content import items_of
    now, ids = M.now_ms(), [u.id for u in people]
    gone = exists().where(M.KV.ns == "post_deleted", M.KV.key == M.Post.id)
    hid = {a: (n, d) for a, n, d in db.execute(select(M.Post.author_id, func.count(), func.count().filter(gone)).where(
        among(M.Post.author_id, ids), M.Post.hidden.is_(True), M.Post.at >= now - YEAR).group_by(M.Post.author_id))}
    down = items_of(db, ids)
    return {u.id: _score(u, now, *hid.get(u.id, (0, 0)), down.get(u.id, [])) for u in people}


def _score(u: M.User, now: int, removed: int, owner_deleted: int, taken_down: list[dict]) -> dict:
    age = min(40, int(40 * max(0, now - (u.created_at or now)) / YEAR))
    ver = (15 if u.phone_verified else 0) + (15 if u.email_verified else 0)
    restricted = ((u.settings or {}).get("restrictedUntil") or 0) > now
    staff = sum(1 for x in taken_down if x.get("at", 0) >= now - YEAR)      # what staff took down stays counted, also if its author deletes it later (vibeloop2)
    strikes = max(staff, removed - owner_deleted)
    standing = 0 if (u.suspended or restricted) else max(0, 30 - 10 * strikes)
    return {"score": age + ver + standing, "parts": {"age": age, "verified": ver, "standing": standing}, "max": {"age": 40, "verified": 30, "standing": 30}}


@router.get("/me/trust-score")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "trustScore"): raise HTTPException(404, "Not available")
    return score(db, u)


# ---- "today's vibe": the person's own activity today, never shown to anybody else (features.vibeMeter, OFF; the recommended answer) ----
BASE["features"].setdefault("vibeMeter", False); META["vibeMeter"] = ("hush", "vibeloop4", "normal", [])
DAY = 86_400_000


def vibe(db: Session, u: M.User) -> dict:
    from .activity import today
    from datetime import datetime, timedelta, timezone
    d = today(M.now_ms()); start = int(datetime.fromisoformat(d).replace(tzinfo=timezone(timedelta(hours=5, minutes=30))).timestamp() * 1000)   # India day
    n = {"drops": db.scalar(select(func.count()).select_from(M.Post).where(M.Post.author_id == u.id, M.Post.at >= start)) or 0,
         "moods": db.scalar(select(func.count()).select_from(M.Status).where(M.Status.user_id == u.id, M.Status.at >= start)) or 0,
         "comments": db.scalar(select(func.count()).select_from(M.Comment).where(M.Comment.by == u.id, M.Comment.at >= start)) or 0}
    return {"day": d, "counts": n, "score": min(100, 20 * n["drops"] + 15 * n["moods"] + 5 * n["comments"])}


@router.get("/me/vibe-score")
def my_vibe(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "vibeMeter"): raise HTTPException(404, "Not available")
    return vibe(db, u)
