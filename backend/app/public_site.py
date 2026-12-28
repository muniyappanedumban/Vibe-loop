"""Public website: server-rendered HTML, no JavaScript. It is built for search engines (SEO), AI answer engines (GEO:
ChatGPT search, Perplexity, Gemini, Copilot) and slow phones.

Served by the API under /_site/… Caddy maps the public host there with `rewrite * /_site{uri}`, so on the public host
the URLs are clean (/, /glow, /@handle, /p/<id>, /sitemap.xml …). The staging API also exposes it at
https://api-staging…/_site/ for review.

Settings (env):
  SITE_URL     canonical origin, e.g. https://vibeloop.app (default: the request's own origin + /_site)
  SITE_INDEX   "1" lets search engines index; anything else is noindex (robots Disallow + X-Robots-Tag). Staging = off
  AI_TRAINING  "allow" lets AI *training* crawlers (GPTBot, Google-Extended, CCBot…) in. Default "block". AI *search*
               crawlers (OAI-SearchBot, ChatGPT-User, PerplexityBot, Bingbot, Googlebot) are always allowed when indexable
  PLAY_URL     Play Store link (default: none, no button)
  ANDROID_SHA256  release-key fingerprint(s) for /.well-known/assetlinks.json (comma-separated)

Privacy (v7 §2.2 "SEO-safe public pages without leaking private or unlisted content"):
  - A profile page exists only for accounts that are not private, hidden, suspended or teen. It is INDEXABLE only when
    the member opted in (PUT /me/seo {indexProfile:true}). Everyone else gets noindex and is left out of the sitemap.
  - A post page exists only for public, visible, published Drops of such accounts, with the same index rule.
  - No Hush content, Moods, Blinks, follower lists, locations or private fields are ever rendered.
"""
import html, json, os, re
from urllib.parse import quote
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, Query
from fastapi.responses import HTMLResponse, PlainTextResponse, Response, JSONResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel
from sqlalchemy import select, func, or_
from sqlalchemy.orm import Session, object_session
from .db import get_db
from . import models as M
from .security import current_user
from .route_path import route_path
from . import site_settings as SS
from .early_access import not_early

E = lambda s: html.escape(str(s if s is not None else ""), quote=True)


# ---------------------------------------------------------------- admin switches (site_settings.py)
SIDES = {"social": ("glow", "profiles", "posts", "search"), "chat": ("hush",)}      # the menu, the sitemap and links inside pages follow by themselves (off_sections)
ALWAYS = ("/manifest.webmanifest", "/og.png", "/.well-known/assetlinks.json", "/.well-known/apple-app-site-association")   # installed apps and share previews keep working


def section_of(path: str) -> str | None:
    """Which switch owns this /_site path. "legal" has none: it is always up. None = home and machine files."""
    if path.startswith("/@"): return "profiles"
    if path.startswith(("/p/", "/embed/p/")): return "posts"
    if path == "/delete-account" or path.startswith(("/legal/", "/qr/")): return "legal"      # an invite somebody sent opens even while the website is switched off
    head = path.strip("/").split("/")[0].split("?")[0]
    return head if head in SS.SECTIONS else None


class _Stop(Exception):
    def __init__(self, response): self.response = response


def site_gate(req: Request, db: Session = Depends(get_db)):
    """Runs before every public page, in the worker threads like the page itself (never on the event loop)."""
    path = route_path(req.scope)[len("/_site"):] or "/"; sec = section_of(path)
    if path in ALWAYS: return      # before any read: these work while the database is down
    s = req.state.site = SS.current(db)
    kinds = set(db.scalars(select(M.Page.kind).where(M.Page.published == True, M.Page.kind.in_(("faq", "guide", "blog", "news"))).distinct()))  # noqa: E712
    req.state.empty = {k for k, has in (("help", {"faq", "guide"}), ("blog", {"blog", "news"})) if not kinds & has}      # nothing published: no links there
    if sec == "legal": return
    if not s["enabled"]:
        raise _Stop(HTMLResponse(f'<!doctype html><html lang="en-IN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>LoopVib</title></head>'
                                 f'<body style="font:18px/1.6 system-ui,sans-serif;max-width:520px;margin:20vh auto;padding:0 20px;text-align:center"><h1>LoopVib</h1><p>{E(s["message"])}</p></body></html>',
                                 status_code=503, headers={"Cache-Control": "no-store", "Retry-After": "3600"}))
    from .config_resolver import resolve
    mods = resolve(db, None)["modules"]; gone = {x for side, xs in SIDES.items() if mods.get(side) is not True for x in xs}      # Admin > Main switches: Glow or Hush off closes its public pages too
    if gone: s = req.state.site = {**s, "sections": {k: v and k not in gone for k, v in s["sections"].items()}}
    if sec and not s["sections"][sec]: raise _Stop(not_found(req))
    from .site_look import shown; req.state.look = shown(db, "pages")
    from .public_discover import discover_on; req.state.discover = discover_on(db)      # the menu shows Watch only then


class GateRoute(APIRoute):
    def get_route_handler(self):
        inner = super().get_route_handler()
        async def handler(req: Request):
            try: return await inner(req)
            except _Stop as x: return x.response
        return handler


def off_sections(req: Request) -> set:
    """Sections without links: switched off, or nothing published in them yet."""
    return {k for k, on in (getattr(req.state, "site", None) or {"sections": {}})["sections"].items() if not on} | getattr(req.state, "empty", set())


def without_off(req: Request, base: str, markup: str, whole: bool = False) -> str:
    """Links to a switched-off section go: menu entries and cards whole, a link inside a sentence keeps its words."""
    off = off_sections(req)
    if not off: return markup
    def one(m): return m[0] if section_of(m[2]) not in off else "" if whole or "card" in m[1] else m[3]
    out = re.sub(r'<a\b([^>]*?)href="' + re.escape(E(base)) + r'(/[^"]*)"[^>]*>(.*?)</a>', one, markup, flags=re.S)
    return re.sub(r'<form action="' + re.escape(E(base)) + r'/search".*?</form>', "", out, flags=re.S) if "search" in off else out


router = APIRouter(prefix="/_site", include_in_schema=False, route_class=GateRoute, dependencies=[Depends(site_gate)])
me_router = APIRouter()
me_router.include_router(SS.router)   # /admin/site/*
MARK = '<svg width="34" height="34" aria-hidden="true" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="16" fill="#2f6bff"/><circle cx="32" cy="32" r="18" fill="none" stroke="#fff" stroke-width="6.5" stroke-linecap="round" pathLength="100" stroke-dasharray="76 24" transform="rotate(-20 32 32)"/><circle cx="32" cy="32" r="7.5" fill="#ffb21e"/></svg>'   # owner 19 Dec: logo 3, Sun in a ring (the app icon)
NAVY, GLOW, TEAL, GREEN, BG = "#1B2A7A", "#C13CA8", "#0E8C8C", "#0E7A4F", "#F3F4F8"
CREDIT = "Crafted in Dharmapuri, Tamil Nadu"   # R111: no company name
DESC = ("LoopVib is an Indian social app with two sides: Glow to share photos, short videos (Flicks), stories (Blinks) and "
        "moods with your circle, and Hush for private chats, groups and voice/video calls. Free on Android. Made in "
        "Dharmapuri, Tamil Nadu.")
SEARCH_BOTS = ["Googlebot", "Bingbot", "OAI-SearchBot", "ChatGPT-User", "PerplexityBot", "Applebot", "DuckDuckBot", "YandexBot"]
TRAINING_BOTS = ["GPTBot", "Google-Extended", "CCBot", "anthropic-ai", "ClaudeBot", "Bytespider", "Applebot-Extended", "meta-externalagent"]

FEATURES = [  # only what exists in the app today
    ("Glow", "glow", "Your public side: Drops (photos, videos, thoughts), Flicks short videos, Blinks stories, reactions, comments and a Feed Dial that lets you choose how your feed is ranked."),
    ("Hush", "hush", "Your private side: 1:1 and group chats, voice notes, photos and videos, reactions, replies, voice and video calls, and group calls for up to 4 people."),
    ("Blinks", "glow", "Stories that disappear after 24 hours, with stickers, polls and questions. Save the best ones as Glints."),
    ("Flicks", "glow", "Short vertical videos with sounds from the LoopVib Sound Library."),
    ("Moods", "hush", "Share how you feel with the friends you choose, with an emoji, a line of text, a photo or a short video."),
    ("Orbit", "hush", "Share your location with chosen friends for 15 minutes, 1 hour or 8 hours. Approximate by default and it always stops by itself."),
    ("Yearbook", "glow", "Your story on LoopVib: Drops, reactions, places and friends over time, as animated cards or a PDF you can share."),
    ("Feed Dial", "glow", "Choose how your feed is ordered (friends first, fresh, trending or calm) instead of a hidden algorithm."),
    ("Wellbeing", "glow", "Daily time limits, break reminders, bedtime quiet hours and a calm mode."),
]
FAQ = [
    ("What is LoopVib?", DESC),
    ("Is LoopVib free?", "Yes. LoopVib is free to download and use. Creators can optionally earn from gifts and memberships."),
    ("Who makes LoopVib?", "LoopVib is crafted in Dharmapuri, Tamil Nadu, India."),
    ("What is the difference between Glow and Hush?", "Glow is for sharing with followers and discovering creators. Hush is for private conversations with friends: chats, groups and calls. One account, one tap to switch."),
    ("Does LoopVib need my phone number?", "No. You sign in with a LoopVib @ID and a one-time code sent to your email."),
    ("Are Hush messages encrypted?", "All messages are protected on the way (HTTPS). Don't count on end-to-end encryption unless the message itself shows a lock: it covers only 1:1 text, and only when both people's devices have keys. Group chats, media and calls are not end-to-end encrypted, and no independent security review has been done yet."),
    ("Does LoopVib share my location?", "Only when you choose to. Places on posts are optional, and Orbit sharing is with friends you pick, for a limited time."),
    ("Where can I get LoopVib?", "LoopVib is available for Android."),
]

