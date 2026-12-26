"""Duets — side-by-side remix of someone's public video (EM-13-052, SOC-025 Duo Motion).

You record your own clip; it is posted as a normal video Drop that links back to the original, and the render worker
joins the two side by side (original on the left, yours on the right, both audio tracks mixed). Until the render
finishes, or on servers without ffmpeg, the app plays the two clips together from `duet.of` (the link is kept either way).

Rules: the original must be a public, visible, unhidden video Drop; its author must allow duets (account setting
`allowDuets`, default on for adults and off for teens, plus a per-Drop switch); blocked either way → not found; teens'
videos can never be dueted. Admin switch features.duets (off by default).

  POST /posts/{pid}/duet          {mediaUrl, text, layout: side|top}  → the new Drop (kind motion)
  GET  /posts/{pid}/duets         duets of this Drop that you can see
  PUT  /posts/{pid}/duet-settings {allow}   (author only) per-Drop switch
  PUT  /me/duet-settings          {allow}   account-wide switch
State: kv ns "duet" (key = new post id → {of, layout}), kv ns "duet_off" (key = original post id).
"""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .leaving import gone_for
from .db import get_db
from . import models as M
from .kvutil import kv_by
from .security import current_user, audit

router = APIRouter()
NS, OFF = "duet", "duet_off"


def _enabled(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "duets"): raise HTTPException(503, "Pairclips aren't turned on yet")

def duets_allowed(u: M.User) -> bool:
    """For the whole account: never of someone under 18, else what they chose."""
    from .routes_trust import is_teen
    return not is_teen(u) and (u.settings or {}).get("allowDuets") is not False

def author_allows(db: Session, author: M.User, p: M.Post) -> bool:
    if not duets_allowed(author): return False
    return db.get(M.KV, (OFF, p.id)) is None

def _original(db: Session, pid: str, u: M.User) -> tuple[M.Post, M.User]:
    from .routes_feed import can_see, blocked_ids
    p = db.get(M.Post, pid); nf = HTTPException(404, "Video not found")
    if not p or p.hidden or p.publish_at or p.media_kind != "video" or not p.media_url: raise nf
    a = db.get(M.User, p.author_id)
    if gone_for(u, a) or a.id in __import__("app.leaving", fromlist=["Blocked"]).Blocked(db, u.id) or not can_see(db, p, u): raise nf
    if a.id != u.id and u.id in __import__("app.leaving", fromlist=["Blocked"]).Blocked(db, a.id): raise nf
    if p.audience != "public": raise HTTPException(403, "Only public videos can be dueted")
    return p, a


class DuetIn(BaseModel):
    mediaUrl: str = Field(max_length=120, pattern=r"^/media/[\w.-]+$"); text: str = Field(default="", max_length=2200)  # caption optional (owner 30 Nov): the video is the content
    layout: Literal["side", "top", "stitch", "stage"] = "side"
    fixTime: bool = False      # features.duetPlus (OFF): start the later one earlier, so that both move together
    stitchSec: int = Field(default=5, ge=1, le=5)   # R164 stitch: how much of the original comes first

