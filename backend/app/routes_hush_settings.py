"""Hush Control Room: per-user Hush (chat) settings that /me/profile doesn't cover, plus blocked list, archive, export, storage.

Stored in User.settings["hush"] (partial-merge); quiet hours live in User.settings["quietHours"] because push.in_quiet_hours reads them there.
"""
import copy
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .config_resolver import BASE as _BASE
from .feature_registry import META as _META
_BASE["features"].setdefault("photoExcept", False); _META["photoExcept"] = ("hush", "vibeloop2", "normal", [])   # R163: hide the chat photo from chosen people (OFF)
from .security import current_user, audit
from .v2common import user_json

router = APIRouter()
Who = Literal["everyone", "friends", "nobody"]
FADES = (None, 3600, 86400, 604800)
BUBBLES = ("aqua", "ink", "sunset", "night", "lime", "grape")
HUSH_DEFAULTS = {
    "typingVisible": True, "privateReactions": False, "allowUrgent": "nobody", "photoVisibility": "everyone", "photoHideFrom": [], "whoCanCall": "friends", "whoCanAdd": "everyone", "silenceUnknown": False, "callDataSaver": False, "callChat": True, "callEmoji": True, "callSayName": False, "callEffects": True, "callSummaryShare": True, "hideCallAddress": False, "callParts": {},
    "notif": {"messages": True, "groups": True, "calls": True, "moods": True, "previews": True, "senders": True},
    "defaultFadeSec": None, "bubbleTheme": "aqua", "fontSize": "m", "enterToSend": False,
    "autoDownload": {"wifi": True, "cellular": False}, "chatLock": False, "blinkUnseen": False,
    "marks": None,   # owner 15 Dec: message-status style (msgMarks); None = the admin's first allowed style
    "doubleTap": True, "pullReply": True,   # chat_gestures.py: used only while the admin has the switch on
    "mood": {"post": True, "audience": "friends", "hours": 0, "glow": False, "city": False, "seen": True, "react": "everyone", "reply": "everyone"},   # moods.py; hours 0 = as long as allowed
}
QUIET_DEFAULT = {"on": False, "from": 22, "to": 7, "tzOffsetMin": 330}

def hush_of(u: M.User) -> dict:
    s = (u.settings or {}).get("hush") or {}
    out = copy.deepcopy(HUSH_DEFAULTS)
    for k, v in s.items():
        if k in out: out[k] = {**out[k], **v} if isinstance(out[k], dict) and isinstance(v, dict) else v
    return out

def storage_of(db: Session, u: M.User) -> dict:
    from .wm_copy import own_files
    n, b = db.execute(select(func.count(), func.coalesce(func.sum(M.MediaFile.size), 0)).where(M.MediaFile.owner_id == u.id, own_files())).one()
    return {"uploads": int(n), "bytes": int(b)}

TYPES = (("photos", ("image",)), ("videos", ("video",)), ("voice", ("audio",)), ("files", ("file",)))
def by_type(rows) -> list[dict]:
    """R72 storage bar: (kind, files, bytes) rows -> photos, videos, voice, files, other, in that order, empty ones included."""
    got = {k: (int(n or 0), int(b or 0)) for k, n, b in rows}; out = []
    for name, kinds in TYPES:
        mine = [got.pop(k) for k in kinds if k in got]
        out.append({"type": name, "files": sum(n for n, _ in mine), "bytes": sum(b for _, b in mine)})
    out.append({"type": "other", "files": sum(n for n, _ in got.values()), "bytes": sum(b for _, b in got.values())}); return out

def storage_types(db: Session, u: M.User) -> list[dict]:
    """One grouped query on the owner's files (media_files.owner_id is indexed): never a scan of everyone's files."""
    from .wm_copy import own_files
    return by_type(db.execute(select(M.MediaFile.kind, func.count(), func.coalesce(func.sum(M.MediaFile.size), 0)).where(M.MediaFile.owner_id == u.id, own_files()).group_by(M.MediaFile.kind)).all())

def payload(db: Session, u: M.User) -> dict:
    return {"settings": hush_of(u), "quietHours": {**QUIET_DEFAULT, **((u.settings or {}).get("quietHours") or {})},
            "storage": storage_of(db, u), "archived": len(archived_convs(db, u)), "blocked": len(blocked_users(db, u))}

