"""Motion & Graphics Manager (owner 28 Nov: 100 places, each different, admin ON/OFF for everything, admin uploads).

Public website only (/_site). The mobile app keeps its own motion (vibeloop2 lane); nothing here reuses app effects.
  GET  /admin/motion            config.read  — master, every place with its group/where/what, graphic slots, history
  PUT  /admin/motion            config.write — {enabled?, items?: {key: bool}, groups?: {group: bool}, graphics?: {slot: url|null}}
  POST /admin/motion/rollback   config.write
Rules
  - Every place starts OFF (V2 §0.3). The master switch OFF removes all of it at once.
  - Pure CSS, server-rendered: only the CSS of switched-on places is sent. No script, no uploaded code is ever run.
  - Every animation sits inside @media (prefers-reduced-motion:no-preference); people who ask for less motion get none.
  - Nothing plays sound. Hush places are slow and quiet by design.
  - Graphic slots take an image the admin uploaded through the existing POST /media (JPEG/PNG/WebP/GIF, scanned,
    EXIF-stripped); only "/media/<id>.<ext>" URLs are accepted, rendered as <img>, never as markup.
"""
import re, time
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import audit
from .perms import perm

router = APIRouter()
CFG = perm("config")
G, N, T = "#C13CA8", "#1B2A7A", "#0E8C8C"

