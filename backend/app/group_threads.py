"""R164 threads and topics in group chats (tab vibeloop9). Switches features.groupThreads and features.groupTopics, both OFF.

Threads: a reply sent with "thread": true goes under the thread's first message (chat_messages.thread_root). The thread is read with
  GET /conv/{cid}/threads/{mid}, oldest first, keyset paged on ix_chat_messages_thread (conv_id, thread_root, at); reply counts for a page
  of messages come from one grouped query on the same index, never a COUNT per message.
Topics: a group's owner or admins name up to MAX_TOPICS topics (Conv.state._g.topics); a message sent with "topic": id belongs to it and is
  read with GET /conv/{cid}/topics/{tid}/messages (ix_chat_messages_topic). Messages of every topic still show in the group's own timeline.
  Rooms (child groups, routes_groups) stay as they are: a topic is a label inside one chat, a room is its own chat.
Both work in groups only, and never on end-to-end encrypted messages' contents (the server sees only the ids)."""
import re
from fastapi import APIRouter, Body, Depends, HTTPException, Query
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from . import models as M
from .security import current_user

BASE["features"].setdefault("groupThreads", False); META["groupThreads"] = ("hush", "vibeloop9", "normal", [])
BASE["features"].setdefault("groupTopics", False); META["groupTopics"] = ("hush", "vibeloop9", "normal", [])
router = APIRouter()
MAX_TOPICS, PAGE = 100, 100
TOPIC_ID = re.compile(r"^[a-z0-9-]{1,24}$")


def _on(db: Session, u: M.User, key: str) -> bool:
    from .realtime import feature
    return feature(db, u, key)


def _topics(c: M.Conv) -> list[dict]:
    return list((((c.state or {}).get("_g") or {}).get("topics")) or [])


def on_send(db: Session, c: M.Conv, u: M.User, reply_to: str | None, thread: bool, topic: str | None) -> dict:
    """routes_chat.send: the extra columns for this message (empty when neither is asked)."""
    kw = {}
    if thread:
        if not c.group or not _on(db, u, "groupThreads"): raise HTTPException(403, "Threads are turned off")
        if not reply_to: raise HTTPException(400, "A thread reply needs replyTo")
        r = db.get(M.ChatMsg, reply_to)
        kw["thread_root"] = (r.thread_root or r.id) if r else reply_to      # a reply to a reply stays in the first message's thread
        if r and r.topic: kw["topic"] = r.topic
    if topic:
        if not c.group or not _on(db, u, "groupTopics"): raise HTTPException(403, "Topics are turned off")
        if topic not in {t["id"] for t in _topics(c)}: raise HTTPException(400, "No such topic in this group")
        if kw.get("topic") and kw["topic"] != topic: raise HTTPException(400, "A thread reply stays in its thread's topic")
        kw["topic"] = topic
    return kw


def reply_counts(db: Session, cid: str, ids: list[str]) -> dict[str, int]:
    if not ids: return {}
    rows = db.execute(select(M.ChatMsg.thread_root, func.count()).where(M.ChatMsg.conv_id == cid, M.ChatMsg.thread_root.in_(ids), M.ChatMsg.deleted == False)  # noqa: E712
                      .group_by(M.ChatMsg.thread_root)).all()
    return {r: n for r, n in rows}


def _visible(q, u: M.User, c: M.Conv):
    now = M.now_ms()
    q = q.where(or_(M.ChatMsg.expires_at == None, M.ChatMsg.expires_at > now), or_(M.ChatMsg.send_at == None, M.ChatMsg.send_at <= now, M.ChatMsg.sender == u.id))  # noqa: E711
    hidden = list(((c.state or {}).get(u.id) or {}).get("hidden") or [])
    return q.where(M.ChatMsg.id.notin_(hidden)) if hidden else q


