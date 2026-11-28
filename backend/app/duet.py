"""Side-by-side Drops ("Duet", EM-13-052): record next to someone's public video Drop; the server joins the two clips
side by side with our own FFmpeg (no outside service) and gives you a new private video file to post.

  POST /posts/{pid}/duet {mediaUrl}   your uploaded clip → job (only if you can view the Drop and its author allows duets)
  GET  /duets/{jid}                   job status; when done, {url} of the joined clip (yours) to post as a new Drop
  PUT  /me/duet-permission {allow}    whether others may duet your Drops (default: allowed while the switch is on)

The original keeps its sound (your clip's audio is mixed under it at 60%), both sides are scaled to the same height,
max 720p and 60 s. The new Drop should credit the original (the app pre-fills "Duet with @handle").
Switch: features.duets (off by default). Jobs live in kv ns="duet".
"""
import os, secrets, threading
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M, render
from .config_resolver import BASE
from .db import get_db, SessionLocal
from .security import current_user

BASE["features"]["duets"] = False
router = APIRouter(tags=["duets"])
NS, H, MAX_SEC = "duet", 720, 60
_sem = threading.Semaphore(1)

def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "duets"): raise HTTPException(404, "Not available")

def allows(db: Session, uid: str) -> bool:
    r = db.get(M.KV, ("duet_perm", uid)); return (r.value or {}).get("allow", True) if r else True

class PermIn(BaseModel): allow: bool
@router.put("/me/duet-permission")
def set_perm(b: PermIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    db.merge(M.KV(ns="duet_perm", key=u.id, value={"allow": b.allow})); db.commit(); return {"allow": b.allow}
@router.get("/me/duet-permission")
def get_perm(u: M.User = Depends(current_user), db: Session = Depends(get_db)): return {"allow": allows(db, u.id)}

def cmd(left: str, right: str, out: str, right_audio: bool, left_audio: bool) -> list[str]:
    v = f"[0:v]scale=-2:{H},setsar=1[a];[1:v]scale=-2:{H},setsar=1[b];[a][b]hstack=inputs=2:shortest=1,scale=trunc(iw/2)*2:trunc(ih/2)*2[v]"
    if left_audio and right_audio: a = ";[0:a]volume=1.0[x];[1:a]volume=0.6[y];[x][y]amix=inputs=2:duration=shortest[aout]"; amap = ["-map", "[aout]"]
    elif left_audio: a = ""; amap = ["-map", "0:a"]
    elif right_audio: a = ""; amap = ["-map", "1:a"]
    else: a = ""; amap = []
    return [render.FFMPEG, "-y", "-v", "error", "-i", left, "-i", right, "-filter_complex", v + a, "-map", "[v]", *amap,
            "-t", str(MAX_SEC), "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-c:a", "aac", "-movflags", "+faststart", "-shortest", out]

def _set(db: Session, jid: str, **kw):
    r = db.get(M.KV, (NS, jid)); r.value = {**(r.value or {}), **kw}; db.commit()

def run(jid: str):
    with _sem:
        db = SessionLocal(); a = b = None
        try:
            j = db.get(M.KV, (NS, jid)).value; _set(db, jid, status="running")
            a, b = render.path_of(j["left"]), render.path_of(j["right"])
            if not (a and b): return _set(db, jid, status="failed", error="A video file is missing")
            tmp = os.path.join(render.media_dir(), f"duet-{secrets.token_hex(6)}.mp4")
            render.run(cmd(a, b, tmp, render.has_audio(b), render.has_audio(a)))
            src = db.get(M.MediaFile, j["right"].split("/")[-1].split(".")[0])
            mf, url = render._new_media(db, j["owner"], tmp, "video", "video/mp4", "mp4", src)
            mf.public = False; db.commit()
            from . import storage
            storage.commit(os.path.join(render.media_dir(), url.split("/")[-1]), url.split("/")[-1], "video/mp4")
            _set(db, jid, status="done", url=url, error=None)
        except Exception as e:
            db.rollback(); _set(db, jid, status="failed", error=str(e)[-200:])
        finally:
            render.release(a); render.release(b); db.close()

class DuetIn(BaseModel): mediaUrl: str = Field(max_length=120, pattern=r"^/media/[\w.-]+$")

@router.post("/posts/{pid}/duet")
def start(pid: str, b: DuetIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .routes_feed import viewable_post
    p = viewable_post(db, pid[:40], u)   # 404 for private/blocked/hidden — same guard as viewing
    if p.media_kind != "video" or not p.media_url: raise HTTPException(400, "Only video Drops can be duetted")
    if p.author_id != u.id and not allows(db, p.author_id): raise HTTPException(403, "This creator has turned off duets")
    mine = db.get(M.MediaFile, b.mediaUrl.split("/")[-1].split(".")[0])
    if not mine or mine.owner_id != u.id or mine.kind != "video": raise HTTPException(400, "Upload your video first")
    if mine.duration_sec and mine.duration_sec > MAX_SEC + 0.5: raise HTTPException(400, f"Your clip must be {MAX_SEC} s or shorter")
    if not render.FFMPEG: raise HTTPException(503, "Video tools aren't available on this server")
    jid = secrets.token_hex(8)
    db.add(M.KV(ns=NS, key=jid, value={"owner": u.id, "post": p.id, "left": p.media_url, "right": b.mediaUrl, "status": "queued", "at": M.now_ms()})); db.commit()
    threading.Thread(target=run, args=(jid,), daemon=True).start()
    return {"id": jid, "status": "queued", "credit": f"Duet with @{(db.get(M.User, p.author_id).handle or '').lstrip('@')}"}

@router.get("/duets/{jid}")
def status(jid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(M.KV, (NS, jid[:20]))
    if not r or r.value.get("owner") != u.id: raise HTTPException(404, "Not found")
    v = r.value; return {"id": jid, "status": v["status"], "url": v.get("url"), "error": v.get("error"), "post": v["post"]}
