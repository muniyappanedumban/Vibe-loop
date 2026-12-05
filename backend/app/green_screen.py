"""Green screen (owner 5 Dec 2026: "give admin control on and off"). features.greenScreen, OFF by default.

The author of a video Drop who filmed in front of a plain green or blue background picks one of their OWN pictures; the
render worker swaps that colour for the picture (ffmpeg chromakey, no new package, nothing runs on the phone).
  PUT    /posts/{pid}/green-screen {background: /media/<own image>, key: green|blue, strength: 1..10}
  DELETE /posts/{pid}/green-screen     back to the video as filmed (always allowed, also with the switch OFF)
Stored in the Drop's own edit JSON (edit.greenScreen), so it goes with the Drop and with its author's account.
It needs features.videoRender too (the worker that renders). OFF: nothing new can be set, and a render skips it."""
import os, secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .feature_registry import META
from .db import get_db
from . import models as M
from .security import current_user

BASE["features"].setdefault("greenScreen", False)
META["greenScreen"] = ("glow", "vibeloop6", "normal", ["videoRender"])
router = APIRouter()


class GreenIn(BaseModel):
    background: str = Field(max_length=120, pattern=r"^/media/[\w.-]+$")
    key: Literal["green", "blue"] = "green"
    strength: int = Field(default=4, ge=1, le=10)


def _mine(db: Session, pid: str, u: M.User) -> M.Post:
    p = db.get(M.Post, pid[:40])
    if not p or p.hidden or p.author_id != u.id or p.media_kind != "video": raise HTTPException(404, "Video not found")
    return p


@router.put("/posts/{pid}/green-screen")
def set_green(pid: str, b: GreenIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "greenScreen"): raise HTTPException(404, "Not available")
    p = _mine(db, pid, u)
    mf = db.get(M.MediaFile, b.background.split("/")[-1].split(".")[0])
    if not mf or mf.owner_id != u.id or mf.kind != "image": raise HTTPException(400, "Pick one of your own pictures")
    if mf.scan_status != "clean": raise HTTPException(409, "That picture is still being checked. Try again in a minute")   # it goes public inside the video
    from . import render
    base = (p.edit or {}).get("gsBase") or p.media_url      # the video before its first swap (trim and speed already in it): never a swap of a swap
    p.edit = {**(p.edit or {}), "gsBase": base, "greenScreen": {"bg": b.background, "key": b.key, "strength": b.strength}}
    if not render.enqueue(db, p, u, src=base): raise HTTPException(503, "Video rendering is turned off")
    db.commit(); return {"greenScreen": p.edit["greenScreen"], "render": "queued"}


@router.delete("/posts/{pid}/green-screen")
def clear_green(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = _mine(db, pid, u)
    if "greenScreen" not in (p.edit or {}): return {"removed": False}
    from . import render
    base = (p.edit or {}).get("gsBase")
    p.edit = {k: v for k, v in (p.edit or {}).items() if k not in ("greenScreen", "gsBase")}
    if base and base != p.media_url:      # the video as it was before the swap; the render worker may be OFF now, then the stored file stays as it is
        if not render.enqueue(db, p, u, src=base):
            p.media_url = base; p.media = [{**m, "url": base} if i == 0 else m for i, m in enumerate(p.media or [{"url": base, "kind": "video"}])]
    db.commit(); return {"removed": True}


def apply(db: Session, p: M.Post, video: str, go, path_of, release) -> bool:
    """Called by the render worker on its output file, BEFORE timeline_render: the timeline's captions and music go on top of the new background. False (and the file unchanged) unless the switch is on for the author,
    the Drop asks for it and the picture is still the author's and allowed to be shown."""
    g = (p.edit or {}).get("greenScreen")
    if not isinstance(g, dict): return False
    from .realtime import feature
    author = db.get(M.User, p.author_id)
    if not author or not feature(db, author, "greenScreen"): return False
    from .media_publish import may_publish
    mf = db.get(M.MediaFile, str(g.get("bg", "")).split("/")[-1].split(".")[0])
    if not mf or mf.owner_id != author.id or mf.scan_status != "clean" or may_publish(db, mf, author.id): return False
    bg = path_of(g["bg"])
    if not bg: return False
    from . import render
    out = video[:-4] + f"-gs{secrets.token_hex(3)}.mp4"
    try:
        go(render.build_greenscreen_cmd(video, bg, out, g.get("key", "green"), int(g.get("strength") or 4), render.has_audio(video)))
        os.replace(out, video); return True
    except Exception as e:      # a broken picture must not lose the trim and speed: the video renders without the swap, and its author is told
        import logging; logging.getLogger(__name__).warning("green screen skipped for %s: %s", p.id, e)
        db.add(M.Notice(user_id=author.id, kind="system", title="Your green screen background couldn't be used", body="The video was made without it. Try another picture.", route="PostDetail", params={"id": p.id}))
        return False
    finally:
        release(bg)
        if os.path.exists(out): os.remove(out)
