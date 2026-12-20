"""Secret chat in Hush (owner 19 Dec). features.secretChat OFF (admin + each person), needs privateChatMode. Extends what exists:
  "keep this chat private" (more_chat: no forward, save or PDF from the app; RAJI stays out), fading chats (chat_privacy: the timer),
  view-once and end-to-end text (enc) stay as they are. New here: the server keeps a message only until it is delivered.
  PUT /conv/{cid}/secret {on, timerSec?}   a chat of two only. On: private mode + chat state "_secret" {by, at}; timerSec sets the fading timer.
  When the other person's phone fetches a message (not peek), its expires_at becomes now and the hourly sweep deletes it; it is no longer
  served again. Copies are then only on the two phones; nobody can stop a photo of the screen, and the app says so."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from . import models as M
from .security import current_user

BASE["features"].setdefault("secretChat", False); META["secretChat"] = ("hush", "vibeloop10", "normal", ["privateChatMode"])
router = APIRouter(tags=["chat"])


def secret(c: M.Conv | None) -> dict | None:
    v = (c.state or {}).get("_secret") if c is not None else None
    return v if isinstance(v, dict) else None


def delivered(db: Session, c: M.Conv, u: M.User, msgs: list, peek: bool) -> None:
    """Called by GET /conv/{cid}/messages: the other person's messages just handed to this phone leave the server."""
    if peek or not secret(c): return
    now = M.now_ms(); n = 0
    for m in msgs:
        if m.sender != u.id and m.kind != "system" and (m.expires_at is None or m.expires_at > now): m.expires_at = now; n += 1
    if n: db.flush()


class SecretIn(BaseModel): on: bool; timerSec: int | None = None


@router.put("/conv/{cid}/secret")
def set_secret(cid: str, b: SecretIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .more_chat import need
    from .routes_chat import add_message, get_conv, publish_msg
    from .private_chats import reading
    c = get_conv(db, cid, u); reading(db, u, c); db.refresh(c, with_for_update=True)
    if c.group or len(c.members or []) != 2: raise HTTPException(409, "Secret chat is for a chat of two")
    if b.on:
        need(db, u, "secretChat")
        if b.timerSec is not None:
            from .chat_privacy import check; check(db, u, b.timerSec, c)
    st = dict(c.state or {})
    if b.on:
        st["_secret"] = {"by": u.id, "at": M.now_ms()}; st.setdefault("_private", {"by": u.id, "at": M.now_ms()})
        if b.timerSec is not None: c.fade_sec = b.timerSec
    else:
        was = st.pop("_secret", None)
        if was and (st.get("_private") or {}).get("at") == was.get("at"): st.pop("_private", None)      # private mode goes only if secret chat turned it on
    c.state = st; name = (u.name or "").split(" ")[0] or "Someone"
    m = add_message(db, c, u, "system", f"{name} turned {'on' if b.on else 'off'} Secret chat"); db.commit(); publish_msg(db, c, m)
    return {"secret": bool(secret(c)), "timerSec": c.fade_sec}
