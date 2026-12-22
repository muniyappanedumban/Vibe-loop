"""Two-camera cut (owner 21 Dec "all ok and conform": preview idea 3; features.studioAngles, OFF, admin + per-person).
Two of the person's own videos of the same moment (front and back camera, or two phones) are lined up by their sound: the loudness of each,
100 times a second, is slid against the other until they match best (a clap or a word lines them up). The editor then switches angle at a tap
(lib/studioAngles.ts): one clip becomes two, the second taken from the other file at the same moment. FFmpeg only, no model, nothing kept."""
import subprocess
from array import array
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .ratelimit import write_limit

BASE["features"].setdefault("studioAngles", False); META["studioAngles"] = ("glow", "vibeloop2", "low", ["studioProjects"])
router = APIRouter(tags=["studio-angles"])
RATE, SECS, MOST = 100, 40, 10.0          # loudness points a second, seconds looked at, how far apart the two may start


def _on(db: Session, u: M.User) -> None:
    from .realtime import feature
    if not (feature(db, u, "studioProjects") is True and feature(db, u, "studioAngles") is True): raise HTTPException(404, "Not available")


def loudness(raw: bytes) -> list[float]:
    """16-bit mono at 8 000 a second -> mean loudness 100 times a second, with its own average taken away (only the changes line up)."""
    a = array("h"); a.frombytes(raw[: len(raw) // 2 * 2]); step = 8000 // RATE
    xs = [sum(abs(v) for v in a[i:i + step]) / step for i in range(0, len(a) - step + 1, step)]
    m = sum(xs) / len(xs) if xs else 0.0
    return [x - m for x in xs]


def best_offset(a: list[float], b: list[float], most: float = MOST) -> tuple[float, float]:
    """Seconds to add to a time in A to find the same moment in B, and how sure (0..1). Pure."""
    n = int(most * RATE); best, at = -1.0, 0
    na = sum(x * x for x in a) ** 0.5 or 1.0; nb = sum(x * x for x in b) ** 0.5 or 1.0
    for lag in range(-n, n + 1):
        s = sum(a[i] * b[i + lag] for i in range(max(0, -lag), min(len(a), len(b) - lag)))
        if s > best: best, at = s, lag
    return at / RATE, max(0.0, min(1.0, best / (na * nb)))


def _pcm(ff: str, path: str) -> bytes:
    r = subprocess.run([ff, "-v", "error", "-t", str(SECS), "-i", path, "-vn", "-ac", "1", "-ar", "8000", "-f", "s16le", "-"], capture_output=True, timeout=60)
    if r.returncode != 0 or len(r.stdout) < 8000 * 2: raise HTTPException(400, "One of the videos has no sound to line them up by")
    return r.stdout


class SyncIn(BaseModel): a: str = Field(max_length=120); b: str = Field(max_length=120)


@router.post("/studio/angles/sync")
def sync(body: SyncIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    _on(db, u)
    from .ai_stop import refuse
    refuse(db)          # the emergency stop holds every new video job
    from .render import path_of
    from .studio_ffmpeg import binary
    from .studio_smart import _files
    fs = _files(db, u, [body.a, body.b])
    if any(m.kind != "video" for m in fs.values()): raise HTTPException(400, "Choose two videos")
    ff = binary()
    if not ff: raise HTTPException(503, "The video engine is not ready. Try again later")
    pa, pb = path_of(body.a), path_of(body.b)
    if not pa or not pb: raise HTTPException(404, "File not found")
    off, sure = best_offset(loudness(_pcm(ff, pa)), loudness(_pcm(ff, pb)))
    return {"offset": off, "sure": round(sure, 2), "ok": sure >= 0.3,
            "says": "Lined up by their sound" if sure >= 0.3 else "Could not line them up by sound. Clap once at the start of both and try again."}
