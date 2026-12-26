"""Chat engines of the social engines page (owner 26 Dec 2026, social_engines.py), each behind its own switch, all OFF:
  voiceLooks  GET  /messages/{mid}/wave             {wave: 34 letters 0-9a-z, or null}: how loud a voice note is, step by step
  vanishLook  PUT  /conv/{cid}/vanish {sec, how}    messages of a chat of two go away `sec` seconds after they are read (0 = off)
              POST /messages/{mid}/vanish           this one goes now
  flamePage   POST /conv/{cid}/flame/freeze         a pass that covers the day that was missed
Vanishing uses what fading chats have: expires_at hides a message at once and the hourly sweep of chat_privacy deletes it with its files (never in a chat under a hold)."""
import subprocess
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user

router = APIRouter(tags=["chat"])
STEPS, LETTERS = 34, "0123456789abcdefghijklmnopqrstuvwxyz"
WAYS = ("Dust", "Melt", "Burn")


def need(db: Session, u: M.User, key: str):
    from .realtime import feature
    if not feature(db, u, key): raise HTTPException(404, "Not available")


# ---------- voice bubble ----------
def wave_of(raw: bytes) -> str | None:
    """16-bit sound to 34 steps: the loudest part of each, against the loudest of all. None: silence."""
    import numpy as np
    x = np.frombuffer(raw[:len(raw) // 2 * 2], np.int16).astype(np.float32)
    if len(x) < STEPS: return None
    part = np.array([float(np.sqrt(np.mean(p * p))) for p in np.array_split(x, STEPS)]); top = float(part.max())
    if top < 40: return None
    return "".join(LETTERS[int(round((v / top) ** 0.7 * 35))] for v in part)


@router.get("/messages/{mid}/wave")
def wave(mid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .render import FFMPEG, path_of, release
    from .routes_chat import get_msg
    need(db, u, "voiceLooks")
    m, _c = get_msg(db, mid, u)
    if m.deleted or m.kind != "voice" or not m.attachment or m.enc or not m.attachment.get("url"): raise HTTPException(404, "Voice message not found")
    if "wave" in (m.meta or {}): return {"wave": m.meta["wave"]}
    if not FFMPEG: return {"wave": None}
    url = m.attachment["url"]; db.commit()      # nothing is held while the sound is read
    src = path_of(url)
    try: raw = subprocess.run([FFMPEG, "-v", "error", "-t", "300", "-i", src, "-vn", "-ac", "1", "-ar", "4000", "-f", "s16le", "-"], capture_output=True, timeout=30).stdout if src else None
    except subprocess.TimeoutExpired: raw = None
    finally: release(src)
    if raw is None: return {"wave": None}      # asked again another time
    got = wave_of(raw); m = db.get(M.ChatMsg, mid, with_for_update=True, populate_existing=True)
    if m: m.meta = {**(m.meta or {}), "wave": got}
    db.commit(); return {"wave": got}


# ---------- vanishing chat ----------
def vanishing(c: M.Conv | None) -> dict | None:
    v = (c.state or {}).get("_vanish") if c is not None and not c.group else None
    return v if isinstance(v, dict) and v.get("sec") else None


def vanish_json(c: M.Conv, me: str) -> dict:
    v = vanishing(c); return {"vanish": {"sec": v["sec"], "how": v.get("how", WAYS[0]), "mine": v.get("by") == me}} if v else {}


def stay(m: M.ChatMsg, sec: int) -> int:
    """How long a read message stays, in ms: a voice note or a video as long as it plays and then the seconds, a long text a little longer."""
    more = float((m.attachment or {}).get("durationSec") or 0) if isinstance(m.attachment, dict) else 0
    return int((sec + min(600, more) + min(60, max(0, len(m.text or "") - 80) // 16)) * 1000)


def read(db: Session, u: M.User, c: M.Conv, up_to: int, now: int) -> None:
    """Called by receipts.mark when somebody read the chat up to `up_to`: what the other one wrote since vanishing began starts its time. No commit."""
    v = vanishing(c)
    if not v: return
    from .realtime import feature
    if not feature(db, u, "vanishLook"): return      # switched off: what is written now stays, like a fading chat
    rows = db.scalars(select(M.ChatMsg).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.sender != u.id, M.ChatMsg.kind != "system", M.ChatMsg.at >= v["at"], M.ChatMsg.at <= min(up_to, now), M.ChatMsg.deleted == False,  # noqa: E712
                                              or_(M.ChatMsg.expires_at.is_(None), M.ChatMsg.expires_at > now)).order_by(M.ChatMsg.at.desc()).limit(200)).all()
    out = {}
    for m in rows:
        if (m.meta or {}).get("goes"): continue      # its time runs already: reading again doesn't make it longer
        at = now + stay(m, v["sec"]); m.expires_at = min(m.expires_at or at, at); m.meta = {**(m.meta or {}), "goes": m.expires_at}; out[m.id] = m.expires_at
    if out: db.info.setdefault("vl_vanish", []).append((c, out, v.get("how", WAYS[0])))


def tell(db: Session) -> None:
    """After the commit: both phones start the ring."""
    from .realtime import publish
    for c, out, how in db.info.pop("vl_vanish", []): publish(c.members, {"type": "conv.vanish", "convId": c.id, "goes": out, "how": how, "now": M.now_ms()})


class VanishIn(BaseModel):
    sec: int = Field(ge=0, le=15); how: str | None = Field(default=None, pattern="^(Dust|Melt|Burn)$")


@router.put("/conv/{cid}/vanish")
def set_vanish(cid: str, b: VanishIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_chat import add_message, get_conv, publish_msg
    from .private_chats import reading
    c = get_conv(db, cid, u); reading(db, u, c); db.refresh(c, with_for_update=True)
    if c.group or len(set(c.members or [])) != 2 or str(c.id).startswith("cvs_"): raise HTTPException(409, "Vanishing messages are for a chat of two")
    if b.sec: need(db, u, "vanishLook")      # turning it off is always allowed
    if b.sec == 1: raise HTTPException(400, "Two seconds or more")
    was = vanishing(c); st = dict(c.state or {})
    if b.sec: st["_vanish"] = {"sec": b.sec, "how": b.how or (was or {}).get("how") or WAYS[0], "by": u.id, "at": (was or {}).get("at") or M.now_ms()}
    else: st.pop("_vanish", None)
    c.state = st; name = (u.name or "").split(" ")[0] or "Someone"; m = None
    if (was or {}).get("sec", 0) != b.sec:
        m = add_message(db, c, u, "system", f"{name} set messages to vanish {b.sec} seconds after they are read" if b.sec else f"{name} turned off vanishing messages")
    db.commit()
    if m: publish_msg(db, c, m)
    return vanish_json(c, u.id) or {"vanish": None}


@router.post("/messages/{mid}/vanish")
def vanish_now(mid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Tap the ring: this message goes now, for both. Only one whose time is running, or one of my own in a vanishing chat."""
    from .routes_chat import get_msg
    need(db, u, "vanishLook"); m, c = get_msg(db, mid, u); v = vanishing(c)
    if not v or m.kind == "system" or m.at < v["at"] or not ((m.meta or {}).get("goes") or m.sender == u.id): raise HTTPException(409, "This message stays")
    now = M.now_ms(); m.expires_at = now; m.meta = {**(m.meta or {}), "goes": now}
    db.info.setdefault("vl_vanish", []).append((c, {m.id: now}, v.get("how", WAYS[0]))); db.commit(); tell(db)
    return {"ok": True}


# ---------- friend flame: the freeze pass ----------
FREEZE = "flamefreeze"      # a row for each: "<who>:<chat>:<day>"


def frozen_days(db: Session, c: M.Conv) -> dict[str, str]:
    """{day: who used a pass}"""
    keys = db.scalars(select(M.KV.key).where(M.KV.ns == FREEZE, or_(*[M.KV.key.like(f"{x}:{c.id}:%") for x in c.members]))).all()
    return {k.rsplit(":", 1)[1]: k.split(":", 1)[0] for k in keys}


def passes(db: Session, u: M.User, month: str) -> tuple[int, int]:
    """(left, a month), over all my chats."""
    from .user_app import setting
    most = setting(db, "defaults.social.flamePasses", u); most = most if isinstance(most, int) and not isinstance(most, bool) else 2
    return max(0, most - len(db.scalars(select(M.KV.key).where(M.KV.ns == FREEZE, M.KV.key.like(f"{u.id}:%:{month}-%"))).all())), most


@router.post("/conv/{cid}/flame/freeze")
def freeze(cid: str, tz: int = Query(330, ge=-720, le=840), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Covers yesterday, when the flame would go out only because of it. The day itself isn't counted."""
    from .addons.routes_addons_b14 import F_CS, need as addon, streak_for
    from .kvutil import kv_put
    from .routes_addons import conv_for
    addon(db, u, F_CS, "Chat Flame"); need(db, u, "flamePage"); c = conv_for(db, cid, u)
    if c.group or len(c.members) != 2: raise HTTPException(400, "Chat Flame is for one-to-one chats")
    db.get(M.User, u.id, with_for_update=True)      # two taps, or two chats at once: one pass each
    f = streak_for(db, c, u, tz).get("freeze") or {}
    if not f.get("day"): raise HTTPException(409, "Nothing needs a freeze pass")
    if f["left"] <= 0: raise HTTPException(429, "No freeze pass left this month")
    kv_put(db, FREEZE, f"{u.id}:{c.id}:{f['day']}", {"at": M.now_ms()}); db.commit()
    return streak_for(db, c, u, tz)