def _faq(c: dict) -> list: return [x for x in FAQ if c["play"] or c.get("ios") or x[0] != "Where can I get LoopVib?"]      # only with a store link


MARKETING_MAP = {"/": "/", "/glow": "/features", "/hush": "/features", "/features": "/features", "/safety": "/safety", "/about": "/about"}


def marketing(path: str):
    """When the landing/ marketing site is configured (MARKETING_URL), its pages own the marketing paths; this site keeps
    member content (/@handle, /p/{id}, search, help/blog from the CMS). 301 so search engines consolidate on one URL."""
    from fastapi.responses import RedirectResponse
    m = os.environ.get("MARKETING_URL", "").rstrip("/")
    return RedirectResponse(m + MARKETING_MAP.get(path, "/"), status_code=301) if m else None


def cfg(req: Request) -> dict:
    gh = os.environ.get("GLOW_HOST", "").strip().lower()
    if gh and req.headers.get("host", "").split(":")[0].lower() == gh: base = f"https://{gh}"      # Glow on its own address: links stay there
    else: base = os.environ.get("SITE_URL", "").rstrip("/") or (html.escape(str(req.base_url).rstrip("/"), quote=True) + "/_site")      # the host the caller names: nothing but an address
    return {"base": base, "index": os.environ.get("SITE_INDEX", "") == "1", "train": os.environ.get("AI_TRAINING", "block") == "allow",
            "play": (fam := family_site()).get("play") or os.environ.get("PLAY_URL", ""), "ios": fam.get("ios", ""), "apps": fam.get("apps", [])}


def site_base() -> str:
    """The address people are given for a public page, where no request is at hand (a post sent to another app, a passport's card). "" while none is set."""
    from .config import PUBLIC_API_URL
    return os.environ.get("SITE_URL", "").rstrip("/") or (f"{PUBLIC_API_URL}/_site" if PUBLIC_API_URL else "")


def moment(req: Request) -> str:
    """A link to a moment (?t= seconds; the end of a cut is end= from a Moment card, e= from a clip): the video opens there. Part of the file's address, so it needs no script."""
    num = lambda k: float(v) if re.fullmatch(r"\d{1,6}(\.\d{1,2})?", v := req.query_params.get(k, "")) else 0.0      # noqa: E731
    a, z = num("t"), num("end") or num("e"); return f"#t={a:g}{f',{z:g}' if z > a else ''}" if a or z else ""


def family_site() -> dict:
    """Owner 15 Dec: the store links staff set for LoopVib itself in App Family (admin) win over PLAY_URL; "apps" is the sister-app list,
    only while staff have the Our apps section ON. 60 s cache; a database that can't be read gives nothing (env link, no list)."""
    from .cache import cache
    def load():
        from .db import SessionLocal
        from .routes_app_family import live
        with SessionLocal() as db: v = live(db)
        me = v["apps"].get("vibeloop") or {}
        url = lambda a, k: (a.get(k) or {}).get("url", "") if (a.get(k) or {}).get("enabled", True) else ""      # noqa: E731
        apps = [{"name": a.get("name", k), "tagline": a.get("tagline", ""), "url": url(a, "web") or url(a, "android") or url(a, "ios")}
                for k, a in sorted(v["apps"].items(), key=lambda x: x[1].get("order", 99)) if not a.get("selfApp") and a.get("enabled")
                and (a.get("where") or {}).get("scope", "global") == "global"] if v["section"].get("enabled") else []
        return {"play": url(me, "android") if url(me, "android").startswith("https://play.google.com/") else "",
                "ios": url(me, "ios") if re.match(r"^https://(apps|itunes)\.apple\.com/", url(me, "ios")) else "",
                "apps": [a for a in apps if a["url"].startswith("https://")]}
    try: return cache.get_or_set("site_family", 60, load) or {}
    except Exception: return {}


def store_buttons(c: dict) -> str:
    return "".join(f'<a class="cta" href="{E(u)}" rel="noopener">{t}</a> ' for u, t in ((c["play"], "Get the Android app"), (c["ios"], "Get the iPhone app")) if u)


def other_apps(c: dict) -> str:
    if not c["apps"]: return ""
    return '<h2>More from us</h2><div class="grid">' + "".join(f'<article class="card"><h3><a href="{E(a["url"])}" rel="noopener">{E(a["name"])}</a></h3><p>{E(a["tagline"])}</p></article>' for a in c["apps"]) + "</div>"


def legal_live() -> set[str]:
    """The legal pages staff published (CMS kind "page"); the footer links only those, never a page that isn't there (vibeloop1 4 Dec). 60 s cache."""
    from .cache import cache
    def load():
        from .db import SessionLocal
        with SessionLocal() as db:
            return sorted(k for k in ("privacy", "terms") if (p := db.get(M.Page, k)) and p.published and p.kind == "page")
    try: return set(cache.get_or_set("site_legal_live", 60, load))
    except Exception: return set()      # a database that can't be read: no link rather than a broken one


with open(os.path.join(os.path.dirname(__file__), "static", "site.js"), "rb") as _f: SITE_JS = _f.read()
SITE_JS_V = __import__("hashlib").sha256(SITE_JS).hexdigest()[:8]      # a changed file has a new address, so nobody keeps an old copy for a new page
def site_js(c: dict) -> str:
    """Everything the public pages do besides showing (static/site.js). A page never holds a script of its own: loopvib.com allows only files of its own address."""
    return f'<script src="{E(c["base"])}/site.js?v={SITE_JS_V}" defer></script>'


def _ld(obj) -> str: return f'<script type="application/ld+json">{json.dumps(obj, ensure_ascii=False).replace("<", chr(92) + "u003c")}</script>'


def page(req: Request, title: str, desc: str, body: str, path: str = "/", index: bool = True, ld: list | None = None, og_image: str | None = None, status: int = 200) -> HTMLResponse:
    look = getattr(req.state, "look", None) or {}; own = lambda v: v if v.startswith("https://") else c["base"] + v      # noqa: E731     C/79 site_look.py
    c = cfg(req); url = c["base"] + path; idx = c["index"] and index and not look.get("hideFromSearch")
    if path == "/": title, desc = look.get("title") or title, look.get("description") or desc
    more = lambda k: "".join(f' <a href="{E(own(x["link"]))}">{E(x["text"])}</a>' for x in look.get(k) or [])      # noqa: E731
    ban = look.get("banner") or {}; words = E(ban.get("text") or "")
    if words and ban.get("link"): words = f'<a href="{E(own(ban["link"]))}">{words}</a>'; words = without_off(req, c["base"], words)
    img = og_image or (c["base"] + "/og.png")
    org = {"@context": "https://schema.org", "@type": "Organization", "@id": c["base"] + "/#org", "name": "LoopVib", "brand": "LoopVib", "url": c["base"] + "/",
           "logo": c["base"] + "/og.png", "address": {"@type": "PostalAddress", "addressLocality": "Dharmapuri", "addressRegion": "Tamil Nadu", "addressCountry": "IN"}}
    head = f"""<!doctype html><html lang="en-IN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{E(title)}</title><meta name="description" content="{E(desc[:300])}">
<link rel="canonical" href="{E(url)}"><meta name="robots" content="{'index,follow,max-image-preview:large' if idx else 'noindex,nofollow'}">
<meta name="theme-color" content="{NAVY}"><link rel="manifest" href="{E(c['base'])}/manifest.webmanifest"><link rel="icon" href="{E(c['base'])}/og.png">
<link rel="alternate" hreflang="en-IN" href="{E(url)}"><link rel="alternate" hreflang="x-default" href="{E(url)}">
<meta property="og:type" content="website"><meta property="og:site_name" content="LoopVib"><meta property="og:title" content="{E(title)}">
<meta property="og:description" content="{E(desc[:300])}"><meta property="og:url" content="{E(url)}"><meta property="og:image" content="{E(img)}"><meta property="og:locale" content="en_IN">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{E(title)}"><meta name="twitter:description" content="{E(desc[:200])}"><meta name="twitter:image" content="{E(img)}">
<style>{CSS}</style>{_ld(org)}{''.join(_ld(x) for x in (ld or []))}</head><body>{f'<p class="muted" role="note" style="text-align:center;margin:0;padding:10px">{words}</p>' if words else ""}"""
    watch = f'<a href="{E(c["base"])}/watch">Watch</a>' if getattr(req.state, "discover", False) else ""
    nav = f"""<header class="top"><a class="brand" href="{E(c['base'])}/" style="display:inline-flex;align-items:center;gap:10px;text-decoration:none">{MARK}<span style="font-weight:800;font-size:20px;letter-spacing:-.03em">Loop<b style="color:#7C5CFF">Vib</b></span></a><nav><a href="{E(c['base'])}/glow">Glow</a><a href="{E(c['base'])}/hush">Hush</a>
<a href="{E(c['base'])}/features">Features</a><a href="{E(c['base'])}/safety">Safety</a><a href="{E(c['base'])}/help">Help</a>{watch}{more("header")}</nav>
<form action="{E(c['base'])}/search" role="search"><input name="q" placeholder="Search creators and Drops" aria-label="Search LoopVib"></form></header><main>"""
    foot = f"""</main><footer><div><b>LoopVib</b> · <a href="{E(c['base'])}/about">About</a> · <a href="{E(c['base'])}/blog">Blog</a> · <a href="{E(c['base'])}/help">Help</a>{"".join(f' · <a href="{E(c["base"])}/legal/{k}">{n}</a>' for k, n in (("privacy", "Privacy"), ("terms", "Terms")) if k in legal_live())}{more("footer")}</div>{f'<p class="muted">{E(look["note"])}</p>' if look.get("note") else ""}<p class="credit">{E(CREDIT)}</p></footer></body></html>"""
    people = path.startswith(("/p/", "/@", "/search", "/watch", "/trending", "/c/", "/categories", "/communities"))   # someone who goes private is not kept on show for an hour
    hdr = {"Cache-Control": "public, max-age=60" if people else "public, max-age=300, stale-while-revalidate=3600", "Content-Language": "en-IN"}
    if not idx: hdr["X-Robots-Tag"] = "noindex, nofollow"
    return HTMLResponse(head + without_off(req, c["base"], nav, True) + without_off(req, c["base"], body) + re.sub(r"·(\s*·)+", "·", without_off(req, c["base"], foot, True)), status_code=status, headers=hdr)