@router.post("/posts/{pid}/duet")
def make_duet(pid: str, b: DuetIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .v2common import publishing_open; publishing_open(db)
    _enabled(db, u)
    if b.layout == "stitch":
        from .realtime import feature
        if not feature(db, u, "stitch"): raise HTTPException(404, "Not available")   # R164 (tab vibeloop6), strict OFF; asked first, so nothing about the original shows
    from .realtime import feature
    plus = feature(db, u, "duetPlus")
    if b.layout == "stage" and not plus: raise HTTPException(404, "Not available")
    orig, author = _original(db, pid, u)
    if db.get(M.KV, (NS, orig.id)): raise HTTPException(400, "You can't duet a duet — duet the original")
    if author.id != u.id and not author_allows(db, author, orig): raise HTTPException(403, f"{author.name} doesn't allow duets on this video")
    mf = db.get(M.MediaFile, b.mediaUrl.split("/")[-1].split(".")[0])
    if not mf or mf.owner_id != u.id or mf.kind != "video": raise HTTPException(400, "Record or upload your own video first")
    from .main import create_post, PostIn
    out = create_post(PostIn(kind="motion", text=b.text, mediaUrl=b.mediaUrl, audience="public"), u, db)   # same checks as any Drop
    from .kvutil import kv_put
    kv_put(db, NS, out["id"], {"of": orig.id, "layout": b.layout, "at": M.now_ms(), **({"secs": b.stitchSec} if b.layout == "stitch" else {})})
    np = db.get(M.Post, out["id"])
    np.edit = {**(np.edit or {}), "duetOf": orig.id, "duetLayout": b.layout, "duetMediaUrl": orig.media_url}   # app plays both until rendered
    from . import render
    row = db.get(M.KV, (render.NS, out["id"]))
    if row: row.value = {**row.value, "duet": {"other": orig.media_url, "layout": b.layout, **({"secs": b.stitchSec} if b.layout == "stitch" else {"score": True, "fix": b.fixTime} if plus else {})}}
    if author.id != u.id:
        db.add(M.Notice(user_id=author.id, kind="social", title=f"{u.name} made a duet with your video", body=b.text[:120] or "A video post", route="PostDetail", params={"id": out["id"]}))
    audit(db, u.handle, "post.duet", f"{out['id']} of {orig.id}"); db.commit()
    from .post_edit import edit_json
    out["edit"] = edit_json(np.edit, orig.media_url)
    return {**out, "duet": {"of": orig.id, "layout": b.layout, "original": {"id": orig.id, "mediaUrl": orig.media_url, "author": author.handle}}}

@router.get("/posts/{pid}/duets")
def list_duets(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_feed import can_see
    from .serial import post_json
    orig, _ = _original(db, pid, u); blocked = __import__("app.leaving", fromlist=["Away"]).Away(db, u)
    keys = list(db.scalars(select(M.KV.key).where(*kv_by(NS, "of", orig.id))))
    posts = [p for p in __import__("app.leaving", fromlist=["pre"]).pre(blocked, db.scalars(select(M.Post).where(M.Post.id.in_(keys or [""]))), "author_id") if p and not p.hidden and p.author_id not in blocked and can_see(db, p, u)]
    return {"items": [post_json(db, p, u) for p in sorted(posts, key=lambda x: -x.at)][:50]}

class AllowIn(BaseModel): allow: bool

@router.put("/posts/{pid}/duet-settings")
def post_setting(pid: str, b: AllowIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.get(M.Post, pid)
    if not p or p.author_id != u.id: raise HTTPException(404, "Not found")
    r = db.get(M.KV, (OFF, pid))
    if b.allow and r: db.delete(r)
    elif not b.allow and not r:
        from .kvutil import kv_put
        kv_put(db, OFF, pid, {"at": M.now_ms()})
    audit(db, u.handle, "post.duet_setting", f"{pid} {b.allow}"); db.commit()
    return {"postId": pid, "allowDuets": b.allow}

@router.put("/posts/{pid}/embed-settings")
def embed_setting(pid: str, b: AllowIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """L1468 (11 Dec): per Drop, may other websites show it (the public embed, features["publicSite.embed"])? Default: allowed."""
    from .public_discover import EMBED_OFF
    p = db.get(M.Post, pid[:40])
    if not p or p.author_id != u.id: raise HTTPException(404, "Not found")
    r = db.get(M.KV, (EMBED_OFF, p.id))
    if b.allow and r: db.delete(r)
    elif not b.allow and not r:
        from .kvutil import kv_put
        kv_put(db, EMBED_OFF, p.id, {"at": M.now_ms()})
    audit(db, u.handle, "post.embed_setting", f"{p.id} {b.allow}"); db.commit()
    return {"postId": p.id, "allowEmbed": b.allow}


@router.get("/posts/{pid}/share-settings")
def share_settings(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """L1468: the author's per-Drop choices in one place: remix (duets/stitch), embed and downloads."""
    from .public_discover import EMBED_OFF
    p = db.get(M.Post, pid[:40])
    if not p or p.author_id != u.id: raise HTTPException(404, "Not found")
    return {"postId": p.id, "allowDuets": db.get(M.KV, (OFF, p.id)) is None, "allowEmbed": db.get(M.KV, (EMBED_OFF, p.id)) is None,
            "allowDownloads": bool((db.get(M.KV, ("mediadl", p.id)) or M.KV(value={})).value.get("downloads"))}


@router.put("/me/duet-settings")
def account_setting(b: AllowIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_trust import is_teen
    if b.allow and is_teen(u): raise HTTPException(403, "Pairclips of under-18s' videos are always off")
    from .private_account import fresh_settings; fresh_settings(db, u)
    u.settings = {**(u.settings or {}), "allowDuets": b.allow}
    audit(db, u.handle, "settings.duets", str(b.allow)); db.commit()
    return {"allowDuets": b.allow}

def duet_info(db: Session, pid: str) -> dict | None:
    r = db.get(M.KV, (NS, pid)); return dict(r.value) if r else None