def _page(db: Session, c: M.Conv, u: M.User, q, after: int | None, afterId: str | None, limit: int, before: int | None = None, beforeId: str | None = None) -> dict:
    """after/afterId: oldest first from there (a thread). before/beforeId: the `limit` messages just before it, oldest first (a topic, newest page first)."""
    from .routes_chat import msg_json
    if before is not None or after is None and beforeId == "":
        if before is not None:
            q = q.where(or_(M.ChatMsg.at < before, and_(M.ChatMsg.at == before, M.ChatMsg.id < beforeId))) if beforeId else q.where(M.ChatMsg.at < before)
        rows = db.scalars(_visible(q, u, c).order_by(M.ChatMsg.at.desc(), M.ChatMsg.id.desc()).limit(limit + 1)).all()
        more = len(rows) > limit; rows = list(reversed(rows[:limit]))
        n = reply_counts(db, c.id, [m.id for m in rows])
        items = [{**msg_json(db, m, u), "threadRoot": m.thread_root, "topic": m.topic, "replies": n.get(m.id, 0)} for m in rows]
        return {"items": items, "older": {"before": rows[0].at, "beforeId": rows[0].id} if more else None}
    if after is not None:
        q = q.where(or_(M.ChatMsg.at > after, and_(M.ChatMsg.at == after, M.ChatMsg.id > afterId))) if afterId else q.where(M.ChatMsg.at > after)
    rows = db.scalars(_visible(q, u, c).order_by(M.ChatMsg.at, M.ChatMsg.id).limit(limit + 1)).all()
    more = len(rows) > limit; rows = rows[:limit]
    n = reply_counts(db, c.id, [m.id for m in rows])
    items = [{**msg_json(db, m, u), "threadRoot": m.thread_root, "topic": m.topic, "replies": n.get(m.id, 0)} for m in rows]
    return {"items": items, "next": {"after": rows[-1].at, "afterId": rows[-1].id} if more else None}


def _group(db: Session, cid: str, u: M.User) -> M.Conv:
    from .routes_groups import group
    from .private_chats import reading
    c = group(db, cid, u); reading(db, u, c); return c


@router.get("/conv/{cid}/threads/{mid}")
def thread(cid: str, mid: str, after: int | None = None, afterId: str | None = Query(None, max_length=40), limit: int = Query(PAGE, ge=1, le=PAGE),
           u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The first message and its replies, oldest first. Page on with after/afterId from "next"."""
    if not _on(db, u, "groupThreads"): raise HTTPException(403, "Threads are turned off")
    c = _group(db, cid, u); root = db.get(M.ChatMsg, mid)
    from .chat_story_extras import since
    if not root or root.conv_id != c.id or root.at < since(db, c, u.id): raise HTTPException(404, "Message not found")
    from .routes_chat import msg_json
    out = _page(db, c, u, select(M.ChatMsg).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.thread_root == mid), after, afterId, limit)
    return {"root": {**msg_json(db, root, u), "replies": reply_counts(db, c.id, [mid]).get(mid, 0)}, **out}


@router.get("/conv/{cid}/topics")
def topics(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = _group(db, cid, u)
    return {"on": _on(db, u, "groupTopics"), "topics": _topics(c)}


@router.put("/conv/{cid}/topics")
def put_topics(cid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """{"topics": [{"id": "news", "name": "News"}, …]}: owner and admins. A removed topic's messages stay in the group's timeline."""
    if not _on(db, u, "groupTopics"): raise HTTPException(403, "Topics are turned off")
    from .routes_groups import group, need_admin, save, changed
    c = group(db, cid, u); need_admin(c, u); v = b.get("topics")
    from .group_boost import extra
    most = MAX_TOPICS + extra(db, c, "Topics")      # boost levels give more (admin settings)
    if not isinstance(v, list) or len(v) > most: raise HTTPException(400, f"Up to {most} topics")
    clean, seen = [], set()
    for t in v:
        tid, name = str((t or {}).get("id") or ""), str((t or {}).get("name") or "").strip()
        if not TOPIC_ID.match(tid) or not 0 < len(name) <= 40 or tid in seen: raise HTTPException(400, "Each topic needs an id (a-z, 0-9, -, up to 24) and a name (up to 40)")
        seen.add(tid); clean.append({"id": tid, "name": name})
    g = dict((c.state or {}).get("_g") or {}); g["topics"] = clean; save(c, g)
    changed(db, c, u, f"{u.name} changed the group's topics"); return {"topics": clean}


@router.get("/conv/{cid}/topics/{tid}/messages")
def topic_messages(cid: str, tid: str, before: int | None = None, beforeId: str | None = Query(None, max_length=40), limit: int = Query(PAGE, ge=1, le=PAGE),
                   u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _on(db, u, "groupTopics"): raise HTTPException(403, "Topics are turned off")
    c = _group(db, cid, u)
    if tid not in {t["id"] for t in _topics(c)}: raise HTTPException(404, "No such topic in this group")
    """The newest messages of the topic, oldest first; page back with before/beforeId from "older"."""
    return _page(db, c, u, select(M.ChatMsg).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.topic == tid, M.ChatMsg.at >= __import__("app.chat_story_extras", fromlist=["x"]).since(db, c, u.id)), None, None, limit, before, beforeId if before is not None else "")
