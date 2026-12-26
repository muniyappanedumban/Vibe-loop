"""Secret chat in Hush (owner 19 Dec). features.secretChat OFF (admin + each person), needs privateChatMode. Extends what exists:
  "keep this chat private" (more_chat: no forward, save or PDF from the app; RAJI stays out), fading chats (chat_privacy: the timer),
  view-once and end-to-end text (enc) stay as they are. New here: the server keeps a message only until the other phone has it.
  PUT  /conv/{cid}/secret {on, timerSec?}   a chat of two only. On: private mode + chat state "_secret" {by, at}; timerSec sets the fading timer.
  POST /conv/{cid}/secret/got {ids}         the other person's phone says "I have read these texts and wrote them down": their expires_at becomes now
  and the hourly sweep deletes them. Nothing goes just because it was asked for: an answer lost on the way would lose the message. Photos, voice notes
  and what points to something else stay until they are deleted or their timer runs out: the phone may empty its picture store, and the app says so.
  Copies are then only on the two phones (mobile/src/lib/secretKeep.ts keeps them there); nobody can stop a photo of the screen, and the app says so."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from . import models as M
from .ratelimit import write_limit
from .security import current_user

BASE["features"].setdefault("secretChat", False); META["secretChat"] = ("hush", "vibeloop10", "normal", ["privateChatMode"])
router = APIRouter(tags=["chat"])


def secret(c: M.Conv | None) -> dict | None:
    v = (c.state or {}).get("_secret") if c is not None else None
    return v if isinstance(v, dict) else None


def secret_json(c: M.Conv, uid: str) -> dict:
    v = secret(c); return {"secretMode": {"mine": v.get("by") == uid, "at": v.get("at")}} if v else {}


class GotIn(BaseModel): ids: list[str] = Field(min_length=1, max_length=200)


@router.post("/conv/{cid}/secret/got")
def got(cid: str, b: GotIn, u: M.User = Depends(write_limit("secret_got")), db: Session = Depends(get_db)):
    """Only what the other one wrote, since the chat is secret, and what this person has read. The switch going off changes nothing here: it was promised."""
    from .routes_chat import get_conv, my_state
    c = get_conv(db, cid, u); v = secret(c); now = M.now_ms()
    if not v: return {"gone": 0}
    rows = [m for m in db.scalars(select(M.ChatMsg).where(M.ChatMsg.id.in_(b.ids), M.ChatMsg.conv_id == c.id, M.ChatMsg.sender != u.id, M.ChatMsg.kind == "text", M.ChatMsg.at >= v.get("at", 0),
        M.ChatMsg.at <= int(my_state(c, u.id).get("lastRead") or 0), or_(M.ChatMsg.expires_at.is_(None), M.ChatMsg.expires_at > now))) if not m.attachment and not m.ref]
    for m in rows: m.expires_at = now
    db.commit(); return {"gone": len(rows)}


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
    return {"secret": bool(secret(c)), "timerSec": c.fade_sec, **secret_json(c, u.id)}
