"""Chats in someone's Hidden Vault are never named outside it: not in a notice, a push, a live event or Quiet Stack.

The app marks a chat when it is moved in or out (PATCH /conv/{id} {"vault": bool}). Only the mark is kept (conv.state[user].vault): no PIN,
never returned to any client, so it can't show on a screen or to another member. It is used for one thing: leaving the text out."""
from sqlalchemy import event, select
from sqlalchemy.orm import Session
from . import models as M

TITLE, BODY = "Hush", "You have something new"


def chat_of(params) -> str | None:
    p = params if isinstance(params, dict) else {}
    cid = p.get("convId") or p.get("id")
    return cid if isinstance(cid, str) and len(cid) <= 40 else None


def in_vault(db: Session, uid: str, params) -> bool:
    cid = chat_of(params)
    if not cid: return False
    with db.no_autoflush: c = db.get(M.Conv, cid)
    return bool(c is not None and ((c.state or {}).get(uid) or {}).get("vault"))


def blank(n: M.Notice):
    """No name, no text, and no link that would open the hidden chat."""
    n.title, n.body, n.route, n.params = TITLE, BODY, None, None


@event.listens_for(Session, "before_flush", insert=True)   # before Quiet Stack, so it can't fold a name into an older notice
def _notices(session, ctx, instances):
    for n in [o for o in session.new if isinstance(o, M.Notice)]:
        if in_vault(session, n.user_id, n.params): blank(n)


def moved_in(db: Session, uid: str, cid: str):
    """Notices from before the move still name the chat."""
    for n in db.scalars(select(M.Notice).where(M.Notice.user_id == uid, M.Notice.module == "chat")):
        if chat_of(n.params) == cid: blank(n)


def push_text(db: Session, uid: str, title: str, body: str, data: dict) -> tuple[str, str, dict]:
    """For pushes that don't come from a notice (add-ons, group calls, group summaries)."""
    if not in_vault(db, uid, (data or {}).get("params")): return title, body, data
    if data.get("kind") == "group_call":   # must still ring and be answerable: only the names go
        p = {k: v for k, v in data["params"].items() if k in ("callId", "convId", "media", "ring")}
        return "Hush", "Incoming group call", {"kind": "group_call", "route": data.get("route"), "params": {**p, "title": "Group call"}}
    return TITLE, BODY, {k: v for k, v in (data or {}).items() if k in ("kind", "sound", "vibration")}
