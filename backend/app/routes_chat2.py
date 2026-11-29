"""V7-CHAT additions (chat group): "Delete for me" and the per-chat media / files / links gallery.
Reactions, reply, forward, copy, star, pin, edit and unsend-for-everyone already live in routes_chat."""
import re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, or_
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user
from .routes_chat import get_conv, get_msg, set_state

router = APIRouter()
HIDE_MAX = 3000
URL_RE = re.compile(r"https?://[^\s<>\"']{4,300}", re.I)


@router.post("/messages/{mid}/hide")
def hide_for_me(mid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Delete for me: the message disappears from my copy of the chat only. Everyone else still sees it."""
    m, c = get_msg(db, mid, u)
    hidden = list(((c.state or {}).get(u.id) or {}).get("hidden") or [])
    if m.id not in hidden: hidden.append(m.id)
    set_state(c, u.id, hidden=hidden[-HIDE_MAX:]); db.commit()
    return {"ok": True, "hidden": m.id}


@router.get("/conv/{cid}/media")
def conv_media(cid: str, kind: Literal["media", "files", "links"] = "media", before: int | None = Query(None, ge=0), limit: int = Query(60, ge=1, le=120),
               u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Photos & videos, files, or links shared in one chat — newest first. Skips unsent, view-once, expired,
    scheduled-not-yet-sent, hidden-for-me and end-to-end encrypted messages (the server can't read those)."""
    c = get_conv(db, cid, u); now = M.now_ms()
    hidden = set(((c.state or {}).get(u.id) or {}).get("hidden") or [])
    from .scheduled_notices import not_held
    q = select(M.ChatMsg).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.deleted == False, M.ChatMsg.enc.is_(None),  # noqa: E712
                                or_(M.ChatMsg.expires_at == None, M.ChatMsg.expires_at > now),  # noqa: E711
                                or_(M.ChatMsg.send_at == None, M.ChatMsg.send_at <= now), not_held(db, u.id))  # noqa: E711
    q = q.where(M.ChatMsg.attachment.is_not(None)) if kind != "links" else q.where(M.ChatMsg.text.ilike("%http%"))
    if before is not None: q = q.where(M.ChatMsg.at < before)
    out = []
    for m in db.scalars(q.order_by(M.ChatMsg.at.desc()).limit(limit * 3)):
        if m.id in hidden: continue
        att = m.attachment or {}
        if att.get("viewOnce") or m.kind in ("snap", "viewonce"): continue
        is_media = att.get("kind") in ("image", "video") or str(att.get("mime", "")).startswith(("image/", "video/"))
        if kind == "media" and not is_media: continue
        if kind == "files" and is_media: continue
        item = {"id": m.id, "at": m.at, "from": "me" if m.sender == u.id else m.sender}
        if kind == "links": item["links"] = URL_RE.findall(m.text or "")[:5]; item["text"] = (m.text or "")[:200]
        else:
            from .routes_media import signed_attachment  # chat files are private: short-lived signed links, like in the chat itself
            item["attachment"] = signed_attachment({k: att.get(k) for k in ("url", "name", "size", "mime", "kind", "durationSec")}); item["caption"] = (m.text or "")[:200]
        if kind == "links" and not item["links"]: continue
        out.append(item)
        if len(out) >= limit: break
    return {"items": out, "next": out[-1]["at"] if len(out) >= limit else None}