CSS = f"""*{{box-sizing:border-box}}body{{margin:0;font:16px/1.6 system-ui,-apple-system,"Segoe UI",Roboto,"Noto Sans",sans-serif;color:#0E1838;background:{BG}}}
a{{color:{NAVY}}}main{{max-width:1040px;margin:0 auto;padding:16px}}.top{{display:flex;flex-wrap:wrap;gap:12px;align-items:center;justify-content:space-between;
padding:12px 16px;background:#fff;position:sticky;top:0;z-index:2;box-shadow:0 2px 12px rgba(14,24,56,.06)}}.brand{{font-weight:800;font-size:22px;text-decoration:none;color:{NAVY}}}
.brand b{{color:{GLOW}}}nav{{display:flex;gap:14px;flex-wrap:wrap}}nav a{{text-decoration:none;font-weight:600;display:inline-block;padding:10px 2px}}form input{{padding:10px 14px;border-radius:999px;border:1px solid #E2E6F0;min-width:220px;font:inherit}}
.hero{{background:linear-gradient(135deg,{NAVY},#0F1D57);color:#fff;border-radius:24px;padding:40px 24px;margin:12px 0 20px}}.hero h1{{font-size:clamp(30px,6vw,52px);line-height:1.1;margin:0 0 12px}}
.hero p{{font-size:clamp(16px,2.4vw,20px);max-width:680px;opacity:.9}}.cta{{display:inline-block;margin-top:14px;background:#fff;color:{NAVY};padding:12px 22px;border-radius:999px;font-weight:700;text-decoration:none}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:14px}}.card{{background:#fff;border-radius:20px;padding:18px;box-shadow:0 6px 20px rgba(14,24,56,.06)}}
.card h2,.card h3{{margin:.2em 0}}.pill{{display:inline-block;padding:2px 10px;border-radius:999px;font-size:12px;font-weight:700;color:#fff}}.pill.hush{{background:#0b7c7c}}.glow{{background:{GLOW}}}.hush{{background:{TEAL}}}
.muted{{color:#606880}}footer{{text-align:center;padding:28px 16px;color:#606880;font-size:14px}}.credit{{margin-top:6px}}details{{background:#fff;border-radius:14px;padding:12px 16px;margin:8px 0}}
summary{{font-weight:700;cursor:pointer}}.av{{width:72px;height:72px;border-radius:50%;display:flex;align-items:center;justify-content:center;color:#fff;font-size:30px;font-weight:800;object-fit:cover}}
.post img{{width:100%;height:auto;border-radius:14px}}@media (max-width:640px){{.top{{position:static}}form input{{min-width:0;width:100%}}form{{width:100%}}.hero{{padding:28px 18px}}}}
@media (prefers-reduced-motion:no-preference){{.card{{transition:transform .2s}}.card:hover{{transform:translateY(-2px)}}}}"""


def _visible_user(u: M.User | None) -> bool:
    from .leaving import leaving
    if not u or u.suspended or not u.verified or leaving(u): return False
    p = u.profile or {}
    from .private_account import is_private
    from .adult import is_minor
    return not (is_private(u) or p.get("hidden") or is_minor(u))   # a teen mark, or young by the date of birth


def chose_search():
    """The same choice as indexable_user, for a query: the database leaves out everybody who never made it."""
    from sqlalchemy import JSON, cast
    return cast(M.User.social, JSON)["privacy"]["searchEngines"].as_string().in_(("true", "1"))


def indexable_user(u: M.User | None) -> bool:
    return _visible_user(u) and bool(((u.social or {}).get("privacy") or {}).get("searchEngines"))


def _post_ok(p: M.Post | None) -> bool:
    if not (p and not p.hidden and p.publish_at is None and p.audience == "public"): return False
    from .early_access import windows
    db = object_session(p); return db is None or p.id not in windows(db)      # its fans pay to see it first (early_access)


def in_web_app(db: Session, screen: str, rid: str, words: str) -> str:
    """Likes, comments and subscriptions need a signed-in person: they are in the web app (/app/), not a second time here. Shown only while
    features["publicSite.webApp"] is ON and an admin has switched the web app on with its address (web_properties)."""
    from . import web_properties as WP
    from .public_discover import on
    if not on(db, "publicSite.webApp") or not WP.live(p := WP.state(db)["webapp"]): return ""
    return f'<p><a class="cta" href="{E(p["url"])}?s={screen}&amp;id={E(rid)}" rel="nofollow">{words}</a></p>'


def open_in_app(db: Session, c: dict, to: str) -> str:
    """openInApp (OFF, UX gap 36): on a shared post or profile, a button that opens the LoopVib app. It goes through /open/..., which is never
    cached, so this page stays the same for every phone: Android opens the app or, without it, Google Play (or this page); others get the app link."""
    from .public_discover import on
    if not on(db, "openInApp"): return ""
    return f'<p><a class="cta" href="{E(c["base"])}/open/{E(to)}" rel="nofollow">Open in the LoopVib app</a></p>'


def _avatar(c: dict, u: M.User) -> str:
    if u.avatar_social: return f'<img class="av" src="{E(u.avatar_social)}" alt="{E(u.name)}" width="72" height="72" loading="lazy">'
    return f'<div class="av" style="background:hsl({int(u.hue or 260)},60%,45%)" aria-hidden="true">{E((u.name or "?")[:1].upper())}</div>'


# ---------------------------------------------------------------- pages
@router.get("", response_class=HTMLResponse)
@router.get("/", response_class=HTMLResponse)
def home(req: Request):
    if (r := marketing("/")): return r
    c = cfg(req)
    cards = "".join(f'<article class="card"><span class="pill {m}">{E(m.title())}</span><h3>{E(n)}</h3><p>{E(d)}</p></article>' for n, m, d in FEATURES)
    asked = _faq(c)
    faq = "".join(f"<details><summary>{E(q)}</summary><p>{E(a)}</p></details>" for q, a in asked)
    get = store_buttons(c)
    body = f"""<section class="hero"><h1>Share your world. Talk in private.</h1><p>{E(DESC)}</p>{get}</section>
<h2>Everything in one app</h2><div class="grid">{cards}</div>{other_apps(c)}<h2 id="faq">Questions</h2>{faq}
<p class="muted">Last updated {datetime.now(timezone.utc).strftime('%d %B %Y')}.</p>"""
    ld = [{"@context": "https://schema.org", "@type": "WebSite", "name": "LoopVib", "url": c["base"] + "/", "inLanguage": "en-IN",
           "publisher": {"@id": c["base"] + "/#org"},
           "potentialAction": {"@type": "SearchAction", "target": c["base"] + "/search?q={search_term_string}", "query-input": "required name=search_term_string"}},
          {"@context": "https://schema.org", "@type": "MobileApplication", "name": "LoopVib", "operatingSystem": "Android", "applicationCategory": "SocialNetworkingApplication",
           "offers": {"@type": "Offer", "price": "0", "priceCurrency": "INR"}, "description": DESC, "publisher": {"@id": c["base"] + "/#org"}, **({"downloadUrl": c["play"]} if c["play"] else {})},
          {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in asked]}]
    return page(req, "LoopVib: share your world with Glow, talk in private with Hush", DESC, body, "/", ld=ld)


