"""R44 items 6–7: Glow interactions, per mode, enforced here.

Admin master switches (features.*): glowLikes (reactions on Drops and likes on comments), glowComments (new comments), glowShares
(sharing a Drop to a chat or outside). They gate behaviour that already exists, so they stay ON by default; off means the server refuses
with 403 and post JSON says likesOff/commentsOff, so the app needs one rule. Duets (features.duets) and Remix Relay (addons.glow.remixRelay)
already have their own switches. Hush chats are not affected. Per-Drop likes/comments off (Post.likes_off / comments_off) comes with
the R44 migration and is checked here too, through the same functions."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from .db import get_db
from .security import current_user
from . import models as M
from .config_resolver import BASE

router = APIRouter()
for _k in ("glowLikes", "glowComments", "glowShares"): BASE["features"].setdefault(_k, True)
BASE["features"].setdefault("postInteractionControls", False)   # R44 item 6: authors may turn likes/comments off per Drop (new: OFF by default)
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


def defaults_for_new(db: Session, u: M.User) -> dict:
    """The person's own postDefaults (settings), applied to a new Drop only while the switch is on."""
    from .realtime import feature
    if not feature(db, u, "postInteractionControls"): return {}
    d = (u.settings or {}).get("postDefaults") or {}
    return {k: v for k, v in (("likes_off", d.get("likesOff")), ("comments_off", d.get("commentsOff"))) if v is True}


class DefaultsIn(BaseModel): likesOff: bool | None = None; commentsOff: bool | None = None


@router.get("/me/post-defaults")
def get_defaults(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    d = (u.settings or {}).get("postDefaults") or {}
    return {"likesOff": d.get("likesOff") is True, "commentsOff": d.get("commentsOff") is True, "available": feature(db, u, "postInteractionControls")}


@router.put("/me/post-defaults")
def put_defaults(b: DefaultsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if (b.likesOff or b.commentsOff) and not feature(db, u, "postInteractionControls"): raise HTTPException(403, "Turning likes or comments off isn't available right now")
    from .private_account import fresh_settings; fresh_settings(db, u)
    s = dict(u.settings or {}); d = dict(s.get("postDefaults") or {})
    for k, v in b.model_dump(exclude_none=True).items(): d[k] = v
    s["postDefaults"] = d; u.settings = s; db.commit()
    return {"postDefaults": d}
