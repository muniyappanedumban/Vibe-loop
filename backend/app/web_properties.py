"""Web property registry (India-only Admin Control §12, owner 28 Nov: "admin enabled only then show"). One switch per
website, each OFF until an admin turns it on AND gives the address it is published at:

  webapp     user web app            (staging: https://<admin host>/app/)
  landing    public website          (staging: https://www-staging…/)
  adsPortal  Ads Manager website     (staging: https://<admin host>/ads/)

Server-rendered public pages (/_site: /@handle, /p/<id>) have their own master + section switches in site_settings (#341,
task 01); this registry does not duplicate them.

Enforcement is at the edge: Caddy asks GET /web-properties/gate?prop=<key> (forward_auth) before serving a property's files,
with the request's Host in X-Forwarded-Host. 204 = serve; 404 = not shown (the same answer whether the site is off, has no
address, or is asked for on another host). No address is ever invented: the admin types it, https only, no query or script.
Staff and the admin console itself are never gated.
"""
import re, time
from urllib.parse import urlparse
from fastapi import APIRouter, Body, Depends, Header, HTTPException, Query, Response
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .host_aliases import same_site
from .perms import perm
from .security import audit

router = APIRouter(tags=["web-properties"])
STAFF = perm("config")
PROPS = {"webapp": "User web app", "landing": "Public website", "adsPortal": "Ads Manager website"}
HOST_RE = re.compile(r"^(?=.{4,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")
PATH_RE = re.compile(r"^(/[A-Za-z0-9._-]{1,40}){0,3}/?$")
MAX_HISTORY = 20


def _kv(db: Session) -> dict:
    r = db.get(M.KV, ("appcfg", "webProperties")); return dict(r.value) if r and isinstance(r.value, dict) else {}

def state(db: Session) -> dict:
    s = _kv(db)
    return {k: {"key": k, "label": lbl, "enabled": bool((s.get(k) or {}).get("enabled")), "url": (s.get(k) or {}).get("url"),
                "updatedBy": (s.get(k) or {}).get("updatedBy"), "at": (s.get(k) or {}).get("at"),
                "history": (s.get(k) or {}).get("history", [])} for k, lbl in PROPS.items()}

def live(p: dict) -> bool: return bool(p["enabled"] and p["url"])

def clean_url(raw) -> str | None:
    if raw in (None, ""): return None
    if not isinstance(raw, str) or len(raw) > 200 or any(c in raw for c in "<>\"'` \\"): raise HTTPException(422, "Address must be a plain https URL")
    u = urlparse(raw.strip())
    if u.scheme != "https" or u.username or u.password or u.port or u.query or u.fragment or u.params:
        raise HTTPException(422, "Address must be https://host/optional-path with no port, login, query or #fragment")
    host = (u.hostname or "").lower()
    if not HOST_RE.match(host): raise HTTPException(422, "Address needs a real domain name")
    if not PATH_RE.match(u.path or "/"): raise HTTPException(422, "Path may only contain letters, numbers, . _ - and /")
    return f"https://{host}{(u.path or '/').rstrip('/') or ''}/"