# (key, group, where, what, css). css "M:" prefix = motion (wrapped in reduced-motion guard); otherwise static design.
PLACES = [
    # ---- 1 Header & shell
    ("shell.logoFlow", "Header", "Logo", "Logo colours flow slowly", f"M:.brand b{{background:linear-gradient(90deg,{G},#7B3FE4,{G});background-size:200%;-webkit-background-clip:text;background-clip:text;color:transparent;animation:mvFlow 6s linear infinite}}"),
    ("shell.logoHop", "Header", "Logo", "Logo hops when pointed at", "M:.brand:hover{animation:mvHop .5s}"),
    ("shell.searchGrow", "Header", "Search bar", "Search bar widens on focus", "M:.q{transition:max-width .35s}.q:focus-within{max-width:760px}"),
    ("shell.searchSpin", "Header", "Search button", "Magnifier turns on hover", "M:.q button:hover{animation:mvSpin .6s}"),
    ("shell.headerShadow", "Header", "Top bar", "Top bar gets a shadow once you scroll", "M:.top{animation:mvShadow linear both;animation-timeline:scroll();animation-range:0 120px}"),
    ("shell.railBar", "Menu", "Left menu", "Selected item shows a growing side bar", f"M:.rail a{{position:relative}}.rail a.on:before{{content:'';position:absolute;left:0;top:20%;width:4px;height:60%;border-radius:4px;background:{G};animation:mvGrowY .4s}}"),
    ("shell.railWiggle", "Menu", "Left menu icons", "Icons wiggle on hover", "M:.rail a:hover span{animation:mvWiggle .5s}"),
    ("shell.chipFade", "Menu", "Phone menu row", "Soft fade at the row edges", ".chipbar{-webkit-mask-image:linear-gradient(90deg,transparent,#000 16px,#000 calc(100% - 24px),transparent);mask-image:linear-gradient(90deg,transparent,#000 16px,#000 calc(100% - 24px),transparent)}"),
    ("shell.skipSlide", "Menu", "Skip link", "Keyboard skip link slides in", "M:.skip:focus{animation:mvDown .25s}"),
    ("shell.getShine", "Header", "Get the app", "Light sweep across the button", "M:.get{background-image:linear-gradient(110deg,transparent 40%,rgba(255,255,255,.45) 50%,transparent 60%);background-size:250% 100%;animation:mvSweep 3.5s infinite}"),
    # ---- 2 Home grid
    ("home.tileLift", "Home", "Video tiles", "Tiles lift on hover", "M:.vgrid .tile{transition:transform .25s}.vgrid .tile:hover{transform:translateY(-4px)}"),
    ("home.thumbZoom", "Home", "Thumbnails", "Picture zooms a little on hover", "M:.th img,.th video{transition:transform .5s}.tile:hover .th img,.tile:hover .th video{transform:scale(1.06)}"),
    ("home.tileRise", "Home", "Video tiles", "Tiles rise in one after another", "M:.vgrid .tile{animation:mvUp .5s both}.vgrid .tile:nth-child(2){animation-delay:.05s}.vgrid .tile:nth-child(3){animation-delay:.1s}.vgrid .tile:nth-child(4){animation-delay:.15s}.vgrid .tile:nth-child(n+5){animation-delay:.2s}"),
    ("home.badgePulse", "Home", "Video badge", "▶ Video badge breathes", "M:.badge{animation:mvBreath 2.4s infinite}"),
    ("home.textPan", "Home", "Text Drops", "Colour card gradient drifts", "M:.th.txt{background-size:180% 180%!important;animation:mvPan 9s ease-in-out infinite alternate}"),
    ("home.avatarRing", "Home", "Creator photo", "Ring appears on hover", f"M:.tile .meta .av{{transition:box-shadow .3s}}.tile:hover .meta .av{{box-shadow:0 0 0 3px #fff,0 0 0 5px {G}}}"),
    ("home.titleLine", "Home", "Tile title", "Title underline grows", f"M:.tile .t{{background:linear-gradient({G},{G}) 0 100%/0 2px no-repeat;transition:background-size .35s}}.tile:hover .t{{background-size:100% 2px}}"),
    ("home.chipPop", "Home", "Topic buttons", "Buttons pop when pressed", "M:.chip:active{transform:scale(.92)}.chip{transition:transform .15s,background .2s}"),
    ("home.chipGlow", "Home", "Selected topic", "Selected topic glows", f"M:.chip.on{{animation:mvGlow 2.8s infinite}}"),
    ("home.scrollReveal", "Home", "Grid while scrolling", "Tiles fade in as they scroll into view", "M:.vgrid .tile{animation:mvUp linear both;animation-timeline:view();animation-range:entry 0% entry 40%}"),
    # ---- 3 Watch page
    ("watch.stageIn", "Watch", "Player", "Player fades and settles in", "M:.stage{animation:mvZoomIn .5s both}"),
    ("watch.stageGlow", "Watch", "Player", "Soft colour glow behind the player", f".stage{{box-shadow:0 18px 60px -20px {G}66}}"),
    ("watch.titleSlide", "Watch", "Title", "Title slides up", "M:.wt{animation:mvUp .5s .1s both}"),
    ("watch.chanPop", "Watch", "Creator photo", "Photo pops in", "M:.chan .av{animation:mvPop .45s .15s both}"),
    ("watch.followBreath", "Watch", "Follow button", "Follow button breathes once", "M:.chan .btn{animation:mvBreath 1.6s .6s 2}"),
    ("watch.shareRipple", "Watch", "Share buttons", "Ring ripples on hover", f"M:.acts .btn{{transition:box-shadow .3s}}.acts .btn:hover{{box-shadow:0 0 0 6px {N}22}}"),
    ("watch.copyFlash", "Watch", "Copy link box", "Box flashes when selected", "M:.copy:focus{animation:mvFlash .6s}"),
    ("watch.descReveal", "Watch", "Description box", "Box unfolds", "M:.descbox{animation:mvUnfold .5s .2s both;transform-origin:top}"),
    ("watch.tagLift", "Watch", "Tags", "Tags lift on hover", "M:.tags a{display:inline-block;transition:transform .2s}.tags a:hover{transform:translateY(-2px)}"),
    ("watch.upnextStagger", "Watch", "Up next", "List items slide in one by one", "M:.upnext .tile{animation:mvLeft .4s both}.upnext .tile:nth-child(3){animation-delay:.06s}.upnext .tile:nth-child(4){animation-delay:.12s}.upnext .tile:nth-child(n+5){animation-delay:.18s}"),
    # ---- 4 Profile
    ("profile.coverDrift", "Profile", "Cover", "Plain cover gradient drifts", f"M:.cover.plain{{background:linear-gradient(120deg,{N},{G},#7B3FE4,{N});background-size:300% 300%;animation:mvPan 14s ease-in-out infinite alternate}}"),
    ("profile.coverKen", "Profile", "Photo cover", "Uploaded cover slowly pans", "M:.cover:not(.plain){animation:mvKen 20s ease-in-out infinite alternate}"),
    ("profile.avatarSpin", "Profile", "Profile photo", "Photo spins in", "M:.prof .av{animation:mvSpinIn .6s both}"),
    ("profile.nameType", "Profile", "Name", "Name types in", "M:.prof h1{overflow:hidden;white-space:nowrap;animation:mvType .9s steps(18) both}"),
    ("profile.handleFade", "Profile", "Handle", "Handle fades in after the name", "M:.prof .by .muted{animation:mvFade .6s .6s both}"),
    ("profile.tabSlide", "Profile", "Tabs", "Selected tab slides its colour", "M:.chips .chip{transition:background .3s,color .3s}"),
    ("profile.shareTilt", "Profile", "Share buttons", "Buttons tilt on hover", "M:.prof .btn:hover{transform:rotate(-2deg) scale(1.03)}.prof .btn{transition:transform .2s}"),
    ("profile.reportFade", "Profile", "Report line", "Report line fades in last", "M:.prof .small{animation:mvFade .5s .8s both}"),
    ("profile.dropsStagger", "Profile", "Drops", "Drops cascade in", "M:.prof~.vgrid .tile{animation:mvUp .45s both}.prof~.vgrid .tile:nth-child(2){animation-delay:.08s}.prof~.vgrid .tile:nth-child(n+3){animation-delay:.16s}"),
    ("profile.countGlow", "Profile", "Follower count", "Count glows once", f"M:.prof .by .muted{{animation:mvTextGlow 2s 1s}}"),
    # ---- 5 Discover (Explore / Local / Creators)
    ("discover.shelfArrow", "Discover", "Shelf titles", "Arrow slides out on hover", "M:.shelf h2 a:after{content:' →';display:inline-block;opacity:0;transition:.25s}.shelf h2 a:hover:after{opacity:1;transform:translateX(6px)}"),
    ("discover.snapGlow", "Discover", "Shelves", "Shelf edge glows while scrolling", f".row-scroll{{scrollbar-color:{G} transparent}}"),
    ("discover.moodColours", "Discover", "Mood buttons", "Each mood gets its own colour", ".chips a[href*='mood=Happy']{border-color:#F5B700}.chips a[href*='mood=Funny']{border-color:#FF7A45}.chips a[href*='mood=Relaxing']{border-color:#2BB3A3}.chips a[href*='mood=Inspiring']{border-color:#7B3FE4}.chips a[href*='mood=Emotional']{border-color:#E84A8A}"),
    ("discover.pinBounce", "Discover", "Local city titles", "Map pin bounces", f"M:.pg-local .shelf h2:before{{content:'⌖ ';color:{G};display:inline-block;animation:mvBounce 1.8s infinite}}"),
    ("discover.creatorTilt", "Discover", "Creator cards", "Cards tilt in 3D on hover", "M:.pg-creators .card{transition:transform .3s}.pg-creators .card:hover{transform:perspective(600px) rotateX(4deg) translateY(-3px)}"),
    ("discover.creatorRing", "Discover", "Creator photos", "Gradient ring around photos", f".pg-creators .av{{box-shadow:0 0 0 3px #fff,0 0 0 6px {G}}}"),
    ("discover.heroFlow", "Discover", "Page banners", "Banner colours flow", f"M:.hero.slim{{background:linear-gradient(120deg,{N},#0F1D57,#3B1F7A,{N});background-size:300%;animation:mvPan 12s ease-in-out infinite alternate}}"),
    ("discover.heroSparks", "Discover", "Page banners", "Tiny sparks float in the banner", "M:.hero.slim{position:relative;overflow:hidden}.hero.slim:after{content:'✦ · ✧ · ✦';position:absolute;right:24px;top:18px;opacity:.5;letter-spacing:8px;animation:mvFloat 4s ease-in-out infinite}"),
    ("discover.cityText", "Discover", "Local city titles", "City names in gradient letters", f".pg-local .shelf h2 a{{background:linear-gradient(90deg,{N},{G});-webkit-background-clip:text;background-clip:text;color:transparent}}"),
    ("discover.heroWave", "Discover", "Page banners", "Wave edge under the banner", ".hero.slim{-webkit-mask:radial-gradient(18px at 50% calc(100% + 8px),#0000 98%,#000) 50% 0/36px 100%;mask:radial-gradient(18px at 50% calc(100% + 8px),#0000 98%,#000) 50% 0/36px 100%}"),
    # ---- 6 Search
    ("search.headSlide", "Search", "Results title", "Title slides in", "M:.pg-search main h1{animation:mvLeft .45s both}"),
    ("search.boxGlow", "Search", "Big search box", "Box glows while typing", f"M:form.big input:focus{{animation:mvGlow 2.2s infinite;outline:none}}"),
    ("search.tabMorph", "Search", "Result tabs", "Tabs morph colour", "M:.pg-search .chip{transition:all .3s}"),
    ("search.sortFlip", "Search", "Sort buttons", "Sort button flips on press", "M:.pg-search .chip:active{transform:rotateX(180deg)}"),
    ("search.resultFade", "Search", "Results", "Results fade in", "M:.pg-search .vgrid .tile,.pg-search .grid .card{animation:mvFade .5s both}"),
    ("search.lensFloat", "Search", "Empty search", "Magnifier floats above the hint", "M:.pg-search form.big+p:before{content:'⌕';display:block;font-size:40px;text-align:center;animation:mvFloat 3s ease-in-out infinite}"),
    ("search.noneDoodle", "Search", "No results", "Doodle next to “No public Drops found”", ".pg-search .muted:only-child:before{content:'◌ ';color:#C13CA8}"),
    ("search.creatorHover", "Search", "Creator results", "Creator cards brighten on hover", "M:.pg-search .card.by{transition:background .25s}.pg-search .card.by:hover{background:#FDF3FB}"),
    ("search.borderSweep", "Search", "Result cards", "Border sweeps around on hover", f"M:.pg-search .card.by{{border:2px solid transparent;background-clip:padding-box}}.pg-search .card.by:hover{{border-color:{G}}}"),
    ("search.hintType", "Search", "Search hint", "Hint types itself out", "M:.pg-search form.big+p{overflow:hidden;animation:mvReveal 1.6s steps(40) both}"),
    # ---- 7 Glow
    ("glow.heroSparkle", "Glow", "Glow page banner", "Sparkle field over the banner", "M:.pg-glow .hero{position:relative;overflow:hidden}.pg-glow .hero:after{content:'✦   ✧      ✦    ✧';position:absolute;inset:auto 20px 16px auto;font-size:22px;opacity:.6;animation:mvTwinkle 2.4s infinite}"),
    ("glow.pillShine", "Glow", "Glow labels", "Glow labels shine", "M:.pill.glow{background-image:linear-gradient(110deg,transparent 40%,rgba(255,255,255,.6) 50%,transparent 60%);background-size:250%;animation:mvSweep 3s infinite}"),
    ("glow.cardGlow", "Glow", "Glow feature cards", "Pink glow on hover", f"M:.pg-glow .card{{transition:box-shadow .3s}}.pg-glow .card:hover{{box-shadow:0 10px 40px -10px {G}}}"),
    ("glow.heroBreath", "Glow", "Glow page banner", "Banner colour breathes", f"M:.pg-glow .hero{{background:linear-gradient(135deg,{N},{G});background-size:200%;animation:mvPan 8s ease-in-out infinite alternate}}"),
    ("glow.railStar", "Glow", "Glow menu icon", "Star twinkles in the menu", f"M:.rail a[href$='/glow'] span{{color:{G};animation:mvTwinkle 2s infinite}}"),
    ("glow.cardStagger", "Glow", "Glow feature cards", "Cards appear one by one", "M:.pg-glow .card{animation:mvUp .5s both}.pg-glow .card:nth-child(2){animation-delay:.1s}.pg-glow .card:nth-child(3){animation-delay:.2s}.pg-glow .card:nth-child(n+4){animation-delay:.3s}"),
    ("glow.dotsBg", "Glow", "Glow page background", "Soft confetti dots", f".pg-glow main{{background-image:radial-gradient({G}22 1.5px,transparent 1.5px);background-size:22px 22px}}"),
    ("glow.headingText", "Glow", "Glow headings", "Headings in Glow gradient", f".pg-glow .card h3{{background:linear-gradient(90deg,{N},{G});-webkit-background-clip:text;background-clip:text;color:transparent}}"),
    ("glow.ctaSweep", "Glow", "Home Play button", "Light sweeps across the download button", "M:.cta{background-image:linear-gradient(110deg,#fff 40%,#F7E3F3 50%,#fff 60%);background-size:250%;animation:mvSweep 3s infinite}"),
    ("glow.footerStar", "Glow", "Footer", "A small Glow star by VibeLoop", f"footer b:after{{content:' ✦';color:{G}}}"),
    # ---- 8 Hush (calm)
    ("hush.moonFade", "Hush", "Hush page banner", "Moon fades in slowly", "M:.pg-hush .hero:before{content:'◐';float:right;font-size:48px;opacity:.85;animation:mvFade 2.4s both}"),
    ("hush.tealDrift", "Hush", "Hush page banner", "Deep teal gradient drifts slowly", f"M:.pg-hush .hero{{background:linear-gradient(135deg,#0B2E3A,{T},#0B2E3A);background-size:250%;animation:mvPan 20s ease-in-out infinite alternate}}"),
    ("hush.cardsSoft", "Hush", "Hush cards", "Cards fade in softly, no bounce", "M:.pg-hush .card{animation:mvFade 1.2s both}"),
    ("hush.railMoon", "Hush", "Hush menu icon", "Moon turns very slowly", f"M:.rail a[href$='/hush'] span{{color:{T};display:inline-block;animation:mvSpin 18s linear infinite}}"),
    ("hush.pillSoft", "Hush", "Hush labels", "Hush labels glow softly", f"M:.pill.hush{{animation:mvSoftGlow 4s ease-in-out infinite}}"),
    ("hush.stars", "Hush", "Hush page banner", "A few slow stars", "M:.pg-hush .hero{position:relative;overflow:hidden}.pg-hush .hero:after{content:'·  ✧   ·    ✧';position:absolute;right:24px;bottom:14px;opacity:.5;animation:mvTwinkle 5s infinite}"),
    ("hush.letterEase", "Hush", "Hush title", "Title letters settle", "M:.pg-hush .hero h1{animation:mvLetters 1.6s both}"),
    ("hush.blurIn", "Hush", "Hush page", "Page comes into focus", "M:.pg-hush main{animation:mvBlurIn 1s both}"),
    ("hush.waveDivider", "Hush", "Hush page", "Calm wave line under the banner", f".pg-hush .hero{{border-bottom:3px solid {T}}}"),
    ("hush.lockMark", "Hush", "Hush cards", "Small lock mark on Hush cards", f".pg-hush .card h3:before{{content:'🔒 ';font-size:.8em}}"),
    # ---- 9 Status & help pages
    ("status.nfFloat", "Status", "Not-found page", "Card floats gently", "M:.empty{animation:mvFloat 4s ease-in-out infinite}"),
    ("status.nfWobble", "Status", "Not-found title", "Title wobbles once", "M:.empty h1{animation:mvWiggle .8s .3s}"),
    ("status.offClock", "Status", "Back-soon page", "Clock hand turns", "M:.empty[role=status] h1:before{content:'◴ ';display:inline-block;animation:mvSpin 4s linear infinite}"),
    ("status.offDots", "Status", "Back-soon page", "Three waiting dots", "M:.empty[role=status] p:after{content:' …';animation:mvBlink 1.4s infinite}"),
    ("status.dashMarch", "Status", "Empty boxes", "Dashed border marches", f".empty{{border:2px dashed {G}55}}"),
    ("status.helpHover", "Status", "Help cards", "Help cards lift on hover", "M:.pg-help .card{transition:transform .2s}.pg-help .card:hover{transform:translateY(-3px)}"),
    ("status.faqSlide", "Status", "Questions", "Answers slide open", "M:details[open] p{animation:mvDown .3s}"),
    ("status.blogZoom", "Status", "Blog cards", "Blog cards zoom slightly", "M:.pg-blog .card{transition:transform .3s}.pg-blog .card:hover{transform:scale(1.02)}"),
    ("status.readBar", "Status", "Legal pages", "Reading progress bar", f"M:.pg-legal main:before{{content:'';position:fixed;left:0;top:0;height:3px;background:{G};z-index:9;width:100%;transform-origin:left;animation:mvGrowX linear both;animation-timeline:scroll()}}"),
    ("status.stepPop", "Status", "Delete-account steps", "Step numbers pop", "M:.pg-delete-account ol li{animation:mvPop .4s both}.pg-delete-account ol li:nth-child(2){animation-delay:.1s}.pg-delete-account ol li:nth-child(n+3){animation-delay:.2s}"),
    # ---- 10 Footer & whole site
    ("site.footerLine", "Site", "Footer", "Moving colour line above the footer", f"M:footer{{background:linear-gradient(90deg,{N},{G},{T},{N}) top/300% 3px no-repeat;animation:mvPan 8s linear infinite}}"),
    ("site.footerLinks", "Site", "Footer links", "Underline slides in", "M:footer a{text-decoration:none;background:linear-gradient(currentColor,currentColor) 0 100%/0 1px no-repeat;transition:background-size .3s}footer a:hover{background-size:100% 1px}"),
    ("site.creditHeart", "Site", "Footer credit", "Heart beats next to Dharmapuri", "M:.credit:after{content:' ♥';color:#E84A8A;display:inline-block;animation:mvBeat 1.6s infinite}"),
    ("site.pageFade", "Site", "Every page", "Page fades in", "M:main{animation:mvFade .35s both}"),
    ("site.focusPulse", "Site", "Keyboard focus", "Focus ring pulses", "M::focus-visible{animation:mvRing 1.2s 2}"),
    ("site.linkFade", "Site", "Links", "Link colour fades", "a{transition:color .2s}"),
    ("site.scrollbar", "Site", "Scrollbar", "Brand-coloured scrollbar", f"html{{scrollbar-color:{N} #EEF0F7}}"),
    ("site.selection", "Site", "Selected text", "Brand colour when selecting text", f"::selection{{background:{G};color:#fff}}"),
    ("site.smoothScroll", "Site", "Scrolling", "Smooth scrolling", "M:html{scroll-behavior:smooth}"),
    ("site.imgFade", "Site", "Pictures", "Pictures fade in", "M:img{animation:mvFade .6s both}"),
]
assert len(PLACES) == 100 and len({p[0] for p in PLACES}) == 100

