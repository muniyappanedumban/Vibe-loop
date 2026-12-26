"""Chat engines of the social engines page (owner 26 Dec 2026, social_engines.py), each behind its own switch, all OFF:
  voiceLooks  GET  /messages/{mid}/wave             {wave: 34 letters 0-9a-z, or null}: how loud a voice note is, step by step
  vanishLook  PUT  /conv/{cid}/vanish {sec, how}    messages of a chat of two go away `sec` seconds after they are read (0 = off)
              POST /messages/{mid}/vanish           this one goes now
  flamePage   POST /conv/{cid}/flame/freeze         a pass that covers the day that was missed
  crowdChoir  GET|PUT /conv/{cid}/choir             short voice clips people gave for the choir of this chat, one each, with their own yes
              DELETE  /conv/{cid}/choir/{uid}       taken back: the sound is deleted for everybody. Always allowed, also with the switch off
Vanishing uses what fading chats have: expires_at hides a message at once and the hourly sweep of chat_privacy deletes it with its files (never in a chat under a hold)."""
import subprocess
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .ratelimit import write_limit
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


# ---------- crowd choir: voices given for the choir of one chat ----------
CHOIR, CLIP_SEC, CLIP_BYTES = "choir", 6, 360_000      # a row for each voice: "<chat>:<who>" {url, sec, at}


def _choir_chat(db: Session, cid: str, u: M.User) -> M.Conv:
    from .private_chats import reading
    from .routes_chat import get_conv
    c = get_conv(db, cid, u); reading(db, u, c); return c


def _choir_open(db: Session, c: M.Conv, u: M.User) -> None:
    """A clip is a plain file on our server, so a chat that is encrypted from phone to phone has no choir."""
    from .routes_chat import conv_e2ee
    from .secret_chat import secret
    need(db, u, "crowdChoir"); need(db, u, "voiceNotes"); st = c.state or {}
    if any(isinstance(v, dict) and v.get("request") for v in st.values()): raise HTTPException(409, "This works after the chat was accepted")
    if secret(c) or (st.get("_g") or {}).get("sealedAt") or conv_e2ee(db, c): raise HTTPException(409, "This chat is encrypted from phone to phone, so it can't keep voices for a choir")


def _choir_rows(db: Session, c: M.Conv) -> list[tuple[str, M.KV]]:
    return [(r.key.rsplit(":", 1)[1], r) for r in db.scalars(select(M.KV).where(M.KV.ns == CHOIR, M.KV.key.startswith(f"{c.id}:", autoescape=True)).order_by(M.KV.key)).all()]


def _choir_most(db: Session, u: M.User) -> int:
    from .user_app import setting
    n = setting(db, "defaults.social.choirMost", u); return max(4, min(24, n)) if isinstance(n, int) and not isinstance(n, bool) else 16


def choir_drop(db: Session, row: M.KV) -> list[str]:
    """Takes one voice out: nobody can open the sound any more. Returns the stored names to delete after the commit; evidence under a hold stays stored."""
    from sqlalchemy import delete
    from .child_safety import media_on_hold
    from .routes_trust import media_name
    from .routes_uploads import media_for
    mf = media_for(db, (row.value or {}).get("url")); db.delete(row)
    if not mf: return []
    db.execute(delete(M.MediaGrant).where(M.MediaGrant.media_id == mf.id)); held = mf.scan_status != "clean" or media_on_hold(db, mf.id)
    if mf.scan_status == "clean": mf.scan_status, mf.scan_note = "blocked", "taken back from a choir"
    return [] if held else [media_name(mf)]


def _choir_told(c: M.Conv) -> None:
    from .realtime import publish
    publish(c.members, {"type": "choir.changed", "convId": c.id})


