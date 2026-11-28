"""CAT10K M083 Community discovery for Hoods (vibeloop4). No migration: kv "town_meta"/<town id> = {tags, language, welcome},
kv "hood_saved"/<user id> = {ids: [...]}. Region tagging is vibeloop2's #391 (kv "town_region") — not duplicated here.

  PUT  /towns/{tid}/meta        {tags[≤8], language, welcome}       owner/admin of the Hood       (A02 topic tags, A05 guide)
  GET  /towns/discover?q=&tag=&lang=&limit=&offset=                  open Hoods + mine, filtered   (A03 directory, A07 language)
  GET  /towns/{tid}/welcome     new-member guide (members only)                                    (A05)
  GET  /me/saved-hoods · POST/DELETE /me/saved-hoods/{tid}                                         (A09 save community)
  GET  /towns/tags              tags in use with counts (for filter chips)
  GET  /me/hood-digest?days=7   activity in Hoods you're in or saved: new messages, board posts, new members   (A08)
Each behind its catalogue switch (Hush app): catalog10k.require_on.
"""
import re
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, or_
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit
from . import catalog10k as K

router = APIRouter()
META, SAVED = "town_meta", "hood_saved"
ITEM = {"digest": K.item_id(83, 8, 1), "tags": K.item_id(83, 2, 1), "directory": K.item_id(83, 3, 1), "guide": K.item_id(83, 5, 1), "language": K.item_id(83, 7, 1), "save": K.item_id(83, 9, 1)}
LANGS = ("en", "hi", "ta", "te", "kn", "ml", "bn", "mr", "gu", "pa", "or", "as", "ur", "kok", "ne", "sa", "sd", "ks", "mni", "brx", "doi", "mai", "sat")
TAG = re.compile(r"^[a-z0-9][a-z0-9 -]{1,23}$")


def meta(db: Session, tid: str) -> dict:
    r = db.get(M.KV, (META, tid)); return dict(r.value) if r else {"tags": [], "language": None, "welcome": ""}

def _admin(db: Session, tid: str, u: M.User) -> M.Town:
    t = db.get(M.Town, tid)
    if not t or t.suspended: raise HTTPException(404, "Hood not found")
    m = db.get(M.TownMember, (tid, u.id))
    if not m or m.role not in ("owner", "admin"): raise HTTPException(403, "Only the Hood's owner or admins can change this")
    return t

def card(db: Session, t: M.Town, saved: set) -> dict:
    mt = meta(db, t.id)
    from sqlalchemy import func
    n = db.scalar(select(func.count()).select_from(M.TownMember).where(M.TownMember.town_id == t.id)) or 0
    return {"id": t.id, "name": t.name, "about": t.about, "hue": t.hue, "open": t.open, "members": n, "tags": mt.get("tags", []),
            "language": mt.get("language"), "saved": t.id in saved, "hasWelcome": bool(mt.get("welcome"))}

def _saved(db: Session, uid: str) -> list[str]:
    r = db.get(M.KV, (SAVED, uid)); return list((r.value or {}).get("ids", [])) if r else []


class MetaIn(BaseModel):
    tags: list[str] | None = Field(default=None, max_length=8); language: str | None = None; welcome: str | None = Field(default=None, max_length=2000)