def _module_page(req: Request, mod: str, title: str, lead: str):
    items = "".join(f'<article class="card"><h3>{E(n)}</h3><p>{E(d)}</p></article>' for n, m, d in FEATURES if m == mod)
    body = f'<section class="hero"><h1>{E(title)}</h1><p>{E(lead)}</p></section><div class="grid">{items}</div>'
    return page(req, f"{title} · LoopVib", lead, body, f"/{mod}")


@router.get("/glow", response_class=HTMLResponse)
def glow(req: Request):
    if (r := marketing("/glow")): return r
    return _module_page(req, "glow", "Glow", "Share Drops, Flicks and Blinks with your followers, discover creators, and choose how your feed works with Feed Dial.")


@router.get("/hush", response_class=HTMLResponse)
def hush(req: Request):
    if (r := marketing("/hush")): return r
    return _module_page(req, "hush", "Hush", "Private chats, groups, Moods and calls with your friends: calm, no ads, and you control who can reach you.")


@router.get("/features", response_class=HTMLResponse)
def features(req: Request):
    if (r := marketing("/features")): return r
    rows = "".join(f'<article class="card"><span class="pill {m}">{E(m.title())}</span><h2>{E(n)}</h2><p>{E(d)}</p></article>' for n, m, d in FEATURES)
    ld = [{"@context": "https://schema.org", "@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "description": d} for i, (n, _, d) in enumerate(FEATURES)]}]
    return page(req, "LoopVib features: Glow, Hush, Blinks, Flicks, Moods, Orbit, Yearbook", "Every LoopVib feature in one place.", f"<h1>Features</h1><div class='grid'>{rows}</div>", "/features", ld=ld)


@router.get("/safety", response_class=HTMLResponse)
def safety(req: Request):
    if (r := marketing("/safety")): return r
    pts = ["Block, restrict, mute and report anyone, from any profile, post or chat.", "LoopVib is for adults: you must be 18 or older to have an account.",
           "No ads inside a conversation, a call or the Vault, ever.", "Location is optional, approximate by default, and Orbit sharing always ends by itself.",
           "Grievance officer and Voiceup reports with tracked response times (IT Rules 2021).", "Two-step sign-in, device sessions you can sign out remotely, and login alerts."]
    body = "<h1>Safety and privacy</h1><div class='grid'>" + "".join(f"<article class='card'><p>{E(p)}</p></article>" for p in pts) + "</div>"
    return page(req, "Safety and privacy on LoopVib", "How LoopVib keeps you safe: blocking, adults only, no ads in private chats, optional approximate location.", body, "/safety")


@router.get("/delete-account", response_class=HTMLResponse)
def delete_account(req: Request, db: Session = Depends(get_db)):
    """Public account-deletion page (Google Play requirement: a web link where people can ask for their account and
    data to be deleted, without installing the app). Says what is deleted, what is kept and for how long."""
    from .routes_trust import ua
    try: grace = int(ua(db, "privacy.deletionGraceDays"))
    except Exception: grace = 30
    from .erasure_hold import held      # ERASURE_HOLD: the erasure waits for a review, so no date is promised
    when = ("You are signed out on every device and your account is hidden from everyone at once. It is then fully erased after a review, within the period the law allows. Signing back in before it is erased cancels the deletion." if held() else
            f"You are signed out and your account is hidden from everyone at once. It is erased <b>{grace} days</b> after you ask. Signing back in during those {grace} days cancels the deletion.")
    app = os.environ.get("APP_WEB_URL", "").rstrip("/")
    web = f'<li>On the web: open <a href="{E(app)}/">the LoopVib web app</a>, sign in, then do the same steps.</li>' if app else ""
    body = f"""<h1>Delete your LoopVib account</h1>
<div class="card"><h2>How to delete it</h2><ol>
<li>In the app: open <b>Settings → Account &amp; security → Delete account</b> (in Hush: <b>Me → Sanctum → Delete account</b>).</li>
{web}
<li>Type your @ID to confirm. You are signed out on every device.</li>
<li>Can't sign in? Use <b>Recover your account</b> on the sign-in screen, or email the grievance officer listed in our {f'<a href="{E(cfg(req)["base"])}/legal/privacy">Privacy Policy</a>' if "privacy" in legal_live() else "Privacy Policy"}, and ask for deletion. We confirm it is your account before acting.</li></ol></div>
<div class="card"><h2>When it happens</h2><p>{when}</p></div>
<div class="card"><h2>What is deleted</h2><ul><li>Your profile, @ID, bios, photos, videos, Drops, Blinks, Flicks, comments, reactions, saved items, follows and friends.</li>
<li>Devices, sessions, push tokens, settings, location history and every add-on record that belongs to you.</li></ul></div>
<div class="card"><h2>What is kept, and why</h2><ul><li>Payment, payout, tax (GST) and invoice records are kept as long as Indian tax and accounting law requires, linked to an anonymised record, not your name.</li>
<li>Messages you sent stay in the other people's chats (as in any messenger) and show "Deleted account".</li>
<li>Reports and safety actions may be kept where the law requires (for example IT Rules 2021), without your profile.</li></ul></div>"""
    return page(req, "Delete your LoopVib account", ("How to delete your LoopVib account and data: in the app or on request. Erased after a review." if held() else f"How to delete your LoopVib account and data: in the app or on request. Erased after {grace} days."), body, "/delete-account")


@router.get("/about", response_class=HTMLResponse)
def about(req: Request):
    if (r := marketing("/about")): return r
    body = f"""<section class="hero"><h1>About LoopVib</h1><p>{E(CREDIT)}.</p></section><div class="card"><p>{E(DESC)}</p>
<p>LoopVib is built in India for people who want one app for public sharing and private conversation, with clear controls instead of hidden algorithms.</p></div>"""
    return page(req, "About LoopVib · crafted in Dharmapuri", CREDIT, body, "/about")


def _pages(db: Session, kinds: tuple) -> list:
    return db.scalars(select(M.Page).where(M.Page.published == True, M.Page.kind.in_(kinds)).order_by(M.Page.order, M.Page.updated_at.desc()).limit(200)).all()  # noqa: E712


def _md(text: str) -> str:
    out = []
    for block in re.split(r"\n\s*\n", text or ""):
        b = E(block.strip())
        if not b: continue
        b = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", b)
        if b.startswith("# "): out.append(f"<h2>{b[2:]}</h2>")
        elif b.startswith("## "): out.append(f"<h3>{b[3:]}</h3>")
        else: out.append("<p>" + b.replace("\n", "<br>") + "</p>")
    return "".join(out)


def _list(req: Request, db: Session, kinds: tuple, base: str, title: str):
    c = cfg(req); rows = _pages(db, kinds)
    items = "".join(f'<article class="card"><h2><a href="{E(c["base"])}/{base}/{E(p.slug)}">{E(p.title)}</a></h2><p class="muted">{E(p.summary)}</p></article>' for p in rows)
    return page(req, f"{title} · LoopVib", f"LoopVib {title.lower()}.", f"<h1>{E(title)}</h1><div class='grid'>{items or '<p>Nothing here yet.</p>'}</div>", f"/{base}")


def _one(req: Request, db: Session, slug: str, kinds: tuple, base: str):
    p = db.get(M.Page, slug)
    if not p or not p.published or p.kind not in kinds: return not_found(req)
    c = cfg(req); faq = ""
    ld = [{"@context": "https://schema.org", "@type": "Article" if p.kind in ("blog", "news", "guide") else "WebPage", "headline": p.title, "description": p.summary,
           "dateModified": datetime.fromtimestamp(p.updated_at / 1000, timezone.utc).isoformat(), "datePublished": datetime.fromtimestamp(p.created_at / 1000, timezone.utc).isoformat(),
           "publisher": {"@id": c["base"] + "/#org"}, "inLanguage": "en-IN", **({"image": p.cover_url} if p.cover_url else {})}]
    if p.items_kind == "faq" and p.items:
        faq = "".join(f"<details open><summary>{E(i.get('q'))}</summary><p>{E(i.get('a'))}</p></details>" for i in p.items)
        ld.append({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": i.get("q"), "acceptedAnswer": {"@type": "Answer", "text": i.get("a")}} for i in p.items]})
    upd = datetime.fromtimestamp(p.updated_at / 1000, timezone.utc).strftime("%d %B %Y")
    body = f'<article class="card"><h1>{E(p.title)}</h1><p class="muted">{E(p.summary)} · Updated {upd}</p>{_md(p.body)}{faq}</article>'
    return page(req, f"{p.title} · LoopVib", p.summary or p.title, body, f"/{base}/{slug}", ld=ld, og_image=p.cover_url)


@router.get("/help", response_class=HTMLResponse)
def help_list(req: Request, db: Session = Depends(get_db)): return _list(req, db, ("faq", "guide"), "help", "Help centre")


@router.get("/ad-library", response_class=HTMLResponse)
def ad_library_page(req: Request, q: str = "", db: Session = Depends(get_db)):
    """Gap L1552: the public Ad Library page (adworks.adLibrary and adworks.adLibraryPublic, OFF): who paid for which ad, when, ranges only."""
    from .realtime import feature
    if feature(db, None, "adworks.adLibrary") is not True or feature(db, None, "adworks.adLibraryPublic") is not True: return not_found(req)
    from .routes_ad_measure import library
    q = q.strip()[:80]; ads = library(db, None, q, "", 30)["ads"]; c = cfg(req)
    day = lambda ms: datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%d %b %Y")
    def one(a):
        cr = (a.get("creatives") or [{}])[0]
        return (f'<article class="card"><h2>{E(cr.get("title") or a["sponsor"])}</h2><p>{E(cr.get("body") or "")}</p>'
                f'<p class="muted">Paid for by <b>{E(a["sponsor"])}</b>{" · verified" if a["verified"] else ""} · {"running" if a["running"] else "ended"} · '
                f'{day(a["startAt"])} to {day(a["endAt"])} · spend {E(a["spendRange"])} · shown {E(a["impressionsRange"])} times</p></article>')
    form = f'<form action="{E(c["base"])}/ad-library" role="search"><input name="q" value="{E(q)}" placeholder="Business name" aria-label="Search by business name"></form>'
    body = (f"<h1>Ad Library</h1><p class='muted'>Ads shown on LoopVib in the last 90 days, and who paid for them. Spend and views are ranges, not exact figures.</p>"
            f"{form}<div class='grid'>{''.join(one(a) for a in ads) or '<p>No ads match.</p>'}</div>")
    return page(req, "Ad Library · LoopVib", "Ads shown on LoopVib in the last 90 days and who paid for them.", body, "/ad-library", index=False)


@router.get("/help/{slug}", response_class=HTMLResponse)
def help_one(slug: str, req: Request, db: Session = Depends(get_db)): return _one(req, db, slug, ("faq", "guide", "page"), "help")


@router.get("/blog", response_class=HTMLResponse)
def blog_list(req: Request, db: Session = Depends(get_db)): return not_found(req) if not _pages(db, ("blog", "news")) else _list(req, db, ("blog", "news"), "blog", "Blog")


PER = {"1d": "for 1 day", "week": "a week", "month": "a month", "60d": "for 60 days", "quarter": "for 3 months", "180d": "for 180 days", "year": "a year"}


@router.get("/pricing", response_class=HTMLResponse)
def pricing(req: Request, db: Session = Depends(get_db)):
    """The plans on sale, as the app shows them. Nothing about payment is public while plans are off in admin: then there is no such page."""
    from . import money_pauses
    from .ledger import money_settings
    from .routes_money import plan_json
    if not (money_settings(db).get("subscriptions") and money_pauses.shown(db, None, "subscription")): return not_found(req)
    from .plan_terms import may_buy
    ps = [plan_json(db, p, "IN") for p in db.scalars(select(M.Plan).where(M.Plan.active.is_(True)).order_by(M.Plan.sort, M.Plan.at)) if may_buy(db, p.id)]; ps = [p for p in ps if p["price"] and p["price"].get("amount")]
    if not ps: return not_found(req)
    card = lambda p: (f'<article class="card"><h2>{E(p["name"])}</h2><p><b>₹{p["price"]["amount"] / 100:,.2f}</b> {E(PER.get(p["period"], p["period"]))}</p>'.replace(".00</b>", "</b>")      # noqa: E731
                      + (f'<ul>{"".join(f"<li>{E(x)}</li>" for x in [*p["perks"], *p["included"]])}</ul>' if p["perks"] or p["included"] else "") + "</article>")
    body = f"<h1>Plans and prices</h1><p>Prices are in Indian rupees{', GST included' if ps[0]['gst'] else ''}. Choose a plan in the LoopVib app: Me, Settings, Plans.</p><div class='grid'>{''.join(card(p) for p in ps)}</div>"
    return page(req, "Plans and prices · LoopVib", "What each LoopVib plan costs and what is in it.", body, "/pricing")


@router.get("/blog/{slug}", response_class=HTMLResponse)
def blog_one(slug: str, req: Request, db: Session = Depends(get_db)): return _one(req, db, slug, ("blog", "news"), "blog")


@router.get("/legal/{slug}", response_class=HTMLResponse)
def legal(slug: str, req: Request, db: Session = Depends(get_db)): return _one(req, db, slug, ("page",), "legal")


@router.get("/@{handle}", response_class=HTMLResponse)
def profile(handle: str, req: Request, tab: str = Query("all", max_length=10), db: Session = Depends(get_db)):
    from .v2common import find_by_handle
    u = find_by_handle(db, handle)
    if not u:      # the @ID was changed: its old link leads to the new one while the old @ID is reserved
        from .v2common import moved_to
        from fastapi.responses import RedirectResponse
        if _visible_user(n := moved_to(db, handle)): return RedirectResponse(f'{cfg(req)["base"]}/@{n.handle.lstrip("@")}', status_code=302)
    if not _visible_user(u): return not_found(req)
    from . import public_discover as PD
    if PD.discover_on(db) and PD.shown(u): return PD.channel(req, db, u, tab if tab in ("all", "videos", "flicks", "about") else "all")      # vl9 21 Dec: video-site channel page while the public video pages are on
    c = cfg(req); idx = indexable_user(u)
    posts = db.scalars(select(M.Post).where(M.Post.author_id == u.id, M.Post.hidden == False, M.Post.publish_at.is_(None), M.Post.audience == "public", *not_early(db))  # noqa: E712
                       .order_by(M.Post.at.desc()).limit(24)).all()
    followers = db.scalar(select(func.count()).select_from(M.Edge).where(M.Edge.kind == "follow", M.Edge.target == u.id)) or 0
    from .share_page import poster_of
    grid = "".join(f'<a class="card post" href="{E(c["base"])}/p/{E(p.id)}">' + (f'<img src="{E(pic)}" alt="{E((p.text or "Drop")[:80])}" loading="lazy" width="320" height="320">' if (pic := (poster_of(p) if p.media_kind == "video" else p.media_url) if p.media_url else None) else "") +
                   f'<p>{E((p.text or "")[:140])}</p></a>' for p in posts)
    h = u.handle.lstrip("@")
    ld = [{"@context": "https://schema.org", "@type": "ProfilePage", "dateModified": datetime.now(timezone.utc).isoformat(),
           "mainEntity": {"@type": "Person", "name": u.name, "alternateName": u.handle, "description": (u.bio or "")[:300], "identifier": u.id,
                          "interactionStatistic": {"@type": "InteractionCounter", "interactionType": "https://schema.org/FollowAction", "userInteractionCount": followers},
                          **({"image": u.avatar_social} if u.avatar_social else {})}}]
    body = f"""<section class="card" style="display:flex;gap:16px;align-items:center">{_avatar(c, u)}<div><h1 style="margin:0">{E(u.name)}{' ✓' if u.verified else ''}</h1>
<p class="muted" style="margin:0">{E(u.handle)} · {followers:,} followers</p><p>{E((u.bio or '')[:300])}</p></div></section>{open_in_app(db, c, 'u/' + h)}{in_web_app(db, 'CreatorProfile', u.id, 'Follow or subscribe')}<h2>Drops</h2><div class="grid">{grid or '<p>No public Drops yet.</p>'}</div>"""
    return page(req, f"{u.name} ({u.handle}) · LoopVib", (u.bio or f"{u.name} on LoopVib")[:200], body, f"/@{h}", index=idx, ld=ld, og_image=u.avatar_social)


@router.get("/videos")
def videos(req: Request):
    """Glow on the web: the video list is the Watch page (public_discover.watch), never a second copy of it."""
    from fastapi.responses import RedirectResponse
    return RedirectResponse(cfg(req)["base"] + "/watch", status_code=301)


def like_this(db: Session, c: dict, p: M.Post) -> str:
    """Glow on the web: up to six public videos or photos from other creators with one of this post's #tags (features.glowWeb)."""
    from .realtime import feature
    from .share_page import poster_of
    tags = [x for x in (p.tags or []) if isinstance(x, str) and re.fullmatch(r"[\w-]{1,40}", x)][:3]
    if not tags or feature(db, None, "glowWeb") is not True: return ""
    from sqlalchemy import String as _S, cast
    rows = db.scalars(select(M.Post).where(M.Post.id != p.id, M.Post.author_id != p.author_id, M.Post.hidden == False, M.Post.publish_at.is_(None), M.Post.audience == "public", *not_early(db),  # noqa: E712
                                           M.Post.media_url.is_not(None), or_(*[cast(M.Post.tags, _S).like('%"' + x.replace("_", "\\_") + '"%', escape="\\") for x in tags]),
                                           M.Post.author_id.in_(select(M.User.id).where(M.User.suspended == False, chose_search())))  # noqa: E712
                      .order_by(M.Post.at.desc()).limit(18)).all()
    people = {u.id: u for u in db.scalars(select(M.User).where(M.User.id.in_({q.author_id for q in rows} or {""})))}
    out = [q for q in rows if indexable_user(people.get(q.author_id))][:6]
    def one(q):
        pic = poster_of(q) if q.media_kind == "video" else q.media_url; w = E((q.text or "Video")[:80])
        return f'<a class="card post" href="{E(c["base"])}/p/{E(q.id)}">' + (f'<img src="{E(pic)}" alt="{w}" loading="lazy" width="240" height="300">' if pic else "") + f'<p>{w}</p><p class="muted">{E(people[q.author_id].name)}</p></a>'
    return f'<section><h2>More like this</h2><div class="grid">{"".join(map(one, out))}</div></section>' if out else ""


@router.get("/qr/{token}", response_class=HTMLResponse)
def invite(token: str, req: Request):
    """Where a room or group invite shared outside the app lands: one button that opens the app. Says nothing about the group or whether the
    link still works (the app asks the server once the person is signed in), and is never indexed."""
    if not re.fullmatch(r"[A-Za-z0-9_-]{10,64}", token): return not_found(req)
    c = cfg(req); play = c["play"]; get = f'<p>{store_buttons(c)}</p>' if play or c["ios"] else ""
    # Android: the intent link opens the installed app, and Chrome sends a phone without it to Google Play (owner 15 Dec).
    ua = req.headers.get("user-agent", ""); fb = f";S.browser_fallback_url={quote(play, safe='')}" if play else ""
    open_url = f"intent://qr/{token}#Intent;scheme=loopvib;package=app.vibeloop.mobile{fb};end" if "Android" in ua else f"loopvib://qr/{token}"
    r = page(req, "You’re invited on LoopVib", "Open this invite in the LoopVib app.",
             f'<h1>You’re invited on LoopVib</h1><p>Open the invite in the app to see the group and ask to join.</p><p><a class="cta" href="{E(open_url)}">Open in LoopVib</a></p>{get}', path="/qr", index=False)
    r.headers["Cache-Control"] = "no-store"; r.headers["Referrer-Policy"] = "no-referrer"
    return r

@router.get("/form/{code}", response_class=HTMLResponse)
def form_page(code: str, req: Request, db: Session = Depends(get_db)):
    """Where the web link of a lead form lands: who asks, why and what, as GET /f/{code} says it, and one button that opens the form in the app. A form that is off, held, closed or full isn't found."""
    from .realtime import feature
    from .lead_billing import apply_fee
    from .routes_leadforms import _by_code
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,40}", code): return not_found(req)
    try: _, f = _by_code(db, code)
    except HTTPException: return not_found(req)
    who = db.get(M.User, f.owner_id)
    if who is None or feature(db, who, "leadForms") is not True: return not_found(req)      # the switch as it stands for the business that asks
    c = cfg(req); play = c["play"]; get = f'<p>{store_buttons(c)}</p>' if play or c["ios"] else ""; who = who.name; to = f"open/LeadFormFill?code={code}"
    fb = f";S.browser_fallback_url={quote(play, safe='')}" if play else ""
    url = f"intent://{to}#Intent;scheme=loopvib;package=app.vibeloop.mobile{fb};end" if "Android" in req.headers.get("user-agent", "") else f"loopvib://{to}"
    asks = ", ".join([{"pin": "PIN code"}.get(x, x.replace("_", " ").capitalize()) for x in f.spec.get("fields", [])] + [q["label"] for q in f.spec.get("questions", [])])
    r = page(req, f"{f.name} · LoopVib", f"A form from {who}.", f'<h1>{E(f.name)}</h1><p>From {E(who)}</p><p>{E(f.purpose or "")}</p>' + (f'<p class="muted">It asks for: {E(asks)}. Answers are kept for {int(f.retention_days)} days.</p>' if asks else "") + (f"<p>It costs ₹{fee / 100:,.2f} to send this form.</p>".replace(".00 ", " ") if (fee := apply_fee(db, f)) else "")
             + f'<p><a class="cta" href="{E(url)}">Fill in on LoopVib</a></p><p class="muted">You need a LoopVib account. Nothing is sent before you agree.</p>{get}', path="/form", index=False)
    r.headers["Cache-Control"] = "no-store"; r.headers["Referrer-Policy"] = "no-referrer"
    return r

@router.get("/open/{kind}/{ref}", response_class=HTMLResponse)
def open_app(kind: str, ref: str, req: Request, db: Session = Depends(get_db)):
    """openInApp (OFF): Android opens the app by its intent link; a phone without the app goes on to Google Play, or back to the page when no store
    link is set. Other phones get one page with the app link, the store buttons and the way back. Says nothing more about the post or person.
    The way on is made from the stored post or person, never from the words of the address; one that the public page does not show is not found here too."""
    from .public_discover import on
    from .v2common import find_by_handle, moved_to
    if kind not in ("p", "u") or not re.fullmatch(r"[A-Za-z0-9._-]{1,64}", ref) or not on(db, "openInApp"): return not_found(req)
    p = db.get(M.Post, ref) if kind == "p" else None; u = (db.get(M.User, p.author_id) if p and _post_ok(p) else None) if kind == "p" else find_by_handle(db, ref) or moved_to(db, ref)
    if not _visible_user(u): return not_found(req)
    c = cfg(req); inside = f"p/{p.id}" if p else "@" + u.handle.lstrip("@"); there = f'{c["base"]}/{inside}'
    if "Android" in req.headers.get("user-agent", ""):
        from fastapi.responses import RedirectResponse
        # The start of the address and the app it opens are ours; only the stored id or name follows, and neither can hold a "/", "#" or ";".
        to = "intent://" + inside + "#Intent;scheme=loopvib;package=app.vibeloop.mobile;S.browser_fallback_url=" + quote(c["play"] or there, safe="") + ";end"
        return RedirectResponse(to, status_code=302, headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})
    get = f'<p>{store_buttons(c)}</p>' if c["play"] or c["ios"] else ""
    r = page(req, "Open in LoopVib", "Open this in the LoopVib app.", f'<h1>Open in LoopVib</h1><p><a class="cta" href="{E("loopvib://" + inside)}">Open in the app</a></p>{get}<p><a href="{E(there)}">Keep reading on the web</a></p>', path="/open", index=False)
    r.headers["Cache-Control"] = "no-store"; r.headers["Referrer-Policy"] = "no-referrer"
    return r

@router.get("/p/{pid}", response_class=HTMLResponse)
def post(pid: str, req: Request, db: Session = Depends(get_db)):
    p = db.get(M.Post, pid)
    from . import share_page as SP
    from .realtime import feature
    share = SP.on(db); raji = feature(db, None, "landingHelpAsk") is True; nope = lambda: SP.gone(req, cfg(req), f"p/{pid}", raji=raji) if share and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", pid) else not_found(req)      # noqa: E731
    if not _post_ok(p): return nope()
    u = db.get(M.User, p.author_id)
    if not _visible_user(u): return nope()
    from .serial import counts_hidden
    from .public_discover import snippet
    c = cfg(req); reacts = None if counts_hidden(u.social) else db.scalar(select(func.count()).select_from(M.PostReaction).where(M.PostReaction.post_id == p.id)) or 0
    comments = db.scalar(select(func.count()).select_from(M.Comment).where(M.Comment.post_id == p.id, M.Comment.held == False)) or 0  # noqa: E712
    when = datetime.fromtimestamp(p.at / 1000, timezone.utc)
    poster = (next((m.get("poster") for m in (p.media or []) if isinstance(m, dict) and m.get("poster")), None) or (p.edit or {}).get("poster")) if p.media_kind == "video" else None   # ONE LIST 1797: a video shows its first frame, not a black box (the render's poster too)
    poster_attr = (' poster="' + E(poster) + '" preload="none"') if poster else ' preload="metadata"'   # no poster yet: the browser loads the first frame   # pre-computed: no nested same-quote f-string (needs 3.12)
    media = (f'<img src="{E(p.media_url)}" alt="{E((p.text or "Drop by " + u.name)[:100])}" width="720" height="720">' if p.media_url and p.media_kind != "video"
             else f'<video src="{E(p.media_url)}{moment(req) or ("" if poster else "#t=0.1")}"{poster_attr} controls style="width:100%;border-radius:14px;background:#111"></video>' if p.media_url else "")
    if p.media_url and p.media_kind == "video":
        from .public_player import player_on, video
        if player_on(db): media = video(db, c, p, poster, moment(req))
    ld = [{"@context": "https://schema.org", "@type": "SocialMediaPosting", "headline": (p.text or "Drop")[:110], "articleBody": p.text or "", "datePublished": when.isoformat(),
           "author": {"@type": "Person", "name": u.name, "alternateName": u.handle, "url": f"{c['base']}/@{u.handle.lstrip('@')}"},
           "interactionStatistic": [*([{"@type": "InteractionCounter", "interactionType": "https://schema.org/LikeAction", "userInteractionCount": reacts}] if reacts is not None else []),
                                    {"@type": "InteractionCounter", "interactionType": "https://schema.org/CommentAction", "userInteractionCount": comments}],
           **({"image": p.media_url} if p.media_url and p.media_kind != "video" else {"image": poster} if poster else {}), **({"keywords": ", ".join(p.tags)} if p.tags else {})}]
    tags = " ".join(f"#{E(t)}" for t in (p.tags or []))
    body = f"""<article class="card post"><h1 style="font-size:16px;margin:0 0 8px"><a href="{E(c['base'])}/@{E(u.handle.lstrip('@'))}">{E(u.name)}</a> <span class="muted" style="font-weight:400">{E(u.handle)} · {when.strftime('%d %b %Y')}</span></h1>
{media}<p style="font-size:18px">{E(p.text or '')}</p><p class="muted">{tags}</p><p class="muted">{'' if reacts is None else f'{reacts} reactions · '}{comments} comments · Open in the LoopVib app to react and comment.</p></article>{open_in_app(db, c, 'p/' + p.id)}{in_web_app(db, 'PostDetail', p.id, 'React or comment')}{snippet(req, db, p, u)}{like_this(db, c, p)}"""
    if p.media_kind == "video" and p.media_url:      # SEO (vl9 21 Dec): search engines read a video as a video
        ld.append({"@context": "https://schema.org", "@type": "VideoObject", "name": (p.text or f"A video by {u.name}")[:110], "description": (p.text or f"A video by {u.name} on LoopVib")[:300],
                   "uploadDate": when.isoformat(), "thumbnailUrl": poster or f"{c['base']}/og-image.png", "url": f"{c['base']}/p/{p.id}", "author": ld[0]["author"]})
    from . import public_discover as PD
    if PD.discover_on(db) and PD.shown(u):      # vl9 21 Dec: the video-site page while the public video pages are on
        out = PD.video_page(req, db, p, u, media, reacts, comments, when, ld)
        from . import web_views; web_views.count(req, db, p.id); return out
    if share:
        face = f'<img class="av" src="{E(u.avatar_social)}" alt="">' if u.avatar_social else f'<span class="av" aria-hidden="true">{E((u.name or "L")[0])}</span>'
        play = media if "data-player" in media else f'<video src="{E(p.media_url)}{moment(req) or "#t=0.1"}" controls playsinline preload="metadata"{poster_attr.split(" preload")[0]}></video>' if p.media_url and p.media_kind == "video" else f'<img class="m" src="{E(p.media_url)}" alt="{E((p.text or "Photo by " + u.name)[:100])}">' if p.media_url else ""
        counts = " · ".join(x for x in (None if reacts is None else f"{reacts} likes", f"{comments} comments") if x)
        inner = f'<article class="c">{play}<div class="p">{face}<div><h1>{E(u.name)}</h1><p class="s">{E(u.handle)} · {when.strftime("%d %b %Y")}</p></div></div><p class="x">{E(p.text or "")}</p><p class="s" style="margin:0 2px">{counts}</p></article>{open_in_app(db, c, "p/" + p.id)}{in_web_app(db, "PostDetail", p.id, "React or comment")}{SP.more(db, c, p, u)}{like_this(db, c, p)}'
        out = SP.render(req, c, f"p/{p.id}", f"{(p.text or 'A post')[:60]} · {u.name} on LoopVib", p.text or f"A post by {u.name}", inner, index=indexable_user(u), head="".join(_ld(x) for x in ld),
                        image=p.media_url if p.media_url and p.media_kind != "video" else poster, video=p.media_url if p.media_kind == "video" else None, raji=raji)
        SP.want_poster(db, p)
    else: out = page(req, f"{(p.text or 'Drop')[:60]} · {u.name} on LoopVib", (p.text or f"A Drop by {u.name}")[:200], body, f"/p/{p.id}", index=indexable_user(u), ld=ld,
                og_image=p.media_url if p.media_url and p.media_kind != "video" else None)
    from . import web_views; web_views.count(req, db, p.id)
    return out


def _rank(q: str, u: M.User, followers: int) -> tuple:
    h, n = u.handle.lstrip("@").lower(), (u.name or "").lower()
    return (h == q, h.startswith(q), n.startswith(q), bool(u.verified), followers)


@router.get("/search", response_class=HTMLResponse)
def search(req: Request, q: str = Query("", max_length=60), type: str = Query("all", max_length=8), db: Session = Depends(get_db)):
    from .ratelimit import client_ip, limiter
    from .routes_search2 import esc, has, norm
    c = cfg(req); qq = norm(q).lstrip("@"); people, posts = [], []
    if len(qq) >= 2 and limiter.hit(f"sitesearch:ip:{client_ip(req)}", 120, 60): return page(req, "Search LoopVib", "", "<h1>Search</h1><p>Too many searches from this connection. Please wait a minute.</p>", "/search", index=False, status=429)
    if len(qq) >= 2:
        e = esc(qq); handle, name = func.lower(M.User.handle), func.lower(M.User.name); found: dict = {}
        say = lambda col, x: col.like(x, escape="\\")   # noqa: E731
        # the exact name first, then names that start so, then names that contain it; only people who chose to be found use up a place
        for w in (or_(say(handle, e), say(handle, "@" + e), say(name, e)), or_(say(handle, e + "%"), say(handle, "@" + e + "%"), say(name, e + "%")), or_(has(handle, qq), has(name, qq))):
            if len(found) < 60: found.update({u.id: u for u in db.scalars(select(M.User).where(M.User.suspended == False, chose_search(), w).limit(60)) if indexable_user(u)})  # noqa: E712
        cand = list(found.values())
        fol = dict(db.execute(select(M.Edge.target, func.count()).where(M.Edge.kind == "follow", M.Edge.target.in_([u.id for u in cand] or [""])).group_by(M.Edge.target)).all())
        people = sorted(cand, key=lambda u: _rank(qq, u, fol.get(u.id, 0)), reverse=True)[:12]
        rows = db.scalars(select(M.Post).where(M.Post.hidden == False, M.Post.publish_at.is_(None), M.Post.audience == "public", *not_early(db), has(func.lower(M.Post.text), qq),  # noqa: E712
                                                M.Post.author_id.in_(select(M.User.id).where(M.User.suspended == False, chose_search())))  # noqa: E712
                          .order_by(M.Post.at.desc()).limit(60)).all()
        authors = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_({p.author_id for p in rows} or {""})))}
        posts = [p for p in rows if indexable_user(authors.get(p.author_id))][:12]
    from . import public_discover as PD
    if PD.discover_on(db):      # vl9 21 Dec: results in the video-site look, with All / Videos / Creators filters
        from urllib.parse import quote
        t = type if type in ("all", "videos", "people") else "all"; qs = E(quote(q))
        tabs = f'<h1 style="margin:0 0 4px">Search{(": " + E(q)) if q else ""}</h1><nav class="vs-tabs" aria-label="Filter">' + "".join(f'<b aria-current="page">{n}</b>' if k == t else f'<a href="{E(c["base"])}/search?q={qs}&amp;type={k}">{n}</a>' for k, n in (("all", "All"), ("videos", "Videos"), ("people", "Creators"))) + "</nav>"
        vids = [(p, authors[p.author_id]) for p in posts if t != "people" and (t == "all" or p.media_kind == "video" or p.kind == "motion") and PD.shown(authors.get(p.author_id))]
        ppl = "" if t == "videos" else "".join(f'<a class="vs-hood" href="{E(c["base"])}/@{E(u.handle.lstrip("@"))}"><b>{E(u.name)}</b><p class="muted">{E(u.handle)}</p></a>' for u in people)
        return PD._show(req, "", "/search", f"Search{(' for ' + q) if q else ''}", "Search public LoopVib creators and videos.", ppl + PD._cards(c, vids), "Nothing found. Try another word.", db=db, tabs=tabs)
    pr = "".join(f'<a class="card" href="{E(c["base"])}/@{E(u.handle.lstrip("@"))}"><b>{E(u.name)}</b><br><span class="muted">{E(u.handle)}</span></a>' for u in people)
    po = "".join(f'<a class="card" href="{E(c["base"])}/p/{E(p.id)}">{E((p.text or "Drop")[:120])}</a>' for p in posts)
    body = f"<h1>Search{(': ' + E(q)) if q else ''}</h1><h2>Creators</h2><div class='grid'>{pr or '<p class=muted>No public creators found.</p>'}</div><h2>Drops</h2><div class='grid'>{po or '<p class=muted>No public Drops found.</p>'}</div>"
    return page(req, f"Search LoopVib{(' for ' + q) if q else ''}", "Search public LoopVib creators and Drops.", body, "/search", index=False)


