"""v6 delivered/read receipts (message_receipts). Reciprocal: users with chat_read_receipts off neither send nor see "read"."""
from fastapi import HTTPException
from sqlalchemy import and_, false, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from . import models as M
from .v2common import prof

def receipts_on(u: M.User) -> bool: return bool(prof(u)["chat_read_receipts"])

def save(db: Session, uid: str, ids: list[str], delivered: int, read: int | None = None) -> None:
    """Receipts of one person. The same row may be written elsewhere at this moment (the live event, their other phone): the first time stays and nothing fails."""
    R = M.MessageReceipt; ids = sorted(ids)
    for i in range(0, len(ids), 1000):
        q = insert(R).values([{"message_id": x, "user_id": uid, "delivered_at": delivered, "read_at": read} for x in ids[i:i + 1000]])
        db.execute(q.on_conflict_do_update(index_elements=[R.message_id, R.user_id], set_={"delivered_at": func.coalesce(R.delivered_at, q.excluded.delivered_at), "read_at": func.coalesce(R.read_at, q.excluded.read_at)}))

def mark(db: Session, u: M.User, conv_id: str, up_to: str, kind: str) -> int:
    """Mark every message from others up to `up_to` delivered (or read). Returns the timestamp; publishes one receipt event per sender."""
    from .realtime import feature, publish
    if not feature(db, u, "readReceipts"): raise HTTPException(403, "Not enabled")
    c = db.get(M.Conv, conv_id)
    if not c or u.id not in c.members: raise HTTPException(404, "Conversation not found")
    m = db.get(M.ChatMsg, up_to)
    if not m or m.conv_id != c.id: raise HTTPException(400, "upTo must be a message in this chat")
    now = M.now_ms(); R = M.MessageReceipt
    if kind == "read":
        from .routes_chat import set_state, my_state
        newer = db.scalar(select(func.min(M.ChatMsg.at)).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.sender != u.id, M.ChatMsg.at > m.at, M.ChatMsg.at <= now, M.ChatMsg.deleted == False))  # noqa: E712
        set_state(c, u.id, lastRead=max(now if newer is None else newer - 1, my_state(c, u.id).get("lastRead", 0)))     # what came after it stays unread
        from . import engine_chat as EC; EC.read(db, u, c, m.at, now)      # vanishLook: read, so its time starts
    from . import privacy_rules as PR  # CAT10K M026: read receipts off in chosen chats
    record_read = kind == "read" and receipts_on(u) and not PR.receipts_off(db, u, c.id)
    # only messages that still miss something: not the whole chat at every read
    rows = db.execute(select(M.ChatMsg.id, M.ChatMsg.sender).outerjoin(R, and_(R.message_id == M.ChatMsg.id, R.user_id == u.id))
                      .where(M.ChatMsg.conv_id == c.id, M.ChatMsg.sender != u.id, M.ChatMsg.at <= m.at, M.ChatMsg.at <= now, or_(R.delivered_at == None, R.read_at == None if record_read else false()))  # noqa: E711
                      .order_by(M.ChatMsg.at, M.ChatMsg.id)).all()
    save(db, u.id, [x.id for x in rows], now, now if record_read else None)
    senders = {x.sender: x.id for x in rows}
    db.commit()
    if db.info.get("vl_vanish"): EC.tell(db)
    if kind == "read" and not record_read: kind = "delivered"
    for s, mid in senders.items():
        publish([s], {"type": "receipt", "convId": c.id, "messageId": mid, "userId": u.id, "kind": kind, "at": now})
    return now

def mark_delivered_ids(db: Session, u: M.User, msgs: list[M.ChatMsg]):
    """Recipient fetched these messages → delivered (no commit; caller commits). Returns {sender: last message id}."""
    others = [m for m in msgs if m.sender != u.id]
    if not others: return {}
    have = set(db.scalars(select(M.MessageReceipt.message_id).where(M.MessageReceipt.user_id == u.id, M.MessageReceipt.message_id.in_([m.id for m in others]))))
    now = M.now_ms(); out = {}
    for m in others:
        if m.id not in have: out[m.sender] = m.id
    save(db, u.id, [m.id for m in others if m.id not in have], now)
    return out

