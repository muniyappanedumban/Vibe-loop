"""Blink archive + profile highlights.

Archive: your own Blinks (sparks), including expired ones, newest first — only you can see it.
Highlights: named, ordered collections of your Blinks pinned to your profile. Viewers see them under the same rules as the
profile (blocked/suspended → 404, private and not followed → 403). Close-friends Blinks are only shown to the owner."""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, BigInteger, JSON, ForeignKey, select, func
from sqlalchemy.orm import Mapped, mapped_column, Session
from .serial import safe_place as _safe_place, no_coords as _no_coords  # a place is a name, never a position (#64)
from .db import Base, get_db
from . import models as M
from .security import current_user, audit
from .addons.routes_addons_b10 import profile_owner

router = APIRouter()
MAX_HIGHLIGHTS = 30
MAX_ITEMS = 100


class Highlight(Base):
    __tablename__ = "highlights"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: M.nid("hl"))
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(40))
    hue: Mapped[int] = mapped_column(Integer, default=280)
    spark_ids: Mapped[list] = mapped_column(JSON, default=list)  # ordered
    position: Mapped[int] = mapped_column(Integer, default=0)
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)


def blink_json(s: M.Spark, db: Session | None = None, viewer: str | None = None, looks: dict | None = None) -> dict:
    from .routes_media import blink_url
    exp = s.expires_at or s.at + 86_400_000
    from .media_scope import viewer_links
    url = blink_url(s)      # a private Blink comes back signed already; otherwise the file's own scope decides (media piece two)
    view = viewer_links(db, s.media_url, viewer) if db is not None and s.media_url and url == s.media_url else s.media_url
    return {"view": {s.media_url: view} if view != s.media_url else {}, "id": s.id, "hue": s.hue, "text": s.text, "lens": s.lens, "mediaUrl": url, "place": _safe_place(s.place), "close": s.close,
            "at": s.at, "expiresAt": exp, "expired": exp <= M.now_ms(), **(looks or {}).get(s.id, {})}


@router.get("/me/blinks/archive")
def archive(before: int | None = None, limit: int = Query(30, ge=1, le=100), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    q = select(M.Spark).where(M.Spark.author_id == u.id).order_by(M.Spark.at.desc(), M.Spark.id.desc()).limit(limit + 1)
    if before: q = q.where(M.Spark.at < before)
    rows = db.scalars(q).all()
    from .look_recipe import blinks
    from .blink_limits import tray
    looks, limits = blinks(db, u, rows[:limit]), tray(db, u, rows[:limit])
    from .media_scope import held
    _files = held(db, [s.media_url for s in rows[:limit]])
    items = [{**blink_json(s, db, u.id, looks), **limits.get(s.id, {})} for s in rows[:limit]]
    return {"items": items, "next": items[-1]["at"] if len(rows) > limit else None}


def _own_ids(db: Session, u: M.User, ids: list[str]) -> list[str]:
    ids = list(dict.fromkeys(ids))  # de-dup, keep order
    if len(ids) > MAX_ITEMS: raise HTTPException(400, f"A highlight holds at most {MAX_ITEMS} Blinks")
    owned = set(db.scalars(select(M.Spark.id).where(M.Spark.id.in_(ids), M.Spark.author_id == u.id))) if ids else set()
    if missing := [i for i in ids if i not in owned]: raise HTTPException(400, f"Not your Blinks: {', '.join(missing[:5])}")
    from .blink_limits import LIMIT
    if ids and db.scalar(select(M.KV.key).where(M.KV.ns == LIMIT, M.KV.key.in_(ids)).limit(1)): raise HTTPException(400, "A Blink with a view limit can't be kept in a highlight")
    return ids

def _pool(db: Session, hs: list, u: M.User | None) -> tuple:
    """What hl_json needs, for all these highlights at once: their Blinks, the looks and the files."""
    from .look_recipe import blinks
    from .media_scope import held
    ids = {i for h in hs for i in h.spark_ids or []}
    sparks = {s.id: s for s in db.scalars(select(M.Spark).where(M.Spark.id.in_(ids)))} if ids else {}
    return sparks, blinks(db, u, list(sparks.values())) if u else {}, held(db, [s.media_url for s in sparks.values()])


def hl_json(db: Session, h: Highlight, viewer_is_owner: bool, viewer=None, u: M.User | None = None, pool: dict | None = None) -> dict:
    """viewer: a blink_rule.Viewer for somebody else's highlights; the owner's own id (str) when viewer_is_owner."""
    from .blink_rule import for_some
    vid = viewer.u.id if hasattr(viewer, "u") else viewer
    sparks, looks, _files = pool or _pool(db, [h], u)
    items = [blink_json(sparks[i], db, vid, looks) for i in (h.spark_ids or []) if i in sparks and (viewer_is_owner or (not for_some(sparks[i]) and viewer is not None and viewer.sees(sparks[i], kept=True)))]
    return {"id": h.id, "title": h.title, "hue": h.hue, "position": h.position, "at": h.at, "count": len(items),
            "cover": items[0] if items else None, "items": items}


class HighlightIn(BaseModel):
    title: str = Field(min_length=1, max_length=40)
    hue: int = Field(default=280, ge=0, le=360)
    sparkIds: list[str] = Field(default_factory=list)

class HighlightPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=40)
    hue: int | None = Field(default=None, ge=0, le=360)
    sparkIds: list[str] | None = None
    position: int | None = Field(default=None, ge=0, le=1000)


