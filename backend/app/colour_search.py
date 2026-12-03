"""G16: find posts by colour or mood. features.colourSearch and features.moodSearch, OFF.
  GET /search/colour?c=red&cursor=   GET /search/mood?m=happy&cursor=   → {items: [post], next}

A background job works out the main colour of each public photo post with FFmpeg (the photo shrunk to 32×32, its pixels counted), so uploading
gets no slower and older photos are covered too, newest first. Kept as KV ns "post_colour", keys "<colour>:<post>" and "done:<post>"; erased with the post's author
(erase_extra.BY_POST). Mostly grey photos have no colour. Who may see a post is the mood feed's answer, and safe search counts."""
import colorsys, logging, subprocess
from collections import Counter
from typing import Literal, get_args
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import exists, func, literal, or_, select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import current_user

router = APIRouter(tags=["glow"])
Colour = Literal["red", "orange", "yellow", "green", "blue", "purple", "pink", "brown", "black", "white"]
NS, PX, DAYS, SIZE = "post_colour", 32, 180, 20
NEUTRAL = ("black", "white", "grey")

def name(r: int, g: int, b: int) -> str:
    h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255); h *= 360
    if v < 0.2: return "black"
    if s < 0.18: return "white" if v > 0.82 else "grey"
    if 15 <= h < 45 and v < 0.65: return "brown"
    for top, c in ((15, "red"), (45, "orange"), (68, "yellow"), (170, "green"), (255, "blue"), (290, "purple"), (345, "pink")):
        if h < top: return c
    return "red"

def main_colour(raw: bytes) -> str | None:
    """A colour that fills a fifth of the picture wins over black, white and grey around it."""
    n = Counter(name(*raw[i:i + 3]) for i in range(0, len(raw) - 2, 3)); total = sum(n.values())
    if not total: return None
    bright = [(k, c) for c, k in n.items() if c not in NEUTRAL]
    if bright and max(bright)[0] >= total / 5: return max(bright)[1]
    c = n.most_common(1)[0][0]; return None if c == "grey" else c

def colour_of(url: str) -> str | None:
    from . import render as R
    if not R.FFMPEG or not (src := R.path_of(url)): return None
    try:
        out = subprocess.run([R.FFMPEG, "-v", "error", "-protocol_whitelist", "file,pipe", "-i", src, "-frames:v", "1", "-vf", f"scale={PX}:{PX}",
                              "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1"], capture_output=True, timeout=10).stdout
        return main_colour(out[:PX * PX * 3])
    except (OSError, subprocess.SubprocessError): return None
    finally: R.release(src)

def run_once(db: Session, n: int = 20) -> int:
    """The newest photo posts not looked at yet. A photo that can't be read is marked too, so it is tried once."""
    from . import render as R
    from .realtime import feature
    if not R.FFMPEG or not feature(db, None, "colourSearch"): return 0
    todo = db.execute(select(M.Post.id, M.Post.media_url, M.Post.media).where(
        M.Post.kind.in_(("photo", "carousel")), or_(M.Post.media_kind.is_(None), M.Post.media_kind != "video"), M.Post.audience == "public", M.Post.hidden == False,  # noqa: E712
        M.Post.publish_at.is_(None), M.Post.at > M.now_ms() - DAYS * 86_400_000, ~exists().where(M.KV.ns == NS, M.KV.key == literal("done:").concat(M.Post.id)))
        .order_by(M.Post.at.desc(), M.Post.id).limit(n)).all()
    db.commit()      # nothing is held while FFmpeg works
    for pid, url, media in todo:
        url = url or next((m.get("url") for m in media or [] if m.get("kind") == "image"), None)
        c = colour_of(url) if url else None
        db.merge(M.KV(ns=NS, key=f"done:{pid}", value=True))
        if c: db.merge(M.KV(ns=NS, key=f"{c}:{pid}", value=True))
        db.commit()
    return len(todo)

def loop(stop):
    from .db import SessionLocal
    while not stop.wait(60):
        try:
            with SessionLocal() as db: run_once(db)
        except Exception: logging.getLogger("vibeloop").exception("post colours")

def _answer(db: Session, u: M.User, where, cursor: str | None) -> dict:
    from . import ranking as RK, safe_search
    from .routes_ranking import _base, dec, keyset_page
    from .serial import posts_json
    page, nxt = keyset_page(db, u, _base(db, u).where(where, M.Post.at > M.now_ms() - DAYS * 86_400_000), dec(cursor) if cursor else {}, SIZE, RK.user_context(db, u, RK.get_config(db)))
    ok = {x["id"] for x in safe_search.apply(db, u, {"normalized": "", "results": [{"type": "posts", "id": p.id} for p in page]})["results"]}
    return {"items": posts_json(db, [p for p in page if p.id in ok], u), "next": nxt}

def _on(db: Session, u: M.User, key: str):
    from .realtime import feature
    if not feature(db, u, key): raise HTTPException(404, "This search is off")

@router.get("/search/colour")
def by_colour(c: Colour, cursor: str | None = Query(None, max_length=400), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "colourSearch"); return _answer(db, u, exists().where(M.KV.ns == NS, M.KV.key == literal(f"{c}:").concat(M.Post.id)), cursor)

@router.get("/search/mood")
def by_mood(m: Literal["happy", "funny", "inspiring", "relaxing", "emotional"], cursor: str | None = Query(None, max_length=400),
            u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """By the mood its author chose. Not /feed/v2?mode=mood: that is a feed, without safe search."""
    _on(db, u, "moodSearch"); return _answer(db, u, func.lower(M.Post.mood) == m, cursor)

COLOURS = get_args(Colour)
