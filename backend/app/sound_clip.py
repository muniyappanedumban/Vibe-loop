"""Soundlab clips (vlq #367, vibeloop4, owner 28 Nov 2026): crop a song, or pull the audio out of a video, from a file the
user uploaded from their phone (songs, BGM, voice, video). The result is a new private audio file; saving it to the sound
library still goes through POST /sounds (rights declaration + review), so nothing here bypasses the rights flow.

  POST /sounds/clip  {mediaUrl, start, end}  → {mediaUrl, durationSec, fromVideo}
Switches: features.soundClips (admin; OFF until the owner approves), the AI/video emergency stop, and the person's own profile.sound_clips. Length cap: limits.soundMaxSec (same as sounds). Own uploads only.
"""
import os, secrets, shutil, tempfile
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit
from .ratelimit import enforce

router = APIRouter()


class ClipIn(BaseModel):
    mediaUrl: str = Field(pattern=r"^/media/[\w.-]+$")
    start: float = Field(ge=0, le=36000)
    end: float = Field(gt=0, le=36000)


# an upload never names its own type: only real media containers and only that one file (a playlist could point elsewhere)
INPUT_ONLY = ["-protocol_whitelist", "file", "-format_whitelist", "mov,matroska,webm,mp3,aac,wav,ogg,flac"]


def clip_cmd(src: str, out: str, start: float, end: float) -> list[str]:
    from .render import FFMPEG
    return [FFMPEG, "-y", "-v", "error", *INPUT_ONLY, "-ss", f"{start:.2f}", "-to", f"{end:.2f}", "-i", src, "-vn", "-map_metadata", "-1", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out]


@router.post("/sounds/clip")
def make_clip(b: ClipIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "soundClips"): raise HTTPException(403, "Sound clips are switched off")
    from .ai_stop import refuse
    refuse(db)
    from .v2common import prof
    if prof(u).get("sound_clips") is False: raise HTTPException(403, "You turned sound clips off")   # the person's own switch, enforced here
    from .routes_trust import assert_not_restricted
    assert_not_restricted(u)
    enforce("sound_clip", u.id, "")
    from .routes_sounds import _max_sec
    if b.end <= b.start: raise HTTPException(400, "End must be after start")
    if b.end - b.start > _max_sec(db, u): raise HTTPException(400, f"Clips can be up to {_max_sec(db, u)} seconds")
    from .routes_uploads import media_for
    mf = media_for(db, b.mediaUrl)
    if not mf or mf.owner_id != u.id: raise HTTPException(404, "Upload the file first")
    if mf.kind not in ("audio", "video"): raise HTTPException(400, "Pick a song, audio or video file")
    if mf.scan_status != "clean": raise HTTPException(409, "This file is still being checked")
    from .render import path_of, run
    if mf.duration_sec and b.start >= float(mf.duration_sec): raise HTTPException(400, "Start is past the end of the file")
    from .render import media_dir, release
    from .routes_uploads import probe_duration
    src_id = mf.id; db.commit()      # nothing is held while the file is fetched and FFmpeg works
    src = path_of(b.mediaUrl)
    if not src or not os.path.isfile(src): raise HTTPException(409, "This file isn't available for editing yet. Try again in a moment")
    mid = secrets.token_hex(12); dest = os.path.join(media_dir(), f"{mid}.m4a")
    with tempfile.TemporaryDirectory() as d:
        tmp = os.path.join(d, "clip.m4a")
        try: run(clip_cmd(src, tmp, b.start, b.end))
        except Exception: raise HTTPException(422, "Couldn't read audio from this file")
        finally: release(src)
        if not os.path.isfile(tmp) or os.path.getsize(tmp) < 200: raise HTTPException(422, "This file has no audio")
        shutil.move(tmp, dest)      # the temp folder may be on another disk
    out = M.MediaFile(id=mid, owner_id=u.id, mime="audio/mp4", size=os.path.getsize(dest), kind="audio", public=False,
                      duration_sec=probe_duration(dest), name=f"clip-{mf.id[:6]}.m4a")
    db.add(out)
    from .routes_trust import on_new_media
    on_new_media(db, out, dest, u)      # checked like any upload
    from .avatar_use import mark, marks
    mark(db, u.id, mid, *marks(db, [src_id]))      # a piece of a made voice is a made voice
    audit(db, u.handle, "sound.clip", f"{mf.id} {b.start:.1f}-{b.end:.1f}s video={mf.kind == 'video'}"); db.commit()
    from .media_links import link
    url = f"/media/{mid}.m4a"; return {"mediaUrl": url, "view": link(db, url, u.id), "durationSec": out.duration_sec, "fromVideo": mf.kind == "video"}
