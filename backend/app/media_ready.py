"""Gap L1544: an upload that can never be processed is refused at once (features.uploadHealthGate, OFF).

A video needs ffmpeg and ffprobe on the server: ffprobe measures it, ffmpeg takes the place out of it (media_privacy.strip_file). Without them a
video is stored but its location can't be removed and its length is unknown, so with the switch on such an upload is refused with a plain reason
instead of being kept half done. Pictures are cleaned in Python and always go. Staff see the same check in GET /admin/media/ready."""
import shutil
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .perms import perm

router = APIRouter(tags=["media-ready"])
STAFF = perm("config")


def tools() -> dict[str, bool]:
    return {"ffmpeg": bool(shutil.which("ffmpeg")), "ffprobe": bool(shutil.which("ffprobe"))}


def missing(kind: str) -> list[str]:
    return [k for k, ok in tools().items() if not ok] if kind in ("video", "audio") else []


def need(db: Session, kind: str) -> None:
    """Raises 503 with the reason when the switch is on and this kind of file can't be processed now."""
    from .realtime import feature
    if feature(db, None, "uploadHealthGate") is not True: return
    if (m := missing(kind)): raise HTTPException(503, f"{'Videos' if kind == 'video' else 'Sound files'} can't be taken right now. Please try again later.")


@router.get("/admin/media/ready")
def ready(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from .realtime import feature
    t = tools(); return {"tools": t, "videosOk": all(t.values()), "gateOn": feature(db, None, "uploadHealthGate") is True}
