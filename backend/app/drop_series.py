"""Gap L850 (11 Dec): a creator's series, a named, ordered list of their own Drops. features.dropSeries, OFF by default.

Nothing here decides who sees a Drop: every Drop of a series is shown only when routes_feed.can_see lets this viewer see it (and it isn't
hidden). So a series of members-only Drops (R105 members_posts, audience "members", paid through the existing membership tiers) is a
private series: members see it, and for everyone else a series with nothing they may see doesn't exist (no count, no title, as
members_posts asks). No new price, no new payment path.
  GET    /creators/{cid}/series          the creator's series this viewer can see something in: title and how many Drops
  GET    /creators/{cid}/series/{sid}    one series: the Drops this viewer can see, in order
  POST   /me/drop-series {title, postIds}     the creator; own Drops only, at most 50 a series and 30 series
  PUT    /me/drop-series/{sid} {title, postIds}
  DELETE /me/drop-series/{sid}
KV ns "dropseries", key "<creatorId>:<seriesId>" {title, postIds, at}: erased with the creator (erase_extra BY_PERSON), in their download."""
import secrets
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .feature_registry import META
from .db import get_db
from . import models as M
from .security import current_user
from .ratelimit import write_limit

BASE["features"].setdefault("dropSeries", False)
META["dropSeries"] = ("glow", "vibeloop6", "normal", [])
router = APIRouter()
NS, MAX_POSTS, MAX_SERIES = "dropseries", 50, 30


def _on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return bool(u) and bool(feature(db, u, "dropSeries"))


class SeriesIn(BaseModel):
    title: str = Field(min_length=1, max_length=60); postIds: list[str] = Field(default_factory=list, max_length=MAX_POSTS)


def _own(db: Session, u: M.User, ids: list[str]) -> list[str]:
    out = []
    for pid in dict.fromkeys(i[:40] for i in ids):
        p = db.get(M.Post, pid)
        if not p or p.hidden: continue                     # a Drop deleted or hidden since: dropped from the series on save
        if p.author_id != u.id: raise HTTPException(400, "A series holds only your own Drops")
        out.append(pid)
    return out


def _title(db: Session, u: M.User, title: str) -> str:
    """A series title is public text: the same word rules as a new caption (safety_rules.check, as routes_posts_edit does)."""
    t = title.strip()
    from .safety_rules import check as _safety; _safety(db, u, "glow", t, [], "post")
    return t


def _creator(db: Session, me: M.User, cid: str) -> M.User:
    from .leaving import gone_for
    from .v2common import blocked_between
    c = db.get(M.User, cid[:40])
    if not c or gone_for(me, c) or blocked_between(db, me.id, c.id) or not _on(db, c): raise HTTPException(404, "Not found")
    return c


def _visible(db: Session, me: M.User, ids: list[str]) -> list[M.Post]:
    from .routes_feed import can_see
    out = []
    for pid in ids:
        p = db.get(M.Post, pid)
        if p and not p.hidden and can_see(db, p, me): out.append(p)
    return out


def _rows(db: Session, cid: str) -> list[M.KV]:
    return list(db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(cid + ":", autoescape=True)).order_by(M.KV.key)))


@router.get("/creators/{cid}/series")
def list_series(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u): raise HTTPException(404, "Not available")
    c = _creator(db, u, cid); out = []
    for r in _rows(db, c.id):
        seen = _visible(db, u, (r.value or {}).get("postIds") or [])
        if seen: out.append({"id": r.key.split(":", 1)[1], "title": r.value.get("title"), "count": len(seen)})    # only what this viewer can see
    return {"items": out}


@router.get("/creators/{cid}/series/{sid}")
def one_series(cid: str, sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u): raise HTTPException(404, "Not available")
    c = _creator(db, u, cid); r = db.get(M.KV, (NS, f"{c.id}:{sid[:20]}"))
    if not r: raise HTTPException(404, "Not found")
    from .serial import posts_json
    seen = _visible(db, u, (r.value or {}).get("postIds") or [])
    if not seen and c.id != u.id: raise HTTPException(404, "Not found")     # nothing this viewer may see: as if there were no series
    return {"id": sid[:20], "title": r.value.get("title"), "posts": posts_json(db, seen, u)}


@router.post("/me/drop-series")
def make(b: SeriesIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    if not _on(db, u): raise HTTPException(404, "Not available")
    if len(_rows(db, u.id)) >= MAX_SERIES: raise HTTPException(409, f"Up to {MAX_SERIES} series")
    sid = secrets.token_hex(5)
    db.add(M.KV(ns=NS, key=f"{u.id}:{sid}", value={"title": _title(db, u, b.title), "postIds": _own(db, u, b.postIds), "at": M.now_ms()})); db.commit()
    return {"id": sid}


@router.put("/me/drop-series/{sid}")
def change(sid: str, b: SeriesIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u): raise HTTPException(404, "Not available")
    r = db.get(M.KV, (NS, f"{u.id}:{sid[:20]}"))
    if not r: raise HTTPException(404, "Not found")
    r.value = {"title": _title(db, u, b.title), "postIds": _own(db, u, b.postIds), "at": M.now_ms()}; db.commit(); return {"id": sid[:20]}


@router.delete("/me/drop-series/{sid}")
def remove(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(M.KV, (NS, f"{u.id}:{sid[:20]}"))
    if not r: raise HTTPException(404, "Not found")
    db.delete(r); db.commit(); return {"removed": True}        # works with the switch off too