KEYFRAMES = """@keyframes mvFlow{to{background-position:200% 0}}@keyframes mvHop{50%{transform:translateY(-4px)}}@keyframes mvSpin{to{transform:rotate(360deg)}}
@keyframes mvShadow{to{box-shadow:0 6px 24px rgba(14,24,56,.14)}}@keyframes mvGrowY{from{transform:scaleY(0)}}@keyframes mvGrowX{from{transform:scaleX(0)}}
@keyframes mvWiggle{25%{transform:rotate(-12deg)}75%{transform:rotate(12deg)}}@keyframes mvDown{from{opacity:0;transform:translateY(-8px)}}
@keyframes mvSweep{from{background-position:150% 0}to{background-position:-50% 0}}@keyframes mvUp{from{opacity:0;transform:translateY(14px)}}
@keyframes mvBreath{50%{transform:scale(1.06)}}@keyframes mvPan{to{background-position:100% 100%}}@keyframes mvGlow{50%{box-shadow:0 0 0 6px rgba(193,60,168,.18)}}
@keyframes mvZoomIn{from{opacity:0;transform:scale(.97)}}@keyframes mvPop{from{opacity:0;transform:scale(.6)}70%{transform:scale(1.08)}}@keyframes mvFlash{40%{background:#FCE7F7}}
@keyframes mvUnfold{from{opacity:0;transform:scaleY(.6)}}@keyframes mvLeft{from{opacity:0;transform:translateX(16px)}}@keyframes mvKen{to{transform:scale(1.08);background-position:60% 40%}}
@keyframes mvSpinIn{from{opacity:0;transform:rotate(-180deg) scale(.5)}}@keyframes mvType{from{max-width:0}to{max-width:100%}}@keyframes mvFade{from{opacity:0}}
@keyframes mvTextGlow{50%{text-shadow:0 0 12px rgba(193,60,168,.6)}}@keyframes mvBounce{50%{transform:translateY(-4px)}}@keyframes mvFloat{50%{transform:translateY(-6px)}}
@keyframes mvReveal{from{max-height:0;opacity:0}to{max-height:200px}}@keyframes mvTwinkle{50%{opacity:.15}}@keyframes mvSoftGlow{50%{box-shadow:0 0 14px rgba(14,140,140,.5)}}
@keyframes mvLetters{from{letter-spacing:.3em;opacity:0}}@keyframes mvBlurIn{from{filter:blur(6px);opacity:.3}}@keyframes mvBlink{50%{opacity:0}}
@keyframes mvBeat{20%{transform:scale(1.25)}40%{transform:scale(1)}}@keyframes mvRing{50%{outline-offset:6px}}"""

