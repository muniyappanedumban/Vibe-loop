"""Scheduled chat messages: at their time the send rules are asked again, by one place (deliver), and only then anybody else gets them.

A message that waits carries its time + HOLD in send_at and at (a date far in the future), so every reader that leaves out what is still to come, also one
written before this, leaves it out: nobody but its writer sees, counts, finds, exports or is pushed a message that nobody has delivered. Delivered: send_at
empty, at = now, and from there it is an ordinary message. Not delivered: NOT_SENT instead of HOLD; the writer keeps the text and sees "not sent", without a
reason (a reason would tell of a block); the others see nothing, ever. Rows from before: one whose time has passed was delivered by the old rule and stays;
one that still waits is taken over by the first run."""
import logging
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M

log = logging.getLogger("vibeloop")
HOLD, NOT_SENT = 10_000_000_000_000, 100_000_000_000_000
MAX_WAITING = 50   # per person and chat

def hold(at: int) -> int: return at + HOLD
def waiting(m: M.ChatMsg) -> bool: return bool(m.send_at) and m.send_at >= HOLD
def not_sent(m: M.ChatMsg) -> bool: return bool(m.send_at) and m.send_at >= NOT_SENT
def due_at(m: M.ChatMsg) -> int | None:
    """The time the writer chose."""
    return m.send_at - (NOT_SENT if not_sent(m) else HOLD) if waiting(m) else m.send_at
def shown_send_at(m: M.ChatMsg) -> int | None:
    """An app that doesn't know notSent (206 and before) shows what has no future time as sent: a message that wasn't keeps looking planned there."""
    return max(due_at(m), M.now_ms()) + 86_400_000 if not_sent(m) else due_at(m)
def shown_at(m: M.ChatMsg) -> int: return due_at(m) if waiting(m) else m.at

def waiting_count(db: Session, conv_id: str, uid: str) -> int:
    from sqlalchemy import func
    return db.scalar(select(func.count()).select_from(M.ChatMsg).where(M.ChatMsg.conv_id == conv_id, M.ChatMsg.sender == uid, M.ChatMsg.send_at >= HOLD, M.ChatMsg.deleted == False)) or 0  # noqa: E712


LATER = {408, 425, 429}
TRY_FOR = 6 * 3_600_000          # how long a refusal that may pass, or an error, is tried again
WAITS = (60_000, 300_000, 900_000, 3_600_000)

def verdict(e: HTTPException) -> str: return "later" if e.status_code in LATER or e.status_code >= 500 else "no"

def allowed(db: Session, c: M.Conv | None, u: M.User | None, m: M.ChatMsg) -> str:
    """The rules of a message that is written now: 'yes', 'no' (a rule refuses: final), or 'later' (too many, too fast, something is down: may pass).
    An account that waits for its deletion sends nothing: it was signed out everywhere, and nobody is there to mean it."""
    st = (u.settings or {}) if u else {}
    if not c or not u or u.suspended or st.get("deletedAt") or st.get("deleteAt") or u.id not in (c.members or []) or m.deleted: return "no"
    from .routes_chat import check_can_send
    from .routes_trust import check_message
    from . import group_tools
    from .routes_groups import once_ok
    if m.kind in ("viewonce", "snap") and not once_ok(db, c, u.id): return "no"      # the group's admins turned it off since it was planned
    try:
        check_can_send(db, c, u, but=m.id); check_message(db, u, c, m.text or ""); group_tools.check_send(db, c, u, m.text, bool(m.enc))
    except HTTPException as e: return verdict(e)
    return "yes"

def _row(db: Session, mid: str, wait: bool):
    m = db.scalar(select(M.ChatMsg).where(M.ChatMsg.id == mid).with_for_update(skip_locked=not wait).execution_options(populate_existing=True))
    return m if m and waiting(m) and not not_sent(m) and not m.deleted and due_at(m) <= M.now_ms() else None

def _tries(db: Session, mid: str) -> dict: r = db.get(M.KV, ("chat_due", mid)); return dict(r.value or {}) if r else {}

def put_off(db: Session, m: M.ChatMsg, now: int) -> bool:
    """Tried again later, behind the others: one that keeps failing never stands at the head of the line. False: long enough."""
    t = _tries(db, m.id); first = int(t.get("first") or due_at(m)); n = int(t.get("n") or 0)
    if now - first > TRY_FOR: return False
    db.merge(M.KV(ns="chat_due", key=m.id, value={"first": first, "n": n + 1})); m.send_at = m.at = hold(now + WAITS[min(n, len(WAITS) - 1)])
    return True

