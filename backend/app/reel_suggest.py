"""Owner 12 Dec (c): suggestions while making a reel (features.reelSuggest, OFF). Rule-based on this server: no paid AI, no face
recognition, nothing sent anywhere.
  POST /studio/suggest {text, interest?}  -> {hashtags: [...], captions: [...]}
- hashtags: the tags most used on recent public, visible posts that share a word with the caption (30 days, 800 posts read at most),
  then the most used overall. Restricted search words never come back. The person's own tags already in the caption are left out.
- captions: short fixed starters filled with the caption's first words or the interest. Plain text, nothing generated.
Sounds come from GET /sounds/trending (already there); people are tagged through the existing tag-approval flow (each person agrees)."""
from __future__ import annotations
import re
from collections import Counter
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from . import models as M
from .security import current_user
from .ratelimit import write_limit
from .feature_registry import META

BASE["features"].setdefault("reelSuggest", False); META["reelSuggest"] = ("glow", "vibeloop9", "utility", [])
router = APIRouter()
TAG = re.compile(r"#([\w]{2,30})"); WORD = re.compile(r"[\w]{3,30}")
STARTERS = ["{t} vibes only", "POV: {t}", "A little bit of {t} today", "{t}, but make it reel", "Who else loves {t}?"]


class SuggestIn(BaseModel):
    text: str = Field(default="", max_length=2200); interest: str = Field(default="", max_length=30)


def _on(db: Session, u: M.User) -> None:
    from .realtime import feature
    if not feature(db, u, "reelSuggest"): raise HTTPException(403, "Suggestions aren't available right now")


@router.post("/studio/suggest")
def suggest(b: SuggestIn, u: M.User = Depends(current_user), db: Session = Depends(get_db), _=Depends(write_limit("reelsuggest"))):
    _on(db, u)
    from .search_v3 import restricted
    bad = restricted(db, "glow"); have = {t.lower() for t in TAG.findall(b.text)}
    words = {w.lower() for w in WORD.findall(TAG.sub(" ", b.text))} | ({b.interest.lower()} if b.interest else set())
    rows = db.scalars(select(M.Post.text).where(M.Post.hidden == False, M.Post.audience == "public", M.Post.publish_at.is_(None),  # noqa: E712
                                                M.Post.at >= M.now_ms() - 30 * 86_400_000).order_by(M.Post.at.desc()).limit(800)).all()
    near, all_ = Counter(), Counter()
    for t in rows:
        tags = {x.lower() for x in TAG.findall(t or "")}
        if not tags: continue
        all_.update(tags)
        if words & ({w.lower() for w in WORD.findall(t or "")} | tags): near.update(tags)
    ok = lambda x: x not in have and not any(w in x for w in bad)  # noqa: E731
    out = [x for x, _ in near.most_common(30) if ok(x)][:8]
    out += [x for x, _ in all_.most_common(30) if ok(x) and x not in out][:8 - len(out)]
    topic = " ".join(WORD.findall(TAG.sub(" ", b.text))[:3]) or b.interest or "today"
    return {"hashtags": ["#" + x for x in out], "captions": [s.format(t=topic) for s in STARTERS]}
