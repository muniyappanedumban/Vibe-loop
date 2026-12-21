"""Public video website extras (vl9, 21 Dec; owner "OK all" on the 11 website ideas). Each part has its own switch, OFF, and shows only
while the public video pages are on (publicSite.discover). Nothing here needs a sign-in; nothing about the visitor is kept.

  siteChapters    chapters under the player from the creator's own list (post.edit.chapters [{at, title}]); a tap jumps there
  siteLive        "Live now" row on Watch: public live broadcasts that started and have not ended
  siteLangFilter  language chips on Watch (?lang=ta): the post's own language
  siteStateShelf  "From your state" on Watch (?state=TN): the creator's own state, never the visitor's place
  sitePlaylists   a creator's collection as a public page (/_site/l/{cid}) only after they make it public (PUT /me/collections/{cid}/public)
  siteTranscript  read-along text under the player from the video's own captions
  siteClipShare   ?t=SECONDS starts the video there; "Share from here" copies that link
  siteFestivals   /_site/festival/{name}: public posts tagged with the festival
  siteTheatre     a wide-player button on the video page
  siteCalm        /_site/calm: quiet topics the admin picks (KV site/calm), no preview on hover
  siteReport      report a video without signing in: one per address an hour; staff read them at GET /admin/site-reports
"""
import json, re
from fastapi import APIRouter, Depends, HTTPException, Request, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from sqlalchemy import String, cast, select, or_
from sqlalchemy.orm import Session
from . import models as M, public_site as S
from .security import current_user
from .db import get_db
from .perms import perm

router = APIRouter()
site = APIRouter(prefix="/_site")
E = S.E
LANGS = {"ta": "தமிழ்", "hi": "हिन्दी", "te": "తెలుగు", "kn": "ಕನ್ನಡ", "ml": "മലയാളം", "bn": "বাংলা", "mr": "मराठी", "en": "English"}
FESTIVALS = {"pongal": "Pongal", "diwali": "Diwali", "onam": "Onam", "holi": "Holi", "eid": "Eid", "christmas": "Christmas", "navratri": "Navratri", "ugadi": "Ugadi", "durgapuja": "Durga Puja", "ganeshchaturthi": "Ganesh Chaturthi"}
CALM = ["Nature", "Books", "Life"]


def on(db: Session, key: str) -> bool:
    from .public_discover import discover_on, on as f
    return discover_on(db) and f(db, key)


def _kv(db: Session, ns: str, key: str):
    r = db.get(M.KV, (ns, key)); return r.value if r else None


# ---------------- pieces the existing pages call (each returns "" while its switch is off)
def chapters(db: Session, p: M.Post) -> str:
    rows = [(int(c.get("at") or 0), str(c.get("title") or "")[:60]) for c in ((p.edit or {}).get("chapters") or []) if isinstance(c, dict) and c.get("title")]
    if not rows and on(db, "studioChapters"):      # vl2's Creator Studio chapters (studio_chapters.py, KV "chapters"; its switch too)
        r = db.get(M.KV, ("chapters", p.id))
        rows = [(int(c.get("at") or 0), str(c.get("name") or "")[:60]) for c in (((r.value if r else None) or {}).get("items") or []) if isinstance(c, dict) and c.get("name")]
    if not rows or not on(db, "siteChapters"): return ""
    t = lambda s: f"{s // 60}:{s % 60:02d}"      # noqa: E731
    return '<nav class="vs-chap" aria-label="Chapters">' + "".join(f'<button type="button" data-at="{a}"><b>{t(a)}</b> {E(n)}</button>' for a, n in sorted(rows)) + "</nav>"


def transcript(db: Session, p: M.Post) -> str:
    caps = [c for c in ((p.edit or {}).get("captions") or []) if isinstance(c, dict) and (c.get("text") or "").strip()]
    if not caps or not on(db, "siteTranscript"): return ""
    t = lambda s: f"{int(s) // 60}:{int(s) % 60:02d}"      # noqa: E731
    return '<details class="vs-desc"><summary><b>Transcript</b></summary>' + "".join(f'<p><button type="button" class="vs-at" data-at="{int(c.get("at") or 0)}">{t(c.get("at") or 0)}</button> {E(str(c["text"])[:300])}</p>' for c in sorted(caps, key=lambda c: c.get("at") or 0)) + "</details>"


