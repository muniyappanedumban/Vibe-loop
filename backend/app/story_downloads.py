"""R187 section 20 (bg vibeloop4): download your own Blink (story). Behind features.mediaDownloads AND features.storiesDownloads
(bg vibeloop5's surface key, default OFF; 403 if either is off, as postsDownloads does for Drops).

  GET /sparks/{sid}/download   the author only (404 for anyone else: there is no per-Blink "others may save" choice), its own file,
                               never watermarked; a signed link for 5 minutes in the downloads namespace, as for Drops. Audited.
                               An expired Blink stays downloadable by its author while its file exists (it is their own)."""
import time

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from . import models as M
from .db import get_db
from .media_rights import DL_TTL, dl_sig
from .security import audit, current_user

router = APIRouter(tags=["story-downloads"])


@router.get("/sparks/{sid}/download")
def download_blink(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "mediaDownloads") or not feature(db, u, "storiesDownloads"): raise HTTPException(403, "Downloads are switched off")
    s = db.get(M.Spark, sid[:40])
    if not s or s.author_id != u.id: raise HTTPException(404, "Blink not found")
    url = s.media_url
    if not url or not str(url).startswith("/media/"): raise HTTPException(409, "This Blink has no photo or video to save")
    name = str(url).split("/")[-1].split("?")[0]; exp = int(time.time()) + DL_TTL
    audit(db, u.handle, "spark.download", s.id); db.commit()
    return {"url": f"/media/{name}?exp={exp}&sig={dl_sig(name, exp)}", "expiresIn": DL_TTL, "watermark": None}
