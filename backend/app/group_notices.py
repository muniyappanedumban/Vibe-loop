"""Push for group messages (owner, 29 Nov; R114 port of 7013c5609, made smaller; features.groupMessagePush, OFF). A push and no in-app notice: "New message" and the group's name.
One push, then silence until the person opens the group or limits.groupNotifyWindowMin have passed. KV ns "group_notice", key = the person: {group: when it last told them}; when they last opened it
the chat knows itself (lastRead). Every other rule is push._send's own: quiet hours, mention-only groups, hidden chats, switches.
Own lane with one thread: a busy group can't hold up calls or security alerts. No retry: a late one is worse than none."""
import logging, re, threading
from concurrent.futures import ThreadPoolExecutor
from sqlalchemy import event, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .feature_registry import META

BASE["features"].setdefault("groupMessagePush", False); META["groupMessagePush"] = ("hush", "vibeloop2", "normal", ["push"])
NS, FLAG, WAITING_MAX, LOOKING_MS, DAY = "group_notice", "groupMessagePush", 2000, 60_000, 86_400_000
LANE = ThreadPoolExecutor(max_workers=1, thread_name_prefix="vl-group-push"); log = logging.getLogger("vibeloop.group_notices")
_waiting, _lock = 0, threading.Lock()

def track(db: Session, u: M.User, m: M.ChatMsg) -> None:
    """A message in a group that is delivered now. Sent after the commit."""
    from .realtime import feature
    if m.kind != "system" and feature(db, u, "groupMessagePush"): db.info.setdefault("vl_group_msgs", []).append(m.id)

@event.listens_for(Session, "after_commit")
def _flush(session):
    for mid in session.info.pop("vl_group_msgs", None) or []: queue(mid)

@event.listens_for(Session, "after_rollback")
def _drop(session): session.info.pop("vl_group_msgs", None)

def queue(mid: str) -> None:
    global _waiting
    from . import push
    if push.SYNC: return _run(mid)
    with _lock:
        if _waiting >= WAITING_MAX: return log.warning("group push: too many waiting, one left out")
        _waiting += 1
    LANE.submit(_lane, mid)

def _lane(mid: str) -> None:
    global _waiting
    try: _run(mid)
    finally:
        with _lock: _waiting -= 1

def _run(mid: str) -> None:
    from . import push
    from .db import SessionLocal
    try:
        with SessionLocal() as db: tell, title, cid = decide(db, mid)      # nothing is held while sending
        for uid in tell: push._send(uid, "message", title, "New message", {"route": "ChatRoom", "params": {"id": cid}, "kind": "message"}, False, "chat", True)
    except Exception: log.exception("group push failed")

def decide(db: Session, mid: str) -> tuple[list[str], str, str]:
    """(whom, the group's name, its id)"""
    from .kvutil import kv_lock
    from .leaving import Away
    from .realtime import feature, hub
    from .routes_chat import is_muted, my_state
    from .user_app import setting
    m = db.get(M.ChatMsg, mid); c = db.get(M.Conv, m.conv_id) if m else None; s = db.get(M.User, m.sender) if m else None; now = M.now_ms()
    if not (c and s and c.group) or m.deleted or (m.expires_at and m.expires_at <= now) or s.suspended or s.id not in (c.members or []): return [], "", ""
    named = set() if m.enc else {"@" + h for h in re.findall(r"@([a-z0-9._]{3,20})", (m.text or "").lower())}
    people = {p.id: p for p in db.scalars(select(M.User).where(M.User.id.in_([i for i in c.members if i != s.id]), M.User.suspended.is_(False)))}
    away = Away(db, s).among(people); told = dict(db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == NS, M.KV.key.in_(list(people)))).all()); tell = []
    def due(p, v) -> bool:
        at = (v or {}).get(c.id) or 0
        return my_state(c, p.id).get("lastRead", 0) >= at or now - at >= int(setting(db, "limits.groupNotifyWindowMin", p) or 10) * 60_000
    for i in sorted(people):      # one order for the rows
        p, st = people[i], my_state(c, i)
        if i in away or is_muted(st) or st.get("request") or not feature(db, p, "groupMessagePush") or not due(p, told.get(i)): continue
        if now - (st.get("lastRead") or 0) < LOOKING_MS and hub.online(i): continue      # looking at it
        k = kv_lock(db, NS, i)      # two messages at once: the second one sees the first one's mark
        if not due(p, k.value): continue
        k.value = {**{g: t for g, t in k.value.items() if now - t < DAY}, c.id: now}
        if p.handle not in named: tell.append(i)      # a mention told them already
    db.commit(); return tell, c.title or "Group", c.id
