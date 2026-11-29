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
  PLAY_URL     Play Store link (default: none, shows "coming soon")
  ANDROID_SHA256  release-key fingerprint(s) for /.well-known/assetlinks.json (comma-separated)

Privacy (v7 §2.2 "SEO-safe public pages without leaking private or unlisted content"):
  - A profile page exists only for accounts that are not private, hidden, suspended or teen. It is INDEXABLE only when
    the member opted in (PUT /me/seo {indexProfile:true}). Everyone else gets noindex and is left out of the sitemap.
  - A post page exists only for public, visible, published Drops of such accounts, with the same index rule.
  - No Hush content, Moods, Blinks, follower lists, locations or private fields are ever rendered.
"""
import html, json, os, re
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, Query
from fastapi.responses import HTMLResponse, PlainTextResponse, Response, JSONResponse
from pydantic import BaseModel
from sqlalchemy import select, func, or_
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user

from fastapi.routing import APIRoute
from . import site_settings as SS

ALWAYS = ("/manifest.webmanifest", "/og.png", "/.well-known/assetlinks.json")  # installed apps + share previews keep working


def section_of(path: str) -> str | None:
    """Which admin section switch (site_settings.SECTIONS) owns this /_site path; None = home / machine files."""
    if path.startswith("/@"): return "profiles"
    if path.startswith("/p/"): return "posts"
    if path == "/delete-account" or path.startswith("/legal/"): return "legal"
    head = path.strip("/").split("/")[0]
    return head if head in SS.SECTIONS else None


class GateRoute(APIRoute):
    """Server-side enforcement of the website switches (Mission Control → Website). Runs before every /_site handler,
    reads the settings once per request (req.state.site) and answers 503 (site off) or 404 (section off)."""
    def get_route_handler(self):
        inner = super().get_route_handler()

        async def handler(req: Request):
            from .db import SessionLocal
            db = SessionLocal()
            try:
                s = SS.settings(db)
                # One switch (vibeloop1 #351): the product feature key is the master, the Website section is only the web
                # surface. glow.discovery.mood → features.moodDiscovery, glow.local → features.places. Key absent = OFF.
                try:
                    from . import config_resolver as R
                    f = R.resolve(db, None).get("features") or {}
                except Exception: f = {}
                s["sections"]["mood"] = s["sections"]["mood"] and bool(f.get("moodDiscovery"))
                s["sections"]["local"] = s["sections"]["local"] and bool(f.get("places"))
            finally: db.close()
            req.state.site = s
            path = req.url.path[len("/_site"):] or "/"
            sec = section_of(path)
            if path in ALWAYS: return await inner(req)
            if not s["enabled"] and not (sec == "legal" and s["keepLegal"]): return offline(req, s)
            if sec and not s["sections"][sec]: return not_found(req, "This part of the VibeLoop website is switched off right now.")
            return await inner(req)
        return handler


router = APIRouter(prefix="/_site", include_in_schema=False, route_class=GateRoute)
me_router = APIRouter()
me_router.include_router(SS.router)  # /admin/site/* (Mission Control → Website)
E = lambda s: html.escape(str(s if s is not None else ""), quote=True)
NAVY, GLOW, TEAL, GREEN, BG = "#1B2A7A", "#C13CA8", "#0E8C8C", "#0E7A4F", "#F3F4F8"
CREDIT = "A product of Dendo · Crafted in Dharmapuri, Tamil Nadu"
DESC = ("VibeLoop is an Indian social app with two sides: Glow to share photos, short videos (Flicks), stories (Blinks) and "
        "moods with your circle, and Hush for private chats, groups and voice/video calls. Free on Android. Made by Dendo in "
        "Dharmapuri, Tamil Nadu.")
SEARCH_BOTS = ["Googlebot", "Bingbot", "OAI-SearchBot", "ChatGPT-User", "PerplexityBot", "Applebot", "DuckDuckBot", "YandexBot"]
TRAINING_BOTS = ["GPTBot", "Google-Extended", "CCBot", "anthropic-ai", "ClaudeBot", "Bytespider", "Applebot-Extended", "meta-externalagent"]

FEATURES = [  # only what exists in the app today
    ("Glow", "glow", "Your public side: Drops (photos, videos, thoughts), Flicks short videos, Blinks stories, reactions, comments and a Feed Dial that lets you choose how your feed is ranked."),
    ("Hush", "hush", "Your private side: 1:1 and group chats, voice notes, photos and videos, reactions, replies, voice and video calls, and group calls for up to 4 people."),
    ("Blinks", "glow", "Posts that disappear after 24 hours, with stickers, polls and questions. Save the best ones as Highlights."),
    ("Flicks", "glow", "Short vertical videos with sounds from the VibeLoop Sound Library."),
    ("Moods", "hush", "Share how you feel with the friends you choose, with an emoji, a line of text, a photo or a short video."),
    ("Orbit Map", "hush", "Share your location with chosen friends for 15 minutes, 1 hour or 8 hours. Approximate by default and it always stops by itself."),
    ("Nearby", "glow", "See public Drops tagged near you within 1 to 25 km. Your own location is rounded to about 1 km and never stored."),
    ("Loop Diary", "glow", "Your story on VibeLoop: Drops, reactions, places and friends over time, as an animated reel or a PDF you can share."),
    ("Feed Dial", "glow", "Choose how your feed is ordered (friends first, fresh, trending or calm) instead of a hidden algorithm."),
    ("Wellbeing", "glow", "Daily time limits, break reminders, bedtime quiet hours and a calm mode."),
]
FAQ = [
    ("What is VibeLoop?", DESC),
    ("Is VibeLoop free?", "Yes. VibeLoop is free to download and use. Creators can optionally earn from gifts and memberships."),
    ("Who makes VibeLoop?", "VibeLoop is a product of Dendo, crafted in Dharmapuri, Tamil Nadu, India."),
    ("What is the difference between Glow and Hush?", "Glow is for sharing with followers and discovering creators. Hush is for private conversations with friends: chats, groups and calls. One account, one tap to switch."),
    ("Does VibeLoop need my phone number?", "No. You sign in with a VibeLoop @ID and a one-time code sent to your email."),
    ("Are Hush messages encrypted?", "1:1 text messages are end-to-end encrypted when both people have keys. Group chats, media and calls are not end-to-end encrypted yet, and an independent security review is still pending."),
    ("Does VibeLoop share my location?", "Only when you choose to. Places on posts are optional, Nearby uses an approximate area, and Orbit Map sharing is with friends you pick, for a limited time."),
    ("Where can I get VibeLoop?", "VibeLoop is available for Android. An iOS app is planned."),
]


MARKETING_MAP = {"/": "/", "/glow": "/features", "/hush": "/features", "/features": "/features", "/safety": "/safety", "/about": "/about"}


def marketing(path: str):
    """When the landing/ marketing site is configured (MARKETING_URL), its pages own the marketing paths; this site keeps
    member content (/@handle, /p/{id}, search, help/blog from the CMS). 301 so search engines consolidate on one URL."""
    from fastapi.responses import RedirectResponse
    m = os.environ.get("MARKETING_URL", "").rstrip("/")
    return RedirectResponse(m + MARKETING_MAP.get(path, "/"), status_code=301) if m else None


def cfg(req: Request) -> dict:
    base = os.environ.get("SITE_URL", "").rstrip("/") or (str(req.base_url).rstrip("/") + "/_site")
    return {"base": base, "index": os.environ.get("SITE_INDEX", "") == "1", "train": os.environ.get("AI_TRAINING", "block") == "allow",
            "play": os.environ.get("PLAY_URL", "")}


def _m(url: str | None) -> str:
    """Uploaded media lives on the API (/media/…). When the site is served on its own host (SITE_URL, e.g.
    site-staging…, where Caddy rewrites everything to /_site), relative /media links would 404 — prefix PUBLIC_API_URL."""
    from .config import PUBLIC_API_URL
    return (PUBLIC_API_URL + url) if url and url.startswith("/") and PUBLIC_API_URL else (url or "")


def _ld(obj) -> str: return f'<script type="application/ld+json">{json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")}</script>'


def _share(req: Request, url: str, text: str, label: str) -> str:
    """No-JS share: WhatsApp, email and a copyable link. Hidden by the admin display switch show.share."""
    if not site(req)["show"]["share"]: return ""
    from urllib.parse import quote
    msg = quote(f"{text} {url}")
    return (f'<div class="acts"><a class="btn pri" href="https://wa.me/?text={msg}" rel="noopener" target="_blank">Share on WhatsApp</a>'
            f'<a class="btn" href="mailto:?subject={quote("On VibeLoop")}&amp;body={msg}">Email</a></div>'
            f'<label class="muted" for="lnk">{E(label)}</label><input id="lnk" class="copy" readonly value="{E(url)}">')


def _report(req: Request, what: str) -> str:
    if not site(req)["show"]["report"]: return ""
    return (f'<p class="muted small">See something wrong? Report it in the app (⋯ → Report) or <a href="mailto:support@dendo.store?subject='
            f'{E("Report " + what)}">email support</a> with this link.</p>')


def _tv(css: str) -> str:
    """Colours → theme variables, so every admin design (site_settings.THEMES) recolours the whole site and the motion places."""
    for hexv, var in ((NAVY, "var(--b)"), (GLOW, "var(--a)"), (BG, "var(--bg)"), ("#F7F8FB", "var(--bg)"), ("#0E1838", "var(--ink)"), ("#69718C", "var(--mut)")):
        css = css.replace(hexv, var)
    return css


def _theme(st: dict) -> str:
    _, b, a, bg, ink = SS.THEMES[st.get("theme", "loop")]
    return f":root{{--b:{b};--a:{a};--bg:{bg};--ink:{ink};--mut:#6B6880}}"


def gfx(req: Request, slot: str, alt: str = "") -> str: return ""  # graphic slots come from the owner-approved motion system (vibeloop3 motionAssets)


def site(req: Request) -> dict:
    return getattr(req.state, "site", None) or SS._merge(None)


def page(req: Request, title: str, desc: str, body: str, path: str = "/", index: bool = True, ld: list | None = None, og_image: str | None = None, status: int = 200) -> HTMLResponse:
    c = cfg(req); url = c["base"] + path; idx = c["index"] and index
    img = og_image or (c["base"] + "/og.png")
    org = {"@context": "https://schema.org", "@type": "Organization", "@id": c["base"] + "/#dendo", "name": "Dendo", "brand": "VibeLoop", "url": c["base"] + "/",
           "logo": c["base"] + "/og.png", "address": {"@type": "PostalAddress", "addressLocality": "Dharmapuri", "addressRegion": "Tamil Nadu", "addressCountry": "IN"}}
    st = site(req)
    head = f"""<!doctype html><html lang="en-IN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{E(title)}</title><meta name="description" content="{E(desc[:300])}">