# Graphic slots: where an admin-uploaded image appears on the website. Empty slot = nothing shown.
SLOTS = {
    "homeBanner": "Banner across the top of the home grid",
    "glowArt": "Picture in the Glow page banner",
    "hushArt": "Picture in the Hush page banner",
    "notFoundArt": "Picture on the not-found page",
    "offlineArt": "Picture on the “back soon” page",
    "searchArt": "Picture on the empty search page",
    "profileCover": "Default cover for creators without one",
    "footerBadge": "Small badge next to the footer credit",
}
URL_RE = re.compile(r"^/media/[A-Za-z0-9]{1,40}\.(jpg|jpeg|png|webp|gif)$")
GROUPS = list(dict.fromkeys(p[1] for p in PLACES))
KEYS = {p[0] for p in PLACES}


def _merge(v: dict | None) -> dict:
    v = v or {}
    return {"enabled": bool(v.get("enabled", False)),
            "items": {p[0]: bool((v.get("items") or {}).get(p[0], False)) for p in PLACES},
            "graphics": {k: (u if isinstance(u := (v.get("graphics") or {}).get(k), str) and URL_RE.match(u) else None) for k in SLOTS}}


def settings(db: Session) -> dict:
    r = db.get(M.KV, ("motion", "settings")); return _merge(r.value if r else None)