def not_found(req: Request):
    return page(req, "Not found · LoopVib", "This page isn't available.", "<h1>This page isn't available</h1><p>It may be private, removed, or never existed.</p>", "/404", index=False, status=404)


# ---------------------------------------------------------------- machine files
@router.get("/apps.json")
def apps_json():
    """For the marketing site (landing) footer: LoopVib's store links and the sister apps staff set in App Family. Empty while off."""
    f = family_site()
    return JSONResponse({"play": f.get("play", ""), "ios": f.get("ios", ""), "apps": f.get("apps", [])}, headers={"Cache-Control": "public, max-age=300", "Access-Control-Allow-Origin": "*"})


@router.get("/robots.txt", response_class=PlainTextResponse)
def robots(req: Request):
    c = cfg(req)
    if not c["index"]: return PlainTextResponse("# Staging / not public: no indexing\nUser-agent: *\nDisallow: /\n", headers={"X-Robots-Tag": "noindex"})
    lines = [f"# LoopVib · {CREDIT}", ""]
    for b in SEARCH_BOTS: lines += [f"User-agent: {b}", "Allow: /", "Disallow: /search", ""]
    for b in TRAINING_BOTS: lines += [f"User-agent: {b}", "Allow: /" if c["train"] else "Disallow: /", ""]
    lines += ["User-agent: *", "Allow: /", "Disallow: /search", "Disallow: /s/*/file/", "", f"Sitemap: {c['base']}/sitemap.xml"]      # a paid Sites file is never crawled
    if (m := os.environ.get("MARKETING_URL", "").rstrip("/")): lines.append(f"Sitemap: {m}/sitemap.xml")   # landing/ marketing site
    return PlainTextResponse("\n".join(lines) + "\n")


