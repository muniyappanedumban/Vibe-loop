"""L1606 (Platform/scale, tab vibeloop9): the author sees a Drop's reaction counts change live. Switch features.liveReactionCounts, OFF.

Scale: one event at most every THROTTLE_SEC per Drop, sent only to the author (never to every viewer), counted by one grouped query on
ix_post_reactions_post_key; the throttle sits in the shared rate limiter, so every server agrees. A reaction that comes inside the window is
not lost: the next event (or the author opening the Drop) carries the newest counts."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .feature_registry import META
from . import models as M

BASE["features"].setdefault("liveReactionCounts", False); META["liveReactionCounts"] = ("glow", "vibeloop9", "normal", [])
THROTTLE_SEC = 2


def counts(db: Session, pid: str) -> dict[str, int]:
    return {k: n for k, n in db.execute(select(M.PostReaction.key, func.count()).where(M.PostReaction.post_id == pid).group_by(M.PostReaction.key)).all()}


def after_react(db: Session, p: M.Post):
    """main.react_post, after its commit. Never fails the reaction."""
    try:
        author = db.get(M.User, p.author_id)
        from .realtime import feature, publish
        if not author or not feature(db, author, "liveReactionCounts"): return
        from .ratelimit import limiter
        if limiter.hit(f"livecounts:{p.id}", 1, THROTTLE_SEC): return      # one event per window per Drop
        publish([author.id], {"type": "post.counts", "postId": p.id, "reactions": counts(db, p.id)})
    except Exception:
        import logging; logging.getLogger("vibeloop.live_counts").exception("live reaction counts not sent")
