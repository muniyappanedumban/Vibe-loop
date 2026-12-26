"""The page a shared LoopVib link opens on a phone without the app, or in any browser (owner, 15 Dec 2026). It extends public_site.post and the
not-found answer of a /p/ link. features["publicSite.sharePage"], OFF = the plain page. No scripts of its own: the look follows the device, and
?look=light|dark|glass is the visitor's own choice. Says the same words for a private, deleted or unknown post, so a link never tells which."""
import html, logging, os, re, secrets
from urllib.parse import quote
from fastapi.responses import HTMLResponse
from sqlalchemy import select
from . import models as M
from .early_access import not_early

E = lambda s: html.escape(str(s if s is not None else ""), quote=True)      # noqa: E731
LOOKS = ("light", "dark", "glass")
LIGHT = "--bg:#EEF0FB;--card:#fff;--ink:#0E1838;--soft:#555E7D;--line:#DDE1F2;--pill:#E4E6FB;--a:#4B4FE0"
DARK = "--bg:#0B0D1C;--card:#171A30;--ink:#F3F4FF;--soft:#B4BAD6;--line:#2A2F50;--pill:#262B4B;--a:#A9ADFF"
GLASS = "--bg:linear-gradient(160deg,#CFE0FF,#E7D3FB 45%,#FFD9E4);--card:rgba(255,255,255,.58);--ink:#0E1838;--soft:#3F4866;--line:rgba(255,255,255,.85);--pill:rgba(255,255,255,.65);--a:#3F43CF"
CSS = """*{box-sizing:border-box}body{margin:0;min-height:100vh;font:16px/1.5 "Plus Jakarta Sans",system-ui,-apple-system,"Segoe UI",Roboto,"Noto Sans",sans-serif;color:var(--ink);background:var(--bg);background-attachment:fixed}
a{color:var(--a)}.w{max-width:520px;margin:0 auto;padding:14px 16px 36px}.t{display:flex;align-items:center;justify-content:space-between;gap:12px;min-height:48px;margin-bottom:10px}
.b{font-weight:800;font-size:21px;color:var(--ink);text-decoration:none}.b b{color:var(--a)}.c{background:var(--card);border:1px solid var(--line);border-radius:24px;padding:14px;margin-bottom:12px;-webkit-backdrop-filter:blur(18px);backdrop-filter:blur(18px)}
video,.c img.m{display:block;width:100%;max-height:56vh;border-radius:16px;background:#10132A;object-fit:contain}.p{display:flex;gap:12px;align-items:center;margin:14px 2px 6px}.av{width:44px;height:44px;border-radius:50%;object-fit:cover;background:linear-gradient(135deg,#3D6BFF,#8A5BFF);color:#fff;display:flex;align-items:center;justify-content:center;font-weight:800}
h1{font-size:17px;margin:0;line-height:1.25}.s{color:var(--soft);font-size:14px;margin:0}.x{margin:8px 2px 4px;font-size:17px}.btn{display:flex;align-items:center;justify-content:center;min-height:52px;border-radius:999px;font-weight:700;text-decoration:none;margin-top:10px;padding:0 18px}
.one{background:linear-gradient(90deg,#3056E8,#6A45E0);color:#fff}.two{background:var(--pill);color:var(--ink)}.row{display:flex;gap:10px}.row .btn{flex:1}.l{display:flex;justify-content:center;gap:8px;flex-wrap:wrap;margin-top:6px}.l a{min-height:44px;display:inline-flex;align-items:center;padding:0 14px;border-radius:999px;font-size:14px;text-decoration:none;color:var(--soft)}
.l a[aria-current]{background:var(--pill);color:var(--ink);font-weight:700}.pill{min-height:44px;margin:0;padding:0 18px;font-size:15px}a:focus-visible{outline:3px solid var(--a);outline-offset:2px}.n{border-left:4px solid var(--a)}
.g{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-top:10px}.g a{display:block;border-radius:14px;overflow:hidden;background:var(--pill);color:var(--ink);text-decoration:none;font-size:13px;line-height:1.35}.g img,.g span{display:block;width:100%;aspect-ratio:3/4;object-fit:cover}.g span{padding:10px;overflow:hidden}"""


NS, STUCK, TRIES = "postposter", 10 * 60_000, 3; log = logging.getLogger("vibeloop.share_page")


def on(db) -> bool:
    from .public_discover import on as o
    return o(db, "publicSite.sharePage")


