"""Message info (vlq #369, vibeloop4, owner 28 Nov 2026): for a message I sent, who it was delivered to and who read it,
per person and with times (groups too). Anyone who hides theirs (message info off, read receipts
off, or receipts off in this chat) is not shown as delivered or read, and sees nobody else's.

  GET /messages/{mid}/info  → {messageId, items: [{userId, handle, name, deliveredAt, readAt}], readCount, deliveredCount, members}
Switches: features.messageInfo (admin, ON by default, owner 29 Nov), each person's profile.message_info, and features.readReceipts.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user

router = APIRouter()


@router.get("/messages/{mid}/info")
def info(mid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "messageInfo") or not feature(db, u, "readReceipts"): raise HTTPException(403, "Message info is switched off")
    m = db.get(M.ChatMsg, mid)
    if not m or m.sender != u.id: raise HTTPException(404, "Message not found")   # only the sender sees who read it
    from .routes_chat import get_conv
    c = get_conv(db, m.conv_id, u)
    from .receipts import receipts_on
    others = [i for i in c.members if i != u.id]
    users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_(others)))} if others else {}
    rows = {r.user_id: r for r in db.scalars(select(M.MessageReceipt).where(M.MessageReceipt.message_id == mid, M.MessageReceipt.user_id.in_(others)))} if others else {}
    from . import privacy_rules as PR
    from .v2common import prof
    # One rule both ways: hidden = message info off, read receipts off, or receipts off for THIS chat. A hidden person shows
    # neither delivered nor read (looks the same as "not delivered yet"), and a hidden viewer sees nobody's.
    shows = lambda x: prof(x).get("message_info") is not False and receipts_on(x) and not PR.receipts_off(db, x, c.id)
    if prof(u).get("message_info") is False: raise HTTPException(403, "You turned message info off")
    see = shows(u)
    items = []
    for i in others:
        x = users.get(i)
        if not x: continue
        r = rows.get(i) if see and shows(x) else None
        items.append({"userId": i, "handle": x.handle, "name": x.name, "deliveredAt": r.delivered_at if r else None, "readAt": r.read_at if r else None})
    items.sort(key=lambda d: (d["readAt"] is None, -(d["readAt"] or 0), d["deliveredAt"] is None))
    return {"messageId": mid, "members": len(others), "items": items, "readCount": sum(1 for d in items if d["readAt"]),
            "deliveredCount": sum(1 for d in items if d["deliveredAt"]), "youSeeRead": see}
