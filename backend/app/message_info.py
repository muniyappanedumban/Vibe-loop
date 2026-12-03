"""R114 port of bc7dc5ba3 (vibeloop2: people away/blocked either way are left out; at most MAX members listed). Message info (vlq #369, vibeloop4, owner 28 Nov 2026): for a message I sent, who it was delivered to and who read it,
per person and with times (groups too). Same reciprocal rule as the ticks: if I turned read receipts off I see no
"read" for anyone, and a member who turned them off never shows as "read". Delivered is always shown.

  GET /messages/{mid}/info  → {messageId, items: [{userId, handle, name, deliveredAt, readAt}], readCount, deliveredCount, members}
Switches: features.messageInfo (off by default) and features.readReceipts.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user

router = APIRouter()
MAX = 500   # a big group lists its newest-read / delivered first, at most this many (scale)


@router.get("/messages/{mid}/info")
def info(mid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "messageInfo") or not feature(db, u, "readReceipts"): raise HTTPException(403, "Message info is switched off")
    m = db.get(M.ChatMsg, mid)
    if not m or m.sender != u.id: raise HTTPException(404, "Message not found")   # only the sender sees who read it
    from .routes_chat import get_conv
    c = get_conv(db, m.conv_id, u)
    from .receipts import receipts_on
    from .leaving import Away
    others = [i for i in c.members if i != u.id]
    away = Away(db, u).among(others) if others else set()      # blocked either way, leaving, deactivated: not named here
    others = [i for i in others if i not in away]
    users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_(others)))} if others else {}
    rows = {r.user_id: r for r in db.scalars(select(M.MessageReceipt).where(M.MessageReceipt.message_id == mid, M.MessageReceipt.user_id.in_(others)))} if others else {}
    see = receipts_on(u)
    items = []
    for i in others:
        x = users.get(i)
        if not x: continue
        r = rows.get(i)
        read = r.read_at if (r and see and receipts_on(x)) else None
        items.append({"userId": i, "handle": x.handle, "name": x.name, "deliveredAt": r.delivered_at if r else None, "readAt": read})
    items.sort(key=lambda d: (d["readAt"] is None, -(d["readAt"] or 0), d["deliveredAt"] is None))
    return {"messageId": mid, "members": len(others), "items": items[:MAX], "readCount": sum(1 for d in items if d["readAt"]),
            "deliveredCount": sum(1 for d in items if d["deliveredAt"]), "youSeeRead": see}