@router.get("/sitemap.xml")
@router.get("/sitemap-pages.xml")
def sitemap(req: Request, db: Session = Depends(get_db)):
    """sitemap-pages.xml: the same without our own few pages, for the website's robots.txt (its sitemap.xml lists its own pages; no list there named a post, a person who asked to be found or a business)."""
    c = cfg(req); urls = [] if route_path(req.scope).endswith("/sitemap-pages.xml") else [(c["base"] + p, None, "weekly") for p in ("/", "/glow", "/hush", "/features", "/safety", "/about", "/help", "/blog", "/delete-account")]
    if c["index"]:
        for p in _pages(db, ("faq", "guide", "blog", "news", "page")):
            base = "blog" if p.kind in ("blog", "news") else "legal" if p.kind == "page" else "help"
            urls.append((f"{c['base']}/{base}/{p.slug}", p.updated_at, "monthly"))
        users = [u for u in db.scalars(select(M.User).where(M.User.suspended == False, chose_search()).order_by(M.User.id).limit(20000)) if indexable_user(u)]  # noqa: E712
        for u in users[:5000]: urls.append((f"{c['base']}/@{u.handle.lstrip('@')}", None, "daily"))
        ids = [u.id for u in users] or [""]
        for p in db.scalars(select(M.Post).where(M.Post.author_id.in_(ids), M.Post.hidden == False, M.Post.publish_at.is_(None), M.Post.audience == "public", *not_early(db))  # noqa: E712
                            .order_by(M.Post.at.desc()).limit(20000)):
            urls.append((f"{c['base']}/p/{p.id}", p.at, "monthly"))
        from . import public_discover as PD, sites as SI
        if PD.discover_on(db): urls += [(f"{c['base']}{x}", None, "daily") for x in ("/watch", "/trending", "/flicks", "/categories", "/communities")]      # the public video pages
        urls += [(f"{c['base']}/s/{slug}", None, "weekly") for slug in SI.listed(db)]      # LoopVib Sites the maker chose to show in search
        from .biz_webpage import listed
        urls += [(c["base"] + path, at, "weekly") for path, at in listed(db)]      # business pages staff said yes to (bizWebPage)
    if (getattr(req.state, "look", None) or {}).get("hideFromSearch"): urls = []
    off = off_sections(req); urls = [x for x in urls if section_of(x[0][len(c["base"]):]) not in off]
    iso = lambda ms: datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%Y-%m-%d")
    body = "".join(f"<url><loc>{E(u)}</loc>{f'<lastmod>{iso(m)}</lastmod>' if m else ''}<changefreq>{f}</changefreq></url>" for u, m, f in urls[:45000])
    return Response(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{body}</urlset>', media_type="application/xml",
                    headers={"Cache-Control": "public, max-age=3600"})


