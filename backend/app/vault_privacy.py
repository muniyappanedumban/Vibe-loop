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
    with db.no_autoflush:
        c = db.get(M.Conv, cid)
        if c is None: return False
        if ((c.state or {}).get(uid) or {}).get("vault"): return True
        pid = ((c.state or {}).get("_g") or {}).get("parent")            # a room is hidden with its group, as in the app's lists
        p = db.get(M.Conv, pid) if pid else None
    return bool(p is not None and ((p.state or {}).get(uid) or {}).get("vault"))


def hides(db: Session, uid: str, other: str) -> bool:
    """Is this person's 1:1 chat with `other` in their Hidden Vault, or locked? A call names nobody then: it has no chat in its params."""
    q = select(M.Conv).where(M.Conv.group == False, M.has_member(M.Conv.members, uid), M.has_member(M.Conv.members, other))      # noqa: E712
    return any(s.get("vault") or s.get("locked") for c in db.scalars(q) if len(c.members or []) == 2 for s in [(c.state or {}).get(uid) or {}])


def blank(n: M.Notice):
    """No name, no text, and no link that would open the hidden chat."""
    n.title, n.body, n.route, n.params = TITLE, BODY, None, None


@event.listens_for(Session, "before_flush", insert=True)   # before Quiet Stack, so it can't fold a name into an older notice
def _notices(session, ctx, instances):
    for n in [o for o in session.new if isinstance(o, M.Notice)]:
        if in_vault(session, n.user_id, n.params): blank(n)


def moved_in(db: Session, uid: str, cid: str):
    """Notices from before the move still name the chat, or who called."""
    c = db.get(M.Conv, cid); ids = {cid, *((((c.state or {}).get("_g") or {}).get("rooms") or []) if c is not None else [])}      # its rooms too
    others = [m for m in (c.members or []) if m != uid] if c is not None and not c.group else []
    calls = set(db.scalars(select(M.Call.id).where(M.Call.callee_id == uid, M.Call.caller_id.in_(others)).order_by(M.Call.started_at.desc()).limit(5000))) if others else set()
    for n in db.scalars(select(M.Notice).where(M.Notice.user_id == uid, M.Notice.module == "chat").order_by(M.Notice.at.desc()).limit(5000)):   # bounded (scale)
        if chat_of(n.params) in ids or (n.kind == "call" and isinstance(n.params, dict) and n.params.get("callId") in calls): blank(n)


def push_text(db: Session, uid: str, title: str, body: str, data: dict) -> tuple[str, str, dict]:
    """For pushes that don't come from a notice (add-ons, group calls, group summaries)."""
    if not in_vault(db, uid, (data or {}).get("params")): return title, body, data
    return TITLE, BODY, {k: v for k, v in (data or {}).items() if k in ("kind", "sound", "vibration")}
