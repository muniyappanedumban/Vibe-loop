"""Topic Follow (ONE LIST 1149): follow a #topic, not only people. A followed topic is an Edge(kind="topic", target=<tag>).
GET /feed?mode=topics (routes_feed) shows visible Drops carrying any followed tag, newest first. Admin switch
features.topicFollow (default OFF, like every new feature). Same visibility rules as every feed: blocks both ways, private profiles, circles,
scheduled and hidden posts never show."""
import unicodedata
from fastapi import APIRouter, Depends, HTTPException, Query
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
    from sqlalchemy.exc import IntegrityError
    try: db.add(M.Edge(user_id=u.id, kind="topic", target=t)); db.commit()
    except IntegrityError: db.rollback()   # two follows at once: the other one won, the answer is the same
    return {"topic": t, "following": True}

@router.delete("/topics/{tag}/follow")
def unfollow_topic(tag: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); t = norm_tag(tag)
    e = db.get(M.Edge, (u.id, "topic", t))
    if e: db.delete(e); db.commit()
    return {"topic": t, "following": False}

# ---------- topic pages (audit A/G19; features.topicPages, OFF) ----------
from .config_resolver import BASE  # noqa: E402
from .feature_registry import META  # noqa: E402
BASE["features"].setdefault("topicPages", False); META["topicPages"] = ("glow", "vibeloop2", "normal", [])
PAGE, READ = 20, 100      # posts on a page; rows one request may read

@router.get("/topics/{tag}")
def topic_page(tag: str, cursor: str | None = Query(None, max_length=70), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The newest posts with this tag that the viewer may see. The same rules as search: blocked words, safe search, mutes."""
    from .realtime import feature
    from .post_tags import MAX_TAG
    from .routes_search2 import tag_keep, tag_norm, tag_rows
    from .safe_search import apply
    from .search_v3 import n3, restricted
    from .serial import posts_json
    if feature(db, u, "topicPages") is not True: raise HTTPException(404, "Not found")
    t = norm_tag(tag); out = {"topic": t, "following": db.get(M.Edge, (u.id, "topic", t)) is not None, "items": [], "next": None}
    if any(w and w in n3(t) for w in restricted(db, "glow")): return out
    after = None
    if cursor:
        at, _, pid = cursor.partition("."); after = (int(at), pid) if at.isdecimal() and len(at) < 16 and pid else None
        if not after: raise HTTPException(400, "Invalid cursor")
    key = tag_norm(t)[:MAX_TAG]; rows = tag_rows(db, u, key, READ, after, for_everyone=True); kept = tag_keep(db, u, key, [p for _, p in rows])
    safe = apply(db, u, {"normalized": n3(t), "results": [{"type": "posts", "id": p.id} for p in kept], "related": []}); ok = {x["id"] for x in safe["results"]}
    kept = [p for p in kept if p.id in ok]; page = kept[:PAGE]; at_of = {p.id: at for at, p in rows}
    last = page[-1] if len(kept) > PAGE else rows[-1][1] if len(rows) == READ else None      # more on the next page: where this one ended
    return {**out, "items": posts_json(db, page, u), "next": f"{at_of[last.id]}.{last.id}" if last else None}


def post_has_topic(p: M.Post, topics: set[str]) -> bool:
    return any(unicodedata.normalize("NFC", str(x).strip().lstrip("#").lower()) in topics for x in (p.tags or []))
