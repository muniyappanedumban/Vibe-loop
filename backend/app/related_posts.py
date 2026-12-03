"""G17: "more like this" under a post. features.relatedPosts, OFF.   GET /posts/{pid}/related?limit= → {items: [post]}

By what the post is about (its hashtags, then its interest), newest first, never by who watched what: "people also watched" would tell about people.
Who may see a post is the feed's answer (routes_ranking._base and _visible: blocks, private accounts, "not interested", muted words), and safe search
counts as in search. Only posts that everybody may see are suggested, at most two from one person."""
from collections import Counter
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import current_user

router = APIRouter(tags=["glow"])
DAYS, POOL, EACH = 180, 100, 2
NO_TOPIC = {"", "life"}      # "Life" is what a post gets when its author chose nothing

@router.get("/posts/{pid}/related")
def related(pid: str, limit: int = Query(10, ge=1, le=20), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import ranking as RK, safe_search
    from .post_tags import MAX_TAG, PostTag
    from .realtime import feature
    from .routes_feed import viewable_post
    from .routes_ranking import _base, _visible
    from .routes_search2 import tag_norm
    from .serial import posts_json
    if not feature(db, u, "relatedPosts"): raise HTTPException(404, "Related posts are off")
    p = viewable_post(db, pid, u)
    key = lambda x: {t for t in (tag_norm(str(t))[:MAX_TAG] for t in x.tags or []) if t}  # noqa: E731
    tags, topic = key(p), (p.interest or "").lower()
    q = _base(db, u).where(M.Post.id != p.id, M.Post.audience == "public", M.Post.at > M.now_ms() - DAYS * 86_400_000).order_by(M.Post.at.desc(), M.Post.id).limit(POOL)
    found: dict[str, M.Post] = {}
    if tags: found.update({x.id: x for x in db.scalars(q.where(M.Post.id.in_(select(PostTag.post_id).where(PostTag.tag.in_(tags)))))})
    if topic not in NO_TOPIC: found.update({x.id: x for x in db.scalars(q.where(func.lower(M.Post.interest) == topic))})
    if not found: return {"items": []}
    rows = _visible(db, u, list(found.values()), RK.user_context(db, u, RK.get_config(db)))
    ok = {x["id"] for x in safe_search.apply(db, u, {"normalized": "", "results": [{"type": "posts", "id": x.id} for x in rows]})["results"]}
    near = lambda x: 2 * len(tags & key(x)) + ((x.interest or "").lower() == topic and topic not in NO_TOPIC)  # noqa: E731
    out: list[M.Post] = []; by: Counter = Counter()
    for x in sorted((x for x in rows if x.id in ok), key=lambda x: (-near(x), -x.at, x.id)):
        if by[x.author_id] < EACH: by[x.author_id] += 1; out.append(x)
        if len(out) == limit: break
    return {"items": posts_json(db, out, u)}
