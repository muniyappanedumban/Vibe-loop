"""Rising creators (audit A/G19; features.risingCreators, OFF): people on Glow who are gaining followers and aren't big yet. GET /discovery/rising → {items: [{user}]}, no numbers.
Who can be in it: known adults with a public account who posted publicly in the last two weeks. Only known adults see it (as "people you may know": never across the teen/adult line).
A follow counts when the follower's account was a month old at that moment, so a batch of new accounts lifts nobody. Old accounts that were bought for it still could: staff see nothing here that bans anyone."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .cache import cache
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .security import current_user

BASE["features"].setdefault("risingCreators", False); META["risingCreators"] = ("glow", "vibeloop2", "normal", [])
router = APIRouter(tags=["discovery"])
DAY = 86_400_000; DAYS, OLD, NEW_MIN, MOST, KEEP = 14, 30 * DAY, 20, 10_000, 200      # at least 20 new followers in 14 days; at most 10,000 in all

def candidates(db: Session) -> list[str]:
    """The same for everybody, worked out once an hour: ids, the fastest growing first."""
    E, F, now = M.Edge, M.User, M.now_ms(); since = now - DAYS * DAY
    new = dict(db.execute(select(E.target, func.count()).join(F, F.id == E.user_id).where(E.kind == "follow", E.at >= since, F.suspended == False, F.created_at <= E.at - OLD)  # noqa: E712
                          .group_by(E.target).having(func.count() >= NEW_MIN).order_by(func.count().desc()).limit(1000)).all())
    if not new: return []
    posted = set(db.scalars(select(M.Post.author_id).where(M.Post.author_id.in_(new), M.Post.at >= since, M.Post.at <= now, M.Post.hidden == False, M.Post.publish_at.is_(None), M.Post.audience == "public").distinct()))  # noqa: E712
    total = dict(db.execute(select(E.target, func.count()).where(E.kind == "follow", E.target.in_(posted)).group_by(E.target)).all()) if posted else {}
    return sorted((i for i, n in total.items() if n <= MOST), key=lambda i: (-new[i] / total[i] ** 0.5, i))[:KEEP]

@router.get("/discovery/rising")
def rising(limit: int = Query(12, ge=1, le=30), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .adult import is_known_adult
    from .content_prefs import active, muted_author
    from .leaving import away_sql
    from .realtime import feature
    from .routes_search2 import here
    from .private_account import is_private
    from .routes_trust import restricted
    from .safe_search import _labelled
    from .v2common import prof, user_json
    if feature(db, u, "risingCreators") is not True: raise HTTPException(404, "Not found")
    if not is_known_adult(u): return {"items": []}
    ids = cache.get_or_set("rising", 3600, lambda: candidates(db))
    people = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_(ids), M.User.id != u.id, M.User.id.in_(here(u)), away_sql(M.User.id, u.id),
                                                               M.User.id.not_in(select(M.Edge.target).where(M.Edge.user_id == u.id, M.Edge.kind.in_(("follow", "restrict", "mute"))))))} if ids else {}
    # asked now, not once an hour: limited by staff, labelled sensitive by a moderator (left out for everybody), and what this viewer muted or isn't interested in
    bad = _labelled(db, "user_label", list(people)); mine = active(db, u); no = bad.union(mine["ni"].get("author", ()), mine["ni"].get("profile", ()), mine["hide"].get("profile", ()))
    out = [x for i in ids if (x := people.get(i)) and i not in no and not restricted(x) and not muted_author(mine, i, "posts") and is_known_adult(x) and not is_private(x) and not prof(x)["hidden"]]
    return {"items": [{"user": user_json(x)} for x in out[:limit]]}
