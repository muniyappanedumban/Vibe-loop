"""Part 14 channelThreads (owner OK 19 Dec, gap parts): comments under a Hush broadcast channel post. features.channelThreads, OFF;
it needs broadcastChannels. Extends routes_channels (same visibility rules: a private channel is for its subscribers, blocks hold).
The channel owner turns comments on for the channel (OFF until then). Hush stays ad-free; nothing here is shown to advertisers.

  PUT    /channels/{cid}/threads {on}                          channel owner
  GET    /channels/{cid}/posts/{pid}/comments                  readers, while on; people in a block with me are left out
  POST   /channels/{cid}/posts/{pid}/comments {text, replyTo?} readers, while on
  DELETE /channels/{cid}/posts/{pid}/comments/{cmid}           my own, or the channel owner's

Storage is KV (no migration): chanthreadcfg "<cid>" {on}; chanthreadc "<pid>:<cmid>" {channel, by, text, at, replyTo}:
erased with the person (erase_extra.BY_OWNER by) and in their download (export_kv)."""
import secrets
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from . import models as M
from .models_channels import HushChannel, ChannelPost
from .ratelimit import write_limit
from .security import current_user, audit
from .v2common import blocked_between
from . import routes_channels as RC

BASE["features"].setdefault("channelThreads", False); META["channelThreads"] = ("hush", "vibeloop3", "normal", ["broadcastChannels"])
router = APIRouter(tags=["channels"])
CFG, CMT, PAGE = "chanthreadcfg", "chanthreadc", 50


def _on(db: Session, u: M.User) -> None:
    from .feature_center import need
    RC._on(db, u); need(db, u, "channelThreads")

def _cfg(db: Session, cid: str) -> bool:
    r = db.get(M.KV, (CFG, cid)); return bool(r and isinstance(r.value, dict) and r.value.get("on"))

def _read(db: Session, u: M.User, cid: str, pid: str) -> tuple[HushChannel, ChannelPost]:
    c = RC._visible(db, db.get(HushChannel, cid), u)
    if not c.public and c.owner_id != u.id and not RC._sub(db, cid, u.id): raise HTTPException(403, "Subscribe to read this channel")
    p = db.get(ChannelPost, pid)
    if not p or p.channel_id != cid or p.deleted: raise HTTPException(404, "Post not found")
    return c, p

def _open(db: Session, u: M.User, cid: str, pid: str) -> tuple[HushChannel, ChannelPost]:
    c, p = _read(db, u, cid, pid)
    if not _cfg(db, c.id): raise HTTPException(403, "Comments are off in this channel")
    return c, p


class CfgIn(BaseModel): on: bool

@router.put("/channels/{cid}/threads")
def set_threads(cid: str, b: CfgIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); c = RC._visible(db, db.get(HushChannel, cid), u)
    if c.owner_id != u.id: raise HTTPException(403, "Only the owner can change this")
    r = db.get(M.KV, (CFG, c.id))
    if r: r.value = {"on": b.on}
    else: db.add(M.KV(ns=CFG, key=c.id, value={"on": b.on}))
    audit(db, u.handle, "channel.threads", f"{c.id} on={b.on}"); db.commit(); return {"on": b.on}


@router.get("/channels/{cid}/posts/{pid}/comments")
def list_comments(cid: str, pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); c, p = _read(db, u, cid, pid)
    if not _cfg(db, c.id): return {"on": False, "items": []}
    rows = db.scalars(select(M.KV).where(M.KV.ns == CMT, M.KV.key.startswith(f"{p.id}:", autoescape=True))).all()
    vals = sorted(((r.key.split(":", 1)[1], r.value or {}) for r in rows), key=lambda kv: kv[1].get("at", 0))
    people = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_({v.get("by") for _, v in vals} or {""})))}
    from .leaving import hidden_from
    out = []
    for k, v in vals:
        by = people.get(v.get("by"))
        if not by or (by.id != u.id and blocked_between(db, u.id, by.id)): continue
        out.append({"id": k, "text": v.get("text", ""), "at": v.get("at"), "replyTo": v.get("replyTo"), "mine": by.id == u.id,
                    "byOwner": by.id == c.owner_id, "by": None if hidden_from(u, by) else {"id": by.id, "name": by.name, "handle": by.handle}})
    return {"on": True, "items": out[-PAGE:], "count": len(out), "canRemoveAll": c.owner_id == u.id}


class CommentIn(BaseModel): text: str = Field(min_length=1, max_length=500); replyTo: str | None = Field(default=None, max_length=20)

@router.post("/channels/{cid}/posts/{pid}/comments")
def add_comment(cid: str, pid: str, b: CommentIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    _on(db, u); c, p = _open(db, u, cid, pid); text = b.text.strip()
    if not text: raise HTTPException(400, "Write something first")
    if b.replyTo and not db.get(M.KV, (CMT, f"{p.id}:{b.replyTo}")): raise HTTPException(404, "That comment is gone")
    cmid = "c" + secrets.token_hex(6); now = M.now_ms()
    db.add(M.KV(ns=CMT, key=f"{p.id}:{cmid}", value={"channel": c.id, "by": u.id, "text": text, "at": now, "replyTo": b.replyTo}))
    if c.public:      # a public channel's words are looked at as other public Hush words are
        from . import safety_words; safety_words.look(db, u, "hush", text, f"channel:{c.id}:{cmid}")
    db.commit(); return {"id": cmid, "text": text, "at": now, "replyTo": b.replyTo, "mine": True}


@router.delete("/channels/{cid}/posts/{pid}/comments/{cmid}")
def remove_comment(cid: str, pid: str, cmid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); c, p = _read(db, u, cid, pid)
    r = db.get(M.KV, (CMT, f"{p.id}:{cmid[:20]}"))
    if not r: raise HTTPException(404, "Comment not found")
    if (r.value or {}).get("by") != u.id and c.owner_id != u.id: raise HTTPException(403, "You can remove only your own comments")
    db.delete(r); audit(db, u.handle, "channel.comment_delete", f"{c.id} {p.id} {cmid}"); db.commit(); return {"ok": True}
