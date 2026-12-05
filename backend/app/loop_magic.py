"""Loop Magic (gap L948): your own video Drop loops without a jump: its first moment is cross-faded onto its end.
features.loopMagic, OFF by default; needs features.videoRender.
  PUT    /posts/{pid}/loop-magic {fade}   0.2–1.0 s of cross-fade (the video gets that much shorter)
  DELETE /posts/{pid}/loop-magic          back as it was (always allowed, also with the switch OFF)
Stored in the Drop's edit (edit.loopMagic), sharing edit.fxBase with green screen and Slow Magic (video_fx)."""
import os, secrets, subprocess
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .feature_registry import META
from .db import get_db
from . import models as M
from .security import current_user

BASE["features"].setdefault("loopMagic", False)
META["loopMagic"] = ("glow", "vibeloop6", "normal", ["videoRender"])
router = APIRouter()


class LoopIn(BaseModel): fade: float = Field(default=0.5, ge=0.2, le=1.0)


def _mine(db: Session, pid: str, u: M.User) -> M.Post:
    p = db.get(M.Post, pid[:40])
    if not p or p.hidden or p.author_id != u.id or p.media_kind != "video": raise HTTPException(404, "Video not found")
    return p


@router.put("/posts/{pid}/loop-magic")
def set_loop(pid: str, b: LoopIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "loopMagic"): raise HTTPException(404, "Not available")
    p = _mine(db, pid, u)
    if (p.edit or {}).get("captions"): raise HTTPException(400, "Loop Magic is for videos without captions: their times would move. Remove the captions first")   # the loop starts f s in
    from .video_fx import set_effect
    if not set_effect(db, p, u, "loopMagic", {"fade": b.fade}): raise HTTPException(503, "Video rendering is turned off")
    db.commit(); return {"loopMagic": p.edit["loopMagic"], "render": "queued"}


@router.delete("/posts/{pid}/loop-magic")
def clear_loop(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = _mine(db, pid, u)
    if "loopMagic" not in (p.edit or {}): return {"removed": False}
    from .video_fx import drop_effect
    shown = drop_effect(db, p, u, "loopMagic"); db.commit(); return {"removed": True, "pending": not shown}


def _duration(path: str) -> float:
    from .render import FFPROBE
    try: return float(subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True, timeout=20).stdout.strip())
    except Exception: return 0.0


def apply(db: Session, p: M.Post, video: str, go) -> bool:
    """Render worker, last of the effects. A clip under 1.2 s, or a failure, keeps the video as it is."""
    s = (p.edit or {}).get("loopMagic")
    if not isinstance(s, dict): return False
    from .realtime import feature
    author = db.get(M.User, p.author_id)
    if not author or not feature(db, author, "loopMagic"): return False
    from . import render
    d = _duration(video)
    if d < 1.2: return False
    out = video[:-4] + f"-lp{secrets.token_hex(3)}.mp4"
    try:
        go(render.build_loop_cmd(video, out, d, float(s.get("fade") or 0.5), render.has_audio(video))); os.replace(out, video); return True
    except Exception as e:
        import logging; logging.getLogger(__name__).warning("loop magic skipped for %s: %s", p.id, e); return False
    finally:
        if os.path.exists(out): os.remove(out)
