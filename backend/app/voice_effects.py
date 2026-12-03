"""Voice changer for a video's own sound (A/M26; plain FFmpeg, no model; features.voiceEffects, OFF: the choice is refused). Post.edit.voice = deep | high | robot | echo.
Made once, when the video is rendered; the length stays the same. It is fun, not a disguise: a changed pitch can be turned back, and the app must say so. Never a copy of somebody's voice.
Nobody else hears the original (vibeloop5): the post waits like a scheduled one (publish_at = HOLD) until it is rendered, its own file is never made public, and only the rendered one is shown. If the render
fails it keeps waiting; the author is told and may publish it without the effect (POST /posts/{id}/voice-off)."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .routes_archive import ARCHIVED
from .security import audit, current_user

router = APIRouter(tags=["posts"])
HOLD = ARCHIVED - 1000      # never reached, and not an archived post

BASE["features"].setdefault("voiceEffects", False); META["voiceEffects"] = ("glow", "vibeloop2", "normal", ["videoRender"])

def _pitch(f: float) -> str: return f"aresample=48000,asetrate={round(48000 * f)},aresample=48000,atempo={1 / f:.6f}"
EFFECTS = {"deep": _pitch(0.8), "high": _pitch(1.35), "echo": "aecho=0.8:0.88:60:0.4", "robot": "afftfilt=real='hypot(re,im)*sin(0)':imag='hypot(re,im)*cos(0)':win_size=512:overlap=0.75"}

def on(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return bool(u) and feature(db, u, "voiceEffects") is True

def filters(edit: dict) -> list[str]: return [EFFECTS[v]] if isinstance(v := edit.get("voice"), str) and v in EFFECTS else []


def _chosen(edit) -> str | None: return v if isinstance(edit, dict) and (v := edit.get("voice")) in EFFECTS else None

def waiting(p: M.Post) -> bool: return p.publish_at == HOLD and _chosen(p.edit) is not None

def not_waiting(p: M.Post):
    if waiting(p): raise HTTPException(409, "This video is still waiting for its voice effect")

def check(db: Session, u: M.User, b) -> bool:
    """A new post: True = it has a voice effect and must wait. Refused when the effect couldn't be made; it is never dropped silently."""
    if not b.edit or b.edit.voice == "off": return False
    from . import render as R
    if not on(db, u) or not R.enabled(db, u) or not R.FFMPEG: raise HTTPException(403, "Voice effects aren't available right now")
    urls = [m.url for m in b.media] if b.media else [b.mediaUrl] if b.mediaUrl else []
    mf = db.get(M.MediaFile, urls[0].split("/")[-1].split(".")[0]) if len(urls) == 1 else None
    if not mf or mf.kind != "video": raise HTTPException(400, "A voice effect needs a post with one video")
    if mf.public or mf.owner_id != u.id: raise HTTPException(400, "Upload the video again to change the voice: others can already open this one")
    if b.collab: raise HTTPException(400, "A video with a voice effect can't have a collaborator")      # they would be asked before it is ready
    return True

def release(p: M.Post, wish: int | None):
    """Ready: out at the time the author picked, or with the next round of scheduled posts (seconds)."""
    p.publish_at = p.at = max(int(wish or 0), M.now_ms())

def tell(db: Session, p: M.Post):
    db.add(M.Notice(user_id=p.author_id, kind="post", title="Your video's voice effect didn't work", body="Nobody else has seen the video. You can publish it without the effect, or delete it.", route="PostDetail", params={"id": p.id}))


@router.post("/posts/{pid}/voice-off")
def voice_off(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Publish with the original sound, after the effect failed. Works while the switch is OFF: nothing is trapped."""
    from . import render as R
    from .routes_trust import assert_not_restricted
    from .v2common import publishing_open
    publishing_open(db); assert_not_restricted(u)
    job = db.scalar(select(M.KV).where(M.KV.ns == R.NS, M.KV.key == pid[:40]).with_for_update(skip_locked=True).execution_options(populate_existing=True))      # a worker that takes it just now keeps it locked: never wait for it
    p = db.get(M.Post, pid[:40], populate_existing=True)
    if not p or p.author_id != u.id or p.hidden or not waiting(p): raise HTTPException(404, "Post not found")
    if not job or job.value.get("status") in ("queued", "running"): raise HTTPException(409, "The voice effect is still being made")
    e = dict(p.edit); wish = e.pop("goLive", None); e.pop("voice"); p.edit = e; release(p, wish); R.enqueue(db, p, u)
    audit(db, u.handle, "post.voice_off", p.id); db.commit()
    from .serial import post_json
    return post_json(db, p, u)
