"""Promotional short links (EM-16-011): /l/{code} → a brand's own https page, with click tracking.

Safety:
  • Off by default (KV promo_links/settings {enabled}); when off every /l/{code} answers 404.
  • No open redirect: the destination must be https on the brand's website host (or a subdomain), or exactly one of the
    brand's listed links; link shorteners / link-in-bio hosts are never allowed. Checked on create AND again on every click (a brand that changes its
    website stops old links instead of sending people somewhere unexpected).
  • Archived brands and deactivated links answer 404. Codes are random (no guessable enumeration of campaigns).
  • Clicks store no IP and no user agent: only a daily, salted, one-way hash for de-duplication, a coarse device class
    and the referring host. Signed-in identity is never read here.
Admin (marketing): create / list (clicks, unique per day) / activate / deactivate / switch. Every write is audited.
"""
import hashlib
import secrets
from urllib.parse import urlencode, urlsplit, urlunsplit, parse_qsl

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import BigInteger, Boolean, Integer, JSON, String, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from . import models as M
from .brands import Brand
from .config import JWT_SECRET
from .db import Base, get_db
from .perms import perm
from .security import audit

router = APIRouter()
MKT = perm("marketing")
UTM_KEYS = ("utm_source", "utm_medium", "utm_campaign", "utm_content")


class PromoLink(Base):
    __tablename__ = "promo_links"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("pl"))
    code: Mapped[str] = mapped_column(String(16), unique=True)
    brand_id: Mapped[str] = mapped_column(String(40), index=True)
    url: Mapped[str] = mapped_column(String(500)); title: Mapped[str] = mapped_column(String(120), default="")
    utm: Mapped[dict] = mapped_column(JSON, default=dict); active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[str] = mapped_column(String(120)); at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


class PromoLinkClick(Base):
    __tablename__ = "promo_link_clicks"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    link_id: Mapped[str] = mapped_column(String(40), index=True); day: Mapped[str] = mapped_column(String(10))
    visitor: Mapped[str] = mapped_column(String(24))  # salted daily hash; not reversible to an IP
    device: Mapped[str] = mapped_column(String(10), default="other"); ref_host: Mapped[str] = mapped_column(String(80), default="")
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


def settings(db: Session) -> dict:
    r = db.get(M.KV, ("promo_links", "settings")); return {"enabled": False, **((r.value if r else None) or {})}


# Known link shorteners / link-in-bio hops: never a destination, even as a brand's own website (chained open redirect).
REDIRECTORS = {"bit.ly", "t.co", "tinyurl.com", "goo.gl", "linktr.ee", "lnkd.in", "ow.ly", "buff.ly", "is.gd", "cutt.ly", "rebrand.ly", "shorturl.at",
               "rb.gy", "tiny.cc", "s.id", "bl.ink", "short.io", "lnk.to", "bio.link", "beacons.ai", "msha.ke", "l.instagram.com", "l.facebook.com", "lm.facebook.com"}


# Shared platforms: many brands' "website" is a profile here. Only that exact URL is allowed, never the whole host.
SHARED_PLATFORMS = {"instagram.com", "facebook.com", "youtube.com", "youtu.be", "x.com", "twitter.com", "linkedin.com", "wa.me", "whatsapp.com", "t.me",
                    "sites.google.com", "wixsite.com", "blogspot.com", "medium.com", "github.io", "pinterest.com", "threads.net", "tiktok.com"}


def _shared(h: str) -> bool: return any(h == r or h.endswith("." + r) for r in SHARED_PLATFORMS)


def _redirector(h: str) -> bool: return any(h == r or h.endswith("." + r) for r in REDIRECTORS)


def _norm(u: str) -> str:
    p = urlsplit(u); return urlunsplit((p.scheme, (p.hostname or "").lower(), p.path.rstrip("/") or "/", "", ""))


def allowed(b: Brand, url: str) -> bool:
    """Brand's website host (and its subdomains), or exactly one of the brand's listed links (shared platforms such as
    instagram.com are allowed only for that exact profile URL, never for any page on the host)."""
    p = urlsplit(url)
    if p.scheme != "https" or not p.hostname or p.username or p.password: return False
    h = p.hostname.lower()
    if _redirector(h): return False
    w = urlsplit(str(b.website or ""))
    if w.scheme == "https" and w.hostname and not _redirector(w.hostname.lower()) and not _shared(w.hostname.lower()):
        site = w.hostname.lower()
        if h == site or h.endswith("." + site): return True
    return any(str(x).startswith("https://") and _norm(str(x)) == _norm(url) for x in [b.website, *(b.links or {}).values()])


