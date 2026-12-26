"""Chat engines of the social engines page (owner 26 Dec 2026, social_engines.py), each behind its own switch, all OFF:
  voiceLooks  GET  /messages/{mid}/wave             {wave: 34 letters 0-9a-z, or null}: how loud a voice note is, step by step
  vanishLook  PUT  /conv/{cid}/vanish {sec, how}    messages of a chat of two go away `sec` seconds after they are read (0 = off)
              POST /messages/{mid}/vanish           this one goes now
  flamePage   POST /conv/{cid}/flame/freeze         a pass that covers the day that was missed
  crowdChoir  GET|PUT /conv/{cid}/choir             short voice clips people gave for the choir of this chat, one each, with their own yes
              DELETE  /conv/{cid}/choir/{uid}       taken back: the sound is deleted for everybody. One's own always: switch off, chat encrypted or left
              GET     /me/choir                     every choir that has my voice, always too; POST /me/choir/drop: a recording that was not given after all
              PUT     /conv/{cid}/choir/{uid}/hide  this voice isn't played to me any more (or again)
Vanishing uses what fading chats have: expires_at hides a message at once and the hourly sweep of chat_privacy deletes it with its files (never in a chat under a hold)."""
import subprocess
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import event, func, inspect, or_, select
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
CHOIR, HIDE, CLIP_SEC, CLIP_BYTES = "choir", "choirhide", 6, 360_000      # a row for each voice: "<chat>:<who>" {url, sec, at}; choirhide "<chat>:<who listens>" {ids}
SHUT = "This chat is encrypted from phone to phone, so it can't keep voices for a choir"


def _choir_chat(db: Session, cid: str, u: M.User) -> M.Conv:
    from .private_chats import reading
    from .routes_chat import get_conv
    c = get_conv(db, cid, u); reading(db, u, c); return c


def _choir_shut(db: Session, c: M.Conv) -> bool:
    """A clip is a plain file on our server, so a chat that is encrypted from phone to phone has no choir."""
    from .routes_chat import conv_e2ee
    from .secret_chat import secret
    return bool(secret(c) or ((c.state or {}).get("_g") or {}).get("sealedAt") or conv_e2ee(db, c))


def _choir_open(db: Session, c: M.Conv, u: M.User) -> None:
    need(db, u, "crowdChoir"); need(db, u, "voiceNotes")
    if any(isinstance(v, dict) and v.get("request") for v in (c.state or {}).values()): raise HTTPException(409, "This works after the chat was accepted")
    if _choir_shut(db, c): choir_end(db, c); raise HTTPException(409, SHUT)


def _choir_rows(db: Session, c: M.Conv) -> list[tuple[str, M.KV]]:
    return [(r.key.rsplit(":", 1)[1], r) for r in db.scalars(select(M.KV).where(M.KV.ns == CHOIR, M.KV.key.startswith(f"{c.id}:", autoescape=True)).order_by(M.KV.key)).all()]


def _choir_most(db: Session, u: M.User) -> int:
    from .user_app import setting
    n = setting(db, "defaults.social.choirMost", u); return max(4, min(24, n)) if isinstance(n, int) and not isinstance(n, bool) else 16


def _choir_link(url: str, cid: str, viewer: str) -> str:
    """The choir's own way to a clip. The clip is never "sent into" the chat, so no list of the chat's files, no library and no search has it."""
    from .routes_media import _choir_sig, window_end
    name = url.split("/")[-1]; exp = window_end(300); return f"/media/{name}?exp={exp}&gc={cid}&gv={viewer}&gsig={_choir_sig(name, viewer, cid, exp)}"


def choir_may(db: Session, m: M.MediaFile, name: str, cid: str, viewer: str) -> bool:
    """Asked at every opening: the clip is in this choir now, the listener is in the chat now, nobody blocked anybody, and the chat isn't encrypted."""
    from .leaving import Away
    c = db.get(M.Conv, cid); who = db.get(M.User, viewer); r = db.get(M.KV, (CHOIR, f"{cid}:{m.owner_id}"))
    if not c or not who or who.suspended or viewer not in (c.members or []) or m.owner_id not in c.members or not r or (r.value or {}).get("url") != f"/media/{name}": return False
    return m.owner_id not in Away(db, who) and not _choir_shut(db, c)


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


def _choir_told(c: M.Conv | None) -> None:
    from .realtime import publish
    if c is not None: publish(c.members, {"type": "choir.changed", "convId": c.id})


def _choir_gone(names: list[str], cid: str) -> None:
    """After the commit: the stored sounds go, and open pages of the chat load again."""
    from . import storage
    from .db import SessionLocal
    with SessionLocal() as db:
        if names: storage.erase(names, db); db.commit()
        _choir_told(db.get(M.Conv, cid))