@router.get("/llms.txt", response_class=PlainTextResponse)
def llms(req: Request):
    """GEO: a short, factual summary for AI answer engines (llmstxt.org format)."""
    c = cfg(req)
    feats = "\n".join(f"- [{n}]({c['base']}/{m}): {d}" for n, m, d in FEATURES)
    faq = "\n".join(f"- **{q}** {a}" for q, a in _faq(c))
    off = off_sections(req); keep = lambda t: "\n".join(l for l in t.split("\n") if not (m := re.search(r"\]\(" + re.escape(c["base"]) + r"(/[^)]*)\)", l)) or section_of(m[1]) not in off)
    return PlainTextResponse(keep(f"""# LoopVib

> {DESC}

LoopVib is made in Dharmapuri, Tamil Nadu, India. It is free. Platforms: Android. Languages: English. Indian languages come later, each after a native-speaker review.

## Features
{feats}

## Facts
{faq}

## Pages
- [Home]({c['base']}/): what LoopVib is
- [Features]({c['base']}/features): every feature
- [Safety]({c['base']}/safety): privacy and safety controls
- [Help]({c['base']}/help): help centre and FAQs
- [About]({c['base']}/about): who makes LoopVib
"""))


@router.get("/manifest.webmanifest")
def manifest(req: Request):
    c = cfg(req)
    return JSONResponse({"name": "LoopVib", "short_name": "LoopVib", "description": DESC, "start_url": c["base"] + "/", "display": "standalone",
                         "background_color": BG, "theme_color": NAVY, "lang": "en-IN", "icons": [{"src": c["base"] + "/og.png", "sizes": "1200x630", "type": "image/png"}]},
                        media_type="application/manifest+json")


