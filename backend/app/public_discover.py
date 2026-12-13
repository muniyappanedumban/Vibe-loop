"""Public website: Watch, Trending, Categories, Communities and embeds (owner docs B 58 + 61; Watch… ported from 4386bad1). Both OFF: 404.
features["publicSite.discover"]  /watch /trending /categories /c/<interest> /communities   always noindex
features["publicSite.embed"]     /embed/p/<id>: one public Drop for an <iframe> on another website
Public, published Drops of visible people known to be adults (a date of birth is on record); categories are the app's own fixed list. An embed also needs the author's own "show me in search engines" choice,
because it puts their Drop on websites they don't know. A Hood is listed only when its owner chose the same. Hush content, Moods, Blinks, closed or approval-only Hoods and member lists are never here.
For many visitors: the heavy part (which Drops) is worked out once in 5 minutes for everybody; who may be seen is checked fresh on every visit."""
from fastapi import Depends, Request
from fastapi.responses import HTMLResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from . import models as M, public_site as S
from .adult import is_known_adult
from .cache import cache
from .db import get_db
from .leaving import gone_for
from .routes_onboarding import INTERESTS

E, router, page, not_found = S.E, S.router, S.page, S.not_found
PAGE, KEEP, DAY = 24, 300, 86_400_000
PUBLIC = (M.Post.hidden.is_(False), M.Post.publish_at.is_(None), M.Post.audience == "public")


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
    rows = {p.id: p for p in db.scalars(select(M.Post).where(M.Post.id.in_(ids or [""]), *PUBLIC))}
    who = {u.id: u for u in db.scalars(select(M.User).where(M.User.id.in_({p.author_id for p in rows.values()} or {""})))}
    return [(rows[i], who[rows[i].author_id]) for i in ids if i in rows and shown(who.get(rows[i].author_id))][:most]


def _poster(p: M.Post) -> str | None: return next((m.get("poster") for m in (p.media or []) if isinstance(m, dict) and m.get("poster")), None)


def _cards(c: dict, items: list) -> str:
    out = []
    for p, u in items:
        video = p.media_kind == "video"; img = _poster(p) if video else p.media_url
        pic = f'<img src="{E(img)}" alt="{E((p.text or "Drop")[:80])}" loading="lazy" width="320" height="320">' if img else ""
        out.append(f'<a class="card post" href="{E(c["base"])}/p/{E(p.id)}">{pic}<p>{E((p.text or "")[:120])}</p><p class="muted">{E(u.name)} {E(u.handle)}{" (video)" if video else ""}</p></a>')
    return "".join(out)


def _show(req: Request, here: str, path: str, title: str, about: str, cards: str, empty: str) -> HTMLResponse:
    c = S.cfg(req)
    nav = " ".join(f"<b>{n}</b>" if k == here else f'<a href="{E(c["base"])}/{k}">{n}</a>' for k, n in (("watch", "Watch"), ("trending", "Trending"), ("categories", "Categories"), ("communities", "Communities")))
    return page(req, f"{title} on VibeLoop", about, f"<h1>{E(title)}</h1><p>{nav}</p><p class='muted'>{E(about)}</p><div class='grid'>{cards or f'<p class=muted>{E(empty)}</p>'}</div>", path, index=False)


@router.get("/watch", response_class=HTMLResponse)
def watch(req: Request, db: Session = Depends(get_db)):
    if not discover_on(db): return not_found(req)
    ids = _ids(db, "watch", select(M.Post.id).where(or_(M.Post.media_kind == "video", M.Post.kind == "motion"), *PUBLIC).order_by(M.Post.at.desc()))
    return _show(req, "watch", "/watch", "Watch", "New public videos and Flicks. Open one to play it.", _cards(S.cfg(req), _items(db, ids)), "No public videos yet.")


@router.get("/trending", response_class=HTMLResponse)
def trending(req: Request, db: Session = Depends(get_db)):
    if not discover_on(db): return not_found(req)
    since = M.now_ms() - 7 * DAY
    ids = _ids(db, "trending", select(M.PostReaction.post_id).join(M.Post, M.Post.id == M.PostReaction.post_id).where(M.Post.at >= since, *PUBLIC).group_by(M.PostReaction.post_id).order_by(func.count().desc(), M.PostReaction.post_id))
    return _show(req, "trending", "/trending", "Trending this week", "Public Drops from the last 7 days with the most reactions.", _cards(S.cfg(req), _items(db, ids)), "Nothing is trending yet.")


