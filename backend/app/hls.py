"""Adaptive streaming (EM-18-020, EM-13-054): HLS renditions of a public video, made with our own FFmpeg.

POST /media/hls {url} — the video's owner asks for a ladder (240p … 1080p, never above the source height; low-data
first). One job at a time per process; jobs live in KV (ns="hls", key=media id). The master playlist and segments sit in
MEDIA_DIR/hls/<media id>/ and are served by GET /hls/<media id>/<file> only while the source file is public, clean and not
view-once — the same rule as /media. Players pick a rendition by bandwidth (or the viewer picks one: GET /media/hls/{id}
lists them). Switch: features.hlsRenditions (off by default). In S3 mode the renditions stay on the API disk for now
(no CDN until the owner approves one — EM-10-013).
"""
import json, os, re, shutil, subprocess, threading
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M, render
from .config_resolver import BASE
from .db import get_db, SessionLocal
from .security import current_user

BASE["features"]["hlsRenditions"] = False
router = APIRouter(tags=["media"])
NS = "hls"
LADDER = [(240, 400_000, 64), (360, 800_000, 96), (480, 1_400_000, 96), (720, 2_800_000, 128), (1080, 5_000_000, 160)]  # height, video bps, audio kbps
_sem = threading.Semaphore(1)
FILE_RE = re.compile(r"^(master|\d{3,4})(?:_\d{3,5})?\.(m3u8|ts)$")

def hls_dir(mid: str) -> str: return os.path.join(render.media_dir(), "hls", mid)

def source_size(path: str) -> tuple[int, int] | None:
    if not render.FFPROBE: return None
    try:
        out = subprocess.run([render.FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "json", path], capture_output=True, text=True, timeout=20)
        st = json.loads(out.stdout or "{}")["streams"][0]; return int(st["width"]), int(st["height"])
    except Exception: return None

def ladder_for(h: int) -> list[tuple[int, int, int]]:
    """Every rung at or below the source height (no upscaling); a source under 240p still gets one rung at its own height."""
    rungs = [r for r in LADDER if r[0] <= h]
    return rungs or [(h - h % 2, LADDER[0][1], LADDER[0][2])]

def rendition_cmd(src: str, out_dir: str, h: int, vbps: int, akbps: int, audio: bool) -> list[str]:
    cmd = [render.FFMPEG, "-y", "-v", "error", "-i", src, "-vf", f"scale=-2:{h}", "-c:v", "libx264", "-preset", "veryfast", "-profile:v", "main",
           "-pix_fmt", "yuv420p", "-b:v", str(vbps), "-maxrate", str(int(vbps * 1.2)), "-bufsize", str(vbps * 2), "-g", "48", "-keyint_min", "48", "-sc_threshold", "0"]
    cmd += ["-c:a", "aac", "-b:a", f"{akbps}k", "-ac", "2"] if audio else ["-an"]
    return cmd + ["-f", "hls", "-hls_time", "4", "-hls_playlist_type", "vod", "-hls_segment_filename", os.path.join(out_dir, f"{h}_%03d.ts"), os.path.join(out_dir, f"{h}.m3u8")]

def master(rungs: list[tuple[int, int, int]], sw: int, sh: int) -> str:
    lines = ["#EXTM3U", "#EXT-X-VERSION:3"]
    for h, v, a in rungs:
        w = max(2, round(sw * h / sh / 2) * 2)   # same as scale=-2:h
        lines += [f"#EXT-X-STREAM-INF:BANDWIDTH={v + a * 1000},RESOLUTION={w}x{h}", f"{h}.m3u8"]
    return "\n".join(lines) + "\n"

def _set(db: Session, mid: str, **kw):
    row = db.get(M.KV, (NS, mid))
    if row: row.value = {**(row.value or {}), **kw}
    else: db.add(M.KV(ns=NS, key=mid, value=kw))
    db.commit()

def build(mid: str, url: str):
    """Make every rendition, then the master playlist last (a half-built ladder is never served as done)."""
    with _sem:
        db = SessionLocal(); src = None
        try:
            from .ai_stop import hold, stopped
            if stopped(db): _set(db, mid, url=url); hold(NS, mid); return
            _set(db, mid, status="running", at=M.now_ms())
            src = render.path_of(url)
            if not src: return _set(db, mid, status="failed", error="Source file not found")
            size = source_size(src)
            if not size: return _set(db, mid, status="failed", error="Could not read the video")
            out = hls_dir(mid); shutil.rmtree(out, ignore_errors=True); os.makedirs(out, exist_ok=True)
            sw, h = size; rungs, audio = ladder_for(h), render.has_audio(src)
            for rh, v, a in rungs: render.run(rendition_cmd(src, out, rh, v, a, audio))
            with open(os.path.join(out, "master.m3u8"), "w") as f: f.write(master(rungs, sw, h))
            _to_bucket(mid, out)      # several servers: whichever answers can serve it (HLS_IN_BUCKET=1)
            _set(db, mid, status="done", renditions=[f"{r[0]}p" for r in rungs], at=M.now_ms(), error=None)
        except Exception as e:
            db.rollback(); _set(db, mid, status="failed", error=str(e)[-300:])
        finally:
            render.release(src); db.close()