def statuses(db: Session, msgs: list[M.ChatMsg], me: M.User, c: M.Conv) -> dict:
    """{message id: sent|delivered|read} for my messages."""
    mine = [m for m in msgs if m.sender == me.id]
    if not mine: return {}
    others = [i for i in c.members if i != me.id]
    if not others: return {m.id: "sent" for m in mine}
    users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_(others)))}
    see_read = receipts_on(me)
    rows = db.scalars(select(M.MessageReceipt).where(M.MessageReceipt.message_id.in_([m.id for m in mine]), M.MessageReceipt.user_id.in_(others))).all()
    by: dict[str, dict] = {}
    for r in rows: by.setdefault(r.message_id, {})[r.user_id] = r
    out = {}
    for m in mine:
        rs = by.get(m.id, {})
        delivered = all(o in rs and rs[o].delivered_at for o in others)
        read = see_read and all(o in rs and rs[o].read_at and users.get(o) and receipts_on(users[o]) for o in others)
        out[m.id] = "read" if read else ("delivered" if delivered else "sent")
    return out

def caught_up(db: Session, u: M.User, convs: list, pre: dict) -> None:
    """The list is ready: a message deleted at this moment, or the same receipts written by another request, must not cost it."""
    from sqlalchemy.exc import SQLAlchemyError
    try: _caught_up(db, u, convs, pre)
    except SQLAlchemyError: db.rollback()

def _caught_up(db: Session, u: M.User, convs: list, pre: dict) -> None:
    """The chat list reached this phone, so it has the new messages' words: delivered. A phone holds no live connection in the background, so they were not marked when sent.
    `pre` is prefetch_convs(): one small query while nothing is new; at most the newest 500 (opening a chat marks the rest)."""
    from sqlalchemy import BigInteger, String, column, values
    from sqlalchemy.dialects.postgresql import insert
    from .realtime import feature, publish
    from .routes_chat import my_state, live_filter
    new = {c.id: c for c in convs if pre["unread"].get(c.id) and (m := pre["last"].get(c.id)) and m.sender != u.id}
    if not new or not feature(db, u, "readReceipts"): return
    last = {pre["last"][i].id: i for i in new}
    for mid in db.scalars(select(M.MessageReceipt.message_id).where(M.MessageReceipt.user_id == u.id, M.MessageReceipt.message_id.in_(last))): new.pop(last[mid])
    if not new: return
    now = M.now_ms()
    lr = values(column("cid", String), column("lr", BigInteger), name="lr").data([(i, int(my_state(c, u.id).get("lastRead", 0) or 0)) for i, c in new.items()])
    rows = db.execute(select(M.ChatMsg.id, M.ChatMsg.sender, M.ChatMsg.conv_id).join(lr, lr.c.cid == M.ChatMsg.conv_id).where(M.ChatMsg.sender != u.id, M.ChatMsg.at > lr.c.lr, live_filter(now))
                      .order_by(M.ChatMsg.at.desc(), M.ChatMsg.id.desc()).limit(500)).all()
    if not rows: return
    got = set(db.scalars(insert(M.MessageReceipt).values([{"message_id": r.id, "user_id": u.id, "delivered_at": now} for r in sorted(rows, key=lambda r: r.id)]).on_conflict_do_nothing().returning(M.MessageReceipt.message_id)))
    newest = {}
    for r in rows:
        if r.id in got: newest.setdefault((r.sender, r.conv_id), r.id)
    tell = [(s, cid, mid) for (s, cid), mid in newest.items()]
    if not tell: return
    db.commit()
    for s, cid, i in tell: publish([s], {"type": "receipt", "convId": cid, "messageId": i, "userId": u.id, "kind": "delivered", "at": now})
