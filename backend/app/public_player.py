"""Public Drop page: the full video player (owner docs B 58): speed, quality, picture-in-picture and captions. features["publicSite.player"], OFF = the plain video.
Quality lists the ready HLS copies (hls.py) and only where the browser plays them itself. Captions are the ones the app shows for the same Drop."""
import os
from fastapi import Depends
from fastapi.responses import Response
from sqlalchemy.orm import Session
from . import models as M, public_site as S
from .db import get_db
from .post_edit import edit_json

E = S.E
CSS = "<style>.player-bar{display:flex;flex-wrap:wrap;gap:12px;align-items:center;margin:10px 0}.player-bar select,.player-bar button{font:inherit;min-height:44px;padding:8px 12px;border:1px solid #69718C;border-radius:10px;background:#fff;color:#0E1838}</style>"


def player_on(db: Session) -> bool:
    from .public_discover import on      # public_discover comes in later than this file
    return on(db, "publicSite.player")


def captions(db: Session, p: M.Post) -> list:
    if not (p.edit or {}).get("captions"): return []
    from .serial import preload_posts
    return (edit_json(p.edit, None, p.id not in preload_posts(db, [p])["autocap"]) or {}).get("captions") or []


def levels(db: Session, p: M.Post) -> list[str]:
    from . import hls
    m = hls._media(db, p.media_url); row = db.get(M.KV, (hls.NS, m.id)) if m else None; v = (row.value or {}) if row else {}
    return [f"/hls/{m.id}/{r[:-1]}.m3u8" for r in v.get("renditions") or []] if v.get("status") == "done" and hls.servable(m, db) else []


def video(db: Session, c: dict, p: M.Post, poster: str | None, at: str = "") -> str:
    track = f'<track kind="captions" src="{E(c["base"])}/p/{E(p.id)}/captions.vtt" label="Captions" default>' if captions(db, p) else ""
    return (f'<video data-player data-levels="{E(" ".join(levels(db, p)))}" src="{E(p.media_url)}{at or ("" if poster else "#t=0.1")}"' + (f' poster="{E(poster)}"' if poster else "")
            + f' controls playsinline preload="metadata" style="width:100%;border-radius:14px">{track}</video>{CSS}<script src="{E(c["base"])}/player.js" defer></script>')


@S.router.get("/player.js")
def script(db: Session = Depends(get_db)):
    if not player_on(db): return Response(status_code=404)
    with open(os.path.join(os.path.dirname(__file__), "static", "player.js"), "rb") as f: return Response(f.read(), media_type="text/javascript; charset=utf-8", headers={"Cache-Control": "public, max-age=3600", "X-Content-Type-Options": "nosniff"})


@S.router.get("/p/{pid}/captions.vtt")
def captions_file(pid: str, db: Session = Depends(get_db)):
    from .video_edit import vtt
    p = db.get(M.Post, pid[:40]) if player_on(db) else None
    caps = captions(db, p) if p and p.media_kind == "video" and S._post_ok(p) and S._visible_user(db.get(M.User, p.author_id)) else []
    return Response(vtt(caps), media_type="text/vtt; charset=utf-8", headers={"Cache-Control": "public, max-age=60", "X-Robots-Tag": "noindex"}) if caps else Response(status_code=404)