def deliver(db: Session, mid: str) -> str | None:
    """One message: 'sent', 'not_sent', 'later', or None when it isn't waiting any more (another worker, deleted, unsent)."""
    from .routes_chat import announce, fade_at, msg_json, publish_msg
    m = _row(db, mid, wait=False)
    if not m: db.rollback(); return None
    c, u = db.get(M.Conv, m.conv_id), db.get(M.User, m.sender)
    seen = (m.text, m.enc, m.attachment, m.edited)                               # what the content rules read; an edit after this is asked again
    ok = allowed(db, c, u, m)                                                     # may commit (a spam flag) and so let go of the row
    db.commit()                                                                   # let go of the message: people first, then the message, always
    # (nothing else holds a person's row FOR UPDATE and then takes a chat message; inserts that name a person need its key only, and wait here.)
    # One order with a block: adding one needs the key of its person's row, so whoever is first is done when the other looks. Asked again under that lock.
    if c: db.scalars(select(M.User.id).where(M.User.id.in_(c.members if not c.group else [m.sender])).order_by(M.User.id).with_for_update()).all()
    m = _row(db, mid, wait=True)
    if not m: db.rollback(); return None
    db.expire_all(); c, u, m = db.get(M.Conv, m.conv_id), db.get(M.User, m.sender), db.get(M.ChatMsg, mid)
    now = M.now_ms()
    if ok == "yes" and (m.text, m.enc, m.attachment, m.edited) != seen: ok = "later"   # edited in between: its new words are checked at the next run, never sent unchecked
    if ok == "yes":
        from .routes_chat import check_can_send
        try:
            if not u or u.suspended or (u.settings or {}).get("deleteAt") or (u.settings or {}).get("deletedAt") or u.id not in (c.members or []): ok = "no"
            else: check_can_send(db, c, u, but=m.id)
        except HTTPException as e: ok = verdict(e)
    if ok == "later" and put_off(db, m, now): db.commit(); return "later"
    if r := db.get(M.KV, ("chat_due", mid)): db.delete(r)
    if ok != "yes":
        m.send_at = m.at = due_at(m) + NOT_SENT; db.commit()
        from .realtime import publish
        if u: publish([u.id], {"type": "message.updated", "convId": m.conv_id, "message": msg_json(db, m, u)})
        return "not_sent"
    d = due_at(m); m.send_at, m.at = None, now
    m.expires_at = fade_at(c, now, m.expires_at - d + now if m.expires_at else None, db, db.get(M.User, m.sender))   # what was counted from the planned time is counted from the real one
    announce(db, c, u, m); db.commit(); publish_msg(db, c, m)
    return "sent"

def take_over(db: Session) -> int:
    """Rows planned by the code before this, also by an old worker that still runs beside this one during a deploy: at every run, until none writes them."""
    n = 0
    for m in db.scalars(select(M.ChatMsg).where(M.ChatMsg.send_at > M.now_ms(), M.ChatMsg.send_at < HOLD).limit(500).with_for_update(skip_locked=True)): m.at = m.send_at = hold(m.send_at); n += 1
    db.commit(); return n

def run(db: Session, limit: int = 200) -> dict:
    take_over(db); now = M.now_ms()
    ids = db.scalars(select(M.ChatMsg.id).where(M.ChatMsg.send_at >= HOLD, M.ChatMsg.send_at <= hold(now), M.ChatMsg.deleted == False).order_by(M.ChatMsg.send_at, M.ChatMsg.id).limit(limit)).all()  # noqa: E712
    out = {"sent": 0, "not_sent": 0, "later": 0, "failed": 0}
    for i in ids:
        try:
            if r := deliver(db, i): out[r] += 1
        except Exception:
            log.exception("scheduled chat message failed"); db.rollback(); out["failed"] += 1
            try:
                if (m := _row(db, i, wait=False)) and not put_off(db, m, now): m.send_at = m.at = due_at(m) + NOT_SENT   # tried for hours: the writer is told
                db.commit()
            except Exception: db.rollback()
    if out["failed"]: log.error("scheduled chat messages: %d of %d failed in this run", out["failed"], len(ids))   # the alert sink reads errors
    return out

def due_loop(stop, every_sec: int = 10):
    from .db import SessionLocal
    while not stop.wait(every_sec):
        db = SessionLocal()
        try: run(db)
        except Exception: log.exception("scheduled chat messages failed"); db.rollback()
        try:
            from .calls import sweep
            from .call_parts import run as call_parts_run
            sweep(db); call_parts_run(db)
        except Exception: log.exception("missed calls failed"); db.rollback()
        try:
            from .live_location import sweep as places_over
            places_over(db)
        except Exception: log.exception("ended live locations failed"); db.rollback()
        try:
            from .shared_board import sweep as boards_over
            boards_over(db)
        except Exception: log.exception("old boards failed"); db.rollback()
        try:
            from .own_raji import sweep as lunch_asks
            lunch_asks(db)
        except Exception: log.exception("lunch of the day was not asked"); db.rollback()
        try:
            from .ring import sweep as rings_over
            rings_over(db)
        except Exception: log.exception("orders that ring: the clock failed"); db.rollback()
        try:
            from .shop_drivers import sweep as drivers_over
            drivers_over(db)
        except Exception: log.exception("shop drivers' clock failed"); db.rollback()
        try:
            from .shop_send import sweep as parcels_late
            parcels_late(db)
        except Exception: log.exception("courier and post: the clock failed"); db.rollback()
        try:
            from .own_people import sweep as lists_over
            lists_over(db)
        except Exception: log.exception("order together: old lists stayed"); db.rollback()
        try:
            from .help_now import sweep as help_over
            help_over(db)
        except Exception: log.exception("help in danger: the clock failed"); db.rollback()
        try:
            from .walk_home import sweep as walks_on
            walks_on(db)
        except Exception: log.exception("walk me home: the clock failed"); db.rollback()
        try:
            from .shop_parcels import sweep as parcels_over
            parcels_over(db)
        except Exception: log.exception("parcels: old addresses stayed"); db.rollback()
        try:
            from .shop_live import sweep as looks_over
            looks_over(db); db.commit()
        except Exception: log.exception("live map: old counts stayed"); db.rollback()
        finally: db.close()
