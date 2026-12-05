"""G16: find posts by colour or mood. features.colourSearch and features.moodSearch, OFF.
  GET /search/colour?c=red&cursor=   GET /search/mood?m=happy&cursor=   → {items: [post], next}

A background job works out the main colour of each photo post with FFmpeg (the photo shrunk to 32×32, its pixels counted), so posting
gets no slower. Table post_colours, kept in step with posts by a flush hook like post_tags; rows carry no visibility. Mostly grey photos have no colour.
Who may see a post is the mood feed's answer, and safe search counts."""
import colorsys, logging, subprocess
from collections import Counter
from typing import Literal, get_args
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import BigInteger, Boolean, ForeignKey, Index, String, and_, delete, event, func, inspect, or_, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship
from . import models as M
from .db import Base, get_db
from .security import current_user

router = APIRouter(tags=["glow"])
Colour = Literal["red", "orange", "yellow", "green", "blue", "purple", "pink", "brown", "black", "white"]
MARK, PX, DAYS, SIZE = "post_colour", 32, 180, 20
NEUTRAL = ("black", "white", "grey")

class PostColour(Base):
    __tablename__ = "post_colours"
    post_id: Mapped[str] = mapped_column(String(40), ForeignKey("posts.id", ondelete="CASCADE"), primary_key=True)
    colour: Mapped[str | None] = mapped_column(String(8), nullable=True)
    pending: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    at: Mapped[int] = mapped_column(BigInteger)
    post = relationship(M.Post, passive_deletes=True)      # the post row is written first
    __table_args__ = (Index("ix_post_colours_colour_at", "colour", "at"), Index("ix_post_colours_pending", "at", postgresql_where=text("pending")))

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

def _photo(p: M.Post) -> str | None:
    """The address of the picture that counts: the first one."""
    if p.kind not in ("photo", "carousel") or p.media_kind == "video": return None
    return p.media_url or next((m.get("url") for m in p.media or [] if isinstance(m, dict) and m.get("kind") == "image"), None)

@event.listens_for(Session, "before_flush")
def _sync(session: Session, ctx, instances):
    """A new or changed photo waits for its colour; a post without a photo any more (erased, edited) has none. The only writer besides the job."""
    for p in [x for x in [*session.new, *session.dirty] if isinstance(x, M.Post)]:
        new = p in session.new; url = _photo(p)
        if new:
            if url:
                if p.id is None: p.id = M.nid("p")
                session.add(PostColour(post_id=p.id, at=p.at or M.now_ms(), pending=True))
            continue
        st = inspect(p).attrs
        if not any(getattr(st, k).history.has_changes() for k in ("kind", "media_url", "media", "media_kind", "at")): continue
        session.execute(delete(PostColour).where(PostColour.post_id == p.id).execution_options(synchronize_session=False))
        if url: session.execute(insert(PostColour).values(post_id=p.id, at=p.at, pending=True).on_conflict_do_nothing())

def run_once(db: Session, n: int | None = None) -> int:
    """The newest waiting photos. With room left, older photos from before this table are queued, n at a time. A photo that can't be read is tried once."""
    from . import render as R
    from .realtime import feature
    from .user_app import setting
    if not R.FFMPEG or not feature(db, None, "colourSearch"): return 0
    n = n or int(setting(db, "limits.postColoursPerMin") or 20)
    todo = list(db.scalars(select(PostColour.post_id).where(PostColour.pending).order_by(PostColour.at.desc()).limit(n)))
    db.commit()      # nothing is held while FFmpeg works
    for pid in todo:
        p = db.get(M.Post, pid); url = _photo(p) if p else None; db.commit()
        c = colour_of(url) if url else None
        r = db.get(PostColour, pid, with_for_update=True, populate_existing=True); p = db.get(M.Post, pid, populate_existing=True)
        if r and p and _photo(p) == url: r.colour, r.pending = c, False      # changed meanwhile: it waits for the next run
        db.commit()
    if len(todo) < n: _older(db, n - len(todo))
    return len(todo)

def _older(db: Session, n: int) -> None:
    """One small step back through the photos posted before this table, newest first; the mark says how far it got."""
    m = db.get(M.KV, (MARK, "back")); v = m.value if m else {"at": M.now_ms(), "id": ""}; cut = M.now_ms() - DAYS * 86_400_000
    if v["at"] <= cut: return
    rows = db.scalars(select(M.Post).where(M.Post.at > cut, or_(M.Post.at < v["at"], and_(M.Post.at == v["at"], M.Post.id > v["id"]))).order_by(M.Post.at.desc(), M.Post.id).limit(n)).all()
    for p in rows:
        if _photo(p): db.execute(insert(PostColour).values(post_id=p.id, at=p.at, pending=True).on_conflict_do_nothing())
    db.merge(M.KV(ns=MARK, key="back", value={"at": rows[-1].at, "id": rows[-1].id} if rows else {"at": cut, "id": ""})); db.commit()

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
    _on(db, u, "colourSearch"); return _answer(db, u, M.Post.id.in_(select(PostColour.post_id).where(PostColour.colour == c, PostColour.at > M.now_ms() - DAYS * 86_400_000)), cursor)

@router.get("/search/mood")
def by_mood(m: str = Query(min_length=1, max_length=30), cursor: str | None = Query(None, max_length=400),
            u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """By the mood its author chose, one that staff left on (glow_discovery). Not /feed/v2?mode=mood: that is a feed, without safe search.
    /discovery/mood is the other way in: a short curated page ranked by views; this one is the paged search with safe search. Both read the one
    staff mood list and the same rule for which posts belong to a mood, so they never disagree (duplicate report D2)."""
    from .glow_discovery import settings
    _on(db, u, "moodSearch")
    if m.strip().lower() not in {str(x["key"]).lower() for x in settings(db)["mood"]["moods"] if x.get("on", True)}: raise HTTPException(404, "No such mood")
    k = m.strip().lower()      # duplicate report D2: the same rule as /discovery/mood (glow_discovery.mood_list): the mood, or its #mood tag
    from sqlalchemy import String, or_
    return _answer(db, u, or_(func.lower(M.Post.mood) == k, func.lower(func.cast(M.Post.tags, String)).contains(f'"#{k}"', autoescape=True)), cursor)

COLOURS = get_args(Colour)