def css(s: dict) -> str:
    """Only the CSS of switched-on places. Motion parts sit behind prefers-reduced-motion."""
    if not s["enabled"]: return ""
    on = [p for p in PLACES if s["items"][p[0]]]
    if not on: return ""
    still = "".join(p[4] for p in on if not p[4].startswith("M:"))
    moving = "".join(p[4][2:] for p in on if p[4].startswith("M:"))
    return still + (f"@media (prefers-reduced-motion:no-preference){{{KEYFRAMES}{moving}}}" if moving else "")


def graphic(s: dict, slot: str, base: str, alt: str = "", cls: str = "gfx") -> str:
    u = s["graphics"].get(slot) if s["enabled"] else None
    if not u: return ""
    import html
    return f'<img class="{cls}" src="{html.escape(u)}" alt="{html.escape(alt)}" loading="lazy">'


def _hist(db):
    r = db.get(M.KV, ("motion", "history")); return list((r.value or {}).get("items", [])) if r else []


def _save(db, new, who, action, detail):
    old = settings(db)
    db.merge(M.KV(ns="motion", key="history", value={"items": ([{"at": int(time.time() * 1000), "by": who, "value": old}] + _hist(db))[:10]}))
    db.merge(M.KV(ns="motion", key="settings", value=new)); audit(db, who, action, detail[:300]); db.commit()


