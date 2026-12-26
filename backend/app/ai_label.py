"""AI-made label on posts (ONE LIST 1507, owner R38). features.aiLabels, OFF by default.

  - The author says so when posting or editing (aiMade: true/false); the server keeps it in posts.synthetic.
  - A moderator can set it (POST /admin/posts/{pid}/ai-label {on}). Once a moderator has set it the author can't take it away;
    only a moderator can (the lock is KV ns "aiLabel", key = post id, so no second column).
  - post JSON carries aiMade (true/false) while the feature is on; the label's words are the app's.
While the feature is off nothing is accepted or shown, and saved labels stay as they are for when it is switched on."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .config_resolver import BASE
from .db import get_db
from . import models as M
from .perms import perm
from .security import audit

router = APIRouter()
BASE["features"].setdefault("aiLabels", False)
NS = "aiLabel"


def on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return feature(db, u, "aiLabels")


def locked(db: Session, pid: str) -> bool: return db.get(M.KV, (NS, pid)) is not None


def made_by_raji(db: Session, p: M.Post) -> bool:
    """Is one of its files a clip RAJI Studio made? Those are AI-made whatever the author says."""
    from .avatar_keys import NS_PICTURE      # or a file with the person's own avatar or a made voice in it (marked by its id, avatar_use.mark); one saved and uploaded again as a photo is not known
    from .rji_studio import CLIP_NAMES
    ids = [str(x).split("/")[-1].split("?")[0].split(".")[0] for x in [p.media_url, *((m or {}).get("url") for m in p.media or [])] if x]
    return any((m := db.get(M.MediaFile, i)) and m.name in CLIP_NAMES for i in ids) or any(db.get(M.KV, (NS_PICTURE, i)) for i in ids)


def set_by_author(db: Session, u: M.User, p: M.Post, ai_made: bool | None):
    """Create/edit: the author's own say. Ignored while the feature is off. A moderator's label can't be cleared (409), nor the one of a RAJI clip."""
    if made_by_raji(db, p): p.synthetic = True; return
    if ai_made is None or not on(db, u): return
    if not ai_made and p.synthetic and locked(db, p.id): raise HTTPException(409, "A moderator marked this post as AI-made; that label stays")
    p.synthetic = bool(ai_made)


def json_of(db: Session, p: M.Post, me: M.User | None) -> dict:
    return {"aiMade": bool(p.synthetic)} if on(db, me) else {}


class LabelIn(BaseModel): on: bool


@router.post("/admin/posts/{pid}/ai-label")
def moderate(pid: str, b: LabelIn, a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    p = db.get(M.Post, pid[:40])
    if not p: raise HTTPException(404, "Post not found")
    p.synthetic = b.on
    if b.on: db.merge(M.KV(ns=NS, key=p.id, value={"by": a.handle, "at": M.now_ms()}))
    elif (r := db.get(M.KV, (NS, p.id))): db.delete(r)
    audit(db, a.handle, "post.ai_label", f"{p.id} {'on' if b.on else 'off'}"); db.commit()
    return {"id": p.id, "aiMade": p.synthetic, "locked": b.on}