def choir_end(db: Session, c: M.Conv) -> None:
    """The chat is encrypted now: every voice goes."""
    rows = _choir_rows(db, c)
    if not rows: return
    names = [n for _i, r in rows for n in choir_drop(db, r)]; db.commit(); _choir_gone(names, c.id)


def choir_pairs(db: Session, uid: str) -> None:
    """This person's phone can read encrypted messages from now on, which may have encrypted chats of two."""
    ids = select(func.split_part(M.KV.key, ":", 1)).where(M.KV.ns == CHOIR)
    for c in db.scalars(select(M.Conv).where(M.Conv.id.in_(ids), M.Conv.group.is_(False), M.has_member(M.Conv.members, uid))).all():
        if _choir_shut(db, c): choir_end(db, c)


@event.listens_for(Session, "before_flush")
def _choir_leave(db: Session, _ctx, _inst) -> None:
    """Whoever leaves a chat, or is taken out of it by any of the many ways, takes their voice along in the same moment. A chat that becomes encrypted loses them all."""
    for c in [x for x in db.dirty if isinstance(x, M.Conv)]:
        h, k = inspect(c).attrs.members.history, inspect(c).attrs.state.history
        gone = set(h.deleted[0] or []) - set(c.members or []) if h.added and h.deleted else set()
        sealed = lambda st: bool((st or {}).get("_secret") or ((st or {}).get("_g") or {}).get("sealedAt"))
        shut = bool(k.added and k.deleted) and sealed(c.state) and not sealed(k.deleted[0])
        if not gone and not shut: continue
        with db.no_autoflush:
            q = select(M.KV).where(M.KV.ns == CHOIR, M.KV.key.startswith(f"{c.id}:", autoescape=True) if shut else M.KV.key.in_([f"{c.id}:{i}" for i in gone]))
            rows = [r for r in db.scalars(q).all() if r not in db.deleted]
            if not rows: continue
            from .session_end import after_commit
            names = [n for r in rows for n in choir_drop(db, r)]; after_commit(db, _choir_gone, names, c.id)


