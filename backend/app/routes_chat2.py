"""V7-CHAT additions (chat group): "Delete for me" and the per-chat media / files / links gallery.
Reactions, reply, forward, copy, star, pin, edit and unsend-for-everyone already live in routes_chat."""
import re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user
from .routes_chat import get_conv, get_msg, set_state

router = APIRouter()
HIDE_MAX = 3000
TIES = 200
URL_SQL = r"https?://[^[:space:]<>\"']{4,}"   # URL_RE for Postgres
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
def conv_media(cid: str, kind: Literal["media", "files", "links"] = "media", before: int | None = Query(None, ge=0), beforeId: str | None = Query(None, max_length=40), limit: int = Query(60, ge=1, le=120),
               u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Photos & videos, files, or links shared in one chat — newest first. Skips unsent, view-once, expired,
    scheduled-not-yet-sent, hidden-for-me and end-to-end encrypted messages (the server can't read those)."""
    from .private_chats import reading
    c = get_conv(db, cid, u); reading(db, u, c); now = M.now_ms()
    hidden = list(((c.state or {}).get(u.id) or {}).get("hidden") or [])
    # Everything is filtered in SQL, so a page is only short when nothing older is left. (It used to look at limit*3 rows, and a text
    # message counts as one: send() stores its empty attachment as JSON null, which IS NOT NULL matches.)
    url, mk, mime = (M.ChatMsg.attachment[x].as_string() for x in ("url", "kind", "mime"))
    q = select(M.ChatMsg).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.deleted == False, M.ChatMsg.enc.is_(None),  # noqa: E712
                                or_(M.ChatMsg.expires_at == None, M.ChatMsg.expires_at > now),  # noqa: E711
                                or_(M.ChatMsg.send_at == None, M.ChatMsg.send_at <= now),  # noqa: E711
                                M.ChatMsg.kind.notin_(("snap", "viewonce")), func.coalesce(M.ChatMsg.attachment["viewOnce"].as_string(), "false") != "true")
    if hidden: q = q.where(M.ChatMsg.id.notin_(hidden))
    if kind == "links": q = q.where(M.ChatMsg.text.regexp_match(URL_SQL, flags="i"))
    else:
        media = func.coalesce(or_(mk.in_(("image", "video")), mime.like("image/%"), mime.like("video/%")), False)
        q = q.where(url.is_not(None), media if kind == "media" else ~media)
    if before is not None:
        q = q.where(or_(M.ChatMsg.at < before, and_(M.ChatMsg.at == before, M.ChatMsg.id < beforeId)) if beforeId else M.ChatMsg.at < before)
    q = q.order_by(M.ChatMsg.at.desc(), M.ChatMsg.id.desc())
    rows = list(db.scalars(q.limit(limit + 1))); more = len(rows) > limit
    if more:
        # Apps that only send `before` would skip the rest of this millisecond, so a page never ends in the middle of one (bounded).
        last = rows[limit - 1]; tied = rows[limit].at == last.at; rows = rows[:limit]
        if tied and not beforeId:
            rows += db.scalars(q.where(M.ChatMsg.at == last.at, M.ChatMsg.id < last.id).limit(TIES)).all()
            more = db.scalar(q.where(M.ChatMsg.at < last.at).limit(1)) is not None or len(rows) == limit + TIES
    from .routes_media import signed_attachment  # chat files are private: short-lived signed links, like in the chat itself
    out = []
    for m in rows:
        item = {"id": m.id, "at": m.at, "from": "me" if m.sender == u.id else m.sender}
        if kind == "links":
            item["links"] = URL_RE.findall(m.text or "")[:5]; item["text"] = (m.text or "")[:200]
            if not item["links"]: continue
        else:
            item["attachment"] = signed_attachment({k: (m.attachment or {}).get(k) for k in ("url", "name", "size", "mime", "kind", "durationSec")}, db=db, viewer=u.id, conv=c); item["caption"] = (m.text or "")[:200]
        out.append(item)
    # the cursor is the last row looked at, shown or not; nextId is for apps that page by (at, id)
    return {"items": out, "next": rows[-1].at if more else None, "nextId": rows[-1].id if more else None}


# R164 (owner, 4 Dec): "Message yourself" / saved messages. A Hush chat with one member, the person; features.selfChat, OFF (admin, and per person,
# place, account type and plan through the usual config targeting). One per person (pair_key "<id>|<id>"). Nobody else is in it, so nothing is
# announced, pushed or counted unread. Switched off: what is in it stays readable and can be deleted or exported; nothing new is written into it.
from .config_resolver import BASE  # noqa: E402
from .feature_registry import META  # noqa: E402
BASE["features"].setdefault("selfChat", False); META["selfChat"] = ("hush", "vibeloop2", "normal", [])
SELF_TITLE = "Message yourself"


def is_self(c: M.Conv) -> bool: return not c.group and list(dict.fromkeys(c.members or [])) == list(c.members or []) and len(c.members or []) == 1


@router.post("/conv/self")
def self_chat(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import section_on; section_on(db, u, "selfChat")
    from .routes_chat import conv_json, pair_key
    from sqlalchemy.exc import IntegrityError
    k = pair_key(u.id, u.id)
    if c := db.scalar(select(M.Conv).where(M.Conv.pair_key == k)): return conv_json(db, c, u)
    c = M.Conv(title=SELF_TITLE, group=False, members=[u.id], created_by=u.id, state={u.id: {}}, pair_key=k, module="hush")
    try:
        with db.begin_nested(): db.add(c); db.flush()
    except IntegrityError: c = db.scalar(select(M.Conv).where(M.Conv.pair_key == k))      # two taps at once: one chat
    db.commit(); return conv_json(db, c, u)
