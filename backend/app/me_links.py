"""Two routes the app already calls (vibeloop6's api_map; vibeloop8, R94).
  GET/PUT /me/media-prefs   Vibe Lite data saver (mobile/src/lib/vibeLite.ts): {autoplay: "always"|"wifi"|"never"} in the person's
                            settings. features.vibeLite, OFF (404). While OFF a PUT may still put back a non-"never" value: when the
                            admin turns Lite off the app restores the person's own choice (restoreIfOff), which must not be stuck.
  GET /links/resolve?url=   Incoming links (mobile/src/lib/links.ts): only OUR public site (public_site.cfg base) /p/<id> and /@<handle>,
                            and vibeloop://p/<id> | vibeloop://@<handle>. Answers {route: PostDetail|CreatorProfile, params} after the
                            same checks as opening it in the app (viewable_post; a person who is gone or blocked either way is "not found";
                            a private profile opens as the app shows it, locked). Anything else 404: never a redirect, never fetched (no SSRF; link_preview is
                            for other sites)."""
import re
from typing import Literal
from urllib.parse import urlsplit, unquote
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .config_resolver import BASE
from .security import current_user

BASE["features"].setdefault("vibeLite", False)   # OFF until an admin turns it on (the app reads features.vibeLite)
from .feature_registry import META  # noqa: E402
# UX lane 1 (vibeloop8): a link to something removed opens a "This isn't available" page instead of nothing (the app reads features.linkGone;
# /links/resolve already answers 404 for it, and "Not one of our links" for a link that is not ours, which the app keeps ignoring)
BASE["features"].setdefault("linkGone", False); META["linkGone"] = ("both", "vibeloop8", "normal", [])
router = APIRouter(tags=["me-links"])
AUTOPLAY = ("always", "wifi", "never")
ID = re.compile(r"^[A-Za-z0-9_-]{1,40}$"); HANDLE = re.compile(r"^@?[A-Za-z0-9._]{1,40}$")


def _lite(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return feature(db, u, "vibeLite")


@router.get("/me/media-prefs")
def get_prefs(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _lite(db, u): raise HTTPException(404, "Not available")
    v = ((u.settings or {}).get("mediaPrefs") or {}).get("autoplay")
    return {"autoplay": v if v in AUTOPLAY else "always"}


class PrefsIn(BaseModel):
    model_config = {"extra": "forbid"}
    autoplay: Literal["always", "wifi", "never"]


@router.put("/me/media-prefs")
def put_prefs(b: PrefsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _lite(db, u) and b.autoplay == "never": raise HTTPException(404, "Not available")   # restoring the person's own value always works
    from .private_account import fresh_settings
    fresh_settings(db, u); s = dict(u.settings or {}); s["mediaPrefs"] = {**(s.get("mediaPrefs") or {}), "autoplay": b.autoplay}
    u.settings = s; db.commit()
    return {"autoplay": b.autoplay}


def _ours(db: Session, req: Request, url: str) -> tuple[str, str] | None:
    """('p', id) | ('@', handle) for one of our links, else None."""
    from .public_site import cfg
    m = re.fullmatch(r"(?:loopvib|vibeloop)://(p/|@)([^/?#]{1,64})/?", url, re.I)
    if m: return ("p" if m.group(1).lower() == "p/" else "@", unquote(m.group(2)))
    base = urlsplit(cfg(req)["base"]); x = urlsplit(url)
    if x.scheme != "https" and not (x.scheme == base.scheme == "http"): return None
    port = lambda y: y.port or {"https": 443, "http": 80}.get(y.scheme)   # an explicit :443 is the same site
    if (x.hostname or "").lower() != (base.hostname or "").lower() or port(x) != port(base) or x.username or x.password: return None
    rest = x.path[len(base.path.rstrip("/")):] if x.path.startswith(base.path.rstrip("/") + "/") else None
    if rest is None: return None
    m = re.fullmatch(r"/(p/|@)([^/]{1,64})/?", rest)
    return ("p" if m.group(1) == "p/" else "@", unquote(m.group(2))) if m else None


@router.get("/links/resolve")
def resolve(req: Request, url: str = Query(min_length=8, max_length=512), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    hit = _ours(db, req, url.strip())
    if not hit: raise HTTPException(404, "Not one of our links")
    kind, key = hit
    if kind == "p":
        if not ID.fullmatch(key): raise HTTPException(404, "Not found")
        from .routes_feed import viewable_post
        p = viewable_post(db, key, u)
        if p.publish_at and p.author_id != u.id: raise HTTPException(404, "Post not found")
        return {"route": "PostDetail", "params": {"id": p.id}}
    if not HANDLE.fullmatch(key): raise HTTPException(404, "Not found")
    from .v2common import find_by_handle, blocked_between, prof, are_friends
    from .leaving import gone_for
    t = find_by_handle(db, key)
    if t is None or gone_for(u, t) or (t.id != u.id and blocked_between(db, u.id, t.id)): raise HTTPException(404, "Not found")
    if t.id != u.id and prof(t)["hidden"] and not are_friends(db, u.id, t.id): raise HTTPException(404, "Not found")   # as @ID lookup: a link can't confirm a hidden account
    return {"route": "CreatorProfile", "params": {"id": t.id}}