@router.get("/conv/{cid}/choir")
def choir(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Everybody of this chat who gave a voice; not the ones I blocked, who blocked me, who left the chat or LoopVib."""
    from .leaving import Away
    from .routes_groups import role
    from .routes_media import signed_attachment
    from .routes_uploads import media_for
    from .v2common import user_json
    c = _choir_chat(db, cid, u); _choir_open(db, c, u); rows = [(i, r) for i, r in _choir_rows(db, c) if i in c.members]; away = Away(db, u).load([i for i, _r in rows]); out = []
    for i, r in rows:
        mf = media_for(db, r.value.get("url")); p = None if i in away else db.get(M.User, i)
        if not p or not mf or mf.scan_status != "clean": continue
        out.append({"id": i, "name": p.name, "avatar": user_json(p)["avatar"], "mine": i == u.id, "sec": r.value.get("sec"), "at": r.value.get("at"), "url": signed_attachment({"url": r.value["url"]}, 300, db, u.id, c)["url"]})
    out.sort(key=lambda x: (not x["mine"], x["at"] or 0))
    return {"items": out[:_choir_most(db, u)], "most": _choir_most(db, u), "sec": CLIP_SEC, "mayRemove": c.group and role(c, u.id) in ("owner", "admin")}


class VoiceIn(BaseModel):
    mediaUrl: str = Field(min_length=8, max_length=200, pattern=r"^/media/[\w.-]+$"); yes: Literal[True]      # the person's own yes for this one choir


@router.put("/conv/{cid}/choir")
def choir_give(cid: str, b: VoiceIn, u: M.User = Depends(write_limit("status")), db: Session = Depends(get_db)):
    from . import storage
    from .kvutil import kv_put
    from .routes_chat import grant_media, one_to_one_ok
    from .routes_groups import can_post
    from .routes_uploads import media_for
    c = _choir_chat(db, cid, u); _choir_open(db, c, u)
    if c.group and not can_post(c, u.id, db): raise HTTPException(403, "Only admins can post in this group")
    if not c.group: one_to_one_ok(db, u, next((i for i in c.members if i != u.id), u.id))
    db.refresh(c, with_for_update=True)      # two phones at once: one after the other
    mf = media_for(db, b.mediaUrl)
    if not mf or mf.owner_id != u.id: raise HTTPException(404, "Record your voice first")
    if mf.kind != "audio" or not (mf.mime or "").startswith("audio/"): raise HTTPException(400, "This is not a voice")
    if mf.scan_status != "clean": raise HTTPException(409, "This recording is still being checked. Try again in a moment")
    if mf.public or mf.view_once or db.scalar(select(M.MediaGrant.conv_id).where(M.MediaGrant.media_id == mf.id).limit(1)): raise HTTPException(409, "Record a new one for the choir")      # a voice note from elsewhere was not given for this
    if (mf.duration_sec or 0) > CLIP_SEC + 1 or (mf.size or 0) > CLIP_BYTES: raise HTTPException(400, f"Up to {CLIP_SEC} seconds")
    rows = [(i, r) for i, r in _choir_rows(db, c)]; old = next((r for i, r in rows if i == u.id), None); names = []
    if old is None and sum(i in c.members for i, _r in rows) >= _choir_most(db, u): raise HTTPException(409, "This choir is full")
    if old is not None: names = choir_drop(db, old); db.flush()
    grant_media(db, mf.id, c.id); kv_put(db, CHOIR, f"{c.id}:{u.id}", {"url": b.mediaUrl, "sec": round(mf.duration_sec, 1) if mf.duration_sec else None, "at": M.now_ms()}); db.commit()
    if names: storage.erase(names, db); db.commit()
    _choir_told(c); return choir(cid, u, db)


@router.delete("/conv/{cid}/choir/{uid}")
def choir_back(cid: str, uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """My own voice, or as an admin of the group anybody's. "me" is me."""
    from . import storage
    from .routes_groups import role
    uid = u.id if uid == "me" else uid; c = _choir_chat(db, cid, u)
    if uid != u.id and not (c.group and role(c, u.id) in ("owner", "admin")): raise HTTPException(403, "Only the person themselves can take this back")
    row = next((r for i, r in _choir_rows(db, c) if i == uid), None)
    if row is None: return {"ok": True}
    names = choir_drop(db, row); db.commit()
    if names: storage.erase(names, db); db.commit()
    _choir_told(c); return {"ok": True}


def choir_sweep(db: Session) -> None:
    """Hourly: voices of people who left the chat, and of chats that are gone."""
    from . import storage
    from .routes_uploads import media_for
    names = []
    for r in db.scalars(select(M.KV).where(M.KV.ns == CHOIR).order_by(M.KV.key).limit(5000)).all():
        cid, _s, uid = r.key.rpartition(":"); c = db.get(M.Conv, cid); mf = media_for(db, (r.value or {}).get("url"))
        if not c or uid not in (c.members or []) or not mf or mf.scan_status == "blocked": names += choir_drop(db, r)
    db.commit()
    if names: storage.erase(names, db); db.commit()
