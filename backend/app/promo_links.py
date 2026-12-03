"""Short links for a brand's own page, /l/<code>, with a count of clicks (R114 port of 7a0fdc288, without its tables; features.promoLinks, OFF: 404).
Never an open redirect: the page is https on the brand's own website, or exactly one of its listed links. Asked when the link is made and again at every click, so a
brand that changes its website or is archived stops its old links. A click is a number per day: nothing about who clicked is kept.
Clicks are counted in memory and saved every few seconds: opening a link waits for nothing (a process that dies loses its last seconds).
KV promo_link/<code> = {brand, url, title, utm, active, by, at, days: {day: clicks}}."""
import datetime as dt, logging, secrets, threading
from collections import Counter
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .brands import Brand
from .config_resolver import BASE, resolve
from .db import get_db
from .feature_registry import META
from .kvutil import kv_ms
from .perms import perm
from .ratelimit import ip_limit
from .security import audit

router = APIRouter(tags=["promo links"])
BASE["features"].setdefault("promoLinks", False); META["promoLinks"] = ("ads", "vibeloop2", "normal", [])
NS, UTM, KEEP = "promo_link", ("utm_source", "utm_medium", "utm_campaign", "utm_content"), 400      # KEEP: days of clicks
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
# Short links and link pages lead anywhere: never, also not as a brand's own website.
HOPS = {"bit.ly", "t.co", "tinyurl.com", "goo.gl", "linktr.ee", "lnkd.in", "ow.ly", "buff.ly", "is.gd", "cutt.ly", "rebrand.ly", "shorturl.at", "rb.gy", "tiny.cc", "s.id", "bl.ink", "short.io", "lnk.to",
        "bio.link", "beacons.ai", "msha.ke", "l.instagram.com", "l.facebook.com", "lm.facebook.com"}
# Everybody has a page there: only the brand's exact one.
SHARED = {"instagram.com", "facebook.com", "youtube.com", "youtu.be", "x.com", "twitter.com", "linkedin.com", "wa.me", "whatsapp.com", "t.me", "google.com", "wixsite.com", "blogspot.com", "wordpress.com",
          "medium.com", "github.io", "pinterest.com", "threads.net", "tiktok.com", "myshopify.com", "vercel.app", "netlify.app", "web.app", "pages.dev"}

def host(u: str) -> str:
    """Of a plain https address; "" for anything else (a name or password in it, a port, a backslash or a space)."""
    try:
        p = urlsplit(u)
        return (p.hostname or "").lower().rstrip(".") if p.scheme == "https" and "@" not in p.netloc and ":" not in p.netloc and not any(c in u for c in "\\ \t\r\n") else ""
    except ValueError: return ""

def under(h: str, hosts) -> bool: return any(h == x or h.endswith("." + x) for x in hosts)
def plain(u: str) -> tuple: p = urlsplit(u); return host(u), p.path.rstrip("/"), p.query

def allowed(b: Brand, url: str) -> bool:
    h, own = host(url), host(str(b.website or ""))
    if not h or under(h, HOPS): return False
    if own and not urlsplit(str(b.website)).path.strip("/") and not under(own, HOPS | SHARED) and own.count(".") and under(h, [own.removeprefix("www.")]): return True
    # A website with a path may be a page on a site of many (a shop's, a map's): that page only.
    return any(host(str(x)) and plain(str(x)) == plain(url) for x in [b.website, *(b.links or {}).values()])

def live(db: Session, v: dict) -> bool:
    b = db.get(Brand, v["brand"]); return bool(v["active"] and b and b.status == "active" and allowed(b, v["url"]))

_clicks: Counter = Counter(); _lock = threading.Lock(); _waiting = False; EVERY = 5.0

def later() -> None: t = threading.Timer(EVERY, flush); t.daemon = True; t.start()

def count(code: str) -> None:
    global _waiting
    with _lock:
        _clicks[(code, dt.datetime.now(IST).strftime("%Y-%m-%d"))] += 1; start, _waiting = not _waiting, True
    if start: later()