@router.get("/admin/web-properties")
def get_all(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return list(state(db).values())

@router.put("/admin/web-properties/{key}")
def put_one(key: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if key not in PROPS: raise HTTPException(404, "Unknown website")
    reason = str(b.get("reason") or "").strip()
    if not 5 <= len(reason) <= 300: raise HTTPException(422, "A reason (5–300 characters) is required")
    if set(b) - {"enabled", "url", "reason"}: raise HTTPException(422, "Only enabled, url and reason can be set")
    s = _kv(db); cur = dict(s.get(key) or {})
    enabled = b.get("enabled", bool(cur.get("enabled", False)))
    if not isinstance(enabled, bool): raise HTTPException(422, "enabled must be true or false")
    url = clean_url(b["url"]) if "url" in b else cur.get("url")
    if enabled and not url: raise HTTPException(409, "Add the website address before switching it on")
    if url:
        h = urlparse(url).hostname; path = urlparse(url).path
        for k, o in s.items():
            if k != key and o.get("url") and urlparse(o["url"]).hostname == h and urlparse(o["url"]).path == path:
                raise HTTPException(409, f"That address is already used by {PROPS.get(k, k)}")
    hist = ([{k: cur.get(k) for k in ("enabled", "url", "updatedBy", "at")}] if cur else []) + cur.get("history", [])
    s[key] = {"enabled": enabled, "url": url, "updatedBy": a.handle, "at": int(time.time() * 1000), "reason": reason, "history": hist[:MAX_HISTORY]}
    db.merge(M.KV(ns="appcfg", key="webProperties", value=s))
    audit(db, a.id, "web.property", f"{key} {'ON' if enabled else 'OFF'} {url or '-'} ({reason})"[:300]); db.commit()
    return state(db)[key]


@router.get("/web-properties")
def public_list(db: Session = Depends(get_db)):
    """What the public may see: only websites that are switched on and have an address."""
    from .site_look import shown      # look: banner, links, search details; absent while staff set nothing
    from . import money_pauses
    from .realtime import feature
    f = getattr(money_pauses, "shown", None); pay = [k for k in ("ad_topup",) if f and f(db, None, k)]      # words about paying: only once that kind is on for everybody (REST_23 Z2)
    off = landing_off(db); gone = landing_modules_off(db); sky = landing_skyline(db); ring = feature(db, None, "landingRing") is True; ent = landing_enterprise(db)
    return [{"key": p["key"], "label": p["label"], "url": p["url"], **({"look": v} if (v := shown(db, p["key"])) else {}), **({"off": off} if p["key"] == "landing" and off else {}), **({"pay": pay} if p["key"] == "landing" and pay else {}), **({"modulesOff": gone} if p["key"] == "landing" and gone else {}), **({"skyline": True} if p["key"] == "landing" and sky else {}), **({"ring": True} if p["key"] == "landing" and ring else {}), **({"enterprise": True} if p["key"] == "landing" and ent else {})}
            for p in state(db).values() if live(p)]


LANDING_PARTS = {"contact": "landingContact", "login": "landingLogin", "signup": "landingSignup", "tour": "landingTour", "faq": "landingFaq", "otherApps": "landingOtherApps"}


def landing_off(db: Session) -> list[str]:
    """The landing website's parts the admin switched off (Switch Desk); the site hides them and its server refuses their forms."""
    from .realtime import feature
    return [part for part, k in LANDING_PARTS.items() if feature(db, None, k) is False]

# Pages of the website with a switch of their own, all OFF. Off, the page answers "not found" and leaves the sitemap.
LANDING_PAGES = {"compare": "landingCompare", "press": "landingPress", "status": "landingStatus", "accessibility": "landingA11y", "stories": "landingStories", "partners": "landingPartners", "search": "landingSearch"}


def landing_modules_off(db: Session) -> list[str]:
    """The products the admin has switched off (the main switches, and My Day). The public website then doesn't show them: no menu entry, card,
    picture or page. "ads" = neither the app's Ads Manager nor its website is on."""
    from . import config_resolver as R
    cfg = R.resolve(db, None); f, m = cfg["features"], cfg["modules"]; web = live(state(db).get("adsPortal") or {"enabled": False, "url": None}); app = f.get("adsManagerApp") is True
    on = {"glow": m.get("social") is True, "hush": m.get("chat") is True, "raji": f.get("rji") is True, "myDay": f.get("myDay") is True,
          "ads": app or web, "adsApp": app, "adsWeb": web, "statePages": f.get("statePages") is True, "enterprise": landing_enterprise(db), **{page: f.get(k) is True for page, k in LANDING_PAGES.items()}}
    if on["stories"]:      # on, but staff typed no story yet: there is nothing to show
        from .site_look import shown
        on["stories"] = any("|" in line for line in str(((shown(db, "landing") or {}).get("texts") or {}).get("stories") or "").splitlines())
    return [k for k, v in on.items() if not v]

def landing_enterprise(db: Session) -> bool:
    """The website's Enterprise page (it links to the request form on the Ads Manager website): only while enterprise AND entRequestForm are ON. Default OFF."""
    from .enterprise import on      # the same rule as the form's own routes: Ads Manager not off, enterprise on, entRequestForm on
    return on(db, None, "entRequestForm")

def landing_skyline(db: Session) -> bool:
    """R190: the website wears the Skyline design only while the admin has both skyline and landingSkyline ON."""
    from .realtime import feature
    return feature(db, None, "landingSkyline") is True and feature(db, None, "skyline") is True


@router.get("/web-properties/gate", include_in_schema=False)
def gate(prop: str = Query(..., max_length=20), x_forwarded_host: str = Header(default=""), host: str = Header(default=""), db: Session = Depends(get_db)):
    p = state(db).get(prop)
    want = (x_forwarded_host or host).split(",")[0].strip().lower().split(":")[0]
    if not p or not live(p) or not same_site(urlparse(p["url"]).hostname, want): raise HTTPException(404, "Not found")
    return Response(status_code=204, headers={"Cache-Control": "no-store"})
