"""Scheduled chat messages: tell people once, when the message becomes visible (owner-approved, 29 Nov).

The claim (kv ns "sched_sent", key = message id) and the notices are written in ONE transaction, so a crash keeps both or
neither: the in-app notice is exact. The push leaves after commit like every other notice push, so it is at-most-once.
The first run stores a start marker and ignores anything due before it; otherwise a deploy would announce old messages.
Everything is re-checked at release: deleted, expired, sender suspended / left / not allowed to post, and per person: still a
member, not suspended, not muted, not a pending request, no block either way. Sealed text is never put in a notice."""
import logging, threading
from sqlalchemy import select, delete, or_, and_
from sqlalchemy.dialects.postgresql import insert
from .db import SessionLocal
from . import models as M

log = logging.getLogger("vibeloop.scheduled")
NS, START = "sched_sent", "_start"
TRY = "sched_try"                     # failed releases: {n, next}; never blocks other messages
BACKOFF_MIN = (1, 5, 30, 120)         # then give up: claimed, logged and audited, nobody told
KEEP_MS = 45 * 86_400_000             # sends are at most 30 days ahead


def _start(db) -> int:
    now = M.now_ms()
    db.execute(insert(M.KV).values(ns=NS, key=START, value={"at": now}).on_conflict_do_nothing(index_elements=[M.KV.ns, M.KV.key]))
    db.commit()
    return int(db.scalar(select(M.KV).where(M.KV.ns == NS, M.KV.key == START)).value["at"])


def _recipients(db, c: M.Conv, sender: M.User) -> list[M.User]:
    from .routes_chat import my_state
    ids = [i for i in c.members if i != sender.id]
    if not ids: return []
    blocked = {e.target if e.user_id == sender.id else e.user_id for e in db.scalars(select(M.Edge).where(M.Edge.kind == "block", or_(
        and_(M.Edge.user_id == sender.id, M.Edge.target.in_(ids)), and_(M.Edge.target == sender.id, M.Edge.user_id.in_(ids)))))}
    out = []
    for t in db.scalars(select(M.User).where(M.User.id.in_(ids))):
        st = my_state(c, t.id)
        if not (t.suspended or t.id in blocked or st.get("muted") or st.get("request")): out.append(t)
    return out


def _notify(db, m: M.ChatMsg, c: M.Conv, u: M.User):
    import re
    from .v2common import chat_notice
    who = _recipients(db, c, u)
    if not c.group:
        body = {"viewonce": "View-once message", "snap": "Sent you a snap", "voice": "Voice note"}.get(m.kind) or ("Sent a file" if m.kind == "file" and not m.text else (m.text or "New message")[:80])
        for t in who: chat_notice(db, t.id, "message", f"New message from {u.name}", "New message" if m.enc else body, "ChatThread", {"id": c.id})
    elif "@" in (m.text or "") and not m.enc:   # groups: @mentions only, exactly as for a message sent now
        handles = {"@" + h.lower() for h in re.findall(r"@([a-z0-9._]{3,20})", m.text.lower())}
        for t in who:
            if t.handle in handles: chat_notice(db, t.id, "mention", f"{u.name} mentioned you in {c.title}", m.text[:80], "ChatThread", {"id": c.id})


# ---------- 1:1 messages stay hidden across a block made before release (owner, 29 Nov) ----------
# Decided once, at release, and kept for good in kv ns "sched_hold" (key = message id): unblocking later doesn't reveal it, and
# cleanup() never touches it. Between send time and release the current block decides. The sender always sees their own.
HOLD = "sched_hold"


def not_held(db, uid: str):
    """SQL condition for queries over ChatMsg: this viewer may see the message as far as the hold goes."""
    C = M.ChatMsg
    s = db.get(M.KV, (NS, START)); start = int(s.value["at"]) if s else 0
    kv = lambda ns: select(M.KV.key).where(M.KV.ns == ns, M.KV.key == C.id).correlate(C).exists()  # noqa: E731
    block = select(M.Edge.user_id).where(M.Edge.kind == "block", or_(and_(M.Edge.user_id == C.sender, M.Edge.target == uid),
                                                                    and_(M.Edge.user_id == uid, M.Edge.target == C.sender))).correlate(C).exists()
    one = select(M.Conv.id).where(M.Conv.id == C.conv_id, M.Conv.group.is_(False)).correlate(C).exists()
    return or_(C.send_at.is_(None), C.sender == uid, and_(~kv(HOLD), or_(C.send_at <= start, kv(NS), ~one, ~block)))


def held(m: M.ChatMsg, uid: str) -> bool:
    if not m.send_at or m.sender == uid: return False
    from sqlalchemy.orm import object_session
    db = object_session(m)
    return db is None or db.scalar(select(M.ChatMsg.id).where(M.ChatMsg.id == m.id, not_held(db, uid))) is None