def app_link(req, c: dict, path: str) -> str:
    """Android: opens the installed app; Chrome sends a phone without it to Google Play, or back here with a note while there is no store link.
    Other phones: the app's own address (an installed iPhone app already takes the https link by itself)."""
    if "Android" not in req.headers.get("user-agent", ""): return f"loopvib://{path}"
    back = c["play"] or f"{c['base']}/{path}?get=1"
    return f"intent://{path}#Intent;scheme=loopvib;package=app.vibeloop.mobile;S.browser_fallback_url={quote(back, safe='')};end"


def site(c: dict) -> str:
    """Where /media is: beside /_site on the API itself, at the root of the website (which passes the files through)."""
    return c["base"].removesuffix("/_site")


def render(req, c: dict, path: str, title: str, desc: str, inner: str, *, image: str | None = None, video: str | None = None, index: bool = False, status: int = 200, head: str = "", raji: bool = False) -> HTMLResponse:
    look = req.query_params.get("look"); look = look if look in LOOKS else None; url = f"{c['base']}/{path}"
    theme = {"light": f":root{{{LIGHT}}}", "dark": f":root{{color-scheme:dark;{DARK}}}", "glass": f":root{{{GLASS}}}"}.get(look or "", f":root{{{LIGHT}}}@media(prefers-color-scheme:dark){{:root{{color-scheme:dark;{DARK}}}}}")
    go = app_link(req, c, path); full = lambda u: site(c) + u if u and u.startswith("/") else u; img = full(image) or c["base"] + "/og-image.png"; video = full(video)      # Chat apps and others need the whole address
    stores = "".join(f'<a class="btn two" rel="noopener" href="{E(u)}">{t}</a>' for u, t in ((c["play"], "Google Play"), (c.get("ios"), "App Store")) if u)
    get = f'<div class="row">{stores}</div>' if stores else '<p class="s" style="margin:12px 2px 0;text-align:center">LoopVib is coming to Google Play and the App Store.</p>'
    note = '<div class="c n" role="status"><b>LoopVib isn’t on this phone yet</b><p class="s">Get the app, then open the link again. You can also watch it here.</p></div>' if req.query_params.get("get") else ""
    ios = re.search(r"/id(\d+)", c.get("ios") or ""); robots = "index,follow,max-image-preview:large" if index and c["index"] else "noindex,nofollow"
    looks = "".join(f'<a href="?look={k}"{" aria-current=true" if k == look else ""}>{k.capitalize()}</a>' for k in LOOKS)
    doc = f"""<!doctype html><html lang="en-IN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><title>{E(title)}</title><meta name="description" content="{E(desc[:300])}">
<link rel="canonical" href="{E(url)}"><meta name="robots" content="{robots}"><meta property="og:type" content="{'video.other' if video else 'website'}"><meta property="og:site_name" content="LoopVib"><meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc[:300])}"><meta property="og:url" content="{E(url)}"><meta property="og:image" content="{E(img)}">{f'<meta property="og:video" content="{E(video)}">' if video else ''}<meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{E(img)}">
{f'<meta name="apple-itunes-app" content="app-id={ios[1]}, app-argument={E(url)}">' if ios else ''}<style>{theme}{CSS}</style>{head}</head><body><div class="w"><header class="t"><a class="b" href="{E(c['base'])}/">Loop<b>Vib</b></a><a class="btn two pill" href="{E(go)}">Open app</a></header><main>{note}{inner}
<div class="c"><a class="btn one" style="margin-top:0" href="{E(go)}">Open in LoopVib</a>{get}</div></main><footer><nav class="l" aria-label="Help"><a href="{E(c['base'])}/help">{"Help: ask RAJI" if raji else "Help"}</a><a href="{E(c['base'])}/safety">Safety</a></nav><nav class="l" aria-label="Look">{looks}</nav></footer></div></body></html>"""
    return HTMLResponse(doc, status_code=status, headers={"Cache-Control": "public, max-age=60" if status == 200 else "no-store", "Vary": "User-Agent", "Content-Language": "en-IN", **({} if robots[0] == "i" else {"X-Robots-Tag": "noindex, nofollow"})})


def gone(req, c: dict, path: str, raji: bool = False) -> HTMLResponse:
    return render(req, c, path, "This post can’t be shown here · LoopVib", "Open LoopVib to see it, if it was shared with you.",
                  '<div class="c"><h1 style="font-size:22px;margin:6px 2px 8px">This post can’t be shown here</h1><p class="s" style="font-size:16px;margin:0 2px 6px">It may be for followers only, or it was taken down. If it was shared with you, the app can open it.</p></div>', status=404, raji=raji)


def poster_of(p: M.Post) -> str | None:
    return (next((m.get("poster") for m in (p.media or []) if isinstance(m, dict) and m.get("poster")), None) or (p.edit or {}).get("poster")) if p.media_kind == "video" else None


