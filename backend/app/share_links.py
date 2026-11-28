"""Universal share + deep links (social spec §18, vlq #339). Reuses the public site's canonical URLs (/@handle, /p/<id>);
no second link scheme and no invented domains: the only https hosts accepted are the configured SITE_URL host plus any
listed in SHARE_HOSTS (comma-separated).

  POST /share {kind: post|profile, id}   → {url, text} for a PUBLIC post/profile (private/hidden/teen → 403)
  GET  /links/resolve?url=…              → {route, params} the app navigates to, or 404 (unknown/hidden/foreign host)
  GET  /_site/.well-known/apple-app-site-association → iOS universal links; empty unless IOS_APP_IDS is set (TEAMID.bundle)

Resolve never reveals whether a hidden post or private profile exists: both answer the same 404 as "not found".
"""
import os, re
from urllib.parse import urlparse
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .public_site import _post_ok, _visible_user

router = APIRouter(tags=["share"])
site_router = APIRouter(prefix="/_site", include_in_schema=False)  # beside public_site's assetlinks.json
ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
HANDLE_RE = re.compile(r"^[A-Za-z0-9._]{1,40}$")


def site_base() -> str:
    """The public site origin for share links: SITE_URL only. Never the request's Host header (a spoofed Host would
    otherwise mint and accept links on any domain)."""
    # Always SITE_URL (staging also runs ENV=dev, so "dev" can't mean "local"). Local dev sets SITE_URL in backend/.env;
    # http is accepted only for a localhost address.
    base = os.environ.get("SITE_URL", "").strip().rstrip("/")
    if base.startswith("https://") or re.match(r"^http://(localhost|127\.0\.0\.1)(:\d+)?(/|$)", base): return base
    raise HTTPException(503, "Public site not configured")

def allowed_hosts() -> set[str]:
    hs = {urlparse(site_base()).hostname or ""}
    hs |= {h.strip().lower() for h in os.environ.get("SHARE_HOSTS", "").split(",") if h.strip()}
    return {h for h in hs if h}

def _base_path() -> str: return urlparse(site_base()).path.rstrip("/")


class ShareIn(BaseModel):
    kind: str = Field(pattern="^(post|profile)$")
    id: str = Field(min_length=1, max_length=64)


@router.post("/share")
def share(b: ShareIn, req: Request, db: Session = Depends(get_db)):
    base = site_base()
    if b.kind == "post":
        p = db.get(M.Post, b.id); u = db.get(M.User, p.author_id) if p else None
        if not (_post_ok(p) and _visible_user(u)): raise HTTPException(403, "Only public Drops can be shared as a link")
        return {"url": f"{base}/p/{p.id}", "text": (p.text or f"A Drop by {u.name}")[:120]}
    u = db.get(M.User, b.id)
    if not _visible_user(u): raise HTTPException(403, "Only public profiles can be shared as a link")
    return {"url": f"{base}/@{u.handle.lstrip('@')}", "text": f"{u.name} ({u.handle}) on VibeLoop"}


def _nf(): raise HTTPException(404, "Link not found")

@router.get("/links/resolve")
def resolve(req: Request, url: str = Query(..., max_length=500), db: Session = Depends(get_db)):
    from .ratelimit import limiter
    from .ratelimit import client_ip
    if limiter.hit(f"linkres:ip:{client_ip(req)}", 120, 600): raise HTTPException(429, "Too many link lookups")  # handle enumeration
    u = urlparse(url.strip())
    if u.scheme == "vibeloop":  # app scheme: vibeloop://p/<id>, vibeloop://@handle (vibeloop://open/<Route> stays app-side)
        path = "/" + (u.netloc + u.path).lstrip("/")
    elif u.scheme == "https" and (u.hostname or "").lower() in allowed_hosts():
        path = u.path; bp = _base_path()
        if bp and path.startswith(bp + "/"): path = path[len(bp):]
    else: _nf()
    if m := re.fullmatch(r"/p/([^/]+)/?", path):
        pid = m.group(1)
        if not ID_RE.match(pid): _nf()
        p = db.get(M.Post, pid)
        if not (_post_ok(p) and _visible_user(db.get(M.User, p.author_id))): _nf()
        return {"route": "PostDetail", "params": {"id": p.id}}
    if m := re.fullmatch(r"/@([^/]+)/?", path):
        h = m.group(1)
        if not HANDLE_RE.match(h): _nf()
        from .v2common import find_by_handle
        usr = find_by_handle(db, h)
        if not _visible_user(usr): _nf()
        return {"route": "CreatorProfile", "params": {"id": usr.id}}
    _nf()


@site_router.get("/.well-known/apple-app-site-association")
def aasa():
    ids = [x.strip() for x in os.environ.get("IOS_APP_IDS", "").split(",") if x.strip()]
    return JSONResponse({"applinks": {"details": [{"appIDs": ids, "components": [{"/": "/p/*"}, {"/": "/@*"}]}] if ids else []}})
