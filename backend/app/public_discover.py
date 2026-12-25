"""Public website: Watch, Trending, Categories, Communities and embeds (owner docs B 58 + 61; Watch… ported from 4386bad1). Both OFF: 404.
features["publicSite.discover"]  /watch /trending /categories /c/<interest> /communities   always noindex
features["publicSite.embed"]     /embed/p/<id>: one public Drop for an <iframe> on another website
Public, published Drops of visible people known to be adults (a date of birth is on record); categories are the app's own fixed list. An embed also needs the author's own "show me in search engines" choice,
because it puts their Drop on websites they don't know. A Hood is listed only when its owner chose the same. Hush content, Moods, Blinks, closed or approval-only Hoods and member lists are never here.
For many visitors: the heavy part (which Drops) is worked out once in 5 minutes for everybody; who may be seen is checked fresh on every visit."""
from fastapi import Depends, Query, Request
from fastapi.responses import HTMLResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from . import models as M, public_site as S
from .adult import is_known_adult
from .cache import cache
from .db import get_db
from .early_access import not_early
from .leaving import gone_for
from .routes_onboarding import INTERESTS

E, router, page, not_found = S.E, S.router, S.page, S.not_found
PAGE, KEEP, DAY = 24, 300, 86_400_000
def public(db: Session) -> tuple: return (M.Post.hidden.is_(False), M.Post.publish_at.is_(None), M.Post.audience == "public", *not_early(db))      # not_early: its fans pay to see it first


def on(db: Session, key: str) -> bool:
    from .config_resolver import resolve
    return resolve(db, None)["features"].get(key) is True
def discover_on(db: Session) -> bool: return on(db, "publicSite.discover")
def embed_on(db: Session) -> bool: return on(db, "publicSite.embed")


def shown(u: M.User | None) -> bool: return not gone_for(None, u) and S._visible_user(u) and is_known_adult(u)      # gone_for: missing, suspended, erased or leaving


def _ids(db: Session, key: str, q) -> list[str]:
    """Ids for one page, with spares. Looks further back when many in a row may not be shown, but never past 10 batches."""
    def find():
        out: list[str] = []; n = PAGE * 4
        for i in range(10):
            ids = list(db.scalars(q.limit(n).offset(i * n))); out += [p.id for p, _ in _items(db, ids, n)]
            if len(out) >= PAGE * 2 or len(ids) < n: break
        return out
    return cache.get_or_set(f"site:d:{key}", KEEP, find)


def _items(db: Session, ids: list[str], most: int = PAGE) -> list:
    rows = {p.id: p for p in db.scalars(select(M.Post).where(M.Post.id.in_(ids or [""]), *public(db)))}
    who = {u.id: u for u in db.scalars(select(M.User).where(M.User.id.in_({p.author_id for p in rows.values()} or {""})))}
    return [(rows[i], who[rows[i].author_id]) for i in ids if i in rows and shown(who.get(rows[i].author_id))][:most]


def _poster(p: M.Post) -> str | None: return next((m.get("poster") for m in (p.media or []) if isinstance(m, dict) and m.get("poster")), None)


def _views(n: int) -> str: return f"{n / 1e7:.1f} crore views" if n >= 10_000_000 else f"{n / 1e5:.1f} lakh views" if n >= 100_000 else f"{n:,} views" if n != 1 else "1 view"      # Indian units


