"""Group message notices (owner-approved, 29 Nov). features.groupMessagePush, default OFF. Push only: no in-app Notice rows.

One kv row per (person, group): {count, at/id of the newest counted message, seen at/id, until}. It changes only under
FOR UPDATE. The first message pushes "1 new message"; until the window ends (limits.groupNotifyWindowMin) later ones only raise
the count. Opening the chat stores what was shown as seen and sets count to what came after it, ordered by (at, id).
The text of a message is never used. An @mention already pushes at once and replaces the summary for that person.

Own one-thread lane, so a busy group can't hold up calls or security alerts: at most one send at a time, no DB connection held
during the HTTP call, no delivery-receipt wait on the shared pool, no retry queue (a late summary is worse than none).
Past BACKLOG waiting messages it only counts; past DROP it does nothing (opening the chat recounts exactly)."""
import hashlib, logging, re, threading
from concurrent.futures import ThreadPoolExecutor
from sqlalchemy import select, func, event, or_, and_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from .db import SessionLocal
from . import models as M

log = logging.getLogger("vibeloop.group_notices")
NS, FLAG, LIMIT = "group_notice", "groupMessagePush", "limits.groupNotifyWindowMin"
LANE = ThreadPoolExecutor(max_workers=1, thread_name_prefix="vl-group-push")
BACKLOG, DROP = 200, 2000
OPEN_MS = 60_000   # online and read this chat within the last minute = looking at it
_waiting, _lock = 0, threading.Lock()
EMPTY = {"count": 0, "at": 0, "id": "", "seenAt": 0, "seenId": "", "until": 0}


def key(uid: str, cid: str) -> str: return hashlib.sha256(f"{uid}:{cid}".encode()).hexdigest()


def _row(db: Session, uid: str, cid: str) -> M.KV:
    k = key(uid, cid)
    db.execute(insert(M.KV).values(ns=NS, key=k, value=EMPTY).on_conflict_do_nothing(index_elements=[M.KV.ns, M.KV.key]))
    return db.scalar(select(M.KV).where(M.KV.ns == NS, M.KV.key == k).with_for_update().execution_options(populate_existing=True))


# ---------- after commit ----------
def track(db: Session, m: M.ChatMsg):
    if m.kind != "system": db.info.setdefault("vl_group_msgs", []).append(m.id)


@event.listens_for(Session, "after_commit")
def _flush(session):
    for mid in session.info.pop("vl_group_msgs", None) or []: queue(mid)


@event.listens_for(Session, "after_rollback")
def _drop(session): session.info.pop("vl_group_msgs", None)


def queue(mid: str):
    global _waiting
    from . import push
    if push.SYNC: return _run(mid, True)
    with _lock:
        if _waiting >= DROP: return log.warning("group notices: backlog full, message not counted")
        _waiting += 1; may_push = _waiting <= BACKLOG
    LANE.submit(_lane, mid, may_push)


def _lane(mid: str, may_push: bool):
    global _waiting
    try: _run(mid, may_push)
    finally:
        with _lock: _waiting -= 1


def _run(mid: str, may_push: bool):
    try:
        db = SessionLocal()
        try: out = decide(db, mid, may_push)
        finally: db.close()   # nothing is held while sending
    except Exception: return log.exception("group notices: message %s", mid)
    from . import push
    for uid, title, body, data in out: push._send(uid, "message", title, body, data, False, "chat", lean=True)


def decide(db: Session, mid: str, may_push: bool = True) -> list[tuple]:
    """Count the message for everyone who should hear of it; returns the pushes to send."""
    from .realtime import feature, hub
    from .routes_chat import my_state
    from .user_app import setting
    from .routes_feed import blocked_ids
    m = db.get(M.ChatMsg, mid); c = db.get(M.Conv, m.conv_id) if m else None; s = db.get(M.User, m.sender) if m else None
    now = M.now_ms()
    if not (m and c and s and c.group) or m.deleted or (m.expires_at and m.expires_at <= now) or s.suspended or s.id not in c.members: return []
    handles = set() if m.enc else {"@" + h for h in re.findall(r"@([a-z0-9._]{3,20})", (m.text or "").lower())}
    people = db.scalars(select(M.User).where(M.User.id.in_([i for i in c.members if i != s.id]))).all()
    blocked = blocked_ids(db, s); out = []
    for t in sorted(people, key=lambda x: key(x.id, c.id)):   # fixed lock order
        st = my_state(c, t.id)
        if t.suspended or st.get("muted") or st.get("request") or not feature(db, t, FLAG) or t.id in blocked: continue
        r = _row(db, t.id, c.id); v = {**EMPTY, **r.value}
        if (m.at, m.id) <= (v["seenAt"], v["seenId"]): continue
        v["count"] += 1; v["at"], v["id"] = max((v["at"], v["id"]), (m.at, m.id))
        window = int(setting(db, LIMIT, t) or 10) * 60_000
        looking = hub.online(t.id) and now - int(st.get("lastRead") or 0) < OPEN_MS
        if t.handle in handles: v["until"] = now + window                # the mention push stands in for the summary
        elif may_push and not looking and now >= v["until"]:
            v["until"] = now + window
            n = v["count"]; body = "1 new message" if n == 1 else f"{n} new messages"
            out.append((t.id, "Hush" if st.get("locked") else (c.title or "Group"), body, {"route": "ChatThread", "params": {"id": c.id, "group": True}, "kind": "message"}))
        r.value = v
    db.commit(); return out


def opened(db: Session, c: M.Conv, u: M.User, upto: M.ChatMsg | None):
    """In the caller's transaction (no commit): everything up to `upto` was shown. A message committed after it stays counted."""
    from .realtime import feature
    if not c.group or upto is None or not feature(db, u, FLAG): return
    r = _row(db, u.id, c.id); v = {**EMPTY, **r.value}
    v["seenAt"], v["seenId"] = max((v["seenAt"], v["seenId"]), (upto.at, upto.id))
    C = M.ChatMsg; now = M.now_ms()
    v["count"] = db.scalar(select(func.count()).select_from(C).where(
        C.conv_id == c.id, C.sender != u.id, C.kind != "system", C.deleted.is_(False), C.at <= now, or_(C.expires_at.is_(None), C.expires_at > now),
        or_(C.at > v["seenAt"], and_(C.at == v["seenAt"], C.id > v["seenId"])))) or 0
    if not v["count"]: v["until"] = 0
    r.value = v
