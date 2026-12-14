"""R167-12 VibePulse (owner's innovation list): one personal activity dashboard, for the person's own eyes only.
It only counts what this person already has: time in the app (their own wellbeing minutes), what they made this week and the
replies it got, the messages they sent, and the pushes Focus held back. Every number is this week next to last week. No names of
other people, nothing about anybody else, nothing new stored, no other person can ask for it (there is no /users/{id} door).
Each part shows only while its own switch is on for this person (wellbeing, focus insight), so VibePulse never opens a door those
switches keep shut. Switch: features.vibePulse (OFF) through feature_center.may: the admin's targeting and the person's own "off"."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .security import current_user

BASE["features"].setdefault("vibePulse", False); META["vibePulse"] = ("glow", "vibeloop4", "normal", [])
router = APIRouter()
DAY = 86_400_000


def _n(db: Session, q) -> int: return int(db.scalar(q) or 0)


def making(db: Session, uid: str, a: int, b: int) -> dict:
    """What this person made between a and b (ms), and how many replies it got from other people (counted, never named)."""
    mine = select(M.Post.id).where(M.Post.author_id == uid, M.Post.hidden == False)  # noqa: E712
    return {
        "drops": _n(db, select(func.count()).select_from(M.Post).where(M.Post.author_id == uid, M.Post.hidden == False, M.Post.at >= a, M.Post.at < b)),  # noqa: E712
        "blinks": _n(db, select(func.count()).select_from(M.Spark).where(M.Spark.author_id == uid, M.Spark.at >= a, M.Spark.at < b)),
        "reactions": _n(db, select(func.count()).select_from(M.PostReaction).where(M.PostReaction.post_id.in_(mine), M.PostReaction.user_id != uid,
                                                                                  M.PostReaction.at >= a, M.PostReaction.at < b)),
        "comments": _n(db, select(func.count()).select_from(M.Comment).where(M.Comment.post_id.in_(mine), M.Comment.by != uid, M.Comment.held == False,  # noqa: E712
                                                                            M.Comment.at >= a, M.Comment.at < b)),
    }


def talking(db: Session, uid: str, a: int, b: int) -> dict:
    """Hush messages this person sent (chat_messages; ix_chat_messages_sender_at). Deleted ones and scheduled ones not yet gone are left out."""
    t = M.now_ms(); c = M.ChatMsg
    return {"messagesSent": _n(db, select(func.count()).select_from(c).where(c.sender == uid, c.at >= a, c.at < b, c.deleted == False,  # noqa: E712
                                                                            (c.send_at.is_(None)) | (c.send_at <= t)))}


def time_spent(db: Session, u: M.User) -> dict | None:
    """The person's own app minutes (wellbeing), this week and last, by their local day. None while wellbeing is off for them."""
    from .realtime import feature
    if not feature(db, u, "wellbeing"): return None
    import datetime as dt
    from .routes_wellbeing import UsageDay, local_now, prefs_of
    now = local_now(prefs_of(db, u.id)); days = [(now - dt.timedelta(days=i)).strftime("%Y-%m-%d") for i in range(13, -1, -1)]
    used = dict(db.execute(select(UsageDay.day, UsageDay.minutes).where(UsageDay.user_id == u.id, UsageDay.day >= days[0])).all())
    this, last = days[7:], days[:7]
    return {"days": [{"day": d, "minutes": int(used.get(d, 0))} for d in this],
            "minutes": sum(int(used.get(d, 0)) for d in this), "minutesBefore": sum(int(used.get(d, 0)) for d in last)}


def focus(db: Session, u: M.User) -> dict | None:
    """Pushes Focus held back, only for the modes whose insight the admin switched on (as /me/focus/insight). None when there is none."""
    from .focus_modes import insight
    held = (insight(u=u, db=db) or {}).get("heldBack") or {}
    return {"heldBack": held} if held else None


@router.get("/me/vibepulse")
def pulse(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .feature_center import may
    if not may(db, u, "vibePulse"): raise HTTPException(404, "Not available")
    t = M.now_ms(); week, before = (t - 7 * DAY, t), (t - 14 * DAY, t - 7 * DAY)
    return {"since": week[0], "until": week[1],
            "making": making(db, u.id, *week), "makingBefore": making(db, u.id, *before),
            "talking": talking(db, u.id, *week), "talkingBefore": talking(db, u.id, *before),
            "time": time_spent(db, u), "focus": focus(db, u)}
