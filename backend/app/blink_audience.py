"""EM-13-072 · Custom Blink audience: everyone · close (Inner Circle, as before) · custom (only the people picked), plus a
"hide from" list on any audience (like Moods' Mood Circle). One check, used by every place a Blink is shown to someone
else: the tray (bootstrap), one Blink (live_spark: view, viewers, replies, stickers), polls, chains, highlights. Custom
and close Blinks are never boosted. A viewer outside the audience gets the same 404 as for any hidden Blink."""
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M

MAX_INCLUDE, MAX_HIDE = 200, 500


def allowed(s: M.Spark, uid: str) -> bool:
    """Audience rules beyond close-friends (checked separately where it always was)."""
    if s.author_id == uid: return True
    if uid in (s.hide_from or []): return False
    if (s.audience or "everyone") == "custom": return uid in (s.include_ids or [])
    return True

def clean(db: Session, u: M.User, audience: str, include: list[str] | None, hide: list[str] | None) -> tuple[str, list, list]:
    inc = list(dict.fromkeys(x for x in (include or []) if x != u.id)); hid = list(dict.fromkeys(x for x in (hide or []) if x != u.id))
    if audience == "custom" and not inc: raise HTTPException(400, "Pick at least one person for a custom audience")
    if len(inc) > MAX_INCLUDE or len(hid) > MAX_HIDE: raise HTTPException(400, f"Up to {MAX_INCLUDE} people in a custom audience and {MAX_HIDE} hidden")
    known = set(db.scalars(select(M.User.id).where(M.User.id.in_(inc + hid or [""]))))
    if (set(inc) | set(hid)) - known: raise HTTPException(400, "Some of those people don't exist")
    return audience, (inc if audience == "custom" else []), hid

def public_to_boost(s: M.Spark) -> bool:
    return not s.close and (s.audience or "everyone") == "everyone" and not (s.hide_from or [])