def more(db, c: dict, p: M.Post, u: M.User) -> str:
    """Up to six more open posts by the same person. The caller has already checked that this person is public."""
    rows = db.scalars(select(M.Post).where(M.Post.author_id == u.id, M.Post.id != p.id, M.Post.hidden == False, M.Post.publish_at.is_(None), M.Post.audience == "public", *not_early(db))      # noqa: E712
                      .order_by(M.Post.at.desc()).limit(6)).all()
    def one(q):
        pic = poster_of(q) if q.media_kind == "video" else q.media_url; words = E((q.text or ("Video" if q.media_kind == "video" else "Post"))[:80])
        return f'<a href="{E(c["base"])}/p/{E(q.id)}">' + (f'<img src="{E(pic)}" alt="{words}" loading="lazy">' if pic else f"<span>{words}</span>") + "</a>"
    return f'<section class="c"><h1>More from {E(u.name)}</h1><div class="g">{"".join(map(one, rows))}</div></section>' if rows else ""


# ---- a picture for a video that has none, made once, when its link is first shared or opened (KV postposter/<post id>; the row goes when it is done) ----
def want_poster(db, p: M.Post) -> None:
    if p.media_kind != "video" or not (p.media_url or "").startswith("/media/") or poster_of(p) or not on(db) or db.get(M.KV, (NS, p.id)): return
    from sqlalchemy.exc import IntegrityError
    try: db.add(M.KV(ns=NS, key=p.id, value={"status": "queued", "tries": 0, "at": M.now_ms()})); db.commit()
    except IntegrityError: db.rollback()      # somebody opened it at the same moment


def run_posters(limit: int = 3) -> int:
    """With the render worker. The video itself isn't touched; a post that changed, closed or went meanwhile is left alone."""
    from . import render as R
    from .db import SessionLocal
    n = 0
    for _ in range(limit if R.FFMPEG else 0):
        with SessionLocal() as db:
            if not on(db): break
            row = db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["status"].as_string() == "queued").order_by(M.KV.key).limit(1).with_for_update(skip_locked=True)).first()
            if not row: break
            pid, tries = row.key, int(row.value.get("tries", 0)) + 1; row.value = {"status": "running", "tries": tries, "at": M.now_ms()}; p = db.get(M.Post, pid); url = p.media_url if p else None; db.commit()
            src, tmp = None, os.path.join(R.media_dir(), f"poster-{secrets.token_hex(6)}.jpg"); n += 1
            try:
                if url and _open(db, p):
                    db.commit(); src = R.path_of(url)
                    if not src: raise RuntimeError("the video file is missing")
                    R.run(R.poster_cmd(src, tmp, R.cover_at(p.edit or {})))
                    p = db.get(M.Post, pid, populate_existing=True, with_for_update=True)
                    if p and p.media_url == url and not poster_of(p) and (mf := _open(db, p)):
                        from . import ad_seen, storage
                        approved = ad_seen.of_post(db, pid); _, pic = R._new_media(db, p.author_id, tmp, "image", "image/jpeg", "jpg", mf)
                        media = list(p.media or [{"url": url, "kind": "video"}]); media[0] = {**media[0], "poster": pic}; p.media = media
                        for a in approved: ad_seen.keep(db, a)
                        db.flush(); name = pic.split("/")[-1]; storage.commit(os.path.join(R.media_dir(), name), name, "image/jpeg")
                if row := db.get(M.KV, (NS, pid)): db.delete(row)
                db.commit()
            except Exception as e:
                db.rollback(); log.warning("poster failed for %s (try %s): %s", pid, tries, e)
                if row := db.get(M.KV, (NS, pid)): row.value = {"status": "queued" if tries < TRIES else "failed", "tries": tries, "at": M.now_ms()}; db.commit()
            finally:
                R.release(src)
                if os.path.exists(tmp): os.remove(tmp)
    return n


def _open(db, p: M.Post) -> M.MediaFile | None:
    """The post and its file may be shown to everybody now."""
    from .public_site import _post_ok, _visible_user
    mf = db.get(M.MediaFile, (p.media_url or "").split("/")[-1].split(".")[0])
    return mf if mf and mf.scan_status == "clean" and _post_ok(p) and _visible_user(db.get(M.User, p.author_id)) else None


def sweep(db) -> None:
    """A worker that died: its row is tried again. One that failed three times may be tried again after a day."""
    for row in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.value["status"].as_string() != "queued")):
        if M.now_ms() - int(row.value.get("at", 0)) > (STUCK if row.value.get("status") == "running" else 86_400_000):
            if db.get(M.Post, row.key): row.value = {**row.value, "status": "queued", "tries": 0 if row.value.get("status") == "failed" else row.value.get("tries", 0), "at": M.now_ms()}
            else: db.delete(row)
    db.commit()
