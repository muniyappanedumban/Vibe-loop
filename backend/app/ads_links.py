"""Where an ad may lead (owner 26 Dec, ads text §8). adsLinkKinds, OFF: any https page, and a photo, video or card ad needs one, as before.
ON: every ad may have a link and none needs one; staff tick the kinds that are open; a short link that hides its page is refused.
  POST /business/ads/link-check {url}     what kind it is, whether it is allowed and what people will see, before the ad is sent
  GET  /business/ads/my-pages             this person's own pages inside LoopVib to choose from
  GET|PUT /admin/ads/links
Taps are counted as before (AdEvent click). The page is read by link_preview: https, public addresses only, checked again at every step."""
from urllib.parse import urlsplit
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import ads_sets as SETS, models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .security import current_user

KEY, NAME = "adsLinkKinds", "links"
BASE["features"].setdefault(KEY, False); META[KEY] = ("glow", "vibeloop4", "normal", ["adsManager"])
router = APIRouter(tags=["ads-links"]); READ, WRITE = perm("adreview"), perm("config")
NAMES = {"inside": "A page inside LoopVib", "website": "Website", "play": "Android app", "appstore": "iPhone app", "whatsapp": "Chat app", "instagram": "Photo app", "facebook": "Social app", "youtube": "Video site", "other": "Another app or map"}
KINDS = tuple(NAMES); Kind = Literal[KINDS]      # type: ignore[valid-type]
HOSTS = {"play": ("play.google.com", "market.android.com"), "appstore": ("apps.apple.com", "itunes.apple.com"), "whatsapp": ("wa.me", "whatsapp.com"), "instagram": ("instagram.com", "instagr.am", "ig.me"),
         "facebook": ("facebook.com", "fb.com", "fb.me", "m.me"), "youtube": ("youtube.com", "youtu.be"),
         "other": ("t.me", "telegram.me", "x.com", "twitter.com", "linkedin.com", "lnkd.in", "threads.net", "threads.com", "snapchat.com", "pinterest.com", "sharechat.com", "mojapp.in", "maps.app.goo.gl", "maps.google.com")}
HIDES = ("bit.ly", "tinyurl.com", "goo.gl", "t.co", "ow.ly", "is.gd", "buff.ly", "cutt.ly", "rb.gy", "shorturl.at", "tiny.cc", "rebrand.ly", "s.id", "t.ly")
DEFAULT = {"kinds": ["inside", "website", "play", "appstore"]}


def on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return feature(db, u, KEY) is True

def _of(host: str, names) -> bool: return any(host == n or host.endswith("." + n) for n in names)

def _ours() -> list[str]:
    from .watch import hosts
    return [h.rsplit(":", 1)[0] for h in hosts()]

def kind(url: str) -> str:
    """What a link opens, by its host. Never by its words."""
    host = (urlsplit(url).hostname or "").lower().rstrip(".")
    if host in _ours(): return "inside"
    return next((k for k, hs in HOSTS.items() if _of(host, hs)), "website")

def open_kinds(db: Session) -> list[str]: ks = SETS.load(db, NAME, DEFAULT)["kinds"]; return [k for k in KINDS if k in ks]

def kinds(db: Session, u: M.User | None) -> list[str]:
    """For the forms. The switch off: a link is a website, as before."""
    return open_kinds(db) if on(db, u) else ["website"]

def why_not(db: Session, url: str) -> str | None:
    from .link_safety import blocklist
    from .routes_ad_creatives import safety_settings
    from .safe_links import problem
    bad = [d.lower() for d in [*blocklist(db)["blockedDomains"], *safety_settings(db)["blockedDomains"]]]
    if not url.startswith("https://"): return "A link starts with https://"
    if p := problem(url, bad): return p
    host = (urlsplit(url).hostname or "").lower()
    if _of(host, HIDES) and not _of(host, HOSTS["other"]): return "This short link hides where it goes. Use the full address"
    if (k := kind(url)) not in (ok := open_kinds(db)): return f"Links to {NAMES[k]} aren't open for ads. Open are: {', '.join(NAMES[x] for x in ok) or 'none'}"
    return None

def must(db: Session, owner: M.User | None, *urls) -> None:
    """Called where a campaign or an ad is saved."""
    if not on(db, owner): return
    for x in urls:
        if x and (p := why_not(db, str(x))): raise HTTPException(400, p)

