"""R114 port of 030a1c69a (vibeloop2: groups streamed, at most PER_RUN purged per run; receipts go with their messages). #302: temporary (wrapped-up) Hush groups are purged `tempGroupsDays` after they close (§08 retention, default 0 = keep; chats under a hold are left alone).
"Closed" = closedAt set by POST /conv/{cid}/close, or an endsAt that has passed. Purge removes the group's messages and media
grants (files then fall to normal media cleanup); the conversation row stays as an empty, closed shell marked purgedAt so member
lists and audit references don't dangle. Runs inside the retention job (routes_retention.execute), so dry-run counts it too."""
from sqlalchemy import select, delete
from sqlalchemy.orm import Session
from . import models as M

G = "_g"; DAY = 86400_000; PER_RUN = 500   # the retention job runs again; a backlog drains over runs, never one huge transaction

def due(db: Session, now: int) -> list[M.Conv]:
    from .chat_privacy import HOLD_NS
    from .routes_retention import policy
    p = policy(db); d = p["tempGroupsDays"]; cut = now - d * DAY
    if d <= 0 or p["tempGroupsSet"] > cut: return []      # counted from when staff set the period, or from the end if that is later
    out = []; held = set(db.scalars(select(M.KV.key).where(M.KV.ns == HOLD_NS)))
    for c in db.scalars(select(M.Conv).where(M.Conv.group.is_(True)).order_by(M.Conv.id).execution_options(yield_per=1000)):
        g = (c.state or {}).get(G) or {}
        if g.get("purgedAt") or c.id in held: continue
        end = g.get("closedAt") or (g.get("endsAt") if g.get("endsAt") and g["endsAt"] <= now else None)
        if end and end <= cut:
            out.append(c)
            if len(out) >= PER_RUN: break
    return out

def run(db: Session, dry: bool, now: int) -> int:
    cs = due(db, now)
    if dry: return len(cs)
    for c in cs:
        db.execute(delete(M.MessageReceipt).where(M.MessageReceipt.message_id.in_(select(M.ChatMsg.id).where(M.ChatMsg.conv_id == c.id))))
        db.execute(delete(M.ChatMsg).where(M.ChatMsg.conv_id == c.id))
        db.execute(delete(M.MediaGrant).where(M.MediaGrant.conv_id == c.id))
        st = dict(c.state or {}); st[G] = {**(st.get(G) or {}), "purgedAt": now}; c.state = st
    return len(cs)
