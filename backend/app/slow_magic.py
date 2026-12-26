"""Slow Magic (gap L1107) and speed ramps (L1108): one part of your own video Drop slower (0.5x, 0.25x) or faster (1.5x, 2x),
optionally eased in and out (ramp), the rest as filmed.
features.slowMagic, OFF by default; it needs features.videoRender (the worker that renders).
  PUT    /posts/{pid}/slow-magic {start, end, factor}   seconds on the Drop as it plays now (after trim and speed); at most 10 s slowed
  DELETE /posts/{pid}/slow-magic                       back as it was (always allowed, also with the switch OFF)
Stored in the Drop's own edit JSON (edit.slowMagic), so it goes with the Drop. Shares edit.fxBase with green screen (video_fx)."""
import os, secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .feature_registry import META
from .db import get_db
from . import models as M
from .security import current_user

BASE["features"].setdefault("slowMagic", False)
META["slowMagic"] = ("glow", "vibeloop6", "normal", ["videoRender"])
router = APIRouter()
MAX_SLOW = 10.0


class Curve(BaseModel):
    slow: int = Field(ge=5, le=100); fast: int = Field(ge=100, le=400); at: int = Field(ge=15, le=85); w: int = Field(ge=5, le=40)      # percent


class SlowIn(BaseModel):
    start: float = Field(ge=0, le=600); end: float = Field(gt=0, le=600); factor: Literal[0.25, 0.5, 1.5, 2.0] = 0.5
    ramp: bool = False      # L1108: ease into and out of the new speed
    curve: Curve | None = None      # features.speedCurve (OFF): the whole clip on a drawn line instead of one part; start, end and factor are not used then

    @model_validator(mode="after")
    def _span(self):
        if self.curve: return self
        if self.end - self.start < 0.3: raise ValueError("Pick at least 0.3 seconds")
        if self.end - self.start > MAX_SLOW: raise ValueError(f"Slow down at most {MAX_SLOW:g} seconds")
        return self


def _mine(db: Session, pid: str, u: M.User) -> M.Post:
    p = db.get(M.Post, pid[:40])
    if not p or p.hidden or p.author_id != u.id or p.media_kind != "video": raise HTTPException(404, "Video not found")
    return p


@router.put("/posts/{pid}/slow-magic")
def set_slow(pid: str, b: SlowIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "slowMagic"): raise HTTPException(404, "Not available")
    p = _mine(db, pid, u)
    # the clip gets longer: refuse when it would pass the admin's limit for this Drop's kind (the render would fail on it anyway)
    base = (p.edit or {}).get("fxBase") or p.media_url
    mf = db.get(M.MediaFile, str(base).split("/")[-1].split(".")[0])
    from .user_app import setting
    if b.curve:
        if not feature(db, u, "speedCurve"): raise HTTPException(404, "Not available")
        if not mf or not mf.duration_sec: raise HTTPException(400, "This video's length isn't known yet. Try again in a moment")
    lim = setting(db, "limits.shortVideoMaxSec" if (p.canvas or {}).get("videoFormat") == "short" else "limits.postVideoMaxSec", u)
    if b.curve:
        from .render import curve_parts
        c = b.curve.model_dump(); long = sum((e - s) / k for s, e, k in curve_parts(mf.duration_sec, c))
        if lim and long > lim: raise HTTPException(400, f"That makes the video {round(long)} s, longer than the {lim} s allowed. Make the slow part shorter")
        from .video_fx import set_effect
        if not set_effect(db, p, u, "slowMagic", {"curve": c}): raise HTTPException(503, "Video rendering is turned off")
        db.commit(); return {"slowMagic": p.edit["slowMagic"], "render": "queued", "seconds": round(long, 1)}
    if mf and mf.duration_sec:
        if b.start >= mf.duration_sec: raise HTTPException(400, f"Your video is {mf.duration_sec:g} s long: start inside it")
        longer = mf.duration_sec + (min(b.end, mf.duration_sec) - b.start) * max(0.0, 1 / b.factor - 1)
        if lim and longer > lim: raise HTTPException(400, f"That makes the video {round(longer)} s, longer than the {lim} s allowed. Slow down a shorter part")
    end = min(b.end, mf.duration_sec) if mf and mf.duration_sec else b.end      # stored as it will be rendered: a ramp's ease-out stays inside the clip
    if end - b.start < 0.3: raise HTTPException(400, "Pick at least 0.3 seconds inside your video")
    from .video_fx import set_effect
    if not set_effect(db, p, u, "slowMagic", {"start": b.start, "end": end, "factor": b.factor, "ramp": b.ramp}): raise HTTPException(503, "Video rendering is turned off")
    db.commit(); return {"slowMagic": p.edit["slowMagic"], "render": "queued"}


@router.delete("/posts/{pid}/slow-magic")
def clear_slow(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = _mine(db, pid, u)
    if "slowMagic" not in (p.edit or {}): return {"removed": False}
    from .video_fx import drop_effect
    shown = drop_effect(db, p, u, "slowMagic"); db.commit(); return {"removed": True, "pending": not shown}


def apply(db: Session, p: M.Post, video: str, go) -> bool:
    """Render worker, after green screen and before the timeline. A failure keeps the video without the slow part."""
    s = (p.edit or {}).get("slowMagic")
    if not isinstance(s, dict): return False
    from .realtime import feature
    author = db.get(M.User, p.author_id)
    if not author or not feature(db, author, "slowMagic"): return False
    from . import render
    out = video[:-4] + f"-sm{secrets.token_hex(3)}.mp4"
    try:
        if isinstance(s.get("curve"), dict):
            if not feature(db, author, "speedCurve"): return False
            from .routes_uploads import probe_duration
            c = Curve(**s["curve"]).model_dump(); go(render.build_speed_cmd(video, out, render.curve_parts(float(probe_duration(video) or 0) or 1.0, c), render.has_audio(video)))
            os.replace(out, video); return True
        f = s.get("factor") if s.get("factor") in (0.25, 0.5, 1.5, 2.0) else 0.5
        go(render.build_slowmo_cmd(video, out, float(s.get("start") or 0), float(s.get("end") or 0), float(f), render.has_audio(video), s.get("ramp") is True))
        os.replace(out, video); return True
    except Exception as e:
        import logging; logging.getLogger(__name__).warning("slow magic skipped for %s: %s", p.id, e); return False
    finally:
        if os.path.exists(out): os.remove(out)