class NotifIn(BaseModel):
    messages: bool | None = None; groups: bool | None = None; calls: bool | None = None; moods: bool | None = None; previews: bool | None = None
    senders: bool | None = None  # curated #035: off = lock-screen banners hide who wrote and which chat
class AutoDlIn(BaseModel): wifi: bool | None = None; cellular: bool | None = None
class QuietIn(BaseModel):
    on: bool | None = None; from_: int | None = Field(default=None, alias="from", ge=0, le=23); to: int | None = Field(default=None, ge=0, le=23)
    tzOffsetMin: int | None = Field(default=None, ge=-720, le=840)
    weekend: "WeekendIn | None" = None  # curated #039: Saturday/Sunday nights can differ
    days: dict[Literal["0", "1", "2", "3", "4", "5", "6"], "NightIn | None"] | None = None  # audit E/039: one night's own times (0 = Monday); null = as usual again
    model_config = {"populate_by_name": True}
class WeekendIn(BaseModel):
    on: bool = False; from_: int = Field(default=23, alias="from", ge=0, le=23); to: int = Field(default=9, ge=0, le=23)
    model_config = {"populate_by_name": True}
class NightIn(BaseModel):
    off: bool = False; from_: int = Field(default=22, alias="from", ge=0, le=23); to: int = Field(default=7, ge=0, le=23)
    model_config = {"populate_by_name": True}
QuietIn.model_rebuild()
class MoodIn(BaseModel):
    post: bool | None = None; audience: Literal["friends", "close", "public", "selected"] | None = None; hours: int | None = Field(default=None, ge=0, le=72)
    glow: bool | None = None; city: bool | None = None; seen: bool | None = None; react: Who | None = None; reply: Who | None = None
class CallPartsIn(BaseModel):      # call_parts.PARTS: a part of calls this person turned off for themselves
    callRinging: bool | None = None; callQuickReply: bool | None = None; callWaiting: bool | None = None; callMini: bool | None = None; callAddPeople: bool | None = None; callNoAnswer: bool | None = None
class HushPatch(BaseModel):
    callParts: CallPartsIn | None = None
    mood: MoodIn | None = None
    typingVisible: bool | None = None; privateReactions: bool | None = None; allowUrgent: Literal["nobody", "friends"] | None = None; photoVisibility: Who | None = None; photoHideFrom: list[str] | None = Field(default=None, max_length=500); whoCanCall: Who | None = None; whoCanAdd: Literal["everyone", "friends", "ask", "nobody"] | None = None; silenceUnknown: bool | None = None; callDataSaver: bool | None = None; callChat: bool | None = None; callEmoji: bool | None = None; callSayName: bool | None = None; callEffects: bool | None = None; callSummaryShare: bool | None = None; hideCallAddress: bool | None = None
    notif: NotifIn | None = None; defaultFadeSec: int | None = None; bubbleTheme: str | None = None
    fontSize: Literal["s", "m", "l", "xl"] | None = None; enterToSend: bool | None = None; autoDownload: AutoDlIn | None = None
    chatLock: bool | None = None; blinkUnseen: bool | None = None; quietHours: QuietIn | None = None
    doubleTap: bool | None = None; pullReply: bool | None = None
    marks: Literal["ticks", "rings", "face", "words", "loop"] | None = None
    blockScreenshots: bool | None = None   # R44 item 3: only while the admin offers it (screen_protect)

@router.get("/me/hush-settings")
def get_hush(u: M.User = Depends(current_user), db: Session = Depends(get_db)): return payload(db, u)