def tools(db: Session) -> str:
    """Theatre and share-from-here buttons, and the script that jumps the player for chapters, transcript and ?t=."""
    th, cl = on(db, "siteTheatre"), on(db, "siteClipShare")
    btns = (('<button type="button" class="vs-tool" id="vs-wide">Theatre mode</button>' if th else "") + ('<button type="button" class="vs-tool" id="vs-clip">Share from here</button><span id="vs-clipok" role="status"></span>' if cl else ""))
    js = ("(()=>{const v=document.querySelector('.vs-watch video');const go=s=>{if(v){v.currentTime=+s;v.play().catch(()=>{})}};"
          "document.querySelectorAll('[data-at]').forEach(b=>b.addEventListener('click',()=>go(b.dataset.at)));"
          + ("const t=+new URLSearchParams(location.search).get('t');if(v&&t>0)v.addEventListener('loadedmetadata',()=>{v.currentTime=t},{once:true});" if cl else "")
          + ("document.getElementById('vs-wide')?.addEventListener('click',()=>document.querySelector('.vs-one')?.classList.toggle('wide'));" if th else "")
          + ("document.getElementById('vs-clip')?.addEventListener('click',async()=>{const u=new URL(location.href);u.searchParams.set('t',String(Math.floor(v?v.currentTime:0)));"
             "try{await navigator.clipboard.writeText(u.toString());document.getElementById('vs-clipok').textContent=' Link copied'}catch(e){document.getElementById('vs-clipok').textContent=' '+u}});" if cl else "")
          + "})()")
    rep = '<form class="vs-rep" method="post" data-rep="1"><button type="submit" class="vs-tool">Report</button><span role="status"></span></form>' if on(db, "siteReport") else ""
    rjs = ("(()=>{const f=document.querySelector('form[data-rep]');if(!f)return;f.addEventListener('submit',async e=>{e.preventDefault();const r=prompt('What is wrong with this video?');if(!r)return;"
           "const x=await fetch(location.pathname.replace('/p/','/report/'),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({reason:r})}).catch(()=>null);"
           "f.querySelector('span').textContent=x&&x.ok?' Thank you. Our team will look at it.':' Could not send. Try again later.'})})()") if rep else ""
    return f'<div class="vs-tools">{btns}{rep}</div><script>{js}{rjs}</script>'


def watch_shelves(db: Session, c: dict, items_of, cards) -> str:
    """Live now row (siteLive) for the Watch page."""
    if not on(db, "siteLive"): return ""
    rows = db.execute(select(M.LiveEvent, M.User).join(M.User, M.User.id == M.LiveEvent.author_id).where(M.LiveEvent.status == "live", M.LiveEvent.audience == "everyone", M.LiveEvent.ended_at.is_(None))
                      .order_by(M.LiveEvent.started_at.desc()).limit(12)).all()
    from .public_discover import shown
    live = [(e, u) for e, u in rows if shown(u) and S.indexable_user(u)]
    if not live: return ""
    return ('<h2 class="vs-h2">Live now</h2><div class="vs-shelf vs-live">' + "".join(
        f'<a class="vs-card" href="{E(c["base"])}/@{E(u.handle.lstrip("@"))}"><span class="vs-thumb"><span class="vs-noimg">● LIVE</span></span><span class="vs-meta"><span><span class="vs-title">{E(e.title[:90])}</span><span class="vs-sub">{E(u.name)}</span></span></span></a>'
        for e, u in live) + "</div>")


def filters(db: Session, c: dict, lang: str, state: str) -> str:
    out = ""
    if on(db, "siteLangFilter"): out += '<nav class="vs-chips" aria-label="Language">' + "".join(f'<b>{n}</b>' if k == lang else f'<a href="{E(c["base"])}/watch?lang={k}">{n}</a>' for k, n in LANGS.items()) + "</nav>"
    if on(db, "siteStateShelf"):
        from .geo_india import STATES
        opts = "".join(f'<option value="{E(k)}"{" selected" if k == state else ""}>{E(v)}</option>' for k, v, *_ in STATES)
        out += f'<form class="vs-state" method="get"><label>Creators from <select name="state" onchange="this.form.submit()"><option value="">all of India</option>{opts}</select></label></form>'
    return out


def watch_where(db: Session, lang: str, state: str) -> list:
    w = []
    if lang in LANGS and on(db, "siteLangFilter"): w.append(M.Post.lang == lang)
    if state and on(db, "siteStateShelf"):
        from .india_states import codes
        w.append(M.Post.author_id.in_(select(M.User.id).where(M.User.state.in_(codes(state[:3])))))
    return w