@router.get("/site.js")
def site_script(): return Response(SITE_JS, media_type="text/javascript; charset=utf-8", headers={"Cache-Control": "public, max-age=3600", "X-Content-Type-Options": "nosniff"})


@router.get("/og.png")
def og():
    p = os.path.join(os.path.dirname(__file__), "static", "og.png")
    if not os.path.exists(p): raise HTTPException(404, "Not found")
    with open(p, "rb") as f: return Response(f.read(), media_type="image/png", headers={"Cache-Control": "public, max-age=604800"})


# Google Play signs the store app with its own key, not the upload key in ANDROID_SHA256: without this line every phone with the store app opened links in the
# browser (read from the store install on a phone, 26 Dec: pm get-app-links). A certificate's fingerprint is public, never a secret.
PLAY_SIGNED = {"app.vibeloop.mobile": "52:58:BB:49:6C:E4:90:E1:62:D9:CA:BC:A6:D0:26:57:BC:75:D3:51:54:0E:E4:50:36:64:8C:32:8B:7D:EE:C4"}

@router.get("/.well-known/assetlinks.json")
def assetlinks():
    """Android App Links: lets https://<site>/@handle and /p/<id> open in the app. Needs the release key fingerprint."""
    fps = [x.strip() for x in os.environ.get("ANDROID_SHA256", "").split(",") if x.strip()]
    ids = ("app.loopvib.mobile", "app.vibeloop.mobile")   # new app ID first; the old one stays while phones still have that app
    pkgs = [*ids, *([f"{i}.staging" for i in ids] if os.environ.get("ENV", "dev") != "prod" else [])]
    return JSONResponse([{"relation": ["delegate_permission/common.handle_all_urls", *(["delegate_permission/common.get_login_creds"] if os.environ.get("PASSKEY_RP_ID") else [])], "target": {"namespace": "android_app", "package_name": p, "sha256_cert_fingerprints": [*fps, *(k for k in [PLAY_SIGNED.get(p)] if k and k not in fps)]}} for p in pkgs] if fps else [])


@router.get("/.well-known/apple-app-site-association")
def aasa():
    """iOS universal links, the partner of assetlinks.json. Empty until IOS_APP_IDS (TEAMID.bundle, comma-separated) is set."""
    ids = [x.strip() for x in os.environ.get("IOS_APP_IDS", "").split(",") if x.strip()]
    return JSONResponse({"applinks": {"details": [{"appIDs": ids, "components": [{"/": "/p/*"}, {"/": "/@*"}]}] if ids else []}})


# ---------------------------------------------------------------- member setting
class SeoIn(BaseModel): indexProfile: bool


@me_router.get("/posts/{pid}/link-check")
def link_check(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Asked just before a link leaves the app: would it open for everybody? Also makes the picture for the preview in time. While the new
    page is OFF it answers yes, so nothing changes."""
    from . import share_page as SP
    from .routes_feed import viewable_post
    p = viewable_post(db, pid[:64], u)
    if not SP.on(db): return {"open": True}
    ok = _post_ok(p) and _visible_user(db.get(M.User, p.author_id))
    if ok: SP.want_poster(db, p)
    return {"open": ok}


@me_router.get("/me/seo")
def get_seo(u: M.User = Depends(current_user)):
    from .adult import is_minor
    teen = is_minor(u)
    return {"indexProfile": indexable_user(u), "canIndex": _visible_user(u), "why": None if _visible_user(u) else
            ("Teen accounts are never shown to search engines" if teen else "Your profile is private or hidden")}


@me_router.put("/me/seo")
def put_seo(b: SeoIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .private_account import fresh; fresh(db, u)
    if b.indexProfile and not _visible_user(u): raise HTTPException(403, "Only public adult profiles can appear in search engines")
    from .settings_registry import check_write; check_write(db, u, {"social.privacy.searchEngines": b.indexProfile})      # VibeControl
    s = dict(u.social or {}); pv = dict(s.get("privacy") or {}); pv["searchEngines"] = b.indexProfile; s["privacy"] = pv; u.social = s; db.commit()
    return get_seo(u)


from . import public_discover  # noqa: E402,F401  Watch, Trending, Categories, Communities, embeds: adds its pages to `router`
from . import public_player  # noqa: E402,F401  the full video player: adds player.js and the captions file

from .config_resolver import BASE as _BASE_UX  # noqa: E402
from .feature_registry import META as _META_UX  # noqa: E402
_BASE_UX["features"].setdefault("openInApp", False); _META_UX["openInApp"] = ("website", "vibeloop8", "normal", [])   # UX gap 36: "Open in the LoopVib app" on shared posts and profiles, Google Play or the page when the app isn't there, OFF