def flush() -> None:
    global _waiting
    from .db import SessionLocal
    with _lock: todo = dict(_clicks); _clicks.clear(); _waiting = False
    try:
        with SessionLocal() as db:
            for (code, day), n in sorted(todo.items()):
                r = db.get(M.KV, (NS, code), with_for_update=True, populate_existing=True)
                if r: days = {**r.value["days"], day: r.value["days"].get(day, 0) + n}; r.value = {**r.value, "days": dict(sorted(days.items())[-KEEP:])}
                db.commit(); del todo[(code, day)]
    except Exception:
        logging.getLogger("vibeloop.promo_links").exception("clicks not saved; kept for the next time")
        with _lock: _clicks.update(todo)

def on(db: Session) -> bool: return resolve(db, None)["features"].get("promoLinks") is True

@router.get("/l/{code}", dependencies=[Depends(ip_limit("promo_link"))])
def follow(code: str, req: Request, db: Session = Depends(get_db)):
    r = db.get(M.KV, (NS, code[:20])) if on(db) else None
    if not r or not live(db, r.value): raise HTTPException(404, "Link not found")
    p = urlsplit(r.value["url"]); utm = r.value["utm"]; to = urlunsplit((p.scheme, p.netloc, p.path, urlencode([x for x in parse_qsl(p.query, keep_blank_values=True) if x[0] not in utm] + list(utm.items())), p.fragment))
    if not any(x in req.headers.get("user-agent", "").lower() for x in ("bot", "spider", "crawl", "preview")): count(r.key)
    return RedirectResponse(to, status_code=302, headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})

def card(db: Session, r: M.KV) -> dict:
    v = r.value; return {"code": r.key, "path": f"/l/{r.key}", **{k: v[k] for k in ("brand", "url", "title", "utm", "active", "by", "at", "days")}, "clicks": sum(v["days"].values()), "works": live(db, v)}

class LinkIn(BaseModel):
    brand: str = Field(max_length=40); url: str = Field(max_length=500); title: str = Field(default="", max_length=120); utm: dict[str, str] = Field(default_factory=dict, max_length=4)

@router.post("/admin/promo-links")
def create(b: LinkIn, a: M.User = Depends(perm("marketing")), db: Session = Depends(get_db)):
    br = db.get(Brand, b.brand)
    if not br or br.status != "active": raise HTTPException(404, "Brand not found")
    if not allowed(br, b.url.strip()): raise HTTPException(400, "The page must be https on the brand's own website, or one of its listed links")
    r = M.KV(ns=NS, key=secrets.token_hex(4), value={"brand": br.id, "url": b.url.strip(), "title": b.title.strip(), "utm": {k: v[:80] for k, v in b.utm.items() if k in UTM and v}, "active": True, "by": a.handle, "at": M.now_ms(), "days": {}})
    db.add(r); audit(db, a.handle, "promo_link.create", f"{r.key} {br.id} {b.url.strip()[:120]}"); db.commit(); return card(db, r)

@router.get("/admin/promo-links")
def links(brand: str = Query("", max_length=40), offset: int = Query(0, ge=0), a: M.User = Depends(perm("marketing")), db: Session = Depends(get_db)):
    w = [M.KV.ns == NS] + ([M.KV.value["brand"].as_string() == brand] if brand else [])
    return {"on": on(db), "items": [card(db, r) for r in db.scalars(select(M.KV).where(*w).order_by(kv_ms("at").desc(), M.KV.key).offset(offset).limit(100))]}

class ActiveIn(BaseModel): active: bool

@router.put("/admin/promo-links/{code}")
def switch(code: str, b: ActiveIn, a: M.User = Depends(perm("marketing")), db: Session = Depends(get_db)):
    r = db.get(M.KV, (NS, code), with_for_update=True)
    if not r: raise HTTPException(404, "Link not found")
    r.value = {**r.value, "active": b.active}; audit(db, a.handle, "promo_link.switch", f"{code} {b.active}"); db.commit(); return card(db, r)