@router.get("/categories", response_class=HTMLResponse)
def categories(req: Request, db: Session = Depends(get_db)):
    if not discover_on(db): return not_found(req)
    from urllib.parse import quote
    c = S.cfg(req); cards = "".join(f'<a class="card" href="{E(c["base"])}/c/{E(quote(n, safe=""))}"><b>{E(n)}</b></a>' for n in INTERESTS)   # the app's own list: what people type themselves is never a heading here
    return _show(req, "categories", "/categories", "Categories", "Browse public Drops by interest.", cards, "")


@router.get("/c/{name}", response_class=HTMLResponse)
def category(name: str, req: Request, db: Session = Depends(get_db)):
    if not discover_on(db) or name not in INTERESTS: return not_found(req)      # made-up names never reach the posts table or fill the cache
    from urllib.parse import quote
    ids = _ids(db, f"c:{name}", select(M.Post.id).where(M.Post.interest == name, *PUBLIC).order_by(M.Post.at.desc()))
    return _show(req, "category", f"/c/{quote(name, safe='')}", name, f"Public Drops about {name}.", _cards(S.cfg(req), _items(db, ids)), "No public Drops here yet.")


@router.get("/communities", response_class=HTMLResponse)
def communities(req: Request, db: Session = Depends(get_db)):
    if not discover_on(db): return not_found(req)
    rows = db.execute(select(M.Town, M.User).join(M.User, M.User.id == M.Town.owner_id).where(M.Town.open.is_(True), M.Town.approval.is_(False), M.Town.suspended.is_(False),
        S.chose_search()).order_by(M.Town.name, M.Town.id).limit(60)).all()
    cards = "".join(f'<div class="card"><b>{E(t.name)}</b><p class="muted">{E((t.about or "")[:140])}</p></div>' for t, u in rows if S.indexable_user(u) and shown(u))
    return _show(req, "communities", "/communities", "Communities", "Open Hoods that anyone can join in the VibeLoop app.", cards, "No open Hoods yet.")


# ---------------- embeds
def embeddable(p: M.Post | None, u: M.User | None) -> bool: return S._post_ok(p) and S.indexable_user(u) and shown(u)

EMBED_OFF = "embed_off"      # L1468 (11 Dec): the author turns embedding off for one Drop; KV key = the post id, erased with the Drop (BY_POST)


def embed_allowed(db: Session, p: M.Post | None, u: M.User | None) -> bool:
    """embeddable(), and the author hasn't turned embedding off for this Drop."""
    return embeddable(p, u) and db.get(M.KV, (EMBED_OFF, p.id)) is None


def snippet(req: Request, db: Session, p: M.Post, u: M.User) -> str:
    """The code to copy, on the Drop's own page."""
    if not embed_on(db) or not embed_allowed(db, p, u): return ""
    code = f'<iframe src="{S.cfg(req)["base"]}/embed/p/{p.id}" width="400" height="560" style="border:0" loading="lazy" title="VibeLoop Drop"></iframe>'
    return f"<details class='card'><summary>Put this Drop on your website</summary><p><code>{E(code)}</code></p></details>"


@router.get("/embed/p/{pid}", response_class=HTMLResponse)
def embed(pid: str, req: Request, db: Session = Depends(get_db)):
    p = db.get(M.Post, pid[:40]) if embed_on(db) else None; u = db.get(M.User, p.author_id) if p else None
    ok = embed_allowed(db, p, u); c = S.cfg(req)
    if not ok: inner = "<p>This Drop isn't available.</p>"
    else:
        poster = _poster(p) if p.media_kind == "video" else None
        media = "" if not p.media_url else (f'<video src="{E(p.media_url)}" controls playsinline preload="none"' + (f' poster="{E(poster)}"' if poster else "") + "></video>") if p.media_kind == "video" else f'<img src="{E(p.media_url)}" alt="{E((p.text or "Drop")[:100])}">'
        inner = f'{media}<p>{E((p.text or "")[:300])}</p><p><a href="{E(c["base"])}/p/{E(p.id)}" target="_blank" rel="noopener">{E(u.name)} {E(u.handle)} on VibeLoop</a></p>'
    # no script, form or cookie on this page, so being framed by another website can't be used against a visitor
    return HTMLResponse('<!doctype html><html lang="en-IN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>VibeLoop Drop</title>'
                        "<style>body{margin:0;font:16px/1.5 system-ui,sans-serif;color:#0E1838;background:#fff}img,video{display:block;width:100%;max-height:420px;object-fit:contain;background:#0E1838}p{margin:12px 16px;overflow-wrap:anywhere}a{color:#1B2A7A}</style></head>"
                        f"<body>{inner}</body></html>", status_code=200 if ok else 404,
                        headers={"Cache-Control": "public, max-age=60", "X-Robots-Tag": "noindex", "Content-Security-Policy": "default-src 'none'; img-src 'self' https:; media-src 'self' https:; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors *"})