# ---------------- pages
@site.get("/l/{cid}", response_class=HTMLResponse)
def playlist(cid: str, req: Request, db: Session = Depends(get_db)):
    from .public_discover import _cards, _items, _show, not_found
    col = db.get(M.Collection, cid)
    if not on(db, "sitePlaylists") or not col or not _kv(db, "collection_public", cid): return not_found(req)
    u = db.get(M.User, col.owner_id)
    from .public_discover import shown
    if not shown(u) or not S.indexable_user(u): return not_found(req)
    c = S.cfg(req); ids = [str(i) for i in (col.items or [])][:200]
    return _show(req, "", f"/l/{cid}", col.name, f"A collection by {u.name}", _cards(c, _items(db, ids, 100)), "This collection is empty.", db=db)


@site.get("/festival/{name}", response_class=HTMLResponse)
def festival(name: str, req: Request, db: Session = Depends(get_db)):
    from .public_discover import PUBLIC, _cards, _items, _show, not_found
    if name not in FESTIVALS or not on(db, "siteFestivals"): return not_found(req)
    ids = list(db.scalars(select(M.Post.id).where(*PUBLIC, M.Post.media_url.is_not(None), or_(M.Post.text.ilike(f"%#{name}%"), cast(M.Post.tags, String).ilike(f'%"{name}"%'))).order_by(M.Post.at.desc()).limit(96)))
    chips = "".join(f'<b>{v}</b>' if k == name else f'<a href="{E(S.cfg(req)["base"])}/festival/{k}">{v}</a>' for k, v in FESTIVALS.items())
    return _show(req, "", f"/festival/{name}", FESTIVALS[name], f"Public videos and photos tagged #{name}.", _cards(S.cfg(req), _items(db, ids, 48)), "Nothing tagged yet.", db=db,
                 tabs=f'<h1 style="margin:0 0 8px">{FESTIVALS[name]}</h1><nav class="vs-chips" aria-label="Festivals">{chips}</nav>')


@site.get("/calm", response_class=HTMLResponse)
def calm(req: Request, db: Session = Depends(get_db)):
    from .public_discover import PUBLIC, _cards, _items, _show, not_found
    if not on(db, "siteCalm"): return not_found(req)
    topics = [t for t in (_kv(db, "site", "calm") or CALM) if isinstance(t, str)][:10]
    ids = list(db.scalars(select(M.Post.id).where(*PUBLIC, M.Post.interest.in_(topics or [""]), M.Post.media_url.is_not(None)).order_by(M.Post.at.desc()).limit(96)))
    cards = _cards(S.cfg(req), _items(db, ids, 48)).replace(' data-v="', ' data-x="')      # no hover preview here
    return _show(req, "", "/calm", "Calm", "Quiet videos. Nothing plays by itself.", cards, "Nothing here yet.", db=db)


class ReportIn(BaseModel):
    reason: str = Field(min_length=2, max_length=300)


@site.post("/report/{pid}")
def report(pid: str, b: ReportIn, req: Request, db: Session = Depends(get_db)):
    if not on(db, "siteReport"): raise HTTPException(404, "Not found")
    from .ratelimit import client_ip, limiter
    if limiter.hit(f"sitereport:{client_ip(req)}", 1, 3600): raise HTTPException(429, "One report an hour from this connection.")
    if not S._post_ok(db.get(M.Post, pid)): raise HTTPException(404, "Not found")
    key = f"{M.now_ms()}:{pid}"; db.add(M.KV(ns="sitereport", key=key, value={"post": pid, "reason": b.reason.strip(), "at": M.now_ms()})); db.commit()      # no address kept
    return {"ok": True}


@router.get("/admin/site-reports")
def site_reports(a: M.User = Depends(perm("moderation.read")), db: Session = Depends(get_db)):
    rows = db.scalars(select(M.KV).where(M.KV.ns == "sitereport").order_by(M.KV.key.desc()).limit(200)).all()
    return {"reports": [r.value for r in rows]}


@router.put("/admin/site/calm")
def put_calm(topics: list[str], a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    from .routes_onboarding import INTERESTS
    t = [x for x in topics if x in INTERESTS][:10]
    r = db.get(M.KV, ("site", "calm"))
    if r: r.value = t
    else: db.add(M.KV(ns="site", key="calm", value=t))
    db.commit(); return {"topics": t}


class PublicIn(BaseModel):
    on: bool


@router.put("/me/collections/{cid}/public")
def make_public(cid: str, b: PublicIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    col = db.get(M.Collection, cid)
    if not col or col.owner_id != u.id: raise HTTPException(404, "Not found")
    r = db.get(M.KV, ("collection_public", cid))
    if b.on and not r: db.add(M.KV(ns="collection_public", key=cid, value=True))
    elif not b.on and r: db.delete(r)
    db.commit(); return {"public": b.on}
