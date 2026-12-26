"""Engagement manager: the mood of the comments under MY own Drop (owner 21 Dec growth spec; features.commentMood OFF). Counted with a small free
word list in English, Hindi (Latin and Devanagari) and Tamil; no outside service, no model. Only the author sees it; nobody's comment is scored
for anyone else, and held or hidden comments are left out.  GET /me/posts/{pid}/comment-mood"""
import re
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import current_user
from .config_resolver import BASE as _BASE
from .feature_registry import META as _META

router = APIRouter(tags=["comment-mood"])
_BASE["features"].setdefault("commentMood", False); _META["commentMood"] = ("glow", "vibeloop3", "normal", [])
_BASE["features"].setdefault("kindFirst", False); _META["kindFirst"] = ("glow", "vibeloop3", "normal", [])  # routes_feed.list_comments
GOOD = re.compile(r"\b(love|loved|lovely|great|awesome|nice|beautiful|super|amazing|best|thanks|thank you|wow|good|cute|superb|mast|badhiya|accha|achha|shandar|"
                  r"semma|arumai|nalla|azhagu|sooper)\b|बहुत अच्छा|सुंदर|शानदार|அருமை|சூப்பர்|அழகு|நல்ல|❤|😍|👏|🔥", re.I)
BAD = re.compile(r"\b(hate|bad|worst|ugly|boring|fake|stupid|waste|trash|poor|bekar|bakwas|ganda|mosam|kevalam|waste of time)\b|बेकार|बकवास|மோசம்|கேவலம்|👎|😡", re.I)


def mood(text: str) -> str:
    g, b = len(GOOD.findall(text or "")), len(BAD.findall(text or ""))
    return "good" if g > b else "bad" if b > g else "neutral"


@router.get("/me/posts/{pid}/comment-mood")
def comment_mood(pid: str, db: Session = Depends(get_db), u=Depends(current_user)):
    from .realtime import feature
    if feature(db, u, "commentMood") is not True: raise HTTPException(404, "Not available")
    p = db.get(M.Post, pid)
    if not p or p.author_id != u.id: raise HTTPException(404, "Not your post")
    rows = db.scalars(select(M.Comment.text).where(M.Comment.post_id == pid, M.Comment.held == False).limit(2000)).all()  # noqa: E712
    out = {"good": 0, "bad": 0, "neutral": 0}
    for t in rows: out[mood(t)] += 1
    return {**out, "total": len(rows), "how": "a word list in English, Hindi and Tamil; a guide, not a judgement"}
