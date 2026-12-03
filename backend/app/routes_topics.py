"""Topic Follow (ONE LIST 1149): follow a #topic, not only people. A followed topic is an Edge(kind="topic", target=<tag>).
GET /feed?mode=topics (routes_feed) shows visible Drops carrying any followed tag, newest first. Admin switch
features.topicFollow (default OFF, like every new feature). Same visibility rules as every feed: blocks both ways, private profiles, circles,
scheduled and hidden posts never show."""
import unicodedata
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user

router = APIRouter(tags=["topics"])
MAX_TOPICS = 100
SCAN_MAX = 200  # rows one topics-feed request may read (10 pages); the cursor carries on from there

def norm_tag(raw: str) -> str:
    t = unicodedata.normalize("NFC", (raw or "").strip().lstrip("#").strip().lower())  # T2: same tag typed composed or decomposed
    # letters/digits in any script plus their combining marks (Tamil, Hindi … vowel signs), underscores inside, 1..30
    ok = 0 < len(t) <= 30 and t[0].isalnum() and all(ch.isalnum() or ch == "_" or unicodedata.category(ch).startswith("M") for ch in t)
    if not ok: raise HTTPException(400, "Use a topic of 1-30 letters or numbers")
    return t

def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "topicFollow"): raise HTTPException(403, "Following topics is turned off")

def my_topics(db: Session, u: M.User) -> list[str]:
    return list(db.scalars(select(M.Edge.target).where(M.Edge.user_id == u.id, M.Edge.kind == "topic").order_by(M.Edge.at.desc())))

@router.get("/me/topics")
def list_topics(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); return {"topics": my_topics(db, u), "max": MAX_TOPICS}

@router.post("/topics/{tag}/follow")
def follow_topic(tag: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); t = norm_tag(tag)
    if db.get(M.Edge, (u.id, "topic", t)): return {"topic": t, "following": True}  # idempotent (double tap, retry)
    n = db.scalar(select(func.count()).select_from(M.Edge).where(M.Edge.user_id == u.id, M.Edge.kind == "topic")) or 0
    if n >= MAX_TOPICS: raise HTTPException(409, f"You can follow up to {MAX_TOPICS} topics")
    db.add(M.Edge(user_id=u.id, kind="topic", target=t)); db.commit()
    return {"topic": t, "following": True}

@router.delete("/topics/{tag}/follow")
def unfollow_topic(tag: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); t = norm_tag(tag)
    e = db.get(M.Edge, (u.id, "topic", t))
    if e: db.delete(e); db.commit()
    return {"topic": t, "following": False}

def post_has_topic(p: M.Post, topics: set[str]) -> bool:
    return any(unicodedata.normalize("NFC", str(x).strip().lstrip("#").lower()) in topics for x in (p.tags or []))