def _hold_if_blocked(db, m: M.ChatMsg | None, c: M.Conv | None):
    from .v2common import blocked_between
    if m and c and not c.group and any(blocked_between(db, m.sender, i) for i in c.members if i != m.sender):
        db.execute(insert(M.KV).values(ns=HOLD, key=m.id, value={"at": M.now_ms()}).on_conflict_do_nothing(index_elements=[M.KV.ns, M.KV.key]))


def release_one(db, mid: str) -> bool:
    """One message, one transaction. True = this call claimed it (whether or not anyone needed telling)."""
    from .routes_groups import can_post
    won = db.execute(insert(M.KV).values(ns=NS, key=mid, value={"at": M.now_ms()}).on_conflict_do_nothing(index_elements=[M.KV.ns, M.KV.key]).returning(M.KV.key)).first()
    if not won: db.rollback(); return False
    m = db.get(M.ChatMsg, mid, with_for_update=True); now = M.now_ms()
    c = db.get(M.Conv, m.conv_id) if m else None; u = db.get(M.User, m.sender) if m else None
    _hold_if_blocked(db, m, c)
    live = bool(m and c and u and not m.deleted and not (m.expires_at and m.expires_at <= now) and not u.suspended and u.id in c.members and can_post(c, u.id))
    if live: _notify(db, m, c, u)
    db.commit()   # claim + notices together; pushes are queued by the after_commit listener
    if live:
        from .routes_chat import publish_msg
        try: publish_msg(db, c, m)   # realtime only; its failure must not undo the claim
        except Exception: log.exception("scheduled message %s: realtime publish failed", mid)
    return True


def release_due(db, limit: int = 200) -> int:
    start, now = _start(db), M.now_ms()
    done = select(M.KV.key).where(M.KV.ns == NS, M.KV.key == M.ChatMsg.id).exists()
    waiting = [r.key for r in db.scalars(select(M.KV).where(M.KV.ns == TRY)) if int(r.value["next"]) > now]   # few rows; epoch ms overflows SQL INTEGER
    ids = db.scalars(select(M.ChatMsg.id).where(M.ChatMsg.send_at.is_not(None), M.ChatMsg.send_at <= now, M.ChatMsg.send_at > start, ~done, M.ChatMsg.id.notin_(waiting))
                     .order_by(M.ChatMsg.send_at, M.ChatMsg.id).limit(limit)).all()
    n = 0
    for mid in ids:
        try: n += release_one(db, mid)
        except Exception as e:
            db.rollback(); log.exception("scheduled message %s: release failed", mid)
            try: _failed(db, mid, type(e).__name__)
            except Exception: db.rollback(); log.exception("scheduled message %s: could not record the failure", mid)
    return n


def _failed(db, mid: str, err: str):
    from .security import audit
    r = db.get(M.KV, (TRY, mid), with_for_update=True, populate_existing=True); n = int((r.value if r else {}).get("n", 0)) + 1
    if n > len(BACKOFF_MIN):
        db.execute(insert(M.KV).values(ns=NS, key=mid, value={"at": M.now_ms(), "gaveUp": err}).on_conflict_do_nothing(index_elements=[M.KV.ns, M.KV.key]))
        m = db.get(M.ChatMsg, mid); _hold_if_blocked(db, m, db.get(M.Conv, m.conv_id) if m else None)
        if r: db.delete(r)
        audit(db, "system", "chat.scheduled_notice_failed", f"{mid} {err} after {n} attempts")
    else: db.merge(M.KV(ns=TRY, key=mid, value={"n": n, "next": M.now_ms() + BACKOFF_MIN[n - 1] * 60_000}))
    db.commit()


def cleanup(db) -> int:
    """Drop old claims. The start marker moves forward in the same transaction, so a dropped claim can't notify again."""
    cut = M.now_ms() - KEEP_MS
    s = db.get(M.KV, (NS, START), with_for_update=True, populate_existing=True)
    if not s or int(s.value["at"]) >= cut: db.rollback(); return 0
    s.value = {"at": cut}
    old = [r.key for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key != START)) if int(r.value["at"]) < cut]
    n = sum(db.execute(delete(M.KV).where(M.KV.ns == NS, M.KV.key.in_(old[i:i + 500]))).rowcount for i in range(0, len(old), 500))
    db.commit(); return n


def loop(stop: threading.Event, every_sec: int = 15):
    last = 0
    while not stop.wait(every_sec):
        db = SessionLocal()
        try:
            release_due(db)
            if M.now_ms() - last > 86_400_000: cleanup(db); last = M.now_ms()
        except Exception: db.rollback(); log.exception("scheduled messages: run failed")
        finally: db.close()