def _with_utm(url: str, utm: dict) -> str:
    p = urlsplit(url); q = dict(parse_qsl(p.query)); q.update({k: v for k, v in (utm or {}).items() if k in UTM_KEYS and v})
    return urlunsplit((p.scheme, p.netloc, p.path, urlencode(q), p.fragment))


def _device(ua: str) -> str:
    u = ua.lower()
    return "android" if "android" in u else "ios" if ("iphone" in u or "ipad" in u) else "bot" if ("bot" in u or "spider" in u) else "desktop" if ua else "other"


@router.get("/l/{code}")
def follow(code: str, req: Request, db: Session = Depends(get_db)):
    if not settings(db)["enabled"]: raise HTTPException(404, "Link not found")
    lk = db.scalar(select(PromoLink).where(PromoLink.code == code[:16]))
    b = db.get(Brand, lk.brand_id) if lk else None
    if not lk or not lk.active or not b or b.status != "active" or not allowed(b, lk.url): raise HTTPException(404, "Link not found")
    day = M.now_ms() // 86_400_000; ua = req.headers.get("user-agent", "")[:300]
    ip = req.client.host if req.client else ""
    visitor = hashlib.sha256(f"{JWT_SECRET}:{day}:{lk.id}:{ip}:{ua}".encode()).hexdigest()[:24]  # rotates daily; raw IP never stored
    ref = (urlsplit(req.headers.get("referer", "")).hostname or "")[:80]
    dev = _device(ua)
    if dev != "bot":
        db.add(PromoLinkClick(link_id=lk.id, day=str(day), visitor=visitor, device=dev, ref_host=ref)); db.commit()
    return RedirectResponse(_with_utm(lk.url, lk.utm), status_code=302, headers={"Cache-Control": "no-store", "Referrer-Policy": "strict-origin-when-cross-origin"})


class LinkIn(BaseModel):
    brandId: str = Field(max_length=40); url: str = Field(max_length=500); title: str = Field(default="", max_length=120)
    utm: dict[str, str] = Field(default_factory=dict)


def link_json(db: Session, lk: PromoLink) -> dict:
    clicks, unique = db.execute(select(func.count(), func.count(func.distinct(PromoLinkClick.visitor))).where(PromoLinkClick.link_id == lk.id)).one()
    return {"id": lk.id, "code": lk.code, "path": f"/l/{lk.code}", "brandId": lk.brand_id, "url": lk.url, "title": lk.title, "utm": lk.utm, "active": lk.active,
            "clicks": clicks, "uniqueVisitorDays": unique, "createdBy": lk.created_by, "at": lk.at}


@router.post("/admin/promo-links")
def create(b: LinkIn, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    br = db.get(Brand, b.brandId)
    if not br or br.status != "active": raise HTTPException(404, "Brand not found")
    url = b.url.strip()
    if not allowed(br, url): raise HTTPException(400, "Destination must be https on the brand's own website or listed links")
    lk = PromoLink(code=secrets.token_urlsafe(6)[:8], brand_id=br.id, url=url, title=b.title.strip(),
                   utm={k: v[:80] for k, v in b.utm.items() if k in UTM_KEYS}, created_by=a.handle)
    db.add(lk); audit(db, a.handle, "promo_link.create", f"{lk.code} {br.id} {url[:120]}"); db.commit()
    return link_json(db, lk)


@router.get("/admin/promo-links")
def list_links(brandId: str | None = None, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    q = select(PromoLink).order_by(PromoLink.at.desc()).limit(500)
    if brandId: q = q.where(PromoLink.brand_id == brandId)
    return {"links": [link_json(db, x) for x in db.scalars(q)], "enabled": settings(db)["enabled"]}


@router.post("/admin/promo-links/{lid}/{action}")
def toggle(lid: str, action: str, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    if action not in ("activate", "deactivate"): raise HTTPException(404, "Unknown action")
    lk = db.get(PromoLink, lid)
    if not lk: raise HTTPException(404, "Link not found")
    lk.active = action == "activate"; audit(db, a.handle, f"promo_link.{action}", lk.code); db.commit()
    return link_json(db, lk)


class SwitchIn(BaseModel): enabled: bool; reason: str = Field(min_length=3, max_length=200)


@router.put("/admin/promo-links/settings")
def put_settings(b: SwitchIn, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    db.merge(M.KV(ns="promo_links", key="settings", value={"enabled": b.enabled}))
    audit(db, a.handle, "promo_link.switch", f"{b.enabled} · {b.reason}"); db.commit()
    return settings(db)
