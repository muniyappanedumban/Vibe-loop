"""L1055 Active Hours (tab vibeloop9): when a creator's audience reacts, by hour of the day (India time), for the creator's own eyes.
Switch features.audienceHours, OFF. GET /me/insights/active-hours

Privacy: counts only, never who; from reactions on the creator's own Drops in the last WINDOW_DAYS; nothing at all below MIN_PEOPLE
different people (too few to hide anybody). Scale: one grouped query on post_reactions joined to the creator's posts (ix_post_reactions_post_key
and posts(author_id, at)); the answer is 24 numbers."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import BigInteger, cast, func, select
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from . import models as M
from .security import current_user

BASE["features"].setdefault("audienceHours", False); META["audienceHours"] = ("glow", "vibeloop9", "normal", [])
router = APIRouter()
WINDOW_DAYS, MIN_PEOPLE, IST_MS = 28, 20, 19_800_000


@router.get("/me/insights/active-hours")
def active_hours(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "audienceHours"): raise HTTPException(404, "Not available")
    since = M.now_ms() - WINDOW_DAYS * 86_400_000; R, P = M.PostReaction, M.Post
    base = select(R).join(P, P.id == R.post_id).where(P.author_id == u.id, P.at > since - 30 * 86_400_000, R.at > since, R.user_id != u.id)
    people = db.scalar(select(func.count(func.distinct(R.user_id))).select_from(base.subquery())) or 0
    if people < MIN_PEOPLE: return {"enough": False, "people": None, "hours": None, "minPeople": MIN_PEOPLE}
    hour = (cast((R.at + IST_MS) / 3_600_000, BigInteger) % 24).label("h")
    rows = db.execute(select(hour, func.count()).join(P, P.id == R.post_id).where(P.author_id == u.id, P.at > since - 30 * 86_400_000, R.at > since, R.user_id != u.id).group_by(hour)).all()
    hours = [0] * 24
    for h, n in rows: hours[int(h)] = n
    total = sum(hours) or 1
    return {"enough": True, "people": people, "hours": [round(100 * n / total, 1) for n in hours], "best": max(range(24), key=lambda i: hours[i]), "days": WINDOW_DAYS, "tz": "Asia/Kolkata"}
