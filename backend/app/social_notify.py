"""Glow activity notices: reactions, comments, replies, @mentions, follows, comment likes.

Every helper adds a Notice row (module "social"); the existing after-commit hook sends it to open sockets and to push,
and Quiet Stack (notice_grouping) folds repeats into "Aanya and 4 others reacted to your Drop".
Never notifies: yourself, someone you've blocked or who blocked you, someone who restricted you (their Restrict hides
your activity from them), suspended accounts, or a user who turned that activity type off (settings.activity.<kind>
= false). @mentions only notify people who can actually see the post.
"""
import re
from sqlalchemy.orm import Session
from .leaving import leaving
from . import models as M

MENTION = re.compile(r"(?<![\w@])@([a-z0-9][a-z0-9._]{2,29})", re.I)
MAX_MENTIONS = 10


def _ok(db: Session, to_id: str | None, actor: M.User, kind: str) -> M.User | None:
    if not to_id or to_id == actor.id: return None
    from .v2common import blocked_between
    t = db.get(M.User, to_id)
    if leaving(actor): return None      # hidden from others: nothing is sent with their name
    if not t or t.suspended or blocked_between(db, actor.id, to_id): return None
    if db.get(M.Edge, (to_id, "restrict", actor.id)) is not None: return None
    if ((t.settings or {}).get("activity") or {}).get(kind) is False: return None
    return t


def activity(db: Session, to_id: str | None, actor: M.User, kind: str, verb: str, route: str, params: dict, body: str = ""):
    if not _ok(db, to_id, actor, kind): return False
    db.add(M.Notice(user_id=to_id, module="social", kind=kind, title=f"{actor.name} {verb}"[:200], body=(body or "")[:120], route=route, params=params))
    return True


def mentions(db: Session, text: str | None, actor: M.User, post: M.Post, where: str, skip: set[str] | None = None) -> int:
    """Notify @handles in text who can see the post. Returns how many were notified."""
    if not text or (post.audience == "chosen" and actor.id != post.author_id): return 0      # one chosen person's words never reach another
    from .v2common import find_by_handle
    from .comment_rules import may_mention
    from .routes_feed import can_see
    seen, n = set(skip or ()), 0
    from .user_app import setting
    mx = setting(db, "limits.mentionsNotifyMax", None); mx = MAX_MENTIONS if mx is None else int(mx)   # R96
    for h in MENTION.findall(text)[: mx * 2]:
        t = find_by_handle(db, h)
        if not t or t.id in seen: continue
        seen.add(t.id)
        if not can_see(db, post, t) or not may_mention(db, t, actor): continue
        if activity(db, t.id, actor, "mention", f"mentioned you {where}", "PostDetail", {"id": post.id}, text): n += 1
        if n >= mx: break
    return n


def post_reaction(db: Session, actor: M.User, post: M.Post):
    activity(db, post.author_id, actor, "reaction", "reacted to your Drop", "PostDetail", {"id": post.id}, post.text or "")


def comment(db: Session, actor: M.User, post: M.Post, cm: M.Comment, allowed: bool = False):
    if cm.held: return                                    # held by Comment Guard / Restrict: the author reviews it first
    told = {actor.id} | ({post.author_id} if allowed else set())      # allowed: its author has just let it through and needs no notice
    if not allowed and activity(db, post.author_id, actor, "comment", "commented on your Drop", "PostDetail", {"id": post.id, "comment": cm.id}, cm.text): told.add(post.author_id)
    if cm.reply_to and (parent := db.get(M.Comment, cm.reply_to)) and parent.by not in told:
        if activity(db, parent.by, actor, "comment", "replied to your comment", "PostDetail", {"id": post.id, "comment": cm.id}, cm.text): told.add(parent.by)
    mentions(db, cm.text, actor, post, "in a comment", skip=told)


def comment_like(db: Session, actor: M.User, cm: M.Comment):
    activity(db, cm.by, actor, "like", "liked your comment", "PostDetail", {"id": cm.post_id, "comment": cm.id}, cm.text)


def follow(db: Session, actor: M.User, target_id: str):
    activity(db, target_id, actor, "follow", "started following you", "CreatorProfile", {"id": actor.id, "from": actor.id}, actor.handle)