def shown(url: str | None) -> dict | None:
    """What the ad tells a person before they tap: the kind and the site's name."""
    return {"kind": (k := kind(url)), "name": NAMES[k], "host": (urlsplit(url).hostname or "").removeprefix("www.")} if url else None


def of_ad(db: Session, owner: M.User | None, cr, url: str | None, cta: str | None = None) -> dict:
    """For the ad a person sees. No link and nothing else to open: no button, instead of one that does nothing. cta: the button of an ad without a version of its own."""
    from .routes_ad_creatives import PROFILE_CTAS
    out: dict = {}
    if (cr.cta if cr is not None else cta) in PROFILE_CTAS and owner: out["profile"] = {"id": owner.id, "handle": owner.handle, "name": owner.name}
    if not on(db, owner): return out
    if url: return {**out, "link": shown(url)}
    return out if out or cr is None or cr.format not in ("image", "video", "carousel", "blink", "flick", "audio", "text", "banner_ad") else {"cta": None}


class LinkIn(BaseModel): url: str = Field(min_length=9, max_length=300)

@router.post("/business/ads/link-check")
def link_check(b: LinkIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """{ok, why, kind, name, host, title, description, image, read}. read false: the link is allowed, but its page showed us nothing."""
    from . import link_preview as LP
    from .ratelimit import client_ip, enforce_write
    from .routes_advertisers import my_adv
    a = my_adv(db, u)
    if not on(db, db.get(M.User, a.owner_id)): raise HTTPException(404, "Not found")
    url = b.url.strip(); why = why_not(db, url)
    if why: return {"ok": False, "why": why, **({k: v for k, v in (shown(url) or {}).items()} if url.startswith("https://") else {}), "read": False}
    base = {"ok": True, "why": "", **shown(url)}
    if base["kind"] == "inside": return {**base, "read": False}      # our own page: nothing to fetch
    enforce_write("link_preview", u.id, client_ip(req))
    try: p = LP.fetch(db, url)
    except LP.Gone: return {**base, "ok": False, "why": "This page isn't there. Look at the address again", "read": False}
    except HTTPException as e:
        if e.status_code == 400: return {**base, "ok": False, "why": str(e.detail), "read": False}
        return {**base, "read": False}
    if p["url"] != url and (why := why_not(db, p["url"])): return {**base, "ok": False, "why": f"This link goes on to another page. {why}", "read": False}      # a redirect to a closed kind or a blocked page
    return {**base, **{x: p.get(x) for x in ("title", "description", "image")}, "read": bool(p.get("title") or p.get("description"))}

@router.get("/business/ads/my-pages")
def my_pages(req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from sqlalchemy import select
    from .public_site import cfg
    from .routes_advertisers import my_adv, sponsorable
    a = my_adv(db, u); own = db.get(M.User, a.owner_id)
    if not on(db, own): raise HTTPException(404, "Not found")
    site = cfg(req)["base"]
    if not site.startswith("https://") or not own: return {"pages": []}      # no public website set: nothing to lead to
    ps = db.scalars(select(M.Post).where(M.Post.author_id == own.id, M.Post.audience == "public", M.Post.hidden == False).order_by(M.Post.at.desc()).limit(12))  # noqa: E712
    return {"pages": [{"name": f"My page {own.handle}", "url": f"{site}/{own.handle}"}, *({"name": " ".join((p.text or "A post").split())[:60] or "A post", "url": f"{site}/p/{p.id}"} for p in ps if sponsorable(p, own.id))]}


class KindsIn(SETS.Saved): kinds: list[Kind]

def _page(db: Session) -> dict: return {**SETS.page(db, NAME, DEFAULT), "on": on(db, None), "all": [{"id": k, "name": n, "open": k in open_kinds(db)} for k, n in NAMES.items()]}

@router.get("/admin/ads/links")
def get_kinds(a: M.User = Depends(READ), db: Session = Depends(get_db)): return _page(db)

@router.put("/admin/ads/links")
def put_kinds(b: KindsIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    """Ads that run keep their link; one whose kind was closed is refused at its next change."""
    SETS.save(db, a, NAME, DEFAULT, {"kinds": [k for k in KINDS if k in b.kinds]}, b); return _page(db)