@router.get("/me/highlights")
def my_highlights(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    hs = db.scalars(select(Highlight).where(Highlight.owner_id == u.id).order_by(Highlight.position, Highlight.at)).all(); pool = _pool(db, hs, u)
    return [hl_json(db, h, True, u.id, u, pool) for h in hs]

@router.post("/me/highlights")
def create_highlight(b: HighlightIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .user_app import setting
    mx = int(setting(db, "limits.highlightsMax", u) or MAX_HIGHLIGHTS)   # R96
    if (db.scalar(select(func.count()).select_from(Highlight).where(Highlight.owner_id == u.id)) or 0) >= mx:
        raise HTTPException(409, f"At most {mx} highlights")
    pos = db.scalar(select(func.coalesce(func.max(Highlight.position), -1)).where(Highlight.owner_id == u.id)) + 1
    h = Highlight(owner_id=u.id, title=b.title.strip(), hue=b.hue, spark_ids=_own_ids(db, u, b.sparkIds), position=pos)
    db.add(h); audit(db, u.handle, "highlight.create", h.title); db.commit()
    return hl_json(db, h, True, u.id, u)

def _mine(db: Session, u: M.User, hid: str) -> Highlight:
    h = db.get(Highlight, hid)
    if not h or h.owner_id != u.id: raise HTTPException(404, "Glint not found")
    return h

@router.patch("/me/highlights/{hid}")
def update_highlight(hid: str, b: HighlightPatch, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    h = _mine(db, u, hid)
    if b.title is not None: h.title = b.title.strip()
    if b.hue is not None: h.hue = b.hue
    if b.sparkIds is not None: h.spark_ids = _own_ids(db, u, b.sparkIds)
    if b.position is not None: h.position = b.position
    db.commit(); return hl_json(db, h, True, u.id, u)

@router.delete("/me/highlights/{hid}")
def delete_highlight(hid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    h = _mine(db, u, hid); db.delete(h); audit(db, u.handle, "highlight.delete", hid); db.commit()
    return {"ok": True}

@router.get("/users/{uid}/highlights")
def user_highlights(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    t = profile_owner(db, uid, u)
    from .blink_rule import Viewer
    v = Viewer(db, u)
    hs = db.scalars(select(Highlight).where(Highlight.owner_id == t.id).order_by(Highlight.position, Highlight.at)).all(); pool = _pool(db, hs, u)
    out = [hl_json(db, h, t.id == u.id, v, u, pool) for h in hs]
    return [h for h in out if h["count"] > 0 or t.id == u.id]