@router.patch("/me/hush-settings")
def patch_hush(b: HushPatch, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    d = b.model_dump(exclude_unset=True, by_alias=True)
    if "defaultFadeSec" in d and d["defaultFadeSec"] not in FADES: raise HTTPException(400, "defaultFadeSec must be null, 3600, 86400 or 604800")
    if d.get("bubbleTheme") is not None and d["bubbleTheme"] not in BUBBLES:
        from .photo_colours import pair_ok
        if not pair_ok(db, u, d["bubbleTheme"], "bubbles"): raise HTTPException(400, "Unknown bubble theme")      # a pair from one's own photo (photoColours, OFF)
    if d.get("photoHideFrom"):      # R163 (features.photoExcept, OFF); emptying the list always works
        from .realtime import feature
        if not feature(db, u, "photoExcept"): raise HTTPException(403, "Not enabled")
        ids = list(dict.fromkeys(i for i in d["photoHideFrom"] if isinstance(i, str) and 0 < len(i) <= 40 and i != u.id and i != "*"))
        known = set(db.scalars(select(M.User.id).where(M.User.id.in_(ids)))) if ids else set()
        d["photoHideFrom"] = [i for i in ids if i in known]
    if d.get("whoCanAdd") not in (None, "everyone"):      # going back to everyone always works
        from .realtime import feature
        if not feature(db, u, "groupAddChoice"): raise HTTPException(403, "Not enabled")
    if d.get("blockScreenshots"):
        from .screen_protect import offered
        if not offered(db, u, "hush"): raise HTTPException(403, "Screenshot protection isn't offered right now")
    if b.mood and (b.mood.glow or b.mood.city):      # turning them off always works
        from .realtime import feature
        if b.mood.glow and not feature(db, u, "moodGlow") or b.mood.city and not feature(db, u, "moodCity"): raise HTTPException(403, "Not enabled")
    nights = b.quietHours.days if b.quietHours else None
    if nights and any(nights.values()):      # taking one's own times back always works
        from .realtime import feature
        if not feature(db, u, "quietDays"): raise HTTPException(403, "Not enabled")
    from .private_account import fresh_settings; fresh_settings(db, u)
    s = dict(u.settings or {})
    if "quietHours" in d:
        q = {k: v for k, v in (d.pop("quietHours") or {}).items() if v is not None}
        if isinstance(q.get("weekend"), dict): q["weekend"] = {"on": bool(q["weekend"].get("on")), "from": q["weekend"].get("from_", q["weekend"].get("from", 23)), "to": q["weekend"].get("to", 9)}
        if nights is not None:
            was = (s.get("quietHours") or {}).get("days"); now = dict(was) if isinstance(was, dict) else {}
            for k, v in nights.items():
                if v is None: now.pop(k, None)
                else: now[k] = {"off": True} if v.off else {"from": v.from_, "to": v.to}
            q["days"] = now
        s["quietHours"] = {**QUIET_DEFAULT, **(s.get("quietHours") or {}), **q}
    cur = dict(s.get("hush") or {})
    for k, v in d.items():
        if isinstance(v, dict): cur[k] = {**(cur.get(k) or {}), **{a: x for a, x in v.items() if x is not None}}
        elif v is not None or k == "defaultFadeSec": cur[k] = v
    from .settings_registry import check_write
    check_write(db, u, {f"settings.hush.{k}": cur.get(k) for k in d})      # VibeControl: only what really changes
    s["hush"] = cur; u.settings = s
    audit(db, u.handle, "hush.settings", ",".join(sorted(b.model_dump(exclude_unset=True)))); db.commit()
    return payload(db, u)

# ---------- blocked ----------
def blocked_users(db: Session, u: M.User) -> list[M.User]:
    ids = db.scalars(select(M.Edge.target).where(M.Edge.user_id == u.id, M.Edge.kind == "block")).all()
    return db.scalars(select(M.User).where(M.User.id.in_(ids))).all() if ids else []

@router.get("/me/blocked")
def list_blocked(u: M.User = Depends(current_user), db: Session = Depends(get_db)): return [user_json(x) for x in blocked_users(db, u)]

# ---------- archive ----------
def archived_convs(db: Session, u: M.User) -> list[M.Conv]:
    from .routes_chat import my_convs, my_state
    return [c for c in my_convs(db, u) if my_state(c, u.id).get("archived")]

@router.get("/me/hush-archive")
def list_archive(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_chat import conv_json
    return [conv_json(db, c, u) for c in archived_convs(db, u)]

class ArchiveIn(BaseModel): archived: bool
@router.post("/conv/{cid}/archive")
def set_archive(cid: str, b: ArchiveIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_chat import get_conv, set_state
    c = get_conv(db, cid, u); set_state(c, u.id, archived=b.archived); db.commit(); return {"id": c.id, "archived": b.archived}

# ---------- export ----------
@router.get("/me/hush-export")
def export_all(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import private_chats as PCx
    from .routes_chat import my_convs
    if PCx.active(db, u) and any(PCx.shut(db, u, c) for c in my_convs(db, u)): raise HTTPException(423, "Unlock your private chats first")
    now = M.now_ms(); out = collect_chats(u, db)
    audit(db, u.handle, "hush.export", str(len(out))); db.commit()
    return {"exportedAt": now, "handle": u.handle, "conversations": out}

def collect_chats(u: M.User, db: Session, own_only: bool = False) -> list:
    """own_only (staff): other people's words, names and a chat title made of a name are left out."""
    from .chat_story_extras import since
    from .routes_chat import my_convs, visible
    now = M.now_ms(); out = []
    for c in my_convs(db, u):
        msgs = db.scalars(select(M.ChatMsg).where(M.ChatMsg.conv_id == c.id, M.ChatMsg.at >= since(db, c, u.id)).order_by(M.ChatMsg.at).limit(5000)).all()
        if own_only:
            out.append({"id": c.id, "group": c.group, **({"title": c.title} if c.group else {}),
                        "messages": [{"at": m.at, "from": "me" if m.sender == u.id else "other", "kind": m.kind,
                                      "text": "[message from another person]" if m.sender != u.id else "[encrypted]" if getattr(m, "enc", None) else m.text}
                                     for m in msgs if not m.deleted and m.kind not in ("viewonce", "snap") and visible(m, u, now)]})
            continue
        names = {x.id: x.handle for x in (db.get(M.User, i) for i in c.members) if x}
        out.append({"id": c.id, "title": c.title, "group": c.group, "members": list(names.values()),
                    "messages": [{"at": m.at, "from": names.get(m.sender, m.sender), "kind": m.kind,
                                  "text": "[encrypted]" if getattr(m, "enc", None) else ("" if m.deleted else m.text)}
                                 for m in msgs if not m.deleted and m.kind not in ("viewonce", "snap") and visible(m, u, now)]})
    return out

# ---------- push test (to my own devices) ----------
@router.post("/me/push-test")
def push_test(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    from . import push
    if not feature(db, u, "push"): raise HTTPException(403, "Not enabled")
    n = db.scalar(select(func.count()).select_from(M.PushToken).where(M.PushToken.user_id == u.id)) or 0
    if n: push.queue(u.id, "test", "Test notification", "Notifications work on this phone ✨", force=True)
    return {"devices": int(n), "sent": bool(n)}


@router.get("/me/storage")
def storage_breakdown(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Curated #078: which chats hold the files you sent, and your biggest ones (newest 2000 file messages scanned).
    Removing is done in the chat (delete for me / unsend within its window) — this screen only shows where space goes."""
    from .routes_chat import my_convs
    convs = {c.id: c for c in my_convs(db, u)}
    rows = db.scalars(select(M.ChatMsg).where(M.ChatMsg.sender == u.id, M.ChatMsg.deleted == False, M.ChatMsg.attachment.is_not(None),  # noqa: E712
                                              M.ChatMsg.conv_id.in_(list(convs) or [""])).order_by(M.ChatMsg.at.desc()).limit(2000)).all()
    per: dict[str, dict] = {}; files = []
    for m in rows:
        a = m.attachment or {}; size = int(a.get("size") or 0)
        x = per.setdefault(m.conv_id, {"convId": m.conv_id, "title": convs[m.conv_id].title or "Chat", "files": 0, "bytes": 0}); x["files"] += 1; x["bytes"] += size
        files.append({"messageId": m.id, "convId": m.conv_id, "name": a.get("name") or a.get("kind") or "file", "kind": a.get("kind"), "bytes": size, "at": m.at})
    return {"total": storage_of(db, u), "byType": storage_types(db, u), "byChat": sorted(per.values(), key=lambda r: -r["bytes"])[:50],
            "largest": sorted(files, key=lambda f: -f["bytes"])[:20]}
