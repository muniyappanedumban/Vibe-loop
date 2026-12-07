"""GIFs without an outside service (EM-12-017). Owner decision 28 Nov 2026: free and self-hosted — GIFs come only from
what people upload. No Giphy/Tenor, no tracking pixels.

  POST   /gifs {url, tags[], share}   add one of YOUR uploaded GIF/WebP/PNG images to your own GIFs; share=true also offers
                                      it to the shared pack, which a moderator must approve first
  GET    /gifs?q=                     your GIFs + approved shared ones, matched on tags
  DELETE /gifs/{id}                   remove from your GIFs (also withdraws it from the shared pack)
  GET    /admin/gifs/pending · POST /admin/gifs/{id}/review {approve}   (content permission)

Stored in KV ns="gifs" (no migration). Only files that passed the upload safety scan can be added. Switch: features.gifLibrary (off).
"""
import re, secrets
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .kvutil import kv_by
from .config_resolver import BASE
from .db import get_db
from .perms import perm
from .security import current_user, audit

BASE["features"]["gifLibrary"] = False
router = APIRouter(tags=["gifs"])
NS, MAX_MINE = "gifs", 300
MOD = perm("content")
OK_MIME = ("image/gif", "image/webp", "image/png")

def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "gifLibrary"): raise HTTPException(404, "Not available")

def _of(db: Session, field: str, value: str) -> list[M.KV]: return list(db.scalars(select(M.KV).where(*kv_by(NS, field, value))))
def _out(k: M.KV) -> dict:
    v = k.value; return {"id": k.key, "url": v["url"], "tags": v.get("tags", []), "shared": v.get("shared"), "at": v.get("at", 0)}

def is_shared_gif(db: Session, media_id: str) -> bool:
    """A moderator-approved shared GIF may be sent in chats by anyone (routes_chat owner check)."""
    from .realtime import feature
    if not feature(db, None, "gifLibrary"): return False
    return any(k.value.get("shared") == "approved" for k in _of(db, "media", media_id))

class GifIn(BaseModel):
    url: str = Field(max_length=300)
    tags: list[str] = Field(default_factory=list, max_length=8)
    share: bool = False

@router.post("/gifs")
def add_gif(b: GifIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    mid = b.url.split("/")[-1].split("?")[0].split(".")[0]
    m = db.get(M.MediaFile, mid) if re.fullmatch(r"[0-9a-f]{8,40}", mid) else None
    if not m or m.owner_id != u.id: raise HTTPException(404, "Upload not found")
    if m.mime not in OK_MIME: raise HTTPException(400, "Only GIF, WebP or PNG images")
    if m.scan_status != "clean" or m.view_once: raise HTTPException(400, "This file can't be used")
    mine = _of(db, "owner", u.id)
    if len(mine) >= MAX_MINE: raise HTTPException(400, f"You can keep up to {MAX_MINE} GIFs")
    if any(k.value.get("media") == mid for k in mine): raise HTTPException(409, "Already in your GIFs")
    tags = sorted({t.strip().lower()[:24] for t in b.tags if t.strip()})
    gid = secrets.token_hex(8)
    from .media_publish import publish
    publish(db, m, u.id)   # sent in chats and shown in the picker; it's the owner's own upload
    db.add(M.KV(ns=NS, key=gid, value={"owner": u.id, "media": mid, "url": f"/media/{m.id}.{m.mime.split('/')[1]}", "tags": tags,
                                       "shared": "pending" if b.share else None, "at": M.now_ms()}))
    db.commit(); return {"id": gid, "url": f"/media/{m.id}.{m.mime.split('/')[1]}", "tags": tags, "shared": "pending" if b.share else None}

@router.get("/gifs")
def list_gifs(q: str = Query("", max_length=40), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    words = [w for w in re.split(r"\W+", q.lower()) if w]
    mine, shared = [], []
    for k in {k.key: k for k in _of(db, "owner", u.id) + _of(db, "shared", "approved")}.values():
        v = k.value
        if words and not all(any(t.startswith(w) for t in v.get("tags", [])) for w in words): continue
        if v.get("owner") == u.id: mine.append({**_out(k), "mine": True})
        elif v.get("shared") == "approved": shared.append({**_out(k), "mine": False})
    key = lambda x: -x["at"]
    return {"mine": sorted(mine, key=key)[:60], "shared": sorted(shared, key=key)[:60]}

@router.delete("/gifs/{gid}")
def remove_gif(gid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); k = db.get(M.KV, (NS, gid))
    if not k or k.value.get("owner") != u.id: raise HTTPException(404, "Not found")
    db.delete(k); db.commit(); return {"ok": True}

@router.get("/admin/gifs/pending")
def pending(a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    return [{**_out(k), "owner": k.value.get("owner")} for k in _of(db, "shared", "pending")][:200]

class ReviewIn(BaseModel): approve: bool

@router.post("/admin/gifs/{gid}/review")
def review(gid: str, b: ReviewIn, a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    k = db.get(M.KV, (NS, gid))
    if not k or k.value.get("shared") != "pending": raise HTTPException(404, "Not pending")
    k.value = {**k.value, "shared": "approved" if b.approve else "rejected", "reviewedBy": a.id}
    audit(db, a.id, "gif.review", f"{gid} approve={b.approve}"); db.commit(); return {"id": gid, "shared": k.value["shared"]}
