"""Links, more (vl9, 22 Dec; owner "OK all" on the Links preview, taken over from vibeloop3). Extends link_preview and link_safety; each
part has its own switch, OFF; the Feature Center adds per person and per state.

  linkCardStyle  GET/PUT /me/link-card {style: big|small|text}      how link cards look for this person (the app draws them)
  readLater      GET/POST/DELETE /me/read-later                     links kept to read later (200 at most), with the cached preview
  shortLinks     POST/GET /me/short-links; GET /go/{code} (public)  the person's own short link; it opens after the same safety check
  linkStats      GET /me/short-links (opens per day)                how often each short link was opened; nothing about who opened it
  deadLinks      GET /me/links/dead                                 the person's own posts whose link page is gone (from the preview cache:
                                                                    nothing new is fetched for this)
Already built, not repeated: the link sticker in a Blink (routes_blink_stickers), safe-links list (link_safety, checked on the phone),
other stores' product links with price (shop_links). Not built: page translate (no free translator on the server), teen-safe links
(LoopVib is for people aged 18 and over)."""
import hashlib, re, secrets, time
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import current_user
from .ratelimit import ip_limit

router = APIRouter(tags=["links"])
MAX_LATER, MAX_SHORT = 200, 100


def need(db: Session, u: M.User, key: str):
    from .feature_center import may
    if not may(db, u, key): raise HTTPException(404, "Not available")


def _kv(db: Session, ns: str, key: str, default):
    r = db.get(M.KV, (ns, key)); return r.value if r is not None and r.value is not None else default


def _set(db: Session, ns: str, key: str, v):
    r = db.get(M.KV, (ns, key))
    if r is None: db.add(M.KV(ns=ns, key=key, value=v))
    else: r.value = v


def _clean(db: Session, url: str) -> str:
    from .routes_post_kinds import clean_link
    return clean_link(db, url)["url"]      # https only, no private hosts, admin-blocked domains refused


def _cached(db: Session, url: str) -> dict | None:
    from .link_preview import norm, NS
    r = db.get(M.KV, (NS, hashlib.sha256(norm(url).encode()).hexdigest()[:40])); return r.value if r is not None and isinstance(r.value, dict) else None


# ---------------- card style
class StyleIn(BaseModel):
    style: str = Field(pattern="^(big|small|text)$")


@router.get("/me/link-card")
def get_style(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "linkCardStyle"); return {"style": _kv(db, "linkcard", u.id, "big")}


@router.put("/me/link-card")
def put_style(b: StyleIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "linkCardStyle"); _set(db, "linkcard", u.id, b.style); db.commit(); return {"style": b.style}


# ---------------- read later
class UrlIn(BaseModel):
    url: str = Field(max_length=500)


@router.get("/me/read-later")
def later(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "readLater"); rows = _kv(db, "readlater", u.id, [])
    return {"items": [{**x, "preview": ((_cached(db, x["url"]) or {}).get("preview"))} for x in rows]}


@router.post("/me/read-later")
def add_later(b: UrlIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "readLater"); url = _clean(db, b.url); rows = [x for x in _kv(db, "readlater", u.id, []) if x["url"] != url]
    rows.insert(0, {"url": url, "at": int(time.time())}); _set(db, "readlater", u.id, rows[:MAX_LATER]); db.commit(); return {"ok": True, "count": len(rows[:MAX_LATER])}


@router.delete("/me/read-later")
def drop_later(url: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "readLater"); rows = [x for x in _kv(db, "readlater", u.id, []) if x["url"] != url]; _set(db, "readlater", u.id, rows); db.commit(); return {"ok": True}


# ---------------- short links and their opens
def today() -> str: return datetime.now(timezone.utc).strftime("%Y-%m-%d")


@router.post("/me/short-links")
def make_short(b: UrlIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "shortLinks"); url = _clean(db, b.url); mine = _kv(db, "ushortmine", u.id, [])
    if len(mine) >= MAX_SHORT: raise HTTPException(400, f"You can keep {MAX_SHORT} short links; remove one first")
    code = secrets.token_urlsafe(5).replace("-", "a").replace("_", "b")[:7]
    _set(db, "ushort", code, {"url": url, "owner": u.id, "at": int(time.time()), "opens": {}}); _set(db, "ushortmine", u.id, [code, *mine]); db.commit()
    return {"code": code, "path": f"/go/{code}", "url": url}


@router.get("/me/short-links")
def my_short(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "shortLinks"); from .feature_center import may
    stats = may(db, u, "linkStats"); out = []
    for c in _kv(db, "ushortmine", u.id, []):
        v = _kv(db, "ushort", c, None)
        if v: out.append({"code": c, "path": f"/go/{c}", "url": v["url"], "at": v["at"], **({"opens": sum(v["opens"].values()), "days": v["opens"]} if stats else {})})
    return {"links": out}


@router.delete("/me/short-links/{code}")
def drop_short(code: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "shortLinks"); v = _kv(db, "ushort", code[:12], None)
    if not v or v["owner"] != u.id: raise HTTPException(404, "Not found")
    r = db.get(M.KV, ("ushort", code)); db.delete(r); _set(db, "ushortmine", u.id, [c for c in _kv(db, "ushortmine", u.id, []) if c != code]); db.commit(); return {"ok": True}


@router.get("/go/{code}", dependencies=[Depends(ip_limit("promo_link"))])
def go(code: str, db: Session = Depends(get_db)):
    v = _kv(db, "ushort", code[:12], None); o = db.get(M.User, v["owner"]) if v else None
    from .feature_center import may
    if not v or not o or o.suspended or not may(db, o, "shortLinks"): raise HTTPException(404, "This link has ended")
    try: url = _clean(db, v["url"])      # checked again: a domain blocked since then is never opened
    except HTTPException: raise HTTPException(410, "This link was stopped because the page is not safe")
    if may(db, o, "linkStats"):
        d = today(); op = dict(v.get("opens") or {}); op[d] = int(op.get(d, 0)) + 1; v = {**v, "opens": {k: op[k] for k in sorted(op)[-90:]}}; _set(db, "ushort", code, v); db.commit()
    return RedirectResponse(url, status_code=302, headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})


# ---------------- dead links on the person's own posts (cache only)
@router.get("/me/links/dead")
def dead(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "deadLinks"); out = []
    for p in db.scalars(select(M.Post).where(M.Post.author_id == u.id, M.Post.hidden == False).order_by(M.Post.at.desc()).limit(300)):      # noqa: E712
        for url in re.findall(r"https://[^\s<>\"']{4,400}", p.text or "")[:3]:
            c = _cached(db, url)
            if c and c.get("error") and c.get("status") == 422 and "isn't there" in str(c.get("error")): out.append({"post": p.id, "url": url})
    return {"links": out[:50], "note": "Found from link previews already made; nothing was fetched for this."}


# linkShopPrice (vl9 22 Dec, OFF): a link to one of our own Shop products (?s=ShopProduct&id=...) shows its title and price on the card.
# Read from our own database only, and only while the item is live. Other stores' links keep shop_links.
@router.get("/me/links/shop-price")
def shop_price(url: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "linkShopPrice")
    from urllib.parse import urlparse, parse_qs
    from .models_shop import ShopItem
    q = parse_qs(urlparse(url[:600]).query)
    if (q.get("s") or [""])[0] != "ShopProduct": return {"product": None}
    pid = (q.get("id") or [""])[0][:64]; it = db.get(ShopItem, pid) if pid else None
    p = db.get(M.Product, pid) if it and it.state == "live" else None
    return {"product": {"id": p.id, "title": p.title, "price": p.price, "currency": p.currency} if p else None}