<link rel="canonical" href="{E(url)}"><meta name="robots" content="{'index,follow,max-image-preview:large' if idx else 'noindex,nofollow'}">
<meta name="theme-color" content="{NAVY}"><link rel="manifest" href="{E(c['base'])}/manifest.webmanifest"><link rel="icon" href="{E(c['base'])}/og.png">
<link rel="alternate" hreflang="en-IN" href="{E(url)}"><link rel="alternate" hreflang="x-default" href="{E(url)}">
<meta property="og:type" content="website"><meta property="og:site_name" content="VibeLoop"><meta property="og:title" content="{E(title)}">
<meta property="og:description" content="{E(desc[:300])}"><meta property="og:url" content="{E(url)}"><meta property="og:image" content="{E(img)}"><meta property="og:locale" content="en_IN">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{E(title)}"><meta name="twitter:description" content="{E(desc[:200])}"><meta name="twitter:image" content="{E(img)}">
<style>{_theme(st)}{CSS_T}</style>{_ld(org)}{''.join(_ld(x) for x in (ld or []))}</head><body class="pg-{E((path.strip('/').split('/')[0] or 'home').lstrip('@') if not path.startswith('/@') else 'profile')}">"""
    st = site(req); on = st["sections"]; b = E(c["base"]); bare = not st["enabled"]
    here = path.split("?")[0]
    RAIL = [("", "/", "⌂", "Home"), ("explore", "/explore", "◎", "Explore"), ("local", "/local", "⌖", "Local"), ("creators", "/creators", "☺", "Creators"),
            None, ("glow", "/glow", "✦", "Glow"), ("hush", "/hush", "◐", "Hush"), None, ("help", "/help", "?", "Help"), ("safety", "/safety", "⛨", "Safety"), ("about", "/about", "i", "About")]
    items = [] if bare else [r for r in RAIL if r is None or not r[0] or on[r[0]]]
    rail = "".join('<hr>' if r is None else f'<a href="{b}{r[1]}"{" aria-current=page class=on" if here == r[1] else ""}><span aria-hidden="true">{r[2]}</span>{r[3]}</a>' for r in items)
    chipbar = "".join(f'<a href="{b}{r[1]}"{" class=on" if here == r[1] else ""}>{r[3]}</a>' for r in items if r)
    srch = (f'<form action="{b}/search" role="search" class="q"><input name="q" type="search" placeholder="Search" aria-label="Search VibeLoop"><button aria-label="Search">⌕</button></form>'
            if on["search"] and not bare else "")
    app_btn = f'<a class="btn pri get" href="{E(c["play"])}" rel="noopener">Get the app</a>' if c["play"] and not bare else ""
    nav = f"""<a class="skip" href="#main">Skip to content</a><header class="top"><a class="brand" href="{b}/" aria-label="VibeLoop home">vibe<b>loop</b></a>{srch}{app_btn}</header>
{f'<nav class="chipbar" aria-label="Main">{chipbar}</nav>' if chipbar else ''}<div class="shell{' norail' if not rail else ''}">{f'<nav class="rail" aria-label="Main">{rail}</nav>' if rail else ''}<main id="main">"""
    fl = [("about", "/about", "About"), ("blog", "/blog", "Blog"), ("help", "/help", "Help"), ("legal", "/legal/privacy", "Privacy"), ("legal", "/legal/terms", "Terms")]
    keep = (lambda k: k == "legal" and st["keepLegal"]) if bare else (lambda k: on[k])
    foot_links = " · ".join(f'<a href="{b}{u}">{l}</a>' for k, u, l in fl if keep(k))
    foot = f"""</main></div><footer><div><b>VibeLoop</b>{' · ' + foot_links if foot_links else ''}</div><p class="credit">{E(CREDIT)}{gfx(req, "footerBadge")}</p></footer></body></html>"""
    hdr = {"Cache-Control": "public, max-age=300, stale-while-revalidate=3600", "Content-Language": "en-IN"}
    if not idx: hdr["X-Robots-Tag"] = "noindex, nofollow"
    if status >= 500: hdr.update({"Cache-Control": "no-store", "Retry-After": "600"})
    return HTMLResponse(head + nav + body + foot, status_code=status, headers=hdr)


CSS = f"""*{{box-sizing:border-box}}body{{margin:0;font:16px/1.6 system-ui,-apple-system,"Segoe UI",Roboto,"Noto Sans",sans-serif;color:#0E1838;background:{BG}}}
a{{color:{NAVY}}}main{{max-width:1040px;margin:0 auto;padding:16px}}.top{{display:flex;flex-wrap:wrap;gap:12px;align-items:center;justify-content:space-between;
padding:12px 16px;background:#fff;position:sticky;top:0;z-index:2;box-shadow:0 2px 12px rgba(14,24,56,.06)}}.brand{{font-weight:800;font-size:22px;text-decoration:none;color:{NAVY}}}
.brand b{{color:{GLOW}}}nav{{display:flex;gap:14px;flex-wrap:wrap}}nav a{{text-decoration:none;font-weight:600}}form input{{padding:10px 14px;border-radius:999px;border:1px solid #E2E6F0;min-width:220px;font:inherit}}
.hero{{background:linear-gradient(135deg,{NAVY},#0F1D57);color:#fff;border-radius:24px;padding:40px 24px;margin:12px 0 20px}}.hero h1{{font-size:clamp(30px,6vw,52px);line-height:1.1;margin:0 0 12px}}
.hero p{{font-size:clamp(16px,2.4vw,20px);max-width:680px;opacity:.9}}.cta{{display:inline-block;margin-top:14px;background:#fff;color:{NAVY};padding:12px 22px;border-radius:999px;font-weight:700;text-decoration:none}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:14px}}.card{{background:#fff;border-radius:20px;padding:18px;box-shadow:0 6px 20px rgba(14,24,56,.06)}}
.card h2,.card h3{{margin:.2em 0}}.pill{{display:inline-block;padding:2px 10px;border-radius:999px;font-size:12px;font-weight:700;color:#fff}}.glow{{background:{GLOW}}}.hush{{background:{TEAL}}}
.muted{{color:#69718C}}footer{{text-align:center;padding:28px 16px;color:#69718C;font-size:14px}}.credit{{margin-top:6px}}details{{background:#fff;border-radius:14px;padding:12px 16px;margin:8px 0}}
summary{{font-weight:700;cursor:pointer}}.av{{width:72px;height:72px;border-radius:50%;display:flex;align-items:center;justify-content:center;color:#fff;font-size:30px;font-weight:800;object-fit:cover}}
.post img{{width:100%;height:auto;border-radius:14px}}.skip{{position:absolute;left:-999px}}.skip:focus{{left:8px;top:8px;z-index:9;background:#fff;padding:8px}}
:focus-visible{{outline:3px solid {GLOW};outline-offset:2px}}.empty{{text-align:center;padding:48px 20px;margin:24px auto;max-width:560px}}
.drop{{max-width:720px;margin:8px auto}}.by{{display:flex;gap:12px;align-items:center}}.by .av{{width:48px;height:48px;font-size:20px}}.by a{{text-decoration:none}}
.player{{width:100%;max-height:78vh;background:#000;border-radius:16px;display:block;margin:12px 0}}.cap{{font-size:clamp(18px,2.6vw,22px);font-weight:600;margin:.4em 0}}
.tags a{{margin-right:8px;text-decoration:none;color:{GLOW};font-weight:600}}.acts{{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0}}
.btn{{display:inline-flex;align-items:center;gap:6px;padding:9px 16px;border-radius:999px;border:1px solid #E2E6F0;background:#fff;color:{NAVY};font-weight:700;text-decoration:none;font-size:15px}}
.btn.pri{{background:{NAVY};color:#fff;border-color:{NAVY}}}.copy{{width:100%;padding:10px 14px;border-radius:12px;border:1px solid #E2E6F0;font:inherit;color:#0E1838;background:{BG}}}
.small{{font-size:14px}}.gfx{{display:block;max-width:100%;height:auto;border-radius:14px;margin:0 auto 14px}}.credit .gfx{{display:inline-block;height:22px;margin:0 0 0 6px;vertical-align:middle;border-radius:4px}}.hero .gfx{{float:right;max-width:38%;margin:0 0 10px 16px}}.empty .gfx{{max-width:220px}}form.big{{margin:0 0 14px}}form.big input{{width:100%;font-size:18px;padding:14px 18px}}.prof{{padding:0;overflow:hidden}}.prof>*:not(.cover){{margin-left:18px;margin-right:18px}}.prof .by{{margin-top:-36px}}.prof .copy{{width:calc(100% - 36px)}}.prof>.acts,.prof>p:last-child{{margin-bottom:18px}}.prof .av{{border:4px solid #fff;width:84px;height:84px}}.cover{{height:160px;background:center/cover no-repeat;background-color:{NAVY}}}.cover.plain{{background:linear-gradient(135deg,{NAVY},{GLOW})}}.prof .by h1{{font-size:24px;margin-top:40px!important}}.hero.slim{{padding:28px 22px}}.shelf h2 a{{text-decoration:none;color:#0E1838}}
.row-scroll{{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(220px,260px);gap:14px;align-items:start;overflow-x:auto;padding-bottom:8px;scroll-snap-type:x mandatory}}
.row-scroll>*{{scroll-snap-align:start}}.tile{{text-decoration:none;color:#0E1838}}.tile p{{margin:.4em 0}}.vid{{display:flex;align-items:center;justify-content:center;height:140px;border-radius:14px;background:#0E1838;color:#fff;font-size:30px}}
.chips{{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 16px}}.chip{{padding:6px 14px;border-radius:999px;background:#fff;border:1px solid #E2E6F0;text-decoration:none;font-weight:600}}.chip.on{{background:{NAVY};color:#fff}}.stats{{display:flex;gap:18px;flex-wrap:wrap;color:#69718C;font-size:15px}}.rel{{max-width:720px;margin:20px auto}}.rel .card{{text-decoration:none;color:#0E1838}}.rel .card p{{margin:.3em 0}}@media (max-width:640px){{.top{{position:static}}form input{{min-width:0;width:100%}}form{{width:100%}}.hero{{padding:28px 18px}}}}
@media (prefers-reduced-motion:no-preference){{.card{{transition:transform .2s}}.card:hover{{transform:translateY(-2px)}}}}
body{{background:#F7F8FB}}h1,h2{{font-weight:850;letter-spacing:-.02em}}.hero{{background:radial-gradient(120% 140% at 0% 0%,{NAVY} 0%,#0D0B1A 62%)!important;border-radius:28px}}
.hero h1{{font-size:clamp(34px,6vw,60px)}}.btn.pri,.chip.on{{box-shadow:0 8px 22px -10px {NAVY}}}.brand{{letter-spacing:-.02em}}
.rules{{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px;margin:8px 0 24px}}.rules .card h2{{display:flex;gap:10px;align-items:center;font-size:20px}}
.rules ul{{margin:0;padding:0;list-style:none}}.rules li{{display:grid;grid-template-columns:26px 1fr;gap:8px;padding:9px 0;border-top:1px solid #EEECF6}}.rules li:first-child{{border-top:0}}
.do li:before{{content:'✓';color:#0E8C5A;font-weight:900}}.dont li:before{{content:'✕';color:#C0352B;font-weight:900}}.do{{border-top:5px solid #0E8C5A}}.dont{{border-top:5px solid #C0352B}}
.sizes{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:8px 0 24px}}.sizes .card{{text-align:center}}.frame{{margin:0 auto 10px;border:3px solid {NAVY};border-radius:8px;background:linear-gradient(135deg,{BG},#fff)}}.top{{position:sticky;top:0;z-index:5;display:flex;flex-wrap:nowrap;gap:16px;align-items:center;justify-content:space-between;padding:10px 20px;background:#fff;box-shadow:0 1px 0 #E6E9F2}}
.q{{flex:1;max-width:640px;display:flex;margin:0 auto}}.q input{{flex:1;min-width:0;border-radius:999px 0 0 999px;border:1px solid #D9DDEA;padding:10px 18px;font:inherit;background:#fff}}
.q button{{border:1px solid #D9DDEA;border-left:0;border-radius:0 999px 999px 0;background:#F1F3F9;padding:0 20px;font-size:18px;cursor:pointer;color:{NAVY}}}.get{{white-space:nowrap}}
.shell{{display:grid;grid-template-columns:220px minmax(0,1fr);max-width:1720px;margin:0 auto}}.shell.norail{{grid-template-columns:minmax(0,1fr)}}main{{max-width:none;margin:0;padding:20px 24px;min-width:0}}
.rail{{position:sticky;top:61px;align-self:start;height:calc(100vh - 61px);overflow:auto;padding:12px 10px;display:flex;flex-direction:column;gap:2px;flex-wrap:nowrap}}
.rail a{{display:flex;gap:16px;align-items:center;padding:10px 14px;border-radius:12px;color:#0E1838;font-weight:600}}.rail a span{{width:22px;text-align:center;color:{NAVY};font-size:18px}}
.rail a:hover{{background:#EEF0F7}}.rail a.on{{background:#E8EAF6;color:{NAVY}}}.rail hr{{border:0;border-top:1px solid #E6E9F2;margin:10px 6px;width:auto}}.chipbar{{display:none}}
.vgrid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:28px 18px}}
.tile{{display:block;text-decoration:none;color:#0E1838;background:none;box-shadow:none;padding:0;border-radius:0}}.th{{position:relative;aspect-ratio:16/9;border-radius:14px;overflow:hidden;background:#0E1838}}
.th img,.th video{{width:100%;height:100%;object-fit:cover;display:block;pointer-events:none}}.th.txt{{display:flex;align-items:center;justify-content:center;padding:18px;color:#fff;font-weight:700;font-size:18px;line-height:1.35;text-align:center}}
.badge{{position:absolute;right:8px;bottom:8px;background:rgba(0,0,0,.75);color:#fff;font-size:12px;font-weight:700;padding:2px 8px;border-radius:6px}}
.tile .meta{{display:flex;gap:12px;margin-top:12px}}.tile .meta .av{{width:36px;height:36px;font-size:15px;flex:none}}.tile .meta>div{{display:flex;flex-direction:column;min-width:0}}
.tile .t{{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;font-size:16px;line-height:1.35;margin-bottom:4px}}.tile:hover .t{{color:{NAVY}}}
.tile.compact{{display:grid;grid-template-columns:168px minmax(0,1fr);gap:10px;margin-bottom:10px}}.tile.compact .th{{border-radius:10px}}.tile.compact .meta{{margin:0}}.tile.compact .t{{font-size:14px}}.tile.compact .th.txt{{font-size:11px;padding:8px}}
.chips.sticky{{position:sticky;top:61px;z-index:3;background:#F7F8FB;padding:8px 0;margin:-8px 0 12px;flex-wrap:nowrap;overflow-x:auto}}.chip{{white-space:nowrap}}
.watch{{display:grid;grid-template-columns:minmax(0,1fr) 402px;gap:24px;max-width:1700px}}.watch.solo{{grid-template-columns:minmax(0,1fr);max-width:1100px}}
.stage{{aspect-ratio:16/9;background:#000;border-radius:14px;overflow:hidden;display:flex;align-items:center;justify-content:center}}.stage video,.stage img{{width:100%;height:100%;object-fit:contain;display:block;border-radius:0;margin:0;max-height:none}}
.stage.txt .th{{width:100%;height:100%;border-radius:0;font-size:clamp(20px,3vw,34px)}}.stage.off{{color:#fff}}.wt{{font-size:clamp(19px,2.2vw,22px);line-height:1.3;margin:14px 0 10px}}
.chan{{display:flex;align-items:center;gap:12px;flex-wrap:wrap}}.chan a{{text-decoration:none;color:#0E1838}}.chan .av{{width:44px;height:44px;font-size:18px}}.chan .btn{{margin-left:auto}}.btn.ghost{{opacity:.7;cursor:default}}
.descbox{{background:#EEF0F7;border-radius:14px;padding:12px 16px;margin:14px 0}}.descbox p{{margin:.4em 0}}.upnext h2{{font-size:16px;margin:0 0 12px}}.main-col .acts{{margin:14px 0 6px}}
@media (max-width:1100px){{.watch{{grid-template-columns:minmax(0,1fr)}}.tile.compact{{grid-template-columns:minmax(140px,40%) minmax(0,1fr)}}}}
@media (max-width:860px){{.shell{{grid-template-columns:minmax(0,1fr)}}.rail{{display:none}}.chipbar{{display:flex;flex-wrap:nowrap;gap:8px;overflow-x:auto;padding:8px 12px;background:#fff;border-bottom:1px solid #E6E9F2;position:sticky;top:57px;z-index:4}}
.chipbar a{{white-space:nowrap;padding:6px 14px;border-radius:999px;background:#F1F3F9;text-decoration:none;font-weight:600;font-size:14px}}.chipbar a.on{{background:{NAVY};color:#fff}}
main{{padding:12px}}.top{{padding:8px 12px;gap:10px}}.q button{{padding:0 14px}}.get{{padding:8px 12px;font-size:14px}}.vgrid{{grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:22px 14px}}.chips.sticky{{top:105px}}}}
@media (max-width:520px){{.brand{{font-size:19px}}.get{{display:none}}.vgrid{{grid-template-columns:minmax(0,1fr)}}main{{padding:10px 0}}main>*:not(.vgrid):not(.watch){{margin-left:12px;margin-right:12px}}.vgrid .th{{border-radius:0}}.vgrid .meta{{padding:0 12px}}
.main-col>*:not(.stage){{margin-left:12px;margin-right:12px}}.stage{{border-radius:0}}.upnext{{padding:0 12px}}.main-col .copy{{width:calc(100% - 24px)}}}}"""
# "Loop" look shared with the landing site (landing/src/styles/tokens.css + global.css): glass header, night hero with
# violet/mint glow and dot grid, prism buttons, lime highlight. Hover/focus transitions only; entrance animations come from
# the owner-approved motion plan (vibeloop3/vibeloop5 web keys), not from here.
CSS += """body{background:var(--bg);color:var(--ink);font-family:ui-sans-serif,-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Noto Sans",sans-serif}
.top{background:color-mix(in srgb,var(--bg) 82%,transparent);backdrop-filter:saturate(1.6) blur(14px);-webkit-backdrop-filter:saturate(1.6) blur(14px);box-shadow:none;border-bottom:1px solid #E3E0EF}
.brand{font-size:24px;font-weight:850;color:var(--ink)}.brand b{color:var(--b)}
.q input{border-color:#E3E0EF;background:#fff;transition:border-color .2s,box-shadow .2s}.q input:focus{outline:none;border-color:var(--b);box-shadow:0 0 0 4px color-mix(in srgb,var(--b) 18%,transparent)}
.q button{background:#EFEDF8;border-color:#E3E0EF}
.btn{border-radius:999px;min-height:44px;padding:0 20px;transition:transform .15s,box-shadow .2s,background .2s}.btn:active{transform:translateY(1px) scale(.99)}
.btn.pri,.get{color:#fff;border:0;background:linear-gradient(125deg,#3D30E0 0%,var(--b) 50%,#7C6CFF 100%);box-shadow:0 10px 30px -10px rgb(91 76 245/.75),inset 0 -2px 0 rgb(0 0 0/.15)}
.btn.pri:hover,.get:hover{box-shadow:0 14px 36px -10px rgb(91 76 245/.9),0 0 0 3px rgb(212 255 63/.35)}
.rail a{transition:background .2s,color .2s}.rail a.on{background:#ECEBFE;color:var(--b)}
.chip{background:#fff;border-color:#E3E0EF;transition:background .2s,color .2s,border-color .2s}.chip:hover{border-color:var(--b)}.chip.on{background:var(--ink);border-color:var(--ink);color:#fff;box-shadow:none}
.card{border:1px solid #E3E0EF;box-shadow:0 1px 2px rgb(13 11 26/.04)}
.th{border-radius:18px;transition:box-shadow .25s,transform .25s}.tile:hover .th{box-shadow:0 18px 40px -18px rgb(91 76 245/.55);transform:translateY(-2px)}
.badge{background:rgb(11 10 20/.78);backdrop-filter:blur(6px);border-radius:999px;padding:3px 10px}
.hero,.night{position:relative;overflow:hidden;isolation:isolate;background:#0B0A14!important;color:#F4F2FF;border-radius:28px}
.hero:before,.night:before{content:"";position:absolute;inset:-30% -10% auto 30%;height:140%;background:radial-gradient(closest-side,rgb(91 76 245/.6),transparent 70%),radial-gradient(closest-side at 70% 65%,rgb(43 217 168/.28),transparent 70%);filter:blur(10px);z-index:-1}
.hero:after,.night:after{content:"";position:absolute;inset:0;background-image:radial-gradient(rgb(255 255 255/.07) 1px,transparent 1px);background-size:22px 22px;-webkit-mask-image:linear-gradient(#000,transparent 85%);mask-image:linear-gradient(#000,transparent 85%);z-index:-1}
.hero p,.night p{color:#CDC9E6}.lime{color:#D4FF3F}.eyebrow{display:inline-flex;gap:8px;align-items:center;padding:6px 12px;border-radius:999px;background:rgb(255 255 255/.08);border:1px solid rgb(255 255 255/.16);font-size:13px;font-weight:600;color:#F4F2FF}
.night{padding:clamp(28px,4vw,56px);margin:0 0 24px}.night h1{font-size:clamp(34px,5vw,64px);line-height:1.04;letter-spacing:-.045em;font-weight:850;margin:16px 0 10px}
.night .row2{display:flex;gap:12px;flex-wrap:wrap;margin-top:18px}.btn.ghostn{background:rgb(255 255 255/.06);color:#fff;border:1px solid rgb(255 255 255/.22)}.btn.ghostn:hover{background:rgb(255 255 255/.12)}
.stage{border-radius:20px;box-shadow:0 30px 80px -40px rgb(91 76 245/.6)}.descbox{background:#EFEDF8;border-radius:18px}
footer{border-top:1px solid #E3E0EF;margin-top:32px}
@media (max-width:520px){.night{border-radius:0;margin:0 0 16px}}
.shorts{margin:28px 0}.shorts h2{display:flex;align-items:center;gap:10px;font-size:22px}.lime-dot{width:12px;height:12px;border-radius:50%;background:#D4FF3F;box-shadow:0 0 0 4px rgb(212 255 63/.25)}
.srow{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(160px,200px);gap:14px;overflow-x:auto;padding-bottom:8px;scroll-snap-type:x mandatory}.srow.wrapg{grid-auto-flow:row;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));overflow:visible}
.short{display:block;text-decoration:none;color:var(--ink);scroll-snap-align:start}.sth{position:relative;aspect-ratio:9/16;border-radius:18px;overflow:hidden;background:#0B0A14}.sth video{width:100%;height:100%;object-fit:cover;pointer-events:none}
.short .t{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;margin:8px 0 2px;font-size:15px}.short:hover .sth{box-shadow:0 18px 40px -18px rgb(91 76 245/.55)}
.chead{margin:0 0 18px}.chead .cover{height:clamp(110px,18vw,210px);border-radius:22px}.cbar{display:flex;gap:20px;align-items:center;flex-wrap:wrap;margin:18px 4px 6px}
.cbar .av{width:clamp(72px,10vw,128px);height:clamp(72px,10vw,128px);font-size:clamp(28px,4vw,48px);flex:none}.cmeta{flex:1;min-width:220px}.cmeta h1{margin:0;font-size:clamp(24px,3vw,36px)}.cmeta p{margin:4px 0}.cbio{color:var(--ink);max-width:640px}
.ctabs{display:flex;flex-wrap:nowrap;gap:4px;border-bottom:1px solid #E3E0EF;overflow-x:auto;margin-top:12px}.ctab{padding:12px 16px;font-weight:700;text-decoration:none;color:#5D5A72;border-bottom:3px solid transparent;white-space:nowrap}
.ctab.on{color:var(--ink);border-bottom-color:var(--b)}.ctab:hover{color:var(--ink)}.about{display:grid;grid-template-columns:minmax(0,2fr) minmax(0,1fr);gap:16px}
@media (max-width:860px){.about{grid-template-columns:minmax(0,1fr)}}@media (max-width:520px){.chead .cover{border-radius:0}.cbar,.ctabs{margin-left:12px;margin-right:12px}}
@media (prefers-reduced-motion:no-preference){.hero:before,.night:before{animation:vlDrift 18s ease-in-out infinite alternate}
main>*{animation:vlRise .45s cubic-bezier(.2,.8,.2,1) both}.vgrid .tile{animation:vlRise .5s cubic-bezier(.2,.8,.2,1) both}
.vgrid .tile:nth-child(2){animation-delay:.04s}.vgrid .tile:nth-child(3){animation-delay:.08s}.vgrid .tile:nth-child(4){animation-delay:.12s}.vgrid .tile:nth-child(n+5){animation-delay:.16s}
.night .lime{display:inline-block;animation:vlRise .6s .15s cubic-bezier(.2,.8,.2,1) both}
@keyframes vlDrift{from{transform:translate3d(-3%,-2%,0) rotate(0)}to{transform:translate3d(3%,2%,0) rotate(8deg)}}
@keyframes vlRise{from{opacity:0;transform:translateY(14px) scale(.985)}to{opacity:1;transform:none}}}"""

CSS_T = _tv(CSS)


def _visible_user(u: M.User | None) -> bool:
    if not u or u.suspended or not u.verified: return False
    p = u.profile or {}
    return not (p.get("social_private") or p.get("hidden") or p.get("teen"))


def indexable_user(u: M.User | None) -> bool:
    return _visible_user(u) and bool(((u.social or {}).get("privacy") or {}).get("searchEngines"))


def _post_ok(p: M.Post | None) -> bool: return bool(p and not p.hidden and p.publish_at is None and p.audience == "public")


def _avatar(c: dict, u: M.User) -> str:
    if u.avatar_social: return f'<img class="av" src="{E(_m(u.avatar_social))}" alt="{E(u.name)}" width="72" height="72" loading="lazy">'
    return f'<div class="av" style="background:hsl({int(u.hue or 260)},60%,45%)" aria-hidden="true">{E((u.name or "?")[:1].upper())}</div>'


# ---------------------------------------------------------------- pages
def _home_band(req: Request) -> str:
    c = cfg(req); b = E(c["base"]); on = site(req)["sections"]
    get = f'<a class="btn pri" href="{E(c["play"])}" rel="noopener">Get the app</a>' if c["play"] else ""
    exp = f'<a class="btn ghostn" href="{b}/explore">Explore topics</a>' if on["explore"] else ""
    return (f'<section class="night"><span class="eyebrow">✦ Glow on the web · no app needed</span><h1>Watch the loop.<br><span class="lime">Right here.</span></h1>'
            f'<p>Public Drops and videos from VibeLoop creators across India. Watch free in your browser; react, comment and chat in the app.</p>'
            f'<div class="row2">{get}{exp}</div></section>')


@router.get("", response_class=HTMLResponse)
@router.get("/", response_class=HTMLResponse)
def home(req: Request, topic: str = Query("", max_length=30), db: Session = Depends(get_db)):
    if (r := marketing("/")): return r
    if site(req)["sections"]["explore"]:   # video-first home: real public Drops only, switched by Mission Control → Website → Explore
        bb = E(cfg(req)["base"]); allp = _public_drops(db, 300)
        topics = sorted({p.interest for p, _ in allp if p.interest})
        rows = [(p, u) for p, u in allp if not topic or p.interest == topic]
        chips = "".join(f'<a class="chip{" on" if (t == topic or (not t and not topic)) else ""}" href="{bb}/{("?topic=" + E(t)) if t else ""}">{E(t or "All")}</a>' for t in ["", *topics])
        dur = _durations(db, [p for p, _ in rows])
        shorts = [(p, u) for p, u in rows if _is_short(p, dur)] if site(req)["sections"]["shorts"] else []
        main_rows = [(p, u) for p, u in rows if (p, u) not in shorts]
        grid = "".join(_card(req, p, u, dur=dur.get(p.id)) for p, u in main_rows[:48]) or "<p class='muted'>No public Drops yet.</p>"
        shelf = (f"<section class='shorts' aria-label='Flicks'><h2><span class='lime-dot'></span>Flicks</h2><div class='srow'>" + "".join(_short_tile(req, p, u) for p, u in shorts[:12]) + "</div></section>") if shorts else ""
        half = 6  # shelf sits after the first two rows, like a break in the grid
        g1 = "".join(_card(req, p, u, dur=dur.get(p.id)) for p, u in main_rows[:half]); g2 = "".join(_card(req, p, u, dur=dur.get(p.id)) for p, u in main_rows[half:48])
        body = f"{_home_band(req)}<nav class='chips sticky' aria-label='Topics'>{chips}</nav>" + (f"<div class='vgrid'>{g1}</div>{shelf}<div class='vgrid'>{g2}</div>" if shelf else f"<div class='vgrid'>{grid}</div>")
        return page(req, "VibeLoop: watch public Drops from Indian creators", DESC, body, "/", index=not topic)
    c = cfg(req)
    cards = "".join(f'<article class="card"><span class="pill {m}">{E(m.title())}</span><h3>{E(n)}</h3><p>{E(d)}</p></article>' for n, m, d in FEATURES)
    faq = "".join(f"<details><summary>{E(q)}</summary><p>{E(a)}</p></details>" for q, a in FAQ)
    get = f'<a class="cta" href="{E(c["play"])}" rel="noopener">Get it on Google Play</a>' if c["play"] else '<span class="cta">Android app: coming soon</span>'
    body = f"""<section class="hero"><h1>Share your world. Talk in private.</h1><p>{E(DESC)}</p>{get}</section>
<h2>Everything in one app</h2><div class="grid">{cards}</div><h2 id="faq">Questions</h2>{faq}
<p class="muted">Last updated {datetime.now(timezone.utc).strftime('%d %B %Y')}.</p>"""
    ld = [{"@context": "https://schema.org", "@type": "WebSite", "name": "VibeLoop", "url": c["base"] + "/", "inLanguage": "en-IN",
           "publisher": {"@id": c["base"] + "/#dendo"},
           "potentialAction": {"@type": "SearchAction", "target": c["base"] + "/search?q={search_term_string}", "query-input": "required name=search_term_string"}},
          {"@context": "https://schema.org", "@type": "SoftwareApplication", "name": "VibeLoop", "operatingSystem": "Android", "applicationCategory": "SocialNetworkingApplication",
           "offers": {"@type": "Offer", "price": "0", "priceCurrency": "INR"}, "description": DESC, "publisher": {"@id": c["base"] + "/#dendo"}, **({"downloadUrl": c["play"]} if c["play"] else {})},
          {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in FAQ]}]
    return page(req, "VibeLoop: share your world with Glow, talk in private with Hush", DESC, body, "/", ld=ld)


def _module_page(req: Request, mod: str, title: str, lead: str):
    items = "".join(f'<article class="card"><h3>{E(n)}</h3><p>{E(d)}</p></article>' for n, m, d in FEATURES if m == mod)
    body = f'<section class="hero">{gfx(req, mod + "Art")}<h1>{E(title)}</h1><p>{E(lead)}</p></section><div class="grid">{items}</div>'
    return page(req, f"{title} · VibeLoop", lead, body, f"/{mod}")


@router.get("/glow", response_class=HTMLResponse)
def glow(req: Request):
    if (r := marketing("/glow")): return r
    return _module_page(req, "glow", "Glow", "Share Drops, Flicks and Blinks with your followers, discover creators, and choose how your feed works with Feed Dial.")


@router.get("/hush", response_class=HTMLResponse)
def hush(req: Request):
    if (r := marketing("/hush")): return r
    return _module_page(req, "hush", "Hush", "Private chats, groups, Moods and calls with your friends: calm by default; any ads appear only if VibeLoop switches them on, and never inside your chats or calls. You control who can reach you.")


@router.get("/features", response_class=HTMLResponse)
def features(req: Request):
    if (r := marketing("/features")): return r
    rows = "".join(f'<article class="card"><span class="pill {m}">{E(m.title())}</span><h2>{E(n)}</h2><p>{E(d)}</p></article>' for n, m, d in FEATURES)
    ld = [{"@context": "https://schema.org", "@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "description": d} for i, (n, _, d) in enumerate(FEATURES)]}]
    return page(req, "VibeLoop features: Glow, Hush, Blinks, Flicks, Moods, Orbit Map, Loop Diary", "Every VibeLoop feature in one place.", f"<h1>Features</h1><div class='grid'>{rows}</div>", "/features", ld=ld)


@router.get("/safety", response_class=HTMLResponse)
def safety(req: Request):
    if (r := marketing("/safety")): return r
    pts = ["Block, restrict, mute and report anyone, from any profile, post or chat.", "Teen accounts get private defaults and never see personalised ads.",
           "Never any ads inside your chats, calls or the Vault.", "Location is optional, approximate by default, and Orbit Map sharing always ends by itself.",
           "Grievance officer and Speak Up help desk with tracked response times (IT Rules 2021).", "Two-step sign-in, device sessions you can sign out remotely, and login alerts."]
    body = "<h1>Safety and privacy</h1><div class='grid'>" + "".join(f"<article class='card'><p>{E(p)}</p></article>" for p in pts) + "</div>"
    return page(req, "Safety and privacy on VibeLoop", "How VibeLoop keeps you safe: blocking, teen protections, no ads in private chats, optional approximate location.", body, "/safety")


@router.get("/delete-account", response_class=HTMLResponse)
def delete_account(req: Request, db: Session = Depends(get_db)):
    """Public account-deletion page (Google Play requirement: a web link where people can ask for their account and
    data to be deleted, without installing the app). Says what is deleted, what is kept and for how long."""
    from .routes_trust import ua
    try: grace = int(ua(db, "privacy.deletionGraceDays"))
    except Exception: grace = 30
    app = os.environ.get("APP_WEB_URL", "").rstrip("/")
    web = f'<li>On the web: open <a href="{E(app)}/">the VibeLoop web app</a>, sign in, then do the same steps.</li>' if app else ""
    body = f"""<h1>Delete your VibeLoop account</h1>
<div class="card"><h2>How to delete it</h2><ol>
<li>In the app: open <b>Settings → Account &amp; security → Delete account</b> (in Hush: <b>Me → Sanctum → Delete account</b>).</li>
{web}
<li>Type your @ID to confirm. You are signed out on every device.</li>
<li>Can't sign in? Use <b>Recover your account</b> on the sign-in screen, or email the grievance officer listed in our <a href="{E(cfg(req)['base'])}/legal/privacy">Privacy Policy</a>, and ask for deletion. We confirm it is your account before acting.</li></ol></div>
<div class="card"><h2>When it happens</h2><p>Your account is erased <b>{grace} days</b> after you ask. Signing back in during those {grace} days cancels the deletion.</p></div>
<div class="card"><h2>What is deleted</h2><ul><li>Your profile, @ID, bios, photos, videos, Drops, Blinks, Flicks, comments, reactions, saved items, follows and friends.</li>
<li>Devices, sessions, push tokens, settings, location history and every add-on record that belongs to you.</li></ul></div>
<div class="card"><h2>What is kept, and why</h2><ul><li>Payment, payout, tax (GST) and invoice records are kept as long as Indian tax and accounting law requires, linked to an anonymised record, not your name.</li>
<li>Messages you sent stay in the other people's chats (as in any messenger) and show "Deleted account".</li>
<li>Reports and safety actions may be kept where the law requires (for example IT Rules 2021), without your profile.</li></ul></div>"""
    return page(req, "Delete your VibeLoop account", f"How to delete your VibeLoop account and data: in the app or on request. Erased after {grace} days.", body, "/delete-account")


@router.get("/about", response_class=HTMLResponse)
def about(req: Request):
    if (r := marketing("/about")): return r
    body = f"""<section class="hero"><h1>About VibeLoop</h1><p>{E(CREDIT)}.</p></section><div class="card"><p>{E(DESC)}</p>
<p>VibeLoop is built in India for people who want one app for public sharing and private conversation, with clear controls instead of hidden algorithms.</p></div>"""
    return page(req, "About VibeLoop · a product of Dendo, Dharmapuri", CREDIT, body, "/about")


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
    return page(req, f"{title} · VibeLoop", f"VibeLoop {title.lower()}.", f"<h1>{E(title)}</h1><div class='grid'>{items or '<p>Nothing here yet.</p>'}</div>", f"/{base}")


def _one(req: Request, db: Session, slug: str, kinds: tuple, base: str):
    p = db.get(M.Page, slug)
    if not p or not p.published or p.kind not in kinds: return not_found(req)
    c = cfg(req); faq = ""
    ld = [{"@context": "https://schema.org", "@type": "Article" if p.kind in ("blog", "news", "guide") else "WebPage", "headline": p.title, "description": p.summary,
           "dateModified": datetime.fromtimestamp(p.updated_at / 1000, timezone.utc).isoformat(), "datePublished": datetime.fromtimestamp(p.created_at / 1000, timezone.utc).isoformat(),
           "publisher": {"@id": c["base"] + "/#dendo"}, "inLanguage": "en-IN", **({"image": p.cover_url} if p.cover_url else {})}]
    if p.items_kind == "faq" and p.items:
        faq = "".join(f"<details open><summary>{E(i.get('q'))}</summary><p>{E(i.get('a'))}</p></details>" for i in p.items)
        ld.append({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": i.get("q"), "acceptedAnswer": {"@type": "Answer", "text": i.get("a")}} for i in p.items]})
    upd = datetime.fromtimestamp(p.updated_at / 1000, timezone.utc).strftime("%d %B %Y")
    body = f'<article class="card"><h1>{E(p.title)}</h1><p class="muted">{E(p.summary)} · Updated {upd}</p>{_md(p.body)}{faq}</article>'
    return page(req, f"{p.title} · VibeLoop", p.summary or p.title, body, f"/{base}/{slug}", ld=ld, og_image=p.cover_url)


@router.get("/help", response_class=HTMLResponse)
def help_list(req: Request, db: Session = Depends(get_db)):
    r = _list(req, db, ("faq", "guide"), "help", "Help centre")
    if not site(req)["show"]["helpRules"]: return r
    body = r.body.decode().replace("<h1>Help centre</h1>", "<h1>Help centre</h1>" + HELP_RULES, 1)
    return HTMLResponse(body, status_code=r.status_code, headers={k: v for k, v in r.headers.items() if k.lower() != "content-length"})


# Built-in "Do and don't" guide for posting (Mission Control → Website → show.helpRules, off by default). Only states what the
# app really does: crop presets 16:9 / 9:16 / 1:1 / 4:5 exist in the editor; uploads are photos ≤ 5 MB and videos ≤ 50 MB.
_DO = ["Post photos and videos you made, or that you have permission to use.", "Write a caption that says what the Drop really is, then add a few topic tags.",
       "Pick a thumbnail that shows what is actually in the video.", "Choose the right topic so your Drop lands on the right Explore shelf.",
       "Crop in the editor before posting: 16:9 for watch videos, 9:16 for Flicks, 1:1 or 4:5 for photos.", "Keep text on images short and large enough to read on a phone.",
       "Say clearly when a Drop is paid or sponsored (for example “Paid partnership”).", "Use Report on anything harmful. It is private and reviewed by people."]
_DONT = ["Don't use a thumbnail or caption that tricks people into tapping.", "Don't upload someone else's video, music or photos without the rights.",
         "Don't post phone numbers, addresses, Aadhaar or other private details — yours or anyone's.", "Don't hide ads: undisclosed paid promotion will be removed.",
         "Don't buy followers, reactions or views. Fake activity is removed and can cost your account.", "Don't share screenshots of Hush chats publicly without everyone's consent.",
         "Don't harass, threaten or target anyone, and never post private images of others.", "Don't post content that puts children at risk. It is reported to the authorities."]
_SIZES = [("16:9", "Watch videos", 160, 90), ("9:16", "Flicks", 72, 128), ("1:1", "Square photos", 110, 110), ("4:5", "Portrait photos", 96, 120)]
HELP_RULES = ("<section aria-label='Posting do and don\'t'><h2>Posting on VibeLoop: do and don't</h2><div class='rules'>"
              "<article class='card do'><h2>✓ Do</h2><ul>" + "".join(f"<li>{E(x)}</li>" for x in _DO) + "</ul></article>"
              "<article class='card dont'><h2>✕ Don't</h2><ul>" + "".join(f"<li>{E(x)}</li>" for x in _DONT) + "</ul></article></div>"
              "<h2>Sizes that look right</h2><div class='sizes'>" + "".join(
                  f"<div class='card'><div class='frame' style='width:{w}px;height:{h}px'></div><b>{r}</b><br><span class='muted small'>{E(l)}</span></div>" for r, l, w, h in _SIZES) +
              "</div><p class='muted small'>Photos up to 5 MB (JPEG, PNG, WebP, GIF). Videos up to 50 MB (MP4, MOV, WebM).</p></section>")


@router.get("/help/{slug}", response_class=HTMLResponse)
def help_one(slug: str, req: Request, db: Session = Depends(get_db)): return _one(req, db, slug, ("faq", "guide", "page"), "help")


@router.get("/blog", response_class=HTMLResponse)
def blog_list(req: Request, db: Session = Depends(get_db)): return _list(req, db, ("blog", "news"), "blog", "Blog")


@router.get("/blog/{slug}", response_class=HTMLResponse)
def blog_one(slug: str, req: Request, db: Session = Depends(get_db)): return _one(req, db, slug, ("blog", "news"), "blog")


@router.get("/legal/{slug}", response_class=HTMLResponse)
def legal(slug: str, req: Request, db: Session = Depends(get_db)): return _one(req, db, slug, ("page",), "legal")


@router.get("/@{handle}", response_class=HTMLResponse)
def profile(handle: str, req: Request, db: Session = Depends(get_db)):
    from .v2common import find_by_handle
    u = find_by_handle(db, handle)
    if not _visible_user(u): return not_found(req)
    c = cfg(req); idx = indexable_user(u)
    posts = db.scalars(select(M.Post).where(M.Post.author_id == u.id, M.Post.hidden == False, M.Post.publish_at.is_(None), M.Post.audience == "public")  # noqa: E712
                       .order_by(M.Post.at.desc()).limit(24)).all()
    followers = db.scalar(select(func.count()).select_from(M.Edge).where(M.Edge.kind == "follow", M.Edge.target == u.id)) or 0
    tab = req.query_params.get("tab", "home")
    if tab not in ("home", "videos", "shorts", "posts", "about"): tab = "home"
    dur = _durations(db, posts); st0 = site(req)
    shorts_on = st0["sections"]["shorts"]
    vids = [p for p in posts if p.media_kind == "video" and not (shorts_on and _is_short(p, dur))]
    shorts = [p for p in posts if shorts_on and _is_short(p, dur)]
    others = [p for p in posts if p.media_kind != "video"]
    pick = {"home": posts, "videos": vids, "shorts": shorts, "posts": others}.get(tab, [])
    grid = ("".join(_short_tile(req, p, u) for p in pick) if tab == "shorts" else "".join(_card(req, p, u, dur=dur.get(p.id)) for p in pick))
    n_drops = db.scalar(select(func.count()).select_from(M.Post).where(M.Post.author_id == u.id, M.Post.hidden == False, M.Post.publish_at.is_(None), M.Post.audience == "public")) or 0  # noqa: E712
    h = u.handle.lstrip("@")
    ld = [{"@context": "https://schema.org", "@type": "ProfilePage", "dateModified": datetime.now(timezone.utc).isoformat(),
           "mainEntity": {"@type": "Person", "name": u.name, "alternateName": u.handle, "description": (u.bio or "")[:300], "identifier": u.id,
                          "interactionStatistic": {"@type": "InteractionCounter", "interactionType": "https://schema.org/FollowAction", "userInteractionCount": followers},
                          **({"image": _m(u.avatar_social)} if u.avatar_social else {})}}]
    st = site(req); b = E(c["base"])
    # "✓" removed: users.verified only means the email was confirmed, not identity verification (spec §5: badge only if genuinely verified)
    cover = f'<div class="cover" style="background-image:url({E(_m(u.cover))})"></div>' if u.cover else '<div class="cover plain"></div>'
    hb = E(u.handle.lstrip("@"))
    tl = [("home", "Home"), ("videos", "Videos"), *([("shorts", "Flicks")] if shorts_on else []), ("posts", "Posts"), ("about", "About")]
    tabs = "".join(f'<a class="ctab{" on" if tab == k else ""}" href="{b}/@{hb}?tab={k}"{" aria-current=page" if tab == k else ""}>{l}</a>' for k, l in tl)
    joined = datetime.fromtimestamp((u.created_at or 0) / 1000, timezone.utc).strftime("%d %b %Y") if u.created_at else ""
    safe_links = [l for l in (u.links or []) if isinstance(l, str) and re.match(r"^https?://[^\s<>\"]{3,200}$", l)][:5]
    stats = " · ".join(x for x in [E(u.handle), f"{followers:,} follower{'' if followers == 1 else 's'}" if st["show"]["counts"] else "",
                                    f"{n_drops:,} Drop{'' if n_drops == 1 else 's'}" if st["show"]["counts"] else ""] if x)
    url = f"{c['base']}/@{u.handle.lstrip('@')}"
    follow = (f'<a class="btn pri" href="{E(c["play"])}" rel="noopener">Follow in the app</a>' if c["play"] else '<span class="btn ghost" title="Following needs the VibeLoop app">Follow in the app</span>') if st["show"]["appPrompt"] else ""
    head = f"""<section class="chead">{cover}<div class="cbar">{_avatar(c, u)}<div class="cmeta"><h1>{E(u.name)}</h1><p class="muted">{stats}</p>
<p class="cbio">{E((u.bio or '')[:160])}</p></div><div class="cact">{follow}</div></div><nav class="ctabs" aria-label="Channel">{tabs}</nav></section>"""
    if tab == "about":
        links = "".join(f'<li><a href="{E(l)}" rel="nofollow ugc noopener" target="_blank">{E(re.sub(r"^https?://(www\.)?", "", l)[:60])}</a></li>' for l in safe_links)
        content = (f'<div class="about"><article class="card"><h2>About</h2><p>{E(u.bio or "No bio yet.")}</p>{f"<h3>Links</h3><ul>{links}</ul>" if links else ""}</article>'
                   f'<aside class="card"><h2>Stats</h2><p>Joined {E(joined)}</p>{f"<p>{followers:,} follower{'' if followers == 1 else 's'}</p><p>{n_drops:,} public Drop{'' if n_drops == 1 else 's'}</p>" if st["show"]["counts"] else ""}'
                   f'{_share(req, url, f"{u.name} on VibeLoop", "Link to this channel")}{_report(req, "profile " + u.handle)}</aside></div>')
    else:
        empty = {"home": "No public Drops yet.", "videos": "No videos yet.", "shorts": "No Flicks yet.", "posts": "No photo or text Drops yet."}[tab]
        content = (f'<div class="{"srow wrapg" if tab == "shorts" else "vgrid"}">{grid}</div>' if grid else f"<p class='muted'>{empty}</p>") if st["sections"]["posts"] else ""
    body = head + content
    return page(req, f"{u.name} ({u.handle}) · VibeLoop", (u.bio or f"{u.name} on VibeLoop")[:200], body, f"/@{h}", index=idx, ld=ld, og_image=_m(u.avatar_social))


@router.get("/p/{pid}", response_class=HTMLResponse)
def post(pid: str, req: Request, db: Session = Depends(get_db)):
    p = db.get(M.Post, pid)
    if not _post_ok(p): return not_found(req)
    u = db.get(M.User, p.author_id)
    if not _visible_user(u): return not_found(req)
    c = cfg(req); reacts = db.scalar(select(func.count()).select_from(M.PostReaction).where(M.PostReaction.post_id == p.id)) or 0
    comments = db.scalar(select(func.count()).select_from(M.Comment).where(M.Comment.post_id == p.id, M.Comment.held == False)) or 0  # noqa: E712
    when = datetime.fromtimestamp(p.at / 1000, timezone.utc)
    media = (f'<img src="{E(_m(p.media_url))}" alt="{E((p.text or "Drop by " + u.name)[:100])}" width="720" height="720">' if p.media_url and p.media_kind != "video"
             else f'<video src="{E(_m(p.media_url))}" controls preload="none" style="width:100%;border-radius:14px"></video>' if p.media_url else "")
    ld = [{"@context": "https://schema.org", "@type": "SocialMediaPosting", "headline": (p.text or "Drop")[:110], "articleBody": p.text or "", "datePublished": when.isoformat(),
           "author": {"@type": "Person", "name": u.name, "alternateName": u.handle, **({"url": f"{c['base']}/@{u.handle.lstrip('@')}"} if site(req)["sections"]["profiles"] else {})},
           "interactionStatistic": [{"@type": "InteractionCounter", "interactionType": "https://schema.org/LikeAction", "userInteractionCount": reacts},
                                    {"@type": "InteractionCounter", "interactionType": "https://schema.org/CommentAction", "userInteractionCount": comments}],
           **({"image": _m(p.media_url)} if p.media_url and p.media_kind != "video" else {}), **({"keywords": ", ".join(p.tags)} if p.tags else {})}]
    st = site(req); sh = st["show"]; on = st["sections"]; b = E(c["base"]); h = E(u.handle.lstrip("@"))
    url = f"{c['base']}/p/{p.id}"
    if p.media_url and p.media_kind == "video" and not sh["video"]:
        media = '<p class="muted">This video plays in the VibeLoop app.</p>'
    # Native player: play/pause, seek, volume + mute, full screen, speed and picture-in-picture (browser menu). Never autoplays.
    media = media.replace('<video src=', '<video class="player" playsinline controls preload="metadata" src=').replace(' controls preload="none" style="width:100%;border-radius:14px"', "")
    who = f'<a href="{b}/@{h}">' if on["profiles"] else "<span>"
    whoend = "</a>" if on["profiles"] else "</span>"
    tags = "".join((f'<a href="{b}/search?q={E(t)}">#{E(t)}</a>' if on["search"] else f"<span>#{E(t)}</span>") for t in (p.tags or []))
    stats = f'<div class="stats"><span>{reacts:,} reactions</span><span>{comments:,} comments</span></div>' if sh["counts"] else ""
    share = _share(req, url, f"{(p.text or 'A Drop')[:80]} · {u.name} on VibeLoop", "Link to this Drop")
    report = _report(req, "Drop " + p.id)
    app = ""
    if sh["appPrompt"]:
        app = (f'<p class="muted">Want to react or comment? <a href="{E(c["play"])}" rel="noopener">Get VibeLoop on Google Play</a>. You can keep watching here without it.</p>'
               if c["play"] else '<p class="muted">React and comment in the VibeLoop app. You can keep watching here without it.</p>')
    _web_view(req, db, p)
    followers = db.scalar(select(func.count()).select_from(M.Edge).where(M.Edge.kind == "follow", M.Edge.target == u.id)) or 0
    rel = ""
    if sh["related"]:
        # Up next: more from this creator first, then same topic from opted-in creators. Deterministic, no hidden ranking.
        mine = [(x, u) for x in db.scalars(select(M.Post).where(M.Post.author_id == u.id, M.Post.id != p.id, M.Post.hidden == False, M.Post.publish_at.is_(None), M.Post.audience == "public")  # noqa: E712
                                         .order_by(M.Post.at.desc()).limit(8))]
        topic = [(x, a) for x, a in _public_drops(db, 60, interest=p.interest) if x.id != p.id and x.author_id != u.id] if p.interest else []
        nxt = (mine + topic)[:12]
        if nxt: rel = '<aside class="upnext" aria-label="Up next"><h2>Up next</h2>' + "".join(_card(req, x, a, compact=True) for x, a in nxt) + "</aside>"
    if not p.media_url: player = f'<div class="stage txt">{_thumb(p)}</div>'
    elif p.media_kind == "video" and sh["video"]: player = f'<div class="stage">{media}</div>'
    elif p.media_kind == "video": player = '<div class="stage off"><p>This video plays in the VibeLoop app.</p></div>'
    else: player = f'<div class="stage"><img src="{E(_m(p.media_url))}" alt="{E((p.text or "Drop by " + u.name)[:100])}"></div>'
    fl = f' · {followers:,} follower{"" if followers == 1 else "s"}' if sh["counts"] else ""
    follow = (f'<a class="btn pri" href="{E(c["play"])}" rel="noopener">Follow in the app</a>' if c["play"] else '<span class="btn ghost" title="Following needs the VibeLoop app">Follow in the app</span>') if sh["appPrompt"] else ""
    desc = f"""<div class="descbox"><b>{f"{p.views:,} view{'' if p.views == 1 else 's'} · {reacts:,} reactions · {comments:,} comments · " if sh["counts"] else ""}<time datetime="{when.isoformat()}">{when.strftime('%d %b %Y')}</time></b>
<p>{E(p.text or '')}</p><p class="tags">{tags}</p>{f'<p class="muted small">{E(p.interest)}{" · " + E(p.mood) if p.mood else ""}</p>' if p.interest else ''}</div>"""
    body = f"""<div class="watch{'' if rel else ' solo'}"><article class="main-col">{player}<h1 class="wt">{E((p.text or ('A Drop by ' + u.name))[:140])}</h1>
<div class="chan">{who}{_avatar(c, u)}{whoend}<div>{who}<b>{E(u.name)}</b>{whoend}<br><span class="muted small">{E(u.handle)}{fl}</span></div>{follow}</div>
{share}{desc}{report}</article>{rel}</div>"""
    return page(req, f"{(p.text or 'Drop')[:60]} · {u.name} on VibeLoop", (p.text or f"A Drop by {u.name}")[:200], body, f"/p/{p.id}", index=indexable_user(u), ld=ld,
                og_image=_m(p.media_url) if p.media_url and p.media_kind != "video" else None)


# ---------------------------------------------------------------- web views (one account, one counter)
BOT_RE = re.compile(r"bot|crawl|spider|slurp|preview|facebookexternalhit|whatsapp|telegram|curl|wget|python|headless", re.I)


def _web_view(req: Request, db: Session, p: M.Post):
    """A visit to /p/<id> on the website adds to the SAME Post.views counter the app uses (Glow insights, ranking, admin
    analytics), so a creator's reach is one number across app and web. Admin switch show.webViews (default OFF).
    Once per visitor per Drop per UTC day; visitor = salted hash of IP + browser, kept only in the short-lived cache,
    never stored. Bots and link-preview fetchers never count. Page caches can only undercount, never inflate."""
    if not site(req)["show"]["webViews"]: return
    ua = req.headers.get("user-agent", "")
    if not ua or BOT_RE.search(ua): return
    import hashlib
    from .config import JWT_SECRET
    from .cache import cache
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    ip = (req.headers.get("x-forwarded-for", "").split(",")[0].strip() or (req.client.host if req.client else ""))
    vh = hashlib.sha256(f"{JWT_SECRET}|{day}|{ip}|{ua}".encode()).hexdigest()[:20]
    first = []
    cache.get_or_set(f"wv:{day}:{p.id}:{vh}", 86400, lambda: first.append(1) or 1)
    if not first: return
    from sqlalchemy import update
    db.execute(update(M.Post).where(M.Post.id == p.id).values(views=M.Post.views + 1))
    r = db.get(M.KV, ("webviews", p.id)); v = dict(r.value) if r else {"total": 0, "days": {}}
    v["total"] = v.get("total", 0) + 1; d = dict(v.get("days") or {}); d[day] = d.get(day, 0) + 1
    v["days"] = dict(sorted(d.items())[-30:]); db.merge(M.KV(ns="webviews", key=p.id, value=v)); db.commit(); db.refresh(p)


@me_router.get("/posts/{pid}/web-views")
def post_web_views(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Creator's own split: how many of the Drop's views came from the website (last 30 days by day)."""
    p = db.get(M.Post, pid)
    if not p or p.author_id != u.id: raise HTTPException(404, "Not found")
    r = db.get(M.KV, ("webviews", pid)); v = r.value if r else {"total": 0, "days": {}}
    from .site_settings import settings as _ss
    return {"postId": pid, "enabled": _ss(db)["show"]["webViews"], "views": p.views, "webViews": v.get("total", 0), "appViews": max(0, p.views - v.get("total", 0)), "webByDay": v.get("days", {})}


# ---------------------------------------------------------------- V2 discovery (Explore / Local / Creators). Each is an admin
# section switch, OFF by default. Only real public Drops of visible authors; no counts are invented, nothing autoplays.
def _public_drops(db: Session, limit: int = 300, **where) -> list:
    q = select(M.Post).where(M.Post.hidden == False, M.Post.publish_at.is_(None), M.Post.audience == "public")  # noqa: E712
    for k, v in where.items(): q = q.where(getattr(M.Post, k) == v)
    rows = db.scalars(q.order_by(M.Post.at.desc()).limit(limit)).all()
    us = {u.id: u for u in db.scalars(select(M.User).where(M.User.id.in_({p.author_id for p in rows} or {""})))}
    # Discovery shelves show creator identity (name, city), so only creators who opted in to being found (indexable_user)
    # appear — same rule as /creators and search (vibeloop6 review). Direct /p/ and /@ links keep the _visible_user rule.
    return [(p, us[p.author_id]) for p in rows if indexable_user(us.get(p.author_id))]


def _durations(db: Session, posts) -> dict:
    """{post_id: seconds} for video Drops, from the upload's MediaFile.duration_sec (measured at upload). Unknown = absent."""
    ids = {}
    for p in posts:
        m = re.match(r"^/media/([A-Za-z0-9]{1,40})\.", p.media_url or "") if p.media_kind == "video" else None
        if m: ids[m.group(1)] = p.id
    if not ids: return {}
    return {ids[f.id]: f.duration_sec for f in db.scalars(select(M.MediaFile).where(M.MediaFile.id.in_(list(ids)))) if f.duration_sec}


def _is_short(p: M.Post, dur: dict) -> bool:
    d = dur.get(p.id); return bool(p.media_kind == "video" and d and d <= SS.SHORT_MAX_SEC)


def _clock(sec: float | None) -> str:
    if not sec: return ""
    t = int(round(sec)); h, m, s_ = t // 3600, t % 3600 // 60, t % 60
    return f"{h}:{m:02d}:{s_:02d}" if h else f"{m}:{s_:02d}"


def _short_tile(req: Request, p: M.Post, u: M.User) -> str:
    b = E(cfg(req)["base"])
    inner = (f'<video src="{E(_m(p.media_url))}#t=0.5" preload="metadata" muted playsinline tabindex="-1" aria-hidden="true"></video>' if p.media_url else "")
    return f'<a class="short" href="{b}/p/{E(p.id)}"><div class="sth">{inner}<span class="badge">Short</span></div><b class="t">{E((p.text or "Short")[:70])}</b><span class="muted small">{E(u.name)}</span></a>'


def _ago(ms: int) -> str:
    d = max(0, int(datetime.now(timezone.utc).timestamp() * 1000) - ms) // 1000
    for n, w in ((31536000, "year"), (2592000, "month"), (604800, "week"), (86400, "day"), (3600, "hour"), (60, "minute")):
        if d >= n: k = d // n; return f"{k} {w}{'' if k == 1 else 's'} ago"
    return "just now"


def _thumb(p: M.Post, big: bool = False, dur: float | None = None) -> str:
    """16:9 frame. Photo → image; video → first frame (preload=metadata, muted, no controls, never plays here); text → colour card."""
    if p.media_url and p.media_kind != "video":
        return f'<div class="th"><img src="{E(_m(p.media_url))}" alt="" loading="lazy"></div>'
    if p.media_url:
        return f'<div class="th"><video src="{E(_m(p.media_url))}#t=0.5" preload="metadata" muted playsinline tabindex="-1" aria-hidden="true"></video><span class="badge">{_clock(dur) or "▶ Video"}</span></div>'
    return f'<div class="th txt" style="background:linear-gradient(135deg,hsl({int(p.hue or 200)},60%,32%),hsl({(int(p.hue or 200) + 40) % 360},65%,45%))"><span>{E((p.text or "")[:90])}</span></div>'


def _card(req: Request, p: M.Post, u: M.User, compact: bool = False, dur: float | None = None) -> str:
    b = E(cfg(req)["base"]); c = cfg(req)
    return (f'<a class="tile{" compact" if compact else ""}" href="{b}/p/{E(p.id)}">{_thumb(p, dur=dur)}<div class="meta">{"" if compact else _avatar(c, u)}'
            f'<div><b class="t">{E((p.text or "Drop")[:100])}</b><span class="muted small">{E(u.name)}</span><span class="muted small">{E(p.interest or "")} · {_ago(p.at)}</span></div></div></a>')


def _shelves(req: Request, groups: dict, base: str, key: str, empty: str) -> str:
    if not groups: return f"<section class='card empty'><p>{E(empty)}</p></section>"
    b = E(cfg(req)["base"])
    return "".join(f'<section class="shelf"><h2><a href="{b}/{base}?{key}={E(k)}">{E(k)}</a></h2><div class="row-scroll">' + "".join(_card(req, p, u) for p, u in v[:8]) + "</div></section>"
                   for k, v in groups.items())


@router.get("/explore", response_class=HTMLResponse)
def explore(req: Request, topic: str = Query("", max_length=30), mood: str = Query("", max_length=30), db: Session = Depends(get_db)):
    st = site(req); b = E(cfg(req)["base"])
    if mood and not st["sections"]["mood"]: mood = ""
    rows = _public_drops(db, **({"interest": topic} if topic else {}), **({"mood": mood} if mood else {}))
    moods = sorted({p.mood for p, _ in _public_drops(db, 300) if p.mood}) if st["sections"]["mood"] else []
    chips = ("<nav class='chips' aria-label='Choose a mood'>" + "".join(f'<a class="chip{" on" if m == mood else ""}" href="{b}/explore?mood={E(m)}">{E(m)}</a>' for m in moods)
             + (f'<a class="chip" href="{b}/explore">Clear</a>' if mood or topic else "") + "</nav>") if moods else ""
    if topic or mood:
        body = f"<h1>{E(topic or mood)}</h1>{chips}<div class='vgrid'>" + ("".join(_card(req, p, u) for p, u in rows[:48]) or "<p class='muted'>No public Drops here yet.</p>") + "</div>"
    else:
        groups: dict = {}
        for p, u in rows: groups.setdefault(p.interest or "More", []).append((p, u))
        body = f"<section class='hero slim'><h1>Explore</h1><p>Public Drops from VibeLoop creators, grouped by topic. Watch here, no app needed.</p></section>{chips}" + \
               _shelves(req, groups, "explore", "topic", "No public Drops yet.")
    return page(req, f"Explore{(' · ' + (topic or mood)) if topic or mood else ''} · VibeLoop", "Explore public VibeLoop Drops by topic and mood.", body, "/explore", index=not (topic or mood))


@router.get("/local", response_class=HTMLResponse)
def local(req: Request, city: str = Query("", max_length=80), db: Session = Depends(get_db)):
    rows = [(p, u) for p, u in _public_drops(db) if (u.city or "").strip()]
    if city: rows = [(p, u) for p, u in rows if u.city.strip().lower() == city.strip().lower()]
    groups: dict = {}
    for p, u in rows: groups.setdefault(u.city.strip(), []).append((p, u))
    if city:
        body = f"<h1>{E(city)}</h1><div class='vgrid'>" + ("".join(_card(req, p, u) for p, u in rows[:48]) or "<p class='muted'>No public Drops from here yet.</p>") + "</div>"
    else:
        body = "<section class='hero slim'><h1>Local</h1><p>Public Drops by city, from the city each creator lists on their profile. We never use your location to show this page.</p></section>" + \
               _shelves(req, groups, "local", "city", "No city shelves yet.")
    return page(req, f"Local{(' · ' + city) if city else ''} · VibeLoop", "Public VibeLoop Drops by city.", body, "/local", index=not city)


@router.get("/creators", response_class=HTMLResponse)
def creators(req: Request, db: Session = Depends(get_db)):
    c = cfg(req); b = E(c["base"]); st = site(req)
    cand = [u for u in db.scalars(select(M.User).where(M.User.suspended == False).limit(2000)) if indexable_user(u)]  # noqa: E712  only opted-in public creators
    fol = dict(db.execute(select(M.Edge.target, func.count()).where(M.Edge.kind == "follow", M.Edge.target.in_([u.id for u in cand] or [""])).group_by(M.Edge.target)).all())
    cand.sort(key=lambda u: fol.get(u.id, 0), reverse=True)
    cards = "".join(f'<a class="card by" href="{b}/@{E(u.handle.lstrip("@"))}">{_avatar(c, u)}<div><b>{E(u.name)}</b><br><span class="muted">{E(u.handle)}'
                    + (f" · {fol.get(u.id, 0):,} follower{"" if fol.get(u.id, 0) == 1 else "s"}" if st["show"]["counts"] else "") + f'</span><p class="small">{E((u.bio or "")[:90])}</p></div></a>' for u in cand[:60])
    body = "<section class='hero slim'><h1>Creators</h1><p>Public VibeLoop creators who chose to be listed.</p></section><div class='grid'>" + (cards or "<p class='muted'>No listed creators yet.</p>") + "</div>"
    return page(req, "Creators on VibeLoop", "Public VibeLoop creators.", body, "/creators")


def _rank(q: str, u: M.User, followers: int) -> tuple:
    h, n = u.handle.lstrip("@").lower(), (u.name or "").lower()
    return (h == q, h.startswith(q), n.startswith(q), bool(u.verified), followers)


@router.get("/search", response_class=HTMLResponse)
def search(req: Request, q: str = Query("", max_length=60), tab: str = Query("all", pattern="^(all|creators|drops)$"), sort: str = Query("relevant", pattern="^(relevant|latest)$"), db: Session = Depends(get_db)):
    c = cfg(req); qq = q.strip().lstrip("@").lower(); people, posts = [], []
    if len(qq) >= 2:
        like = f"%{qq.replace('%', '').replace('_', ' ')}%"
        cand = [u for u in db.scalars(select(M.User).where(or_(func.lower(M.User.handle).like(like), func.lower(M.User.name).like(like))).limit(60)) if indexable_user(u)]
        fol = dict(db.execute(select(M.Edge.target, func.count()).where(M.Edge.kind == "follow", M.Edge.target.in_([u.id for u in cand] or [""])).group_by(M.Edge.target)).all())
        people = sorted(cand, key=lambda u: _rank(qq, u, fol.get(u.id, 0)), reverse=True)[:12]
        rows = db.scalars(select(M.Post).where(M.Post.hidden == False, M.Post.publish_at.is_(None), M.Post.audience == "public", func.lower(M.Post.text).like(like))  # noqa: E712
                          .order_by(M.Post.at.desc()).limit(60)).all()
        authors = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_({p.author_id for p in rows} or {""})))}
        posts = [p for p in rows if indexable_user(authors.get(p.author_id))][:12]
    if sort == "relevant" and qq:  # deterministic, explainable: words matched, then newest (spec 7.8)
        posts.sort(key=lambda p: (sum(w in (p.text or "").lower() for w in qq.split()), p.at), reverse=True)
    b = E(c["base"]); from urllib.parse import quote
    link = lambda **kw: f'{b}/search?q={quote(q)}&amp;' + "&amp;".join(f"{k}={v}" for k, v in {"tab": tab, "sort": sort, **kw}.items())
    pr = "".join(f'<a class="card by" href="{b}/@{E(u.handle.lstrip("@"))}">{_avatar(c, u)}<div><b>{E(u.name)}</b><br><span class="muted">{E(u.handle)}</span></div></a>' for u in people)
    po = "".join(_card(req, p, authors[p.author_id]) for p in posts) if posts else ""
    tabs = "".join(f'<a class="chip{" on" if tab == k else ""}" href="{link(tab=k)}">{l}</a>' for k, l in (("all", "All"), ("creators", "Creators"), ("drops", "Drops")))
    sorts = "".join(f'<a class="chip{" on" if sort == k else ""}" href="{link(sort=k)}">{l}</a>' for k, l in (("relevant", "Most relevant"), ("latest", "Latest")))
    form = f'<form action="{b}/search" role="search" class="big"><input name="q" type="search" value="{E(q)}" placeholder="Search creators and Drops" aria-label="Search VibeLoop" autofocus></form>'
    if len(qq) < 2:
        body = f"<h1>Search</h1>{gfx(req, 'searchArt')}{form}<p class='muted'>Type at least 2 letters. Only public Drops and creators who chose to be found are shown; Hush is never searchable.</p>"
    else:
        cr = f"<h2>Creators</h2><div class='grid'>{pr or '<p class=muted>No public creators found.</p>'}</div>" if tab in ("all", "creators") else ""
        dr = f"<h2>Drops</h2><div class='grid'>{po or '<p class=muted>No public Drops found. Try fewer or different words.</p>'}</div>" if tab in ("all", "drops") else ""
        body = f"<h1>Results for “{E(q)}”</h1>{form}<nav class='chips' aria-label='Result type'>{tabs}<span class='muted small' style='align-self:center'>Sort:</span>{sorts}</nav>{cr}{dr}"
    return page(req, f"Search VibeLoop{(' for ' + q) if q else ''}", "Search public VibeLoop creators and Drops.", body, "/search", index=False)


def not_found(req: Request, why: str = "It may be private, removed, or never existed."):
    return page(req, "Not found · VibeLoop", "This page isn't available.", f"<section class='card empty'>{gfx(req, 'notFoundArt')}<h1>This page isn't available</h1><p>{E(why)}</p></section>", "/404", index=False, status=404)


def offline(req: Request, s: dict):
    """Whole website switched off by an admin: one notice, nothing else (no nav, search, member content or links)."""
    return page(req, "VibeLoop", s["message"], f"<section class='card empty' role='status'>{gfx(req, 'offlineArt')}<h1>We'll be back soon</h1><p>{E(s['message'])}</p></section>",
                "/", index=False, status=503)


# ---------------------------------------------------------------- machine files
@router.get("/robots.txt", response_class=PlainTextResponse)
def robots(req: Request):
    c = cfg(req)
    if not c["index"]: return PlainTextResponse("# Staging / not public: no indexing\nUser-agent: *\nDisallow: /\n", headers={"X-Robots-Tag": "noindex"})
    lines = [f"# VibeLoop · {CREDIT}", ""]
    for b in SEARCH_BOTS: lines += [f"User-agent: {b}", "Allow: /", "Disallow: /search", ""]
    for b in TRAINING_BOTS: lines += [f"User-agent: {b}", "Allow: /" if c["train"] else "Disallow: /", ""]
    lines += ["User-agent: *", "Allow: /", "Disallow: /search", "", f"Sitemap: {c['base']}/sitemap.xml"]
    if (m := os.environ.get("MARKETING_URL", "").rstrip("/")): lines.append(f"Sitemap: {m}/sitemap.xml")   # landing/ marketing site
    return PlainTextResponse("\n".join(lines) + "\n")


@router.get("/sitemap.xml")
def sitemap(req: Request, db: Session = Depends(get_db)):
    c = cfg(req); on = site(req)["sections"]   # switched-off sections are left out
    urls = [(c["base"] + p, None, "weekly") for p in ("/", "/explore", "/local", "/creators", "/glow", "/hush", "/features", "/safety", "/about", "/help", "/blog", "/delete-account") if on.get(section_of(p) or "", True)]
    if c["index"]:
        for p in _pages(db, ("faq", "guide", "blog", "news", "page")):
            base = "blog" if p.kind in ("blog", "news") else "legal" if p.kind == "page" else "help"
            if on[base]: urls.append((f"{c['base']}/{base}/{p.slug}", p.updated_at, "monthly"))
        users = [u for u in db.scalars(select(M.User).where(M.User.suspended == False).limit(20000)) if indexable_user(u)]  # noqa: E712
        if not on["profiles"]: users = []
        for u in users[:5000]: urls.append((f"{c['base']}/@{u.handle.lstrip('@')}", None, "daily"))
        ids = [u.id for u in users] or [""]
        for p in [] if not on["posts"] else db.scalars(select(M.Post).where(M.Post.author_id.in_(ids), M.Post.hidden == False, M.Post.publish_at.is_(None), M.Post.audience == "public")  # noqa: E712
                            .order_by(M.Post.at.desc()).limit(20000)):
            urls.append((f"{c['base']}/p/{p.id}", p.at, "monthly"))
    iso = lambda ms: datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%Y-%m-%d")
    body = "".join(f"<url><loc>{E(u)}</loc>{f'<lastmod>{iso(m)}</lastmod>' if m else ''}<changefreq>{f}</changefreq></url>" for u, m, f in urls[:45000])
    return Response(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{body}</urlset>', media_type="application/xml",
                    headers={"Cache-Control": "public, max-age=3600"})


@router.get("/llms.txt", response_class=PlainTextResponse)
def llms(req: Request):
    """GEO: a short, factual summary for AI answer engines (llmstxt.org format)."""
    c = cfg(req)
    feats = "\n".join(f"- [{n}]({c['base']}/{m}): {d}" for n, m, d in FEATURES)
    faq = "\n".join(f"- **{q}** {a}" for q, a in FAQ)
    return PlainTextResponse(f"""# VibeLoop

> {DESC}

VibeLoop is made by Dendo (Dharmapuri, Tamil Nadu, India). It is free. Platforms: Android (iOS planned). Languages: English first, Indian languages via the app.

## Features
{feats}

## Facts
{faq}

## Pages
- [Home]({c['base']}/): what VibeLoop is
- [Features]({c['base']}/features): every feature
- [Safety]({c['base']}/safety): privacy and safety controls
- [Help]({c['base']}/help): help centre and FAQs
- [About]({c['base']}/about): who makes VibeLoop
""")


@router.get("/manifest.webmanifest")
def manifest(req: Request):
    c = cfg(req)
    return JSONResponse({"name": "VibeLoop", "short_name": "VibeLoop", "description": DESC, "start_url": c["base"] + "/", "display": "standalone",
                         "background_color": BG, "theme_color": NAVY, "lang": "en-IN", "icons": [{"src": c["base"] + "/og.png", "sizes": "1200x630", "type": "image/png"}]},
                        media_type="application/manifest+json")


@router.get("/og.png")
def og():
    p = os.path.join(os.path.dirname(__file__), "static", "og.png")
    if not os.path.exists(p): raise HTTPException(404, "Not found")
    with open(p, "rb") as f: return Response(f.read(), media_type="image/png", headers={"Cache-Control": "public, max-age=604800"})


@router.get("/.well-known/assetlinks.json")
def assetlinks():
    """Android App Links: lets https://<site>/@handle and /p/<id> open in the app. Needs the release key fingerprint."""
    fps = [x.strip() for x in os.environ.get("ANDROID_SHA256", "").split(",") if x.strip()]
    pkgs = ["app.vibeloop.mobile"] + (["app.vibeloop.mobile.staging"] if os.environ.get("ENV", "dev") != "prod" else [])
    return JSONResponse([{"relation": ["delegate_permission/common.handle_all_urls"], "target": {"namespace": "android_app", "package_name": p, "sha256_cert_fingerprints": fps}} for p in pkgs] if fps else [])


# ---------------------------------------------------------------- member setting
class SeoIn(BaseModel): indexProfile: bool


@me_router.get("/me/seo")
def get_seo(u: M.User = Depends(current_user)):
    teen = bool((u.profile or {}).get("teen"))
    return {"indexProfile": indexable_user(u), "canIndex": _visible_user(u), "why": None if _visible_user(u) else
            ("Teen accounts are never shown to search engines" if teen else "Your profile is private or hidden")}


@me_router.put("/me/seo")
def put_seo(b: SeoIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if b.indexProfile and not _visible_user(u): raise HTTPException(403, "Only public adult profiles can appear in search engines")
    s = dict(u.social or {}); pv = dict(s.get("privacy") or {}); pv["searchEngines"] = b.indexProfile; s["privacy"] = pv; u.social = s; db.commit()
    return get_seo(u)
