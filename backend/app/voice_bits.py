"""Owner lists (GAPS_BY_AREA, AI row L1272, L1166): short voice clips beside what people already have. Both OFF; nothing here is AI and nothing leaves our servers.
  features.voiceIntro    PUT/DELETE /me/voice-intro {mediaUrl}   GET /users/{uid}/voice-intro   a voice introduction on the profile (30 s at most)
  features.voiceCaption  PUT/DELETE /posts/{pid}/voice-caption {mediaUrl}   GET /posts/{pid}/voice-caption   a voice note on one's own photo post (60 s at most)
A clip is one's own upload, an audio file that passed the scan. Who may hear it: whoever may see the profile or the post (blocks either way, leaving,
suspended and private accounts as everywhere). Kept as kv (voice_intro/<uid>, voice_caption/<pid>): no new table; erase_extra.BY_OWNER takes both rows with the person."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_put
from .security import current_user

BASE["features"].setdefault("voiceIntro", False); BASE["features"].setdefault("voiceCaption", False); BASE["features"].setdefault("talkCard", False)      # talkCard: the app part only (speech.py does the words)
META["voiceIntro"] = ("glow", "vibeloop4", "normal", []); META["voiceCaption"] = ("glow", "vibeloop4", "normal", []); META["talkCard"] = ("hush", "vibeloop4", "normal", [])
BASE["features"].setdefault("talkCardStyles", False); META["talkCardStyles"] = ("glow", "vibeloop8", "normal", ["talkCard"])   # 21 Dec: ready card looks after Talk Card (app only)
router = APIRouter()
INTRO_SEC, CAPTION_SEC = 30, 60


class ClipIn(BaseModel): mediaUrl: str = Field(min_length=3, max_length=300)


def _on(db: Session, u: M.User, flag: str):
    from .realtime import feature
    if not feature(db, u, flag): raise HTTPException(404, "Not available")


def _clip(db: Session, u: M.User, url: str, most: int) -> dict:
    mid = url.split("/")[-1].split("?")[0].split(".")[0]
    f = db.get(M.MediaFile, mid) if mid.isalnum() else None
    if not f or f.owner_id != u.id or not (f.kind == "audio" or (f.mime or "").startswith("audio/")): raise HTTPException(400, "Use a voice clip you recorded or uploaded")
    if f.scan_status != "clean": raise HTTPException(409, "That clip is still being checked. Try again in a moment")
    if f.duration_sec and f.duration_sec > most + 0.5: raise HTTPException(400, f"Keep it under {most} seconds")
    return {"url": url, "sec": round(f.duration_sec or 0, 1), "media": f.id, "at": M.now_ms()}


def _seen(db: Session, me: M.User, other: str) -> bool:
    from .leaving import gone_for
    from .v2common import blocked_between
    o = db.get(M.User, other)
    return o is not None and (o.id == me.id or (not gone_for(me, o) and not blocked_between(db, me.id, o.id)))


@router.put("/me/voice-intro")
def put_intro(b: ClipIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "voiceIntro"); v = _clip(db, u, b.mediaUrl, INTRO_SEC); kv_put(db, "voice_intro", u.id, {**v, "owner": u.id}); _uses(db, "voice_intro", u.id, u.id, v["media"]); db.commit(); return {"url": v["url"], "sec": v["sec"]}


@router.delete("/me/voice-intro")
def drop_intro(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(M.KV, ("voice_intro", u.id))      # taking it off always works, also with the switch off
    if r: db.delete(r)
    _uses(db, "voice_intro", u.id, u.id, None); db.commit()
    return {"ok": True}


def intro_ok(db: Session, me: M.User, other: str) -> bool:
    """The ONE rule for the intro, for its JSON and its file (media_scope.may_view): seen, and a private profile only by followers."""
    if not _seen(db, me, other): return False
    from .private_account import is_private
    o = db.get(M.User, other)
    return o.id == me.id or not is_private(o) or db.get(M.Edge, (me.id, "follow", o.id)) is not None


def _uses(db: Session, place: str, ref: str, owner: str, mid: str | None):
    """The clip's file opens to listeners only through a MediaUse (media_scope.may_view asks the place's rule)."""
    from . import media_scope as S
    S.recompute(db, S._set_uses(db, place, ref, owner, {mid} if mid else set(), S.AUDIENCE))


@router.get("/users/{uid}/voice-intro")
def get_intro(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "voiceIntro")
    r = db.get(M.KV, ("voice_intro", uid[:40]))
    if not r or not intro_ok(db, u, uid[:40]): raise HTTPException(404, "No voice intro")
    return {"url": r.value["url"], "sec": r.value.get("sec")}


def _collab_ok(db: Session, p: M.Post, uid: str) -> bool:
    """L1258 Voice Collab: the post's accepted collaborator (routes_collab: KV collab/<post> partner, status accepted) may narrate it too."""
    r = db.get(M.KV, ("collab", p.id)); v = (r.value or {}) if r else {}
    return v.get("partner") == uid and v.get("status") == "accepted"


def _my_photo_post(db: Session, u: M.User, pid: str) -> M.Post:
    p = db.get(M.Post, pid[:40])
    if not p or p.hidden or (p.author_id != u.id and not _collab_ok(db, p, u.id)): raise HTTPException(404, "Post not found")
    if not (p.media_url or p.media) or (p.media_kind or "image") != "image": raise HTTPException(400, "A voice note goes on a photo post")
    return p


def caption_sec(db: Session, u: M.User) -> int:
    """L1166: the admin's voice caption length (limits.voiceCaptionMaxSec, 5-120; CAPTION_SEC when unset)."""
    from .user_app import setting
    v = setting(db, "limits.voiceCaptionMaxSec", u)
    return max(5, min(120, int(v))) if v is not None else CAPTION_SEC


@router.put("/posts/{pid}/voice-caption")
def put_caption(pid: str, b: ClipIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "voiceCaption"); p = _my_photo_post(db, u, pid); v = _clip(db, u, b.mediaUrl, caption_sec(db, u))
    had = db.get(M.KV, ("voice_caption", p.id))
    if had and p.author_id != u.id and (had.value or {}).get("by") != u.id:      # a collaborator never replaces somebody else's voice (vibeloop2)
        raise HTTPException(409, "The post already has a voice note; ask its author to take it off")
    kv_put(db, "voice_caption", p.id, {**v, "by": u.id}); _uses(db, "voice_caption", p.id, u.id, v["media"]); db.commit(); return {"url": v["url"], "sec": v["sec"]}


@router.delete("/posts/{pid}/voice-caption")
def drop_caption(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(M.KV, ("voice_caption", pid[:40]))
    p = db.get(M.Post, pid[:40])
    if r and ((r.value or {}).get("by") == u.id or (p is not None and p.author_id == u.id)):      # the narrator, or the post's author (their post)
        db.delete(r); _uses(db, "voice_caption", pid[:40], (r.value or {}).get("by") or u.id, None); db.commit()
    return {"ok": True}


@router.get("/posts/{pid}/voice-caption")
def get_caption(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "voiceCaption")
    from .routes_feed import viewable_post
    p = viewable_post(db, pid[:40], u)      # hidden, audience and blocks: as for the post itself
    r = db.get(M.KV, ("voice_caption", p.id))
    if not r: raise HTTPException(404, "No voice note")
    from .routes_media import signed_attachment      # L1166: an expiring signed link, as for a chat voice note, so the player opens it without the bearer header
    return {"url": signed_attachment({"url": r.value["url"]})["url"], "sec": r.value.get("sec")}
