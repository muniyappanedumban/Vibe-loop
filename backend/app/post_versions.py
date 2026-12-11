"""R187 section 19 (owner, 8 Dec): replacing a posted Drop's photos or videos keeps the post (its id, likes, comments and links) and
makes a new VERSION of its media. Behind features.postVersions (OFF): while off, editing works exactly as before and nothing is kept.

  On a media change (PATCH /posts/{pid} with a different media list), the media as it was is kept as a version (who, when, the list and
  its photo edits), at most 20 per post, and the post's canvas carries mediaVersion {n, at} so every viewer's app can say "Media
  updated". A change of words, place, alt text or cover is not a new media version.
  GET /posts/{pid}/versions   the author only (404 for anyone else and while off): the versions, newest first.
KV ns "postver", key the post id: no migration. Erased with the Drop (erase_extra BY_POST). Retention: the earlier files stay as long as
the Drop does, and go when it is erased; a Drop staff took down shows no versions (404)."""
import copy

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from . import models as M
from .db import get_db
from .security import current_user

router = APIRouter(tags=["post-versions"])
NS, MAX = "postver", 20


def on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return feature(db, u, "postVersions") is True


def _urls(media: list | None, url: str | None) -> list[str]:
    return [m.get("url") for m in (media or ([{"url": url}] if url else []))]


def before(db: Session, u: M.User, p: M.Post, new_urls: list[str] | None) -> dict | None:
    """The media as it is now, if this edit replaces it (and the switch is on)."""
    if new_urls is None or not on(db, u): return None
    old = _urls(p.media, p.media_url)
    if old == new_urls: return None
    return {"media": copy.deepcopy(p.media or [{"url": p.media_url, "kind": p.media_kind}]), "photos": copy.deepcopy((p.canvas or {}).get("photos"))}


def after(db: Session, u: M.User, p: M.Post, snap: dict | None) -> None:
    """Keep the old media as a version and mark the post, under the KV row's lock (two edits keep both)."""
    if not snap: return
    from .kvutil import kv_lock
    row = kv_lock(db, NS, p.id, {"items": []})
    items = list((row.value or {}).get("items") or [])
    n = (items[0]["n"] + 1) if items else 1; now = M.now_ms()
    row.value = {"items": [{"n": n, "at": now, "by": u.id, **snap}, *items][:MAX]}
    cv = dict(p.canvas or {}); cv["mediaVersion"] = {"n": n + 1, "at": now}; p.canvas = cv      # the live media is version n + 1


@router.get("/posts/{pid}/versions")
def versions(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.get(M.Post, pid[:40])
    if not on(db, u) or not p or p.hidden or p.author_id != u.id: raise HTTPException(404, "Post not found")      # a post staff took down shows no earlier media either (bg vibeloop2)
    r = db.get(M.KV, (NS, p.id))
    items = (r.value or {}).get("items") or [] if r else []
    return {"current": (p.canvas or {}).get("mediaVersion") or {"n": 1, "at": p.at},
            "items": [{"n": i["n"], "at": i["at"], "media": [{"url": m.get("url"), "kind": m.get("kind")} for m in i.get("media") or []]} for i in items]}
