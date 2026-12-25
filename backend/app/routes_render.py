"""Render queue: the author sees their Drop's render state; ops staff see the whole queue and can retry jobs."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit
from .perms import perm
from . import render
from .post_edit import job_json

router = APIRouter()

@router.get("/posts/{pid}/render")
def render_state(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.get(M.Post, pid[:40])
    if not p or p.author_id != u.id: raise HTTPException(404, "Post not found")
    row = db.get(M.KV, (render.NS, p.id))
    return job_json(row.value) if row else {"postId": p.id, "status": "none"}

@router.get("/admin/render")
def admin_queue(status: str | None = Query(None, max_length=12), a: M.User = Depends(perm("ops")), db: Session = Depends(get_db)):
    rows = db.scalars(select(M.KV).where(M.KV.ns == render.NS)).all()
    counts: dict[str, int] = {}
    for r in rows: counts[r.value.get("status", "?")] = counts.get(r.value.get("status", "?"), 0) + 1
    items = sorted((job_json(r.value) for r in rows if not status or r.value.get("status") == status), key=lambda v: -int(v.get("at", 0)))[:100]
    return {"ffmpeg": bool(render.FFMPEG), "counts": counts, "items": items}

@router.post("/admin/render/{pid}/retry")
def admin_retry(pid: str, a: M.User = Depends(perm("ops")), db: Session = Depends(get_db)):
    from .ai_stop import refuse
    refuse(db)
    row = db.get(M.KV, (render.NS, pid[:40]))
    if not row: raise HTTPException(404, "No render job for this post")
    row.value = {**row.value, "status": "queued", "attempts": 0, "error": None, "at": M.now_ms()}
    audit(db, a.handle, "render.retry", pid); db.commit(); return job_json(row.value)


# ---------- CAT10K M051.A02: choose the cover frame of your video Drop ----------
from pydantic import BaseModel, Field  # noqa: E402

class CoverIn(BaseModel): at: float = Field(ge=0, le=600)

@router.post("/posts/{pid}/cover")
def set_cover(pid: str, b: CoverIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Grab the frame at `at` seconds of the playing file as the Drop's poster (grids, previews, first frame)."""
    from . import catalog10k
    catalog10k.require_on(db, catalog10k.item_id(51, 2, 1), "glow")
    p = db.get(M.Post, pid[:40])
    if not p or p.author_id != u.id or p.media_kind != "video" or not p.media_url: raise HTTPException(404, "Video Drop not found")
    from .ai_stop import refuse; refuse(db)
    if not render.FFMPEG: raise HTTPException(503, "Video tools aren't available right now")
    db.commit()      # nothing is held while the file is fetched and FFmpeg works
    src = render.path_of(p.media_url)
    if not src: raise HTTPException(404, "Video file is missing")
    import os, secrets
    from .routes_uploads import probe_duration
    tmp = os.path.join(render.media_dir(), f"cover-{secrets.token_hex(6)}.jpg")
    try:
        dur = probe_duration(src)
        at = min(b.at, max(0.0, (dur or b.at) - 0.1))
        render.run([render.FFMPEG, "-y", "-v", "error", "-ss", f"{at:.2f}", "-i", src, "-frames:v", "1", "-vf", "scale=720:-2", "-q:v", "4", tmp])
        if not os.path.isfile(tmp): raise HTTPException(422, "No frame at that time")
    except RuntimeError: raise HTTPException(422, "Couldn't read a frame there — try another moment")
    finally: render.release(src)
    src_mf = db.get(M.MediaFile, p.media_url.split("/")[-1].split(".")[0])
    _, url = render._new_media(db, u.id, tmp, "image", "image/jpeg", "jpg", src_mf)
    media = list(p.media or [{"url": p.media_url, "kind": "video"}]); media[0] = {**media[0], "poster": url}; p.media = media
    p.edit = {**(p.edit or {}), "poster": url, "coverAt": round(at, 2)}
    audit(db, u.id, "post.cover", f"{p.id} {at:.2f}s"); db.commit()
    from . import storage
    storage.commit(os.path.join(render.media_dir(), url.split("/")[-1]), url.split("/")[-1], "image/jpeg")
    from .media_scope import views
    return {"poster": url, "at": round(at, 2), "view": views(db, [url], u.id)}      # the cover of a video for some people opens by the author's link