@router.get("/conv/{cid}/choir")
def choir(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Everybody of this chat who gave a voice; not the ones I blocked, who blocked me, who left the chat or LoopVib. hidden: the ones I don't want to hear."""
    from .leaving import Away
    from .routes_groups import role
    from .routes_uploads import media_for
    from .v2common import user_json
    c = _choir_chat(db, cid, u); _choir_open(db, c, u); rows = [(i, r) for i, r in _choir_rows(db, c) if i in c.members]; away = Away(db, u).load([i for i, _r in rows]); out, hidden = [], []
    hide = set(((x.value or {}).get("ids") or []) if (x := db.get(M.KV, (HIDE, f"{c.id}:{u.id}"))) else [])
    for i, r in rows:
        mf = media_for(db, r.value.get("url")); p = None if i in away else db.get(M.User, i)
        if not p or not mf or mf.scan_status != "clean": continue
        if i in hide and i != u.id: hidden.append({"id": i, "name": p.name}); continue
        out.append({"id": i, "clip": mf.id, "name": p.name, "avatar": user_json(p)["avatar"], "mine": i == u.id, "sec": r.value.get("sec"), "at": r.value.get("at"), "url": _choir_link(r.value["url"], c.id, u.id)})
    out.sort(key=lambda x: (not x["mine"], x["at"] or 0))
    return {"items": out[:_choir_most(db, u)], "hidden": hidden, "most": _choir_most(db, u), "sec": CLIP_SEC, "mayRemove": c.group and role(c, u.id) in ("owner", "admin")}


@router.get("/me/choir")
def my_choirs(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Where my voice is, whatever was switched off or left since. A locked chat isn't named; a session that must not know of locked chats isn't told."""
    from .duress import decoy
    from .private_chats import shut
    from .routes_chat import my_state
    out = []
    for r in db.scalars(select(M.KV).where(M.KV.ns == CHOIR, M.KV.key.endswith(f":{u.id}", autoescape=True)).order_by(M.KV.key).limit(500)).all():
        cid = r.key.rpartition(":")[0]; c = db.get(M.Conv, cid); here = c is not None and u.id in (c.members or [])
        if here and my_state(c, u.id).get("locked") and decoy(db): continue
        out.append({"convId": cid, "title": c.title or None if here and c.group and not shut(db, u, c) else None, "locked": here and shut(db, u, c), "at": (r.value or {}).get("at")})
    return {"items": out}


class VoiceIn(BaseModel):
    mediaUrl: str = Field(min_length=8, max_length=200, pattern=r"^/media/[\w.-]+$"); yes: Literal[True]      # the person's own yes for this one choir


def _measured(url: str) -> tuple[float, int] | None:
    """Seconds and bytes of the sound itself, never what the phone said about it. None: it can't be played."""
    import os
    from .render import FFMPEG, path_of, release
    if not FFMPEG: raise HTTPException(503, "Voices can't be checked right now. Try again later")
    src = path_of(url)
    try:
        if not src: return None
        size = os.path.getsize(src)
        if size > CLIP_BYTES: return 0.0, size
        raw = subprocess.run([FFMPEG, "-v", "error", "-t", str(CLIP_SEC * 3), "-i", src, "-vn", "-ac", "1", "-ar", "4000", "-f", "s16le", "-"], capture_output=True, timeout=30).stdout
        return (len(raw) / 8000, size) if len(raw) > 2400 else None
    except subprocess.TimeoutExpired: return None
    finally: release(src)


def _choir_send_ok(db: Session, c: M.Conv, u: M.User) -> None:
    """What a voice message into this chat has to pass (routes_chat.send_into): blocks, requests, a chat link's end, who may post, slow mode, a mute, restrictions, the quiet hours of somebody under 18."""
    from . import group_tools
    from .routes_chat import check_can_send
    from .routes_trust import check_message
    from .teen_quiet import check
    check(db, c, u); check_can_send(db, c, u, attachment=True); check_message(db, u, c, ""); group_tools.check_send(db, c, u, "", False, attachment=True)


@router.put("/conv/{cid}/choir")
def choir_give(cid: str, b: VoiceIn, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    from . import storage
    from .kvutil import kv_put
    from .routes_chat import vault_media
    from .routes_uploads import media_for
    c = _choir_chat(db, cid, u); _choir_open(db, c, u)

    def given() -> bool:      # the very same recording again: the phone did not get the answer to its first try. It sings already, so that is the answer
        return (db.scalar(select(M.KV.value).where(M.KV.ns == CHOIR, M.KV.key == f"{c.id}:{u.id}")) or {}).get("url") == b.mediaUrl
    if given(): return choir(cid, u, db)
    _choir_send_ok(db, c, u)

    def fit() -> M.MediaFile:
        mf = media_for(db, b.mediaUrl)
        if not mf or mf.owner_id != u.id: raise HTTPException(404, "Record your voice first")
        if mf.kind != "audio" or not (mf.mime or "").startswith("audio/"): raise HTTPException(400, "This is not a voice")
        if mf.scan_status == "pending": raise HTTPException(409, {"code": "checking", "message": "This recording is still being checked. Try again in a moment"})
        if mf.scan_status != "clean": raise HTTPException(409, "This recording can't be used. Record a new one")
        if mf.public or mf.view_once or db.scalar(select(M.MediaGrant.conv_id).where(M.MediaGrant.media_id == mf.id).limit(1)): raise HTTPException(409, "Record a new one for the choir")      # a voice note from elsewhere was not given for this
        return mf
    fit(); db.commit(); got = _measured(b.mediaUrl)      # nothing is held while the sound is read
    if got is None: raise HTTPException(400, "This recording could not be opened. Record a new one")
    if got[0] > CLIP_SEC + 1 or got[1] > CLIP_BYTES: raise HTTPException(400, f"Up to {CLIP_SEC} seconds")
    db.refresh(c, with_for_update=True)      # two phones at once: one after the other
    if u.id not in (c.members or []): raise HTTPException(404, "Conversation not found")
    if _choir_shut(db, c): raise HTTPException(409, SHUT)
    if given(): return choir(cid, u, db)      # both tries at the same moment: the other one was first
    mf = fit(); rows = _choir_rows(db, c); old = next((r for i, r in rows if i == u.id), None); names = []
    if old is None and sum(i in c.members for i, _r in rows) >= _choir_most(db, u): raise HTTPException(409, "This choir is full")
    if old is not None: names = choir_drop(db, old); db.flush()
    vault_media(db, mf, u); kv_put(db, CHOIR, f"{c.id}:{u.id}", {"url": b.mediaUrl, "sec": round(got[0], 1), "at": M.now_ms()}); db.commit()      # private to its owner; the others only through _choir_link
    if names: storage.erase(names, db); db.commit()
    _choir_told(c); return choir(cid, u, db)


class DropIn(BaseModel): mediaUrl: str = Field(min_length=8, max_length=200, pattern=r"^/media/[\w.-]+$")


@router.post("/me/choir/drop")
def drop_take(b: DropIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A recording that was uploaded for a choir but never given ("No, delete it"): gone here too. Only such a one: my own, named by the choir page, used nowhere."""
    from . import storage
    from .child_safety import media_on_hold
    from .routes_trust import media_name
    from .routes_uploads import media_for
    mf = media_for(db, b.mediaUrl)
    if not mf or mf.owner_id != u.id or mf.kind != "audio" or mf.name != "choir.m4a" or mf.public or mf.scan_status == "blocked" or any(db.scalar(select(t.media_id).where(t.media_id == mf.id).limit(1)) for t in (M.MediaGrant, M.MediaUse)): return {"ok": True}
    names = [] if media_on_hold(db, mf.id) or mf.scan_status != "clean" else [media_name(mf)]; mf.scan_status, mf.scan_note = "blocked", "not given to a choir"; db.commit()
    if names: storage.erase(names, db); db.commit()
    return {"ok": True}


class HideIn(BaseModel): on: bool


@router.put("/conv/{cid}/choir/{uid}/hide")
def choir_hide(cid: str, uid: str, b: HideIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """In a chat of two nobody else can take a voice out, so the other one can stop hearing it. Only for the one who asks; nobody is told."""
    from .kvutil import kv_lock
    c = _choir_chat(db, cid, u)
    if uid == u.id or uid not in (c.members or []): raise HTTPException(404, "Not found")
    r = kv_lock(db, HIDE, f"{c.id}:{u.id}"); ids = [i for i in ((r.value or {}).get("ids") or []) if i != uid and i in c.members]
    if b.on: ids.append(uid)
    if ids: r.value = {"ids": ids}
    else: db.delete(r)
    db.commit(); return {"ok": True}


@router.delete("/conv/{cid}/choir/{uid}")
def choir_back(cid: str, uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """My own voice ("me"), always; or as an admin of the group anybody's."""
    from . import storage
    from .routes_groups import role
    uid = u.id if uid == "me" else uid
    if uid != u.id:
        c = _choir_chat(db, cid, u)
        if not (c.group and role(c, u.id) in ("owner", "admin")): raise HTTPException(403, "Only the person themselves can take this back")
    row = db.get(M.KV, (CHOIR, f"{cid}:{uid}"))
    if row is None: return {"ok": True}
    names = choir_drop(db, row); db.commit()
    if names: storage.erase(names, db); db.commit()
    _choir_told(db.get(M.Conv, cid)); return {"ok": True}


# ---- a report about one clip (Speak Up): by the id of the clip, so a new recording is a new thing
def _clip_row(db: Session, mid: str) -> M.KV | None:
    mf = db.get(M.MediaFile, mid or ""); return db.scalar(select(M.KV).where(M.KV.ns == CHOIR, M.KV.key.endswith(f":{mf.owner_id}", autoescape=True), M.KV.value["url"].as_string().startswith(f"/media/{mf.id}.", autoescape=True)).limit(1)) if mf else None


def _clip_info(db: Session, mid: str) -> dict | None:
    r = _clip_row(db, mid); return {"label": "A voice recording in the choir of a chat", "userId": r.key.rpartition(":")[2]} if r else None


def _clip_seen(db: Session, u: M.User, mid: str) -> bool:
    r = _clip_row(db, mid); c = db.get(M.Conv, r.key.rpartition(":")[0]) if r else None
    return c is not None and u.id in (c.members or []) and r.key.rpartition(":")[2] != u.id


def _clip_off(db: Session, mid: str) -> str | None:
    from .session_end import after_commit
    if (r := _clip_row(db, mid)) is None: return None
    cid, _s, uid = r.key.rpartition(":"); after_commit(db, _choir_gone, choir_drop(db, r), cid); return f"removed the voice of {uid}"


def _tell_speakup() -> None:
    from .routes_speakup import register_target
    register_target("choir", others_only=True, keep=True, info=_clip_info, visible=_clip_seen, remove=_clip_off)


_tell_speakup()


def choir_sweep(db: Session, step: int = 500) -> None:
    """Hourly, every row: voices of people who left the chat, of chats that are gone or encrypted now, and of files that were removed."""
    from .routes_uploads import media_for
    for ns in (CHOIR, HIDE):
        last, shut = "", {}
        while rows := db.scalars(select(M.KV).where(M.KV.ns == ns, M.KV.key > last).order_by(M.KV.key).limit(step)).all():
            last, names = rows[-1].key, {}
            for r in rows:
                cid, _s, uid = r.key.rpartition(":"); c = db.get(M.Conv, cid); left = not c or uid not in (c.members or [])
                if ns == HIDE:
                    if left: db.delete(r)
                    continue
                if not left:
                    if cid not in shut: shut[cid] = _choir_shut(db, c)
                    mf = media_for(db, (r.value or {}).get("url"))
                if left or shut[cid] or not mf or mf.scan_status == "blocked": names.setdefault(cid, []).extend(choir_drop(db, r))
            db.commit()
            for cid, some in names.items(): _choir_gone(some, cid)