@router.put("/towns/{tid}/meta")
def put_meta(tid: str, b: MetaIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _admin(db, tid, u); cur = meta(db, tid)
    if b.tags is not None:
        K.require_on(db, ITEM["tags"], "hush")
        tags = sorted({" ".join(x.lower().split()) for x in b.tags if x.strip()})
        if any(not TAG.match(x) for x in tags): raise HTTPException(400, "Tags: 2–24 letters, digits, spaces or dashes")
        cur["tags"] = tags
    if b.language is not None:
        K.require_on(db, ITEM["language"], "hush")
        if b.language and b.language not in LANGS: raise HTTPException(400, "Unknown language")
        cur["language"] = b.language or None
    if b.welcome is not None:
        K.require_on(db, ITEM["guide"], "hush"); cur["welcome"] = b.welcome.strip()
    from .kvutil import kv_put
    kv_put(db, META, tid, cur); audit(db, u.handle, "town.meta", f"{tid} {','.join(b.model_dump(exclude_none=True))}"); db.commit()
    return cur

@router.get("/towns/discover")
def discover(q: str = Query("", max_length=60), tag: str | None = Query(None, max_length=24), lang: str | None = Query(None, max_length=5),
             limit: int = Query(30, ge=1, le=100), offset: int = Query(0, ge=0), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    K.require_on(db, ITEM["directory"], "hush")
    if lang: K.require_on(db, ITEM["language"], "hush")
    mine = select(M.TownMember.town_id).where(M.TownMember.user_id == u.id)
    s = select(M.Town).where(M.Town.suspended == False, or_(M.Town.open == True, M.Town.id.in_(mine)))  # noqa: E712
    if q.strip(): s = s.where(or_(M.Town.name.ilike(f"%{q.strip()}%"), M.Town.about.ilike(f"%{q.strip()}%")))
    towns = db.scalars(s.order_by(M.Town.at.desc()).limit(1000)).all()
    from .v2common import blocked_between
    towns = [t for t in towns if not blocked_between(db, u.id, t.owner_id)]
    if tag: towns = [t for t in towns if tag.lower() in meta(db, t.id).get("tags", [])]
    if lang: towns = [t for t in towns if meta(db, t.id).get("language") == lang]
    saved = set(_saved(db, u.id))
    return {"total": len(towns), "items": [card(db, t, saved) for t in towns[offset:offset + limit]]}

@router.get("/towns/tags")
def tags(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    K.require_on(db, ITEM["tags"], "hush")
    from collections import Counter
    open_ids = {t for t in db.scalars(select(M.Town.id).where(M.Town.suspended == False, M.Town.open == True))}  # noqa: E712
    c = Counter(x for r in db.scalars(select(M.KV).where(M.KV.ns == META)) if r.key in open_ids for x in (r.value or {}).get("tags", []))
    return {"items": [{"tag": k, "hoods": n} for k, n in c.most_common(50)]}

@router.get("/towns/{tid}/welcome")
def welcome(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    K.require_on(db, ITEM["guide"], "hush")
    t = db.get(M.Town, tid)
    if not t or t.suspended or not db.get(M.TownMember, (tid, u.id)): raise HTTPException(404, "Hood not found")
    return {"id": tid, "name": t.name, "welcome": meta(db, tid).get("welcome", ""), "rules": t.rules}

@router.get("/me/saved-hoods")
def saved_list(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    K.require_on(db, ITEM["save"], "hush")
    ids = _saved(db, u.id); ts = {t.id: t for t in db.scalars(select(M.Town).where(M.Town.id.in_(ids), M.Town.suspended == False))}  # noqa: E712
    return {"items": [card(db, ts[i], set(ids)) for i in ids if i in ts]}

@router.post("/me/saved-hoods/{tid}")
def save(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    K.require_on(db, ITEM["save"], "hush")
    t = db.get(M.Town, tid)
    if not t or t.suspended or not (t.open or db.get(M.TownMember, (tid, u.id))): raise HTTPException(404, "Hood not found")
    from .kvutil import kv_lock
    r = kv_lock(db, SAVED, u.id, {"ids": []}); ids = [x for x in (r.value or {}).get("ids", []) if x != tid]
    if len(ids) >= 200: raise HTTPException(400, "Up to 200 saved Hoods")
    r.value = {"ids": [tid, *ids]}; db.commit(); return {"saved": True}

@router.delete("/me/saved-hoods/{tid}")
def unsave(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    K.require_on(db, ITEM["save"], "hush")
    from .kvutil import kv_lock
    r = kv_lock(db, SAVED, u.id, {"ids": []}); r.value = {"ids": [x for x in (r.value or {}).get("ids", []) if x != tid]}; db.commit()
    return {"saved": False}


def hood_activity(db: Session, u: M.User, since: int) -> list[dict]:
    """Per Hood you belong to or saved: new messages (not yours), board posts and new members since `since`."""
    from sqlalchemy import func
    mine = set(db.scalars(select(M.TownMember.town_id).where(M.TownMember.user_id == u.id))) | set(_saved(db, u.id))
    out = []
    for t in db.scalars(select(M.Town).where(M.Town.id.in_(mine), M.Town.suspended == False)):  # noqa: E712
        chans = select(M.TownChannel.id).where(M.TownChannel.town_id == t.id)
        member = db.get(M.TownMember, (t.id, u.id)) is not None
        msgs = db.scalar(select(func.count()).select_from(M.TownMessage).where(M.TownMessage.channel_id.in_(chans), M.TownMessage.at > since,
                                                                               M.TownMessage.sender != u.id)) or 0 if (member or t.open) else 0
        board = db.scalar(select(func.count()).select_from(M.TownBoard).where(M.TownBoard.town_id == t.id, M.TownBoard.at > since)) or 0
        joined = db.scalar(select(func.count()).select_from(M.TownMember).where(M.TownMember.town_id == t.id, M.TownMember.at > since, M.TownMember.user_id != u.id)) or 0
        if msgs or board or joined: out.append({"id": t.id, "name": t.name, "messages": msgs, "boardPosts": board, "newMembers": joined})
    return sorted(out, key=lambda x: -(x["messages"] + 5 * x["boardPosts"]))

@router.get("/me/hood-digest")
def hood_digest(days: int = Query(7, ge=1, le=30), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    K.require_on(db, ITEM["digest"], "hush")
    items = hood_activity(db, u, M.now_ms() - days * 86_400_000)
    return {"days": days, "items": items[:30], "hoodsWithActivity": len(items)}