def _media(db: Session, url_or_id: str) -> M.MediaFile | None:
    mid = (url_or_id or "").split("/")[-1].split("?")[0].split(".")[0]
    return db.get(M.MediaFile, mid) if re.fullmatch(r"[0-9a-f]{8,40}", mid or "") else None

def servable(m: M.MediaFile | None, db: Session | None = None) -> bool:
    """Only a video for everybody (piece two): one that isn't plays from its own file by the viewer's link; playlists and segments carry no per-viewer check."""
    if not (m and m.kind == "video" and m.public and not m.view_once and m.scan_status == "clean"): return False
    from .media_scope import is_open
    return db is None or is_open(db, m)

def queue_after_render(db: Session, owner: M.User | None, vid_url: str):
    """render.py calls this once a Drop's MP4 is done: with the switch on, a public video gets its ladder automatically."""
    from .realtime import feature
    if not render.FFMPEG or not feature(db, owner, "hlsRenditions"): return
    m = _media(db, vid_url)
    if not servable(m, db) or db.get(M.KV, (NS, m.id)): return
    _set(db, m.id, status="queued", owner=m.owner_id, at=M.now_ms())
    threading.Thread(target=build, args=(m.id, vid_url), daemon=True).start()

class HlsIn(BaseModel): url: str = Field(max_length=300)

@router.post("/media/hls")
def request_hls(b: HlsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "hlsRenditions"): raise HTTPException(404, "Not available")
    m = _media(db, b.url)
    if not m or m.owner_id != u.id: raise HTTPException(404, "Video not found")
    if not servable(m, db): raise HTTPException(400, "Only a public, checked video can be streamed")
    if not render.FFMPEG: raise HTTPException(503, "Video processing isn't available right now")
    from .ai_stop import refuse
    refuse(db)
    cur = db.get(M.KV, (NS, m.id))
    if cur and (cur.value or {}).get("status") in ("queued", "running", "done"): return {"id": m.id, **cur.value}
    _set(db, m.id, status="queued", owner=u.id, at=M.now_ms())
    threading.Thread(target=build, args=(m.id, b.url), daemon=True).start()
    return {"id": m.id, "status": "queued"}

@router.get("/media/hls/{mid}")
def hls_status(mid: str, db: Session = Depends(get_db)):
    m = _media(db, mid); row = db.get(M.KV, (NS, mid)) if m else None
    if not servable(m, db) or not row: raise HTTPException(404, "Not found")
    v = row.value or {}
    out = {"id": mid, "status": v.get("status"), "renditions": v.get("renditions", [])}
    if v.get("status") == "done": out["master"] = f"/hls/{mid}/master.m3u8"; out["playlists"] = {r: f"/hls/{mid}/{r[:-1]}.m3u8" for r in out["renditions"]}
    return out

def _in_bucket() -> bool:
    from . import storage
    return os.environ.get("HLS_IN_BUCKET", "0").strip() == "1" and storage.is_s3()

def _hls_key(mid: str, name: str) -> str: return (os.environ.get("HLS_S3_PREFIX", "hls/").strip().lstrip("/").rstrip("/") + "/") + f"{mid}/{name}"

def _to_bucket(mid: str, out: str) -> int:
    """Every file of the ladder into the bucket; the master last, so a half ladder is never found there. Raises when the bucket refuses: the ladder is then "failed", not "done"."""
    if not _in_bucket(): return 0
    from . import storage
    names = sorted(n for n in os.listdir(out) if FILE_RE.match(n) and n != "master.m3u8") + ["master.m3u8"]
    for n in names:
        storage.client().upload_file(os.path.join(out, n), storage._bucket(), _hls_key(mid, n), ExtraArgs={"ContentType": "application/vnd.apple.mpegurl" if n.endswith(".m3u8") else "video/mp2t"})
    return len(names)

def _from_bucket(mid: str, name: str, path: str) -> bool:
    """Another server made the ladder: this file once from the bucket onto this disk (it is served many times). False: the bucket has none."""
    if not _in_bucket(): return False
    from . import storage
    os.makedirs(os.path.dirname(path), exist_ok=True); tmp = path + ".part"
    try: storage.client().download_file(storage._bucket(), _hls_key(mid, name), tmp); os.replace(tmp, path); return True
    except Exception as e:
        try: os.remove(tmp)
        except OSError: pass
        if "404" in str(e) or "Not Found" in str(e) or "NoSuchKey" in str(e): return False
        raise

@router.get("/hls/{mid}/{name}")
def hls_file(mid: str, name: str, db: Session = Depends(get_db)):
    if not FILE_RE.match(name): raise HTTPException(404, "Not found")
    m = _media(db, mid); row = db.get(M.KV, (NS, mid)) if m else None
    if not servable(m, db) or not row or (row.value or {}).get("status") != "done": raise HTTPException(404, "Not found")
    from .storage import inside
    path = inside(hls_dir(mid), name)
    if path is None or (not os.path.isfile(path) and not _from_bucket(mid, name, path)): raise HTTPException(404, "Not found")
    mime = "application/vnd.apple.mpegurl" if name.endswith(".m3u8") else "video/mp2t"
    from .media_costs import count_out
    try: count_out(os.path.getsize(path))      # traffic for the cost model
    except OSError: pass
    return FileResponse(path, media_type=mime, headers={"Cache-Control": "public, max-age=86400", "X-Content-Type-Options": "nosniff", "Cross-Origin-Resource-Policy": "same-site"})
