"""L1268 Mood Bubble (Hush; features.moodBubble, OFF): a person picks a mood in one chat and their own message bubbles there take that
mood's colour, for everyone in the chat, until they clear it or a day has passed. One of a fixed list (the app owns the colours).
It is a chat setting of that person, like a chat wallpaper: kept in the chat's per-member state, never on a message, and never
in any other chat. Choosing needs the switch; while it is off for a reader, no mood is sent to them (the chat looks as today).
  PUT /conv/{cid}/mood-bubble {mood: <one of MOODS> | null}  a member of the chat only"""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .ratelimit import write_limit

BASE["features"].setdefault("moodBubble", False); META["moodBubble"] = ("hush", "vibeloop4", "normal", [])
router = APIRouter()
MOODS = ("calm", "happy", "love", "focused", "celebrate", "low")
LASTS_MS = 24 * 3600_000


class MoodIn(BaseModel):
    mood: Literal["calm", "happy", "love", "focused", "celebrate", "low"] | None = None


def moods_of(db: Session, c: M.Conv, me: M.User) -> dict | None:
    """For conv_json: {"me" | member id: mood} of the moods still running in this chat, or None while the reader's switch is off."""
    from .realtime import feature
    if feature(db, me, "moodBubble") is not True: return None
    now = M.now_ms(); out = {}
    for uid in c.members:
        x = ((c.state or {}).get(uid) or {}).get("moodBubble")
        if isinstance(x, dict) and x.get("mood") in MOODS and int(x.get("until") or 0) > now: out["me" if uid == me.id else uid] = x["mood"]
    return out


@router.put("/conv/{cid}/mood-bubble")
def set_mood(cid: str, b: MoodIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    from .realtime import feature, publish
    from .routes_chat import set_state
    if feature(db, u, "moodBubble") is not True: raise HTTPException(404, "Not available")
    c = db.get(M.Conv, cid[:40])
    if not c or u.id not in (c.members or []): raise HTTPException(404, "Chat not found")
    from .routes_chat import conv_e2ee
    if b.mood and conv_e2ee(db, c): raise HTTPException(409, "A mood isn't sealed, so it isn't offered in sealed chats")      # bg vibeloop2's read: a mood like "low" is personal
    until = M.now_ms() + LASTS_MS if b.mood else None
    set_state(c, u.id, moodBubble=({"mood": b.mood, "until": until} if b.mood else None))
    db.commit(); publish(c.members, {"type": "conv.updated", "convId": c.id})
    return {"mood": b.mood, "until": until}