def _view(db):
    s = settings(db)
    return {**s, "places": [{"key": k, "group": g, "where": w, "what": d, "motion": c.startswith("M:")} for k, g, w, d, c in PLACES],
            "groups": GROUPS, "slots": [{"key": k, "where": v} for k, v in SLOTS.items()],
            "history": [{"at": h["at"], "by": h["by"], "on": sum(h["value"].get("items", {}).values())} for h in _hist(db)]}


@router.get("/admin/motion")
def get_motion(a: M.User = Depends(CFG), db: Session = Depends(get_db)): return _view(db)


@router.put("/admin/motion")
def put_motion(b: dict, a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    s = settings(db)
    for k, v in b.items():
        if k == "enabled":
            if not isinstance(v, bool): raise HTTPException(400, "enabled must be true/false")
            s["enabled"] = v
        elif k == "items":
            if not isinstance(v, dict) or any(x not in KEYS or not isinstance(y, bool) for x, y in v.items()): raise HTTPException(400, "items: {place key: true/false}")
            s["items"].update(v)
        elif k == "groups":
            if not isinstance(v, dict) or any(x not in GROUPS or not isinstance(y, bool) for x, y in v.items()): raise HTTPException(400, f"groups: {{{', '.join(GROUPS)}: true/false}}")
            for g, on in v.items(): s["items"].update({p[0]: on for p in PLACES if p[1] == g})
        elif k == "graphics":
            if not isinstance(v, dict) or any(x not in SLOTS for x in v): raise HTTPException(400, f"graphics: slots are {', '.join(SLOTS)}")
            for x, u in v.items():
                if u is not None and (not isinstance(u, str) or not URL_RE.match(u)): raise HTTPException(400, "Upload the image first (POST /media), then use its /media/… URL")
                s["graphics"][x] = u
        else: raise HTTPException(400, f"Unknown setting: {k}")
    _save(db, s, a.handle, "motion.settings", str(b)); return _view(db)


@router.post("/admin/motion/rollback")
def rollback(a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    h = _hist(db)
    if not h: raise HTTPException(409, "Nothing to roll back to")
    _save(db, _merge(h[0]["value"]), a.handle, "motion.rollback", f"restored version from {h[0]['by']}")
    db.merge(M.KV(ns="motion", key="history", value={"items": h[1:]})); db.commit(); return _view(db)
