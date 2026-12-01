"""R44 items 6–7: Glow interactions, per mode, enforced here.

Admin master switches (features.*): glowLikes (reactions on Drops and likes on comments), glowComments (new comments), glowShares
(sharing a Drop to a chat or outside). They gate behaviour that already exists, so they stay ON by default; off means the server refuses
with 403 and post JSON says likesOff/commentsOff, so the app needs one rule. Duets (features.duets) and Remix Relay (addons.glow.remixRelay)
already have their own switches. Hush chats are not affected. Per-Drop likes/comments off (Post.likes_off / comments_off) comes with
the R44 migration and is checked here too, through the same functions."""
from fastapi import HTTPException
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE

for _k in ("glowLikes", "glowComments", "glowShares"): BASE["features"].setdefault(_k, True)
WORDS = {"glowLikes": "Likes are turned off for this Drop", "glowComments": "Comments are turned off for this Drop", "glowShares": "Sharing is turned off right now"}


def _switch(db: Session, u: M.User | None, flag: str) -> bool:
    from .realtime import feature
    if flag == "glowLikes": return feature(db, u, "glowLikes")       # literal names: test_switches_closed reads every switch asked
    if flag == "glowComments": return feature(db, u, "glowComments")
    if flag == "glowShares": return feature(db, u, "glowShares")
    return False


def allowed(db: Session, u: M.User | None, flag: str, p: M.Post | None = None) -> bool:
    if not _switch(db, u, flag): return False
    if p is not None and flag == "glowLikes" and getattr(p, "likes_off", False): return False
    if p is not None and flag == "glowComments" and getattr(p, "comments_off", False): return False
    return True


def need(db: Session, u: M.User, flag: str, p: M.Post | None = None):
    if not allowed(db, u, flag, p): raise HTTPException(403, WORDS[flag])
