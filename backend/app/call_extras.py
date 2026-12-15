"""During a call (owner approved screens 33, 34 and 40 on 15 Dec 2026): messages in a two-person call or to one person in a group call, and
emoji that fit how the call feels. Relayed to people in that call only and never stored. Switches, all OFF: callDirectChat, callEmoji; and on the phone only (owner, 15 Dec)
callSayName (the phone says who is calling) and callEffects (moving rings and buttons).
Frames (from calls.py and group_calls.py):
  call.chat         {callId, text}            two-person call
  call.group.chat   {callId, text, to?}       "to" = one person in the call; needs callDirectChat (to everyone stays as it was)
  call.react | call.group.react  {callId, emoji}
  call.feel | call.group.feel    {callId, feel: friends | work | class}   a group's feel is the host's choice
Each person can stop receiving them: hush settings callChat and callEmoji. Blocked pairs never reach each other (the callers pass who is left).
  GET/PUT /admin/calls/emoji      which emoji each kind of call has"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .cache import cache
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .models import now_ms
from .perms import perm
from .security import audit
from .v2common import publish_as, user_json

router = APIRouter(tags=["calls"])
NS, KEY, CACHE_KEY = "callextras", "emoji", "callextras:emoji"
FEELS = ("friends", "work", "class")
DEFAULT = {"friends": ["❤️", "😂", "😍", "🎉", "👏", "🔥"], "work": ["👍", "👏", "✋", "💯"], "class": ["✋"]}
for _k in ("callDirectChat", "callEmoji", "callSayName", "callEffects"):
    BASE["features"].setdefault(_k, False); META[_k] = ("hush", "vibeloop5", "normal", ["calls"])


class Emoji(BaseModel):
    friends: list[str] = Field(min_length=1, max_length=8); work: list[str] = Field(min_length=1, max_length=8); class_: list[str] = Field(min_length=1, max_length=8, alias="class")
    model_config = {"populate_by_name": True}

class EmojiIn(BaseModel):
    emoji: Emoji; was: Emoji; reason: str = Field(min_length=5, max_length=300)


def _is_emoji(s: str) -> bool:
    """One picture sign, with its joiners: no letters, digits, spaces or marks that could carry words."""
    return 0 < len(s) <= 12 and all(ord(c) >= 0x2190 or c == "‍" for c in s) and any(0x2300 <= ord(c) <= 0x2BFF or ord(c) >= 0x1F000 for c in s)

def _read(v) -> dict:
    return {f: [x for x in ((v or {}).get(f) or []) if isinstance(x, str) and _is_emoji(x)][:8] or DEFAULT[f] for f in FEELS}

def saved(db: Session) -> dict:
    r = db.get(M.KV, (NS, KEY)); return _read(r.value if r else None)

def emoji(db: Session) -> dict: return cache.get_or_set(CACHE_KEY, 30, lambda: saved(db))

def public(db: Session, features: dict) -> dict | None:
    """For one person, from their resolved switches. None = today's app."""
    chat, em, name, fx = (features.get(k) is True for k in ("callDirectChat", "callEmoji", "callSayName", "callEffects"))
    return {"chat": chat, "emoji": emoji(db) if em else None, "sayName": name, "effects": fx} if chat or em or name or fx else None


def wants(u: M.User, key: str) -> bool: return ((u.settings or {}).get("hush") or {}).get(key) is not False

def _takers(db: Session, ids: list[str], key: str) -> list[str]:
    return [x.id for x in db.scalars(select(M.User).where(M.User.id.in_(ids))) if wants(x, key)] if ids else []

def frame(db: Session, u: M.User, t: str, msg: dict, cid: str, ids: list[str], host: bool, feel: str) -> dict | None:
    """One of the frames above, after the caller checked that u is in this live call. ids = the others who may hear from u."""
    from .realtime import err, feature, publish
    kind = t.rsplit(".", 1)[1]; on = "callDirectChat" if kind == "chat" else "callEmoji"
    if not feature(db, u, on): return err("disabled", "Not enabled", t)
    if kind == "chat":
        text = str(msg.get("text", "")).strip()[:300]; to = str(msg.get("to") or "")[:40]
        if not text: return err("bad_request", "text required", t)
        if to and to not in ids: return err("not_found", "That person isn't in the call", t)
        got = _takers(db, [to] if to else ids, "callChat")
        if not got: return err("not_taking", "This person has turned off messages in calls", t)
        publish_as(publish, got, {"type": t, "callId": cid, "from": user_json(u), "text": text, "at": now_ms(), **({"to": to} if to else {})}, "from", u)
        return {"type": t + ".sent", "callId": cid, "text": text, **({"to": to} if to else {})}
    if kind == "react":
        e = str(msg.get("emoji", ""))[:12]
        if e not in emoji(db)[feel if feel in FEELS else "friends"]: return err("bad_request", "This emoji isn't used in this call", t)
        publish(_takers(db, ids, "callEmoji"), {"type": t, "callId": cid, "by": u.id, "emoji": e}); return None
    f = msg.get("feel")
    if f not in FEELS: return err("bad_request", "feel must be friends, work or class", t)
    if not host: return err("forbidden", "Only the host can change this", t)
    publish(ids, {"type": t, "callId": cid, "by": u.id, "feel": f}); return {"type": t, "callId": cid, "by": u.id, "feel": f}


@router.get("/admin/calls/emoji")
def get_emoji(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)): return {"emoji": saved(db)}

@router.put("/admin/calls/emoji")
def put_emoji(b: EmojiIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    new = b.emoji.model_dump(by_alias=True)
    for f in FEELS:
        if any(not _is_emoji(x) for x in new[f]): raise HTTPException(400, "Use emoji only, no words")
        if len(set(new[f])) != len(new[f]): raise HTTPException(400, "Each emoji can be there once")
    r = kv_lock(db, NS, KEY, {}); now = _read(r.value)
    if now != b.was.model_dump(by_alias=True): db.rollback(); raise HTTPException(409, "Somebody changed this since. Load the page again")
    r.value = new; audit(db, a.handle, "calls.emoji", f"({b.reason}): " + "; ".join(f"{f}: {' '.join(new[f])}" for f in FEELS if new[f] != now[f])); db.commit(); cache.delete(CACHE_KEY)
    return {"emoji": new}


from . import calls as _calls  # noqa: E402  register with calls (calls never imports this module back)
_calls.PLUGINS["extra"] = (FEELS, frame)
