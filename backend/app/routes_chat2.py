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
    from .chat_story_extras import since
    if (cut := since(db, c, u.id)): q = q.where(M.ChatMsg.at >= cut)      # groupHistory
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
    from .realtime import feature as _feature
    from .more_chat import private
    can_save = bool(_feature(db, u, "chatDownloads"))      # R184: the app shows Save only where this is true; viewing is unaffected
    out = []
    for m in rows:
        item = {"id": m.id, "at": m.at, "from": "me" if m.sender == u.id else m.sender, "canDownload": can_save and not private(c)}
        if kind == "links":
            item["links"] = URL_RE.findall(m.text or "")[:5]; item["text"] = (m.text or "")[:200]
            if not item["links"]: continue
        else:
            item["attachment"] = signed_attachment({k: (m.attachment or {}).get(k) for k in ("url", "name", "size", "mime", "kind", "durationSec")}, db=db, viewer=u.id, conv=c); item["caption"] = (m.text or "")[:200]
        out.append(item)
    # the cursor is the last row looked at, shown or not; nextId is for apps that page by (at, id)
    return {"items": out, "next": rows[-1].at if more else None, "nextId": rows[-1].id if more else None}


@router.get("/conv/{cid}/messages/{mid}/download")
def save_one(cid: str, mid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """R184 item 1: the app's Save for a chat photo or video. Refused (403) while chatDownloads is OFF; viewing is not affected.
    It limits the app's own save only: it cannot stop a screenshot or screen capture."""
    from .realtime import feature
    if not feature(db, u, "chatDownloads"): raise HTTPException(403, "Saving chat media is switched off")
    c = get_conv(db, cid, u)
    from .more_chat import refuse_private; refuse_private(c, "saved from")
    m = db.get(M.ChatMsg, mid)
    if not m or m.conv_id != c.id or m.deleted or not (m.attachment or {}).get("url"): raise HTTPException(404, "No such file")
    hidden = list(((c.state or {}).get(u.id) or {}).get("hidden") or [])
    if m.kind in ("viewonce", "snap") or m.id in hidden: raise HTTPException(404, "No such file")      # bg vibeloop2 FIX 1: a view-once is seen once and never kept; nor one deleted for me
    from .routes_media import signed_attachment
    a = signed_attachment({k: (m.attachment or {}).get(k) for k in ("url", "name", "size", "mime", "kind", "durationSec")}, db=db, viewer=u.id, conv=c)
    return {"url": a["url"], "name": a.get("name")}


# R164 (owner, 4 Dec): "Message yourself" / saved messages. A Hush chat with one member, the person; features.selfChat, OFF (admin, and per person,
# place, account type and plan through the usual config targeting). One per person (pair_key "<id>|<id>"). Nobody else is in it, so nothing is
# announced, pushed or counted unread. Switched off: what is in it stays readable and can be deleted or exported; nothing new is written into it.
from .config_resolver import BASE  # noqa: E402
from .feature_registry import META  # noqa: E402
BASE["features"].setdefault("selfChat", False); META["selfChat"] = ("hush", "vibeloop2", "normal", [])
BASE["features"].setdefault("chatDownloads", True); META["chatDownloads"] = ("hush", "vibeloop5", "normal", [])      # R184 item 1 (7 Dec): saving a chat photo or video; released = ON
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


# R164 L1277 Drop Request (features.dropRequest, OFF): ask somebody in the chat for a file. It is an ordinary message (so blocks, the PIN lock,
# fading and every send rule apply) that carries ref {type: "filereq", status}; a file sent as a reply to it marks it "sent".
from .config_resolver import BASE as _B2  # noqa: E402
from .feature_registry import META as _M2  # noqa: E402
_B2["features"].setdefault("dropRequest", False); _M2["dropRequest"] = ("hush", "vibeloop2", "normal", [])
from pydantic import BaseModel as _BM, Field as _F  # noqa: E402


class FileAskIn(_BM): text: str = _F(min_length=1, max_length=200)


@router.post("/conv/{cid}/file-request")
def ask_for_file(cid: str, b: FileAskIn, u: M.User = Depends(__import__("app.ratelimit", fromlist=["write_limit"]).write_limit("message")), db: Session = Depends(get_db)):
    from .realtime import section_on; section_on(db, u, "dropRequest")
    from .routes_chat import MsgIn, send_into
    c = get_conv(db, cid, u)
    return send_into(db, c, MsgIn(text=b.text.strip()), u, ref={"type": "filereq", "status": "open"})


def answered(db: Session, m: M.ChatMsg) -> None:
    """Called by send_into after a file went out as a reply: the request it answers (somebody else's, open, same chat) is marked sent."""
    if not m.reply_to or m.kind not in ("file", "voice"): return
    r = db.get(M.ChatMsg, m.reply_to)
    if r and r.conv_id == m.conv_id and r.sender != m.sender and isinstance(r.ref, dict) and r.ref.get("type") == "filereq" and r.ref.get("status") == "open":
        r.ref = {**r.ref, "status": "sent", "by": m.sender, "msg": m.id}


# R164 L1208 Batch Drop (features.batchDrop, OFF): several files in one action. Each goes through the one send path (owner, size, type,
# blocks, filters, switches); the words go with the first. Ownership of every file is checked before the first is sent; after that it stops
# at the first refusal (a scan hold, a type or size rule): those before it stay sent, as if they had been sent one by one. Each file counts
# against the message limit.
_B2["features"].setdefault("batchDrop", False); _M2["batchDrop"] = ("hush", "vibeloop2", "normal", [])
BATCH_MAX = 10


class BatchIn(_BM):
    urls: list[str] = _F(min_length=2, max_length=BATCH_MAX); text: str = _F(default="", max_length=1000)


@router.post("/conv/{cid}/batch")
def send_batch(cid: str, b: BatchIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import section_on; section_on(db, u, "batchDrop")
    from .routes_chat import MsgIn, AttachIn, send_into
    from pydantic import ValidationError
    from fastapi import HTTPException as _HE
    c = get_conv(db, cid, u)
    try: items = [MsgIn(attachment=AttachIn(url=x), text=b.text.strip() if i == 0 else "") for i, x in enumerate(dict.fromkeys(b.urls))]
    except ValidationError: raise _HE(400, "Each file must be an upload of yours (/media/…)")
    for it in items:      # checked first, sent second: no half batch
        mf = db.get(M.MediaFile, it.attachment.url.split("/")[-1].split(".")[0])
        if not mf or mf.owner_id != u.id: raise _HE(400, "Upload the files first")
    from .ratelimit import enforce_write
    out = []
    for it in items:
        enforce_write("message", u.id, "", db, u); out.append(send_into(db, c, it, u))
    return {"messages": out}


# R164 L1275 Plan Bubble (features.planBubble, OFF): turn a message I can read into a task or an event in my own planner, with a pointer back
# to the message. Only my planner: nobody is added (sharing stays the planner's own invitation, which asks them first). The words are copied
# once; a message that is end-to-end encrypted, view-once, a Zap or deleted can't be turned into one (the server can't, or mustn't, read it).
_B2["features"].setdefault("planBubble", False); _M2["planBubble"] = ("hush", "vibeloop2", "normal", ["planner"])


class PlanIn(_BM):
    kind: str = _F(pattern="^(task|event)$"); at: int | None = None; title: str | None = _F(default=None, max_length=120)


@router.post("/messages/{mid}/plan")
def message_to_plan(mid: str, b: PlanIn, u: M.User = Depends(__import__("app.ratelimit", fromlist=["write_limit"]).write_limit("post")), db: Session = Depends(get_db)):
    from fastapi import HTTPException as _HE
    from .realtime import section_on; section_on(db, u, "planBubble")
    m, c = get_msg(db, mid, u)
    if m.deleted or m.enc or m.kind in ("viewonce", "snap", "system"): raise _HE(409, "This message can't become a plan")
    from . import private_chats as PCx
    if PCx.is_locked(db, u, c): raise _HE(409, "A message from a locked chat can't become a plan")      # its words would sit outside the lock (as translation, local_ai)
    if m.expires_at: raise _HE(409, "This message fades: it can't become a plan")      # its words would outlive the timer the chat chose
    title = " ".join((b.title or m.text or "").split())[:120]
    if not title: raise _HE(400, "Give it a name")
    from . import planner as P
    body = {"title": title}
    if b.kind == "event":
        if b.at is None: raise _HE(400, "Choose a date and time")
        body["at"] = b.at; out = P.add_event(body, None, u, db)
    else: out = P.add_task(body, None, u, db)
    return {**out, "fromMessage": {"id": m.id, "convId": c.id}}