def _ago(at: int) -> str:
    d = max(0, (M.now_ms() - int(at or 0)) // 1000)
    for n, w in ((31_536_000, "year"), (2_592_000, "month"), (604_800, "week"), (86_400, "day"), (3_600, "hour"), (60, "minute")):
        if d >= n: k = d // n; return f"{k} {w}{'s' if k > 1 else ''} ago"
    return "just now"


def _cards(c: dict, items: list) -> str:
    """Video cards (owner 21 Dec: a video-site layout in LoopVib's own look): picture, title, channel and real views."""
    out = []
    for p, u in items:
        video = p.media_kind == "video"; img = _poster(p) if video else p.media_url; words = E((p.text or ("Video" if video else "Post"))[:110])
        pic = f'<img src="{E(img)}" alt="{words}" loading="lazy">' if img else f'<span class="vs-noimg">{words[:40]}</span>'
        face = E((u.name or "L")[:1].upper())
        dv = f' data-v="{E(p.media_url)}"' if video and p.media_url else ""
        out.append(f'<a class="vs-card" href="{E(c["base"])}/p/{E(p.id)}"><span class="vs-thumb"{dv}>{pic}{"<span class=vs-play aria-hidden=true>▶</span>" if video else ""}</span>'
                   f'<span class="vs-meta"><span class="vs-av" aria-hidden="true">{face}</span><span><span class="vs-title">{words}</span>'
                   f'<span class="vs-sub">{E(u.name)}{" ✓" if u.verified else ""}</span><span class="vs-sub">{_views(int(p.views or 0))} · {_ago(p.at)}</span></span></span></a>')
    return "".join(out)


VS_CSS = """main:has(.vs){max-width:1440px;width:100%;padding-left:16px;padding-right:16px}.vs{display:grid;grid-template-columns:200px 1fr;gap:24px;max-width:1440px;margin:0 auto}.vs-side{position:sticky;top:12px;align-self:start;display:flex;flex-direction:column;gap:2px}
.vs-side a,.vs-side b{display:flex;align-items:center;gap:12px;padding:10px 14px;border-radius:10px;text-decoration:none;color:inherit;font-weight:500}.vs-side b{background:rgba(27,42,122,.10);font-weight:700}
.vs-side a:hover{background:rgba(127,127,127,.12)}.vs-chips{display:flex;flex-wrap:nowrap;gap:8px;overflow-x:auto;padding:4px 0 14px;scrollbar-width:none}.vs-chips a,.vs-chips b{flex:0 0 auto;padding:6px 14px;border-radius:999px;background:rgba(127,127,127,.14);text-decoration:none;color:inherit;font-size:14px;white-space:nowrap}
.vs-chips b{background:#1B2A7A;color:#fff}.vs-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:22px 16px}.vs-card{text-decoration:none;color:inherit;display:block}
.vs-thumb{position:relative;display:block;aspect-ratio:16/9;border-radius:12px;overflow:hidden;background:#111827}.vs-thumb img{width:100%;height:100%;object-fit:cover;display:block}
.vs-noimg{display:flex;align-items:center;justify-content:center;height:100%;padding:12px;color:#fff;font-weight:600;text-align:center;background:linear-gradient(135deg,#1B2A7A,#C13CA8)}
.vs-play{position:absolute;right:8px;bottom:8px;background:rgba(0,0,0,.72);color:#fff;font-size:11px;padding:3px 7px;border-radius:6px}
.vs-meta{display:flex;gap:10px;margin-top:10px}.vs-av{flex:0 0 36px;height:36px;border-radius:50%;background:linear-gradient(135deg,#1B2A7A,#C13CA8);color:#fff;display:flex;align-items:center;justify-content:center;font-weight:700}
.vs-title{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;font-weight:600;line-height:1.35}.vs-sub{display:block;font-size:13px;opacity:.7;line-height:1.4}
.vs-head h1{margin:0 0 4px;font-size:22px}.vs-head p{margin:0 0 12px;opacity:.7}.vs-cat{display:flex;align-items:center;justify-content:center;aspect-ratio:16/9;border-radius:12px;font-weight:700;color:#fff;text-decoration:none;background:linear-gradient(135deg,#1B2A7A,#0E8C8C)}
.vs-hood{padding:16px;border-radius:12px;background:rgba(127,127,127,.10)}
.vs>section{min-width:0}.vs-len{position:absolute;right:6px;bottom:6px;background:#000c;color:#fff;font-size:12px;font-weight:700;padding:1px 6px;border-radius:6px}.vs-prev{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}.vs-hr{border:0;border-top:1px solid #8884;margin:10px 0}.vs-you{font-weight:700;padding:6px 14px}.vs-h2{font-size:20px;margin:18px 0 10px}.vs-shelf{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(160px,180px);gap:12px;overflow-x:auto;padding-bottom:8px;margin-bottom:8px}.vs-shelf .vs-thumb{aspect-ratio:9/16}.vs-more{height:1px}.vs-tabs{display:flex;gap:6px;margin:12px 0;border-bottom:1px solid #D9DCEB}.vs-tabs a,.vs-tabs b{padding:10px 14px;text-decoration:none;color:inherit;font-weight:600}.vs-tabs b{border-bottom:3px solid #2F6BFF}.vs-chan{display:flex;gap:16px;align-items:center;margin-bottom:8px}.vs-chan .vs-av{width:72px;height:72px;font-size:30px}.vs-banner{height:140px;border-radius:16px;background:linear-gradient(135deg,#1B2A7A,#7C5CFF);margin-bottom:16px}.vs-follow{background:#2F6BFF;color:#fff;border-radius:99px;padding:8px 16px;text-decoration:none;font-weight:700}@media (min-width:1100px){.vs:has(.vs-ad){grid-template-columns:200px minmax(0,1fr) 220px}.vs-ad{position:sticky;top:12px;align-self:start;min-height:420px}}.vs-ad{border:1px solid #D9DCEB;border-radius:14px;padding:14px;display:flex;flex-direction:column;gap:6px}.vs-ad small{color:#6B7090;font-weight:600}.vs-ad p{margin:0;font-size:14px}.vs-adbtn{margin-top:6px;align-self:start;background:#2F6BFF;color:#fff;padding:8px 14px;border-radius:99px;text-decoration:none;font-weight:700}.vs>section{min-width:0}@media (max-width:860px){.vs{grid-template-columns:minmax(0,1fr)}.vs-grid{grid-template-columns:minmax(0,1fr)}.vs-side{position:static;flex-direction:row;flex-wrap:nowrap;overflow-x:auto}.vs-side a,.vs-side b{padding:8px 12px;white-space:nowrap}}
@media (prefers-color-scheme:dark){body{background:#0B0F1A;color:#E8EAF2}header.top,footer{background:#0B0F1A;color:#E8EAF2;border-color:#1F2535}header.top a,footer a{color:#C9CEFF}header.top a.brand{color:#fff}header.top input{background:#151B2B;color:#E8EAF2;border-color:#2A3247}.vs-side b{background:rgba(255,255,255,.12)}.vs-chips b{background:#E8EAF2;color:#0B0F1A}}"""
MENU = (("watch", "Watch", "▶"), ("flicks", "Flicks", "▮"), ("trending", "Trending", "↗"), ("categories", "Categories", "▦"), ("communities", "Communities", "◎"))


def _site_ad(db: Session | None, page: str = "") -> str:
    """vl9 21 Dec: one of our own ads (house ads) on the public video website: only ads the admin ticked "site" for, only while ads are live
    (Promotion Centre master switch). No sign-in, so nothing about the visitor is used: no targeting, no tracking, no paid campaigns."""
    if db is None: return ""
    web = getattr(__import__("app.next_ads", fromlist=["x"]), "web_serve", None)      # vl4's one ad engine for the website (webAds, OFF): house + advertiser campaigns
    if web and page and (w := (web(f"web_{page}", db) or {}).get("ad")):
        u = w.get("url") or ""; u = u if u.startswith("https://") else ""; slot = E(str(w.get("slot") or f"web_{page}")); i = E(str(w.get("id") or "")); t = E(str(w.get("token") or ""))
        go = f'<a class="vs-adbtn" href="{E(u)}" rel="sponsored noopener" data-ev="click">{E(w.get("cta") or "Learn more")}</a>' if u else ""
        return (f'<aside class="vs-ad" aria-label="Sponsored" data-slot="{slot}" data-id="{i}" data-t="{t}"><small>{E(w.get("label") or "Sponsored")}</small><b>{E(w.get("title") or "")}</b>'
                f'{"<p>" + E(w.get("body")) + "</p>" if w.get("body") else ""}{go}</aside>'
                '<script>(()=>{const a=document.querySelector(".vs-ad[data-t]");if(!a)return;const s=k=>fetch("/ads/web/"+a.dataset.slot+"/"+a.dataset.id+"/event",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({type:k,token:a.dataset.t}),keepalive:true}).catch(()=>{});s("impression");a.querySelector("[data-ev]")?.addEventListener("click",()=>s("click"))})()</script>')
    from .promo_settings import live
    if not live(db): return ""
    ads = [a for a in db.scalars(select(M.Ad).where(M.Ad.active == True)) if f"site_{page}" in (a.places or [])]  # noqa: E712
    if not ads: return ""
    a = ads[int(M.now_ms() // 60000) % len(ads)]; __import__("app.house_ads", fromlist=["count"]).count(a.id)
    url = a.url if (a.url or "").startswith("https://") else ""
    btn = f'<a class="vs-adbtn" href="{E(url)}" rel="sponsored noopener">{E(a.cta or "Learn more")}</a>' if url else ""
    return (f'<aside class="vs-ad" aria-label="Sponsored"><small>Sponsored · {E(a.sponsor)}</small><b>{E(a.title)}</b>'
            f'{f"<p>{E(a.body)}</p>" if a.body else ""}{btn}</aside>')


def _you(db: Session | None, c: dict) -> str:
    """The signed-in parts (subscriptions, history, playlists, watch later, upload, notifications) live in the web app or the app: one copy only.
    Links go to the web app while the admin has it live, else to the page with the app."""
    if db is None: return ""
    from . import web_properties as WP
    w = WP.state(db)["webapp"]; live = on(db, "publicSite.webApp") and WP.live(w)
    go = (lambda s: f'{E(w["url"])}?s={s}') if live else (lambda s: f'{E(c["base"])}/')
    rows = (("Subscriptions", "Following", "◉"), ("History", "History", "↺"), ("Playlists", "Collections", "≡"), ("Watch later", "Saved", "⏱"), ("Upload", "Create", "+"), ("Notifications", "Notifications", "🔔"))
    return '<hr class="vs-hr"><span class="vs-you">You</span>' + "".join(f'<a href="{go(s)}" rel="nofollow"><span aria-hidden="true">{i}</span>{n}</a>' for n, s, i in rows)


CARD_JS = ("(()=>{const f=s=>{s=Math.round(s);const h=s/3600|0,m=(s%3600)/60|0,x=String(s%60).padStart(2,'0');return h?h+':'+String(m).padStart(2,'0')+':'+x:m+':'+x};"
           "const io=new IntersectionObserver(es=>es.forEach(e=>{if(!e.isIntersecting)return;io.unobserve(e.target);const t=e.target,v=document.createElement('video');"
           "v.preload='metadata';v.muted=true;v.src=t.dataset.v;v.onloadedmetadata=()=>{if(isFinite(v.duration)&&v.duration>0){const b=document.createElement('span');b.className='vs-len';b.textContent=f(v.duration);t.appendChild(b)}v.removeAttribute('src');v.load()}}),{rootMargin:'200px'});"
           "document.querySelectorAll('.vs-thumb[data-v]').forEach(t=>{io.observe(t);if(matchMedia('(hover:hover)').matches&&!matchMedia('(prefers-reduced-motion:reduce)').matches){let p;"
           "t.addEventListener('mouseenter',()=>{p=document.createElement('video');p.className='vs-prev';p.muted=true;p.playsInline=true;p.src=t.dataset.v;p.play().catch(()=>{});t.appendChild(p)});"
           "t.addEventListener('mouseleave',()=>{p&&p.remove();p=null})}})})()")


def _show(req: Request, here: str, path: str, title: str, about: str, cards: str, empty: str, chip: str = "", db: Session | None = None, top: str = "", after: str = "", tabs: str = "", index: bool = False) -> HTMLResponse:
    """One layout for every discover page: menu on the left, topics on top, a grid of cards (owner 21 Dec, LoopVib's own look)."""
    from urllib.parse import quote
    c = S.cfg(req); b = E(c["base"])
    you = _you(db, c)
    side = "".join(f'<b aria-current="page"><span aria-hidden="true">{i}</span>{n}</b>' if k == here else f'<a href="{b}/{k}"><span aria-hidden="true">{i}</span>{n}</a>' for k, n, i in MENU)
    chips = ('<b>All</b>' if here in ("watch", "trending") else f'<a href="{b}/watch">All</a>') + "".join(f'<b>{E(n)}</b>' if n == chip else f'<a href="{b}/c/{E(quote(n, safe=""))}">{E(n)}</a>' for n in INTERESTS)
    grid = cards or f'<p class="muted">{E(empty)}</p>'
    nav = tabs or f'<nav class="vs-chips" aria-label="Topics">{chips}</nav>'
    head = '' if tabs else f'<div class="vs-head"><h1>{E(title)}</h1><p>{E(about)}</p></div>'
    body = (f'<style>{VS_CSS}</style><div class="vs"><nav class="vs-side" aria-label="Browse">{side}{you}</nav><section>{head}'
            f'{nav}{top}<div class="vs-grid">{grid}</div>{after}<script>{CARD_JS}</script></section>{_site_ad(db, "categories" if here == "category" else here)}</div>')
    return page(req, f"{title} on LoopVib", about, body, path, index=index)


@router.get("/watch", response_class=HTMLResponse)
def watch(req: Request, page: int = Query(0, ge=0, le=40), part: int = Query(0, ge=0, le=1), lang: str = Query("", max_length=3), state: str = Query("", max_length=3), db: Session = Depends(get_db)):
    if not discover_on(db): return not_found(req)
    from . import site_extras as X
    c = S.cfg(req); narrow = X.watch_where(db, lang, state); vids = select(M.Post.id).where(or_(M.Post.media_kind == "video", M.Post.kind == "motion"), *public(db), *narrow).order_by(M.Post.at.desc(), M.Post.id)
    page_ids: list = []
    if narrow and not page: page_ids = list(db.scalars(vids.limit(PAGE * 2)))      # a language or state: fresh, not the shared cache
    if page:      # the next screenful as the page is scrolled (vl9 21 Dec): only the cards, no cache, never past 40 pages
        cards = _cards(c, _items(db, list(db.scalars(vids.offset(page * PAGE).limit(PAGE * 2)))))
        return HTMLResponse(cards, headers={"X-Robots-Tag": "noindex"}) if part else _show(req, "watch", f"/watch?page={page}", "Watch", "More public videos.", cards, "No more videos.", db=db)
    shorts = _items(db, _ids(db, "shorts", select(M.Post.id).where(M.Post.kind == "motion", *public(db)).order_by(M.Post.at.desc())), 12)
    shelf = X.filters(db, c, lang, state) + X.watch_shelves(db, c, _items, _cards) + ((f'<h2 class="vs-h2">Flicks</h2><div class="vs-shelf">{_cards(c, shorts)}</div><h2 class="vs-h2">Videos</h2>') if shorts and not narrow else "")
    more = f'<div class="vs-more" data-next="{E(c["base"])}/watch?part=1&amp;page=1"></div><script>{MORE_JS}</script>'
    return _show(req, "watch", "/watch", "Watch", "New public videos and Flicks. Open one to play it.", _cards(c, _items(db, page_ids if narrow else _ids(db, "watch", vids))), "No public videos yet.", db=db, top=shelf, after=more)


MORE_JS = ("(()=>{const m=document.querySelector('.vs-more');if(!m||!('IntersectionObserver'in window))return;let n=1,busy=false;"
           "const io=new IntersectionObserver(async e=>{if(!e[0].isIntersecting||busy)return;busy=true;"
           "const r=await fetch(m.dataset.next.replace(/page=\\d+/,'page='+n)).catch(()=>null);const h=r&&r.ok?await r.text():'';"
           "if(!h.trim()){io.disconnect();return}document.querySelector('.vs-grid').insertAdjacentHTML('beforeend',h);n++;busy=false},{rootMargin:'600px'});io.observe(m)})()")


@router.get("/trending", response_class=HTMLResponse)
def trending(req: Request, db: Session = Depends(get_db)):
    if not discover_on(db): return not_found(req)
    since = M.now_ms() - 7 * DAY
    ids = _ids(db, "trending", select(M.PostReaction.post_id).join(M.Post, M.Post.id == M.PostReaction.post_id).where(M.Post.at >= since, *public(db)).group_by(M.PostReaction.post_id).order_by(func.count().desc(), M.PostReaction.post_id))
    return _show(req, "trending", "/trending", "Trending this week", "Public Drops from the last 7 days with the most reactions.", _cards(S.cfg(req), _items(db, ids)), "Nothing is trending yet.", db=db)


@router.get("/categories", response_class=HTMLResponse)
def categories(req: Request, db: Session = Depends(get_db)):
    if not discover_on(db): return not_found(req)
    from urllib.parse import quote
    c = S.cfg(req); cards = "".join(f'<a class="vs-cat" href="{E(c["base"])}/c/{E(quote(n, safe=""))}">{E(n)}</a>' for n in INTERESTS)   # the app's own list: what people type themselves is never a heading here
    return _show(req, "categories", "/categories", "Categories", "Browse public Drops by interest.", cards, "", db=db)


@router.get("/c/{name}", response_class=HTMLResponse)
def category(name: str, req: Request, db: Session = Depends(get_db)):
    if not discover_on(db) or name not in INTERESTS: return not_found(req)      # made-up names never reach the posts table or fill the cache
    from urllib.parse import quote
    ids = _ids(db, f"c:{name}", select(M.Post.id).where(M.Post.interest == name, *public(db)).order_by(M.Post.at.desc()))
    return _show(req, "category", f"/c/{quote(name, safe='')}", name, f"Public Drops about {name}.", _cards(S.cfg(req), _items(db, ids)), "No public Drops here yet.", chip=name, db=db)


@router.get("/communities", response_class=HTMLResponse)
def communities(req: Request, db: Session = Depends(get_db)):
    if not discover_on(db): return not_found(req)
    rows = db.execute(select(M.Town, M.User).join(M.User, M.User.id == M.Town.owner_id).where(M.Town.open.is_(True), M.Town.approval.is_(False), M.Town.suspended.is_(False),
        S.chose_search()).order_by(M.Town.name, M.Town.id).limit(60)).all()
    cards = "".join(f'<div class="vs-hood"><b>{E(t.name)}</b><p class="muted">{E((t.about or "")[:140])}</p></div>' for t, u in rows if S.indexable_user(u) and shown(u))
    return _show(req, "communities", "/communities", "Communities", "Open Hoods that anyone can join in the LoopVib app.", cards, "No open Hoods yet.", db=db)


# ---------------- embeds
def embeddable(p: M.Post | None, u: M.User | None) -> bool: return S._post_ok(p) and S.indexable_user(u) and shown(u)

EMBED_OFF = "embed_off"      # L1468 (11 Dec): the author turns embedding off for one Drop; KV key = the post id, erased with the Drop (BY_POST)


def embed_allowed(db: Session, p: M.Post | None, u: M.User | None) -> bool:
    """embeddable(), and the author hasn't turned embedding off for this Drop."""
    return embeddable(p, u) and db.get(M.KV, (EMBED_OFF, p.id)) is None


def snippet(req: Request, db: Session, p: M.Post, u: M.User) -> str:
    """The code to copy, on the Drop's own page."""
    if not embed_on(db) or not embed_allowed(db, p, u): return ""
    code = f'<iframe src="{S.cfg(req)["base"]}/embed/p/{p.id}" width="400" height="560" style="border:0" loading="lazy" title="LoopVib post"></iframe>'
    return f"<details class='card'><summary>Put this Drop on your website</summary><p><code>{E(code)}</code></p></details>"


@router.get("/embed/p/{pid}", response_class=HTMLResponse)
def embed(pid: str, req: Request, db: Session = Depends(get_db)):
    p = db.get(M.Post, pid[:40]) if embed_on(db) else None; u = db.get(M.User, p.author_id) if p else None
    ok = embed_allowed(db, p, u); c = S.cfg(req)
    if not ok: inner = "<p>This Drop isn't available.</p>"
    else:
        poster = _poster(p) if p.media_kind == "video" else None
        media = "" if not p.media_url else (f'<video src="{E(p.media_url)}" controls playsinline preload="none"' + (f' poster="{E(poster)}"' if poster else "") + "></video>") if p.media_kind == "video" else f'<img src="{E(p.media_url)}" alt="{E((p.text or "Drop")[:100])}">'
        inner = f'{media}<p>{E((p.text or "")[:300])}</p><p><a href="{E(c["base"])}/p/{E(p.id)}" target="_blank" rel="noopener">{E(u.name)} {E(u.handle)} on LoopVib</a></p>'
    # no script, form or cookie on this page, so being framed by another website can't be used against a visitor
    return HTMLResponse('<!doctype html><html lang="en-IN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>LoopVib Drop</title>'
                        "<style>body{margin:0;font:16px/1.5 system-ui,sans-serif;color:#0E1838;background:#fff}img,video{display:block;width:100%;max-height:420px;object-fit:contain;background:#0E1838}p{margin:12px 16px;overflow-wrap:anywhere}a{color:#1B2A7A}</style></head>"
                        f"<body>{inner}</body></html>", status_code=200 if ok else 404,
                        headers={"Cache-Control": "public, max-age=60", "X-Robots-Tag": "noindex", "Content-Security-Policy": "default-src 'none'; img-src 'self' https:; media-src 'self' https:; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors *"})


# ---------------- channel page (vl9 21 Dec: the video-site layout for a creator's public page; follow and the rest open in the app)
def channel(req: Request, db: Session, u: M.User, tab: str) -> HTMLResponse:
    c = S.cfg(req); h = u.handle.lstrip("@"); base = f'{E(c["base"])}/@{E(h)}'
    q = select(M.Post.id).where(M.Post.author_id == u.id, *public(db))
    q = q.where(M.Post.kind == "motion") if tab == "flicks" else q.where(M.Post.media_kind == "video", M.Post.kind != "motion") if tab == "videos" else q
    followers = db.scalar(select(func.count()).select_from(M.Edge).where(M.Edge.kind == "follow", M.Edge.target == u.id)) or 0
    tabs = "".join(f'<b aria-current="page">{n}</b>' if k == tab else f'<a href="{base}?tab={k}">{n}</a>' for k, n in (("all", "All"), ("videos", "Videos"), ("flicks", "Flicks"), ("about", "About")))
    head = (f'<div class="vs-banner" aria-hidden="true"></div><div class="vs-chan"><span class="vs-av" aria-hidden="true">{E((u.name or "L")[:1].upper())}</span>'
            f'<div><h1 style="margin:0">{E(u.name)}{" ✓" if u.verified else ""}</h1><p class="muted" style="margin:2px 0">{E(u.handle)} · {followers:,} followers</p>'
            f'{S.in_web_app(db, "CreatorProfile", u.id, "Follow in LoopVib")}</div></div><nav class="vs-tabs" aria-label="Channel">{tabs}</nav>')
    cards = f'<p>{E((u.bio or "No about text yet.")[:600])}</p>' if tab == "about" else _cards(c, _items(db, list(db.scalars(q.order_by(M.Post.at.desc()).limit(PAGE * 2)))))
    return _show(req, "", f"/@{h}" + ("" if tab == "all" else f"?tab={tab}"), u.name or h, (u.bio or "")[:160], cards, "No public posts yet.", db=db, tabs=head, index=S.indexable_user(u) and tab == "all")


# ---------------- one video (vl9 21 Dec): big player, title, channel, views, date, description; "Up next" beside it on computers, under it on phones
def video_page(req: Request, db: Session, p: M.Post, u: M.User, media: str, reacts: int | None, comments: int, when, ld_head: list) -> HTMLResponse:
    from . import site_extras as X
    c = S.cfg(req); h = u.handle.lstrip("@")
    q = select(M.Post.id).where(M.Post.id != p.id, or_(M.Post.media_kind == "video", M.Post.kind == "motion"), *public(db))
    near = list(db.scalars((q.where(M.Post.interest == p.interest) if p.interest else q).order_by(M.Post.at.desc()).limit(PAGE)))
    if len(near) < 6: near += [i for i in db.scalars(q.order_by(M.Post.at.desc()).limit(PAGE)) if i not in near]
    nums = " · ".join(x for x in (_views(int(p.views or 0)), when.strftime("%d %b %Y"), None if reacts is None else f"{reacts:,} likes", f"{comments:,} comments") if x)
    tags = " ".join(f"#{E(t)}" for t in (p.tags or []) if isinstance(t, str))
    main = (f'<section class="vs-watch">{media or "<div class=vs-noplayer>This post has no video.</div>"}<h1 class="vs-vt">{E((p.text or "Video")[:140])}</h1>'
            f'<div class="vs-chan"><span class="vs-av" aria-hidden="true">{E((u.name or "L")[:1].upper())}</span><div><a href="{E(c["base"])}/@{E(h)}"><b>{E(u.name)}{" ✓" if u.verified else ""}</b></a>'
            f'<p class="muted" style="margin:0">{E(u.handle)}</p></div>{S.in_web_app(db, "CreatorProfile", u.id, "Follow")}</div>'
            f'{X.tools(db)}{X.chapters(db, p)}<div class="vs-desc"><b>{E(nums)} · {_ago(p.at)}</b><p>{E(p.text or "")}</p><p class="muted">{tags}</p><p class="muted">Like, comment, save and share in the LoopVib app.</p></div>{X.transcript(db, p)}</section>')
    rows = db.execute(select(M.Comment, M.User).join(M.User, M.User.id == M.Comment.by).where(M.Comment.post_id == p.id, M.Comment.held.is_(False), M.Comment.reply_to.is_(None))
                      .order_by(M.Comment.pinned.desc(), M.Comment.at.desc()).limit(40)).all()
    shown_c = [(x, w) for x, w in rows if S.indexable_user(w) and shown(w)][:20]      # only people who chose to be public; the rest are counted, never named
    main += (f'<section class="vs-comments" aria-label="Comments"><h2 class="vs-h2">{comments:,} comments</h2>'
             + "".join(f'<div class="vs-cm"><span class="vs-av" aria-hidden="true">{E((w.name or "L")[:1].upper())}</span><div><b>{E(w.name)}</b> <span class="muted">{_ago(x.at)}</span><p>{E((x.text or "")[:500])}</p></div></div>' for x, w in shown_c)
             + f'{S.in_web_app(db, "PostDetail", p.id, "Add a comment in LoopVib")}</section>')
    side = f'<aside class="vs-next" aria-label="Up next"><h2 class="vs-h2">Up next</h2>{_cards(c, _items(db, near, 12))}</aside>'
    body = f'<style>{VS_CSS}{WATCH_CSS}</style><div class="vs-one"><div>{main}</div>{side}</div>'
    return S.page(req, f"{(p.text or 'Video')[:60]} · {u.name} on LoopVib", (p.text or f"A video by {u.name}")[:200], body, f"/p/{p.id}", index=S.indexable_user(u), ld=ld_head)


WATCH_CSS = (".vs-one{display:grid;grid-template-columns:minmax(0,1fr) 380px;gap:24px;max-width:1440px;margin:0 auto}.vs-watch video,.vs-watch img{width:100%;border-radius:14px;background:#000;aspect-ratio:16/9;object-fit:contain}"
             ".vs-noplayer{aspect-ratio:16/9;border-radius:14px;background:linear-gradient(135deg,#1B2A7A,#7C5CFF);color:#fff;display:grid;place-items:center}.vs-vt{font-size:22px;line-height:1.25;margin:12px 0}"
             ".vs-desc{background:#8882;border-radius:12px;padding:12px;margin-top:12px}.vs-desc p{margin:6px 0}.vs-next .vs-card{display:grid;grid-template-columns:168px minmax(0,1fr);gap:8px;margin-bottom:10px}"
             ".vs-next .vs-av{display:none}.vs-chan a{color:inherit;text-decoration:none}.vs-chap{display:flex;gap:6px;overflow-x:auto;margin:10px 0}.vs-chap button,.vs-at,.vs-tool{border:1px solid #8886;background:transparent;color:inherit;border-radius:99px;padding:6px 12px;cursor:pointer;font:inherit;white-space:nowrap}.vs-tools{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:8px 0}.vs-rep{display:inline}.vs-one.wide{grid-template-columns:minmax(0,1fr)}.vs-state select{font:inherit;padding:6px;border-radius:8px}.vs-cm{display:flex;gap:10px;margin:12px 0}.vs-cm p{margin:2px 0}main:has(.vs-one){max-width:1440px;width:100%}@media (max-width:1000px){.vs-one{grid-template-columns:minmax(0,1fr)}}")



# ---------------- Flicks: one short video per screen, swipe or scroll up (vl9 21 Dec)
@router.get("/flicks", response_class=HTMLResponse)
def flicks(req: Request, db: Session = Depends(get_db)):
    if not discover_on(db): return not_found(req)
    c = S.cfg(req); items = _items(db, _ids(db, "shorts", select(M.Post.id).where(M.Post.kind == "motion", *public(db)).order_by(M.Post.at.desc())), PAGE)
    one = lambda p, u: ('<article class="fl-one">' + (f'<video src="{E(p.media_url)}" muted loop playsinline preload="none"' + (f' poster="{E(_poster(p))}"' if _poster(p) else "") + '></video>' if p.media_url else f'<div class="vs-noplayer">{E((p.text or "Flick")[:60])}</div>')
                        + f'<div class="fl-meta"><a href="{E(c["base"])}/@{E(u.handle.lstrip("@"))}"><b>{E(u.name)}</b></a><p>{E((p.text or "")[:140])}</p><a href="{E(c["base"])}/p/{E(p.id)}">Open</a></div></article>')
    feed = "".join(one(p, u) for p, u in items) or '<p class="muted">No Flicks yet.</p>'
    js = ("(()=>{const io=new IntersectionObserver(es=>es.forEach(e=>{const v=e.target.querySelector('video');if(!v)return;"
          "if(e.isIntersecting){v.play().catch(()=>{})}else v.pause()}),{threshold:.6});document.querySelectorAll('.fl-one').forEach(a=>io.observe(a));"
          "document.querySelectorAll('.fl-one video').forEach(v=>v.addEventListener('click',()=>{v.muted=!v.muted}))})()")
    css = (".fl{height:calc(100vh - 120px);overflow-y:auto;scroll-snap-type:y mandatory;display:grid;justify-content:center;gap:16px}"
           ".fl-one{scroll-snap-align:center;position:relative;height:calc(100vh - 140px);aspect-ratio:9/16;max-width:100%;border-radius:16px;overflow:hidden;background:#000}"
           ".fl-one video,.fl-one .vs-noplayer{width:100%;height:100%;object-fit:cover;aspect-ratio:auto}.fl-meta{position:absolute;left:0;right:0;bottom:0;padding:14px;color:#fff;background:linear-gradient(transparent,#000c)}"
           ".fl-meta a{color:#fff}.fl-meta p{margin:4px 0}")
    return _show(req, "flicks", "/flicks", "Flicks", "Short videos. Scroll up for the next one; tap a video for sound.", "", "", db=db, top=f'<style>{css}</style><h1 class="vs-h2">Flicks</h1><div class="fl">{feed}</div><script>{js}</script>', tabs=" ")
