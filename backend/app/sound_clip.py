"""Soundlab clips (vlq #367, vibeloop4, owner 28 Nov 2026): crop a song, or pull the audio out of a video, from a file the
user uploaded from their phone (songs, BGM, voice, video). The result is a new private audio file; saving it to the sound
library still goes through POST /sounds (rights declaration + review), so nothing here bypasses the rights flow.

  POST /sounds/clip  {mediaUrl, start, end}  → {mediaUrl, durationSec, fromVideo}
Switches: features.soundClips (admin, ON by default, owner 29 Nov) and the person's own profile.sound_clips. Length cap: limits.soundMaxSec (same as sounds). Own uploads only.
"""
import os, secrets, tempfile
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


def clip_cmd(src: str, out: str, start: float, end: float) -> list[str]:
    from .render import FFMPEG
    return [FFMPEG, "-y", "-v", "error", "-ss", f"{start:.2f}", "-to", f"{end:.2f}", "-i", src, "-vn", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out]


@router.post("/sounds/clip")
def make_clip(b: ClipIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "soundClips"): raise HTTPException(403, "Sound clips are switched off")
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
    src = path_of(b.mediaUrl)
    if not src or not os.path.isfile(src): raise HTTPException(409, "This file isn't available for editing yet — try again in a moment")
    if mf.duration_sec and b.start >= float(mf.duration_sec): raise HTTPException(400, "Start is past the end of the file")
    tmp = os.path.join(tempfile.gettempdir(), f"clip_{secrets.token_hex(8)}.m4a")
    try: run(clip_cmd(src, tmp, b.start, b.end))
    except Exception: raise HTTPException(422, "Couldn't read audio from this file")
    if not os.path.isfile(tmp) or os.path.getsize(tmp) < 200:
        if os.path.exists(tmp): os.remove(tmp)
        raise HTTPException(422, "This file has no audio")
    from .render import media_dir
    from .routes_uploads import probe_duration
    mid = secrets.token_hex(12); dest = os.path.join(media_dir(), f"{mid}.m4a"); os.replace(tmp, dest)
    out = M.MediaFile(id=mid, owner_id=u.id, mime="audio/mp4", size=os.path.getsize(dest), kind="audio", public=False,
                      duration_sec=probe_duration(dest), scan_status="clean", name=f"clip-{mf.id[:6]}.m4a")
    db.add(out); audit(db, u.handle, "sound.clip", f"{mf.id} {b.start:.1f}-{b.end:.1f}s video={mf.kind == 'video'}"); db.commit()
    return {"mediaUrl": f"/media/{mid}.m4a", "durationSec": out.duration_sec, "fromVideo": mf.kind == "video"}
