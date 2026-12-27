"""v4 resumable uploads (≤ 1 GB): images, video, audio, pdf, zip, office docs, txt.
Type = extension allowlist AND magic bytes of the first chunk must agree; executables/scripts are rejected (415).
Chunks must arrive in order (offset == received) — anything else is 409 with the current `received` so clients resume."""
import codecs, hashlib, json, logging, os, secrets, shutil, subprocess, threading
from .perms import perm
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from typing import Literal
from pydantic import BaseModel, Field
from sqlalchemy import delete, select, func
from sqlalchemy.orm import Session
from .db import get_db, SessionLocal
from . import models as M
from .security import current_user, audit
from .ratelimit import write_limit
from .routes_media import MEDIA_DIR

log = logging.getLogger(__name__)

router = APIRouter()
CHUNK = 5 * 1024 * 1024
CHUNK_SLACK = 64 * 1024
MAX_UPLOAD = 4_000_000_000  # default ceiling; per-account caps in transfer_limits (1 GB general / 4 GB verified professional; limits.uploadMaxBytes above, R96)
MAX_VIDEO_SEC = 60
MAX_IMAGE = 100_000_000      # audit 12 Dec: a photo is read whole to strip its location; a 1 GB "photo" would fill the memory
BIG = 4_000_000_000          # R96: above this, per-chunk hashes replace the whole-file pass and the disk check counts other open big uploads
MAX_OPEN_BIG = 2             # unfinished uploads above BIG per user
MAX_OPEN_SESSIONS = 20  # unfinished resumable uploads per user (each reserves disk until complete / 24 h cleanup)
PART_DIR = os.path.join(MEDIA_DIR, "uploads")
os.makedirs(PART_DIR, exist_ok=True)
FFPROBE = shutil.which("ffprobe")

# ext → (kind, mime, magic family)
ALLOWED = {
    "jpg": ("image", "image/jpeg", "jpeg"), "jpeg": ("image", "image/jpeg", "jpeg"), "png": ("image", "image/png", "png"),
    "gif": ("image", "image/gif", "gif"), "webp": ("image", "image/webp", "webp"),
    "mp4": ("video", "video/mp4", "ftyp"), "mov": ("video", "video/quicktime", "ftyp"), "webm": ("video", "video/webm", "ebml"),
    "m4a": ("audio", "audio/mp4", "ftyp"), "mp3": ("audio", "audio/mpeg", "mp3"), "ogg": ("audio", "audio/ogg", "ogg"), "wav": ("audio", "audio/wav", "wav"),
    "pdf": ("file", "application/pdf", "pdf"), "zip": ("file", "application/zip", "zip"),
    "docx": ("file", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "zip"),
    "xlsx": ("file", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "zip"),
    "pptx": ("file", "application/vnd.openxmlformats-officedocument.presentationml.presentation", "zip"),
    "txt": ("file", "text/plain", "text"),
    "vlenc": ("sealed", "application/octet-stream", "sealed"),      # a chat photo/video encrypted on the phone (features.e2eeMedia): the server never sees inside
}
SEALED_MAGIC = b"VLENC1\n"
EXEC_MAGIC = (b"MZ", b"\x7fELF", b"#!", b"\xfe\xed\xfa\xce", b"\xfe\xed\xfa\xcf", b"\xce\xfa\xed\xfe", b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe", b"\x00asm")

def family(head: bytes) -> str | None:
    if head.startswith(SEALED_MAGIC): return "sealed"      # before the rest: what follows is random-looking bytes
    if any(head.startswith(m) for m in EXEC_MAGIC): return "exec"
    if head.startswith(b"\xff\xd8\xff"): return "jpeg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"): return "png"
    if head[:6] in (b"GIF87a", b"GIF89a"): return "gif"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP": return "webp"
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE": return "wav"
    if head[4:8] == b"ftyp": return "ftyp"
    if head.startswith(b"\x1a\x45\xdf\xa3"): return "ebml"
    if head.startswith(b"ID3") or head[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"): return "mp3"
    if head.startswith(b"OggS"): return "ogg"
    if head.startswith(b"%PDF-"): return "pdf"
    if head.startswith(b"PK\x03\x04"): return "zip"
    if b"\x00" not in head[:4096]:
        try: codecs.getincrementaldecoder("utf-8")().decode(head[:4096]); return "text"      # a letter cut at the end (Hindi: three bytes) is still text
        except UnicodeDecodeError: return None
    return None

def ext_of(name: str) -> str: return name.rsplit(".", 1)[-1].lower() if "." in name else ""

def probe_duration(path: str) -> float | None:
    if not FFPROBE: return None
    try:
        out = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "json", path], capture_output=True, timeout=20, text=True)
        return float(json.loads(out.stdout or "{}").get("format", {}).get("duration"))
    except Exception: return None

def part_path(sid: str) -> str: return os.path.join(PART_DIR, f"{sid}.part")

# With MEDIA_BACKEND=s3 the chunks of an unfinished upload lie in the bucket, so any host can take the next one and finish.
# kv ns "upload_parts", key = the session: {"names": every object ever tried (written down before it is sent), "parts": those that count, in order}.
PARTS, LAST = "upload_parts", "upload_last"      # LAST: per person, when a chunk last came

def new_part(sid: str):
    from . import storage
    if not storage.is_s3(): open(part_path(sid), "wb").close()

def _shared(db: Session, s: M.UploadSession) -> bool:
    """An upload that began on this host's disk (before S3 was on) ends there."""
    from . import storage
    return storage.is_s3() and (s.received == 0 or db.get(M.KV, (PARTS, s.id)) is not None)

def _store_shared(db: Session, s: M.UploadSession, offset: int, data: bytes):
    from . import storage
    from .kvutil import kv_lock, kv_put
    sid, name = s.id, f"up-{s.id}-{offset}-{hashlib.sha256(data).hexdigest()[:12]}"
    k = kv_lock(db, PARTS, sid, {"names": [], "parts": []})
    if name not in k.value["names"]: k.value = {**k.value, "names": [*k.value["names"], name]}
    db.commit()                                    # neither the row nor a connection is held while S3 answers
    try: storage.put_part(name, data)
    except Exception: raise HTTPException(429, "Couldn't store this part, try again in a moment", headers={"Retry-After": "5"})      # 429: apps read 503 as maintenance
    s = db.scalar(select(M.UploadSession).where(M.UploadSession.id == sid).with_for_update().execution_options(populate_existing=True))
    if not s: storage.erase([name], db); db.commit(); raise HTTPException(404, "Upload not found")      # cancelled meanwhile
    if s.done: storage.erase([name], db); db.commit()      # it came after complete() had removed the chunks
    if s.done or s.received != offset: return JSONResponse({"detail": "Out-of-order chunk — resume from `received`", "received": s.received}, status_code=409)
    k = kv_lock(db, PARTS, sid); k.value = {**k.value, "parts": [*k.value["parts"], name]}
    s.received += len(data); kv_put(db, LAST, s.owner_id, {"at": M.now_ms()}); db.commit()
    return {"received": s.received}

def _erase_shared(db: Session, sid: str):
    """The caller commits. What S3 refuses to delete is queued there and tried again (storage.erase)."""
    k = db.get(M.KV, (PARTS, sid))
    from . import storage
    if not k or not storage.is_s3(): return      # S3 switched off: the list stays, and the clean-up finds the chunks once it is on again
    storage.erase(k.value.get("names") or [], db); db.delete(k)

def get_session(db: Session, sid: str, u: M.User) -> M.UploadSession:
    s = db.get(M.UploadSession, sid)
    if not s or s.owner_id != u.id: raise HTTPException(404, "Upload not found")
    return s

def drop(db: Session, s: M.UploadSession):
    try: os.remove(part_path(s.id))
    except FileNotFoundError: pass
    _erase_shared(db, s.id); db.delete(s); db.commit()

class UploadIn(BaseModel):
    filename: str = Field(min_length=1, max_length=200); size: int = Field(gt=0); mime: str = Field(default="", max_length=100)
    sha256: str | None = Field(default=None, pattern=r"^[0-9a-fA-F]{64}$"); durationSec: float | None = Field(default=None, ge=0)
    videoType: Literal["shorts", "story", "vlog", "promotion", "job", "other"] | None = None      # asked before any byte comes: on, and not too long by the declared length
    mode: Literal["hush", "glow"] | None = None      # R96: which section it is for; an admin may give each its own maximum (config mode layer)
    usedIds: list[str] | None = Field(default=None, max_length=100)      # the kept files a picture was put together from on the phone; older apps send none
@router.post("/uploads")
def start(b: UploadIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    from . import transfer_limits as TL
    from .avatar_use import used_in
    made = used_in(db, u.id, b.usedIds)      # before the lock; the ids themselves are not kept and the answer is the same either way
    db.execute(select(M.User.id).where(M.User.id == u.id).with_for_update())   # serialise this user's reservations (quota can't be overshot in parallel)
    TL.check(db, u, b.size, PART_DIR, b.mode)
    open_n = db.scalar(select(func.count()).select_from(M.UploadSession).where(M.UploadSession.owner_id == u.id, M.UploadSession.done == False))  # noqa: E712
    if b.size > BIG and db.scalar(select(func.count()).select_from(M.UploadSession).where(M.UploadSession.owner_id == u.id, M.UploadSession.done == False, M.UploadSession.size > BIG)) >= MAX_OPEN_BIG:  # noqa: E712
        raise HTTPException(429, "Finish one of your large uploads first", headers={"Retry-After": "3600"})
    from .user_app import setting as _ua
    open_max = max(1, min(int(_ua(db, "limits.uploadOpenSessions", u) or MAX_OPEN_SESSIONS), 100))
    if open_n >= open_max: raise HTTPException(429, "Too many unfinished uploads — finish or wait for them to expire", headers={"Retry-After": "3600"})
    ext = ext_of(b.filename)
    if ext not in ALLOWED: raise HTTPException(415, "This file type isn't allowed")
    kind, mime, _ = ALLOWED[ext]
    if kind == "image" and b.size > MAX_IMAGE: raise HTTPException(413, "This photo is too large. The most is 100 MB.")
    if kind == "sealed":
        from .realtime import feature
        if not feature(db, u, "e2eeMedia"): raise HTTPException(403, "Encrypted photos and videos are turned off")
    if b.videoType: type_check(db, u, b.videoType, b.durationSec if kind == "video" else None)
    name = os.path.basename(b.filename.replace("\\", "/"))[:200]
    s = M.UploadSession(owner_id=u.id, filename=name, ext=ext, mime=mime, kind=kind, size=b.size, sha256=(b.sha256 or "").lower() or None, duration_sec=b.durationSec)
    db.add(s)
    if b.mode or made: db.flush(); db.add(M.KV(ns="upload_mode", key=s.id, value={"mode": b.mode, **({"made": True} if made else {})}))   # the same section's maximum is asked again at completion
    db.commit(); new_part(s.id)
    return {"uploadId": s.id, "chunkSize": CHUNK, "received": 0}

async def _chunk_body(req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)) -> bytes:
    """The bytes, before any lock: a slow phone holds neither a row nor a database connection while it sends."""
    await run_in_threadpool(db.commit)
    return await req.body()

@router.put("/uploads/{sid}/chunk")
def chunk(sid: str, offset: int, req: Request, data: bytes = Depends(_chunk_body), u: M.User = Depends(current_user), db: Session = Depends(get_db)):      # not async: waiting for the row would stop the whole process
    get_session(db, sid, u)
    # row lock serialises concurrent PUTs (client retries) so two requests can't both pass the offset check and append
    s = db.scalar(select(M.UploadSession).where(M.UploadSession.id == sid).with_for_update().execution_options(populate_existing=True))
    if not s: raise HTTPException(404, "Upload not found")      # cleaned up while this waited
    if s.done: raise HTTPException(409, "Upload already complete")
    if offset != s.received: return JSONResponse({"detail": "Out-of-order chunk — resume from `received`", "received": s.received}, status_code=409)
    if not data: raise HTTPException(400, "Empty chunk")
    want = (req.headers.get("x-chunk-sha256") or "").lower()
    if not want and s.size > BIG: raise HTTPException(400, "Files over 4 GB need X-Chunk-SHA256 on every chunk")   # vibeloop2 MED 1: no whole-file pass then   # R96: optional per-chunk checksum; a bad chunk writes nothing, resume from `received`
    if want and hashlib.sha256(data).hexdigest() != want:
        return JSONResponse({"detail": "Chunk checksum mismatch — send this chunk again", "received": s.received}, status_code=422)
    if len(data) > CHUNK + CHUNK_SLACK: raise HTTPException(413, "Chunk too large")
    if s.received + len(data) > s.size: raise HTTPException(400, "More bytes than the declared size")
    if offset == 0:
        fam = family(data[:4096])
        if fam == "exec" or fam != ALLOWED[s.ext][2]:
            audit(db, u.handle, "upload.rejected", f"{s.id} {s.filename} magic={fam}"); drop(db, s)
            raise HTTPException(415, "File contents don't match an allowed type")
    if _shared(db, s): return _store_shared(db, s, offset, data)
    if not os.path.exists(part_path(s.id)):      # S3 was switched off meanwhile
        if s.received: raise HTTPException(404, "Upload not found")      # the app starts again
        open(part_path(s.id), "wb").close()
    with open(part_path(s.id), "r+b") as f: f.seek(offset); f.write(data); f.truncate()
    from .kvutil import kv_put
    s.received += len(data); kv_put(db, LAST, s.owner_id, {"at": M.now_ms()}); db.commit()
    return {"received": s.received}

@router.get("/uploads/{sid}")
def status(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = get_session(db, sid, u); return {"received": s.received, "size": s.size, "done": s.done}

@router.post("/uploads/{sid}/complete")
def complete(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = get_session(db, sid, u)
    if s.done and s.media_id:
        mf = db.get(M.MediaFile, s.media_id); return media_out(mf, s.ext)
    if s.received != s.size: return JSONResponse({"detail": "Upload incomplete", "received": s.received}, status_code=409)
    # One finisher at a time: a client that timed out retries while the first call is still hashing. A row with a time, not a lock: joining, checking and
    # reading a big file takes minutes, and nothing is held meanwhile. 429, not 503: apps read 503 as maintenance.
    from .kvutil import kv_lock
    k = kv_lock(db, FIN, sid, {})
    if finishing(k): db.rollback(); raise HTTPException(429, "Still finishing this upload, try again in a moment", headers={"Retry-After": "5"})
    token, stop = secrets.token_hex(8), threading.Event(); k.value = {"at": M.now_ms(), "token": token}; db.commit()
    threading.Thread(target=_still, args=(sid, token, stop), daemon=True).start()
    try: return _complete(db, sid, u)
    finally: stop.set(); db.rollback(); _mark(db, sid, token, over=True)

# kv ns "upload_fin", key = the session: {"at", "token", "over"}. Marked over, not deleted: a retry may be waiting for the row. The hourly clean-up deletes it.
FIN, FIN_MS = "upload_fin", 10 * 60_000      # a finisher that died: the next one may begin after this
def finishing(k: M.KV | None) -> bool: v = (k.value if k else None) or {}; return not v.get("over") and v.get("at", 0) > M.now_ms() - FIN_MS

def _mark(db: Session, sid: str, token: str, over: bool = False) -> bool:
    k = db.get(M.KV, (FIN, sid), with_for_update=True, populate_existing=True); ours = bool(k and k.value.get("token") == token and not k.value.get("over"))
    if ours: k.value = {"at": M.now_ms(), "token": token, "over": over}
    db.commit(); return ours

def _still(sid: str, token: str, stop: threading.Event):
    """While the finisher works its time is renewed, also during one long step."""
    while not stop.wait(FIN_MS / 4000):
        try:
            with SessionLocal() as db:
                if stop.is_set() or not _mark(db, sid, token): return
        except Exception as e: log.warning("upload finisher not renewed (%s)", type(e).__name__)

def _complete(db: Session, sid: str, u: M.User):
    s = db.get(M.UploadSession, sid, populate_existing=True)   # it may have finished between the read above and our turn
    if not s: raise HTTPException(404, "Upload not found")
    if s.done and s.media_id: return media_out(db.get(M.MediaFile, s.media_id), s.ext)
    from . import transfer_limits as TL
    _v = (db.get(M.KV, ("upload_mode", s.id)) or M.KV(value={})).value; _m, made = _v.get("mode"), _v.get("made")
    if s.size > TL.upload_cap(db, u, _m):   # R96: an admin lowering the maximum applies to uploads not finished yet
        audit(db, u.handle, "upload.over_limit", f"{s.id} {s.size}B"); drop(db, s)
        raise HTTPException(413, "This file is now over the upload limit set by the admins")
    path = part_path(s.id)
    if (parts := db.get(M.KV, (PARTS, s.id), populate_existing=True)) and parts.value["parts"]:      # none: S3 refused the first chunk, was switched off, and the file is on this disk
        from . import storage
        db.commit()
        try: storage.join_parts(parts.value["parts"], path)
        except Exception: raise HTTPException(429, "Still finishing this upload, try again in a moment", headers={"Retry-After": "5"})
    db.commit()
    if not os.path.exists(path):   # an earlier finish moved the file and died before saving: the client starts again
        drop(db, s); raise HTTPException(404, "Upload not found")
    if os.path.getsize(path) != s.size: drop(db, s); raise HTTPException(400, "The stored file isn't the declared size — upload again")   # R96 final size check
    with open(path, "rb") as f: fam = family(f.read(4096))      # again on the whole start: a first chunk of one byte says little
    if fam != ALLOWED[s.ext][2]:
        audit(db, u.handle, "upload.rejected", f"{s.id} {s.filename} magic={fam}"); drop(db, s)
        raise HTTPException(415, "File contents don't match an allowed type")
    if s.sha256 and s.size <= BIG:   # above BIG every chunk was hashed on arrival: no minutes-long pass inside the request
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for blk in iter(lambda: f.read(1 << 20), b""): h.update(blk)
        if h.hexdigest() != s.sha256: drop(db, s); raise HTTPException(400, "Checksum mismatch — upload again")
    if ALLOWED[s.ext][2] == "zip":   # zip/docx/xlsx/pptx: traversal, bomb and nesting checks before anything else sees it
        from .archive_check import inspect
        cap = TL.upload_cap(db, u, _m); db.commit()
        if (why := inspect(path, s.ext, max_total=max(2 * 1024 ** 3, min(2 * cap, 200 * 10 ** 9)))):
            audit(db, u.handle, "upload.archive_refused", f"{s.id} {s.filename} {why}"); drop(db, s)
            raise HTTPException(422, f"This archive can't be uploaded: {why}")
    from . import virus_scan as VS
    if s.kind == "file" and VS.address():      # OFF until a scanner is set up
        if VS.too_big(s.size): audit(db, u.handle, "upload.not_scanned", f"{s.id} {s.size}B")
        else:
            try: bad = VS.scan(path)
            except VS.Unavailable as e:
                log.warning("virus scanner gave no verdict: %s", e)
                raise HTTPException(429, "This file can't be checked right now, try again in a moment", headers={"Retry-After": "30"})      # the upload stays; never shared unchecked
            if bad:
                audit(db, u.handle, "upload.virus", f"{s.id} {s.filename} {bad}"); drop(db, s)
                raise HTTPException(422, "This file can't be uploaded: our virus check found a problem in it")
    dur = None
    if s.kind == "video": dur = probe_duration(path) or s.duration_sec
    mid = secrets.token_hex(12); final = os.path.join(MEDIA_DIR, f"{mid}.{s.ext}"); os.replace(path, final)
    from .media_privacy import strip_file
    from .routes_trust import on_new_media, sha256_file
    sha = sha256_file(final)      # the blocklist knows the original bytes
    from . import edited_signs as ES
    says = ES.at_upload(db, u, final, s.mime)      # what the file itself says, before its notes go (editedSigns, OFF)
    strip_file(final, s.mime); ES.put_mark(db, u, final, s.mime, says); size = os.path.getsize(final)   # then EXIF/GPS removed (v7 §14)
    s = db.get(M.UploadSession, sid, with_for_update=True, populate_existing=True)
    if not s or s.done:      # cancelled meanwhile, or somebody else finished it
        os.remove(final)
        if s and s.media_id: return media_out(db.get(M.MediaFile, s.media_id), s.ext)
        raise HTTPException(404, "Upload not found")
    mf = M.MediaFile(id=mid, owner_id=u.id, mime=s.mime, size=size, kind=s.kind, name=s.filename, duration_sec=dur)
    db.add(mf); ES.keep(db, mf, says); on_new_media(db, mf, final, u, sha)
    if made:
        from . import avatar_use as U
        U.mark(db, u.id, mid, U.MADE)      # put together on the phone from something a machine made: the post says so (ai_label.py)
    s.done, s.media_id = True, mid
    ext, mime = s.ext, s.mime
    audit(db, u.handle, "upload.complete", f"{mid} {mime} {s.size}B"); db.commit()
    _erase_shared(db, sid); db.commit()
    from . import storage
    storage.commit(os.path.join(MEDIA_DIR, f"{mid}.{ext}"), f"{mid}.{ext}", mime)   # s3 mode: row first, then the bucket; a retry of /complete is already idempotent
    return media_out(mf, ext)

def media_out(mf: M.MediaFile, ext: str) -> dict:
    return {"url": f"/media/{mf.id}.{ext}", "kind": mf.kind, "mime": mf.mime, "size": mf.size, "name": mf.name, "durationSec": mf.duration_sec}

def check_video_length(mf: M.MediaFile | None, limit: int = MAX_VIDEO_SEC):
    """Posts/Blinks: videos must be ≤ 60 s (ffprobe when installed, else client-declared duration)."""
    if mf and mf.kind == "video" and mf.duration_sec and mf.duration_sec > limit + 0.5:
        raise HTTPException(400, f"Videos for posts and Blinks must be {limit} seconds or shorter")

def type_check(db: Session, u: M.User, video_type: str, seconds: float | None):
    """Before an upload: this video type is on, and the length (declared, or measured) fits it. The post checks again with the measured length."""
    from .config_resolver import resolve
    from .user_app import video_limit
    mx = video_limit(resolve(db, u), video_type)
    if seconds and seconds > mx + 0.5: raise HTTPException(400, f"{video_type.capitalize()} videos must be {mx} seconds or shorter")

def check_post_video(mf: M.MediaFile | None, edit, fmt: str | None, short_max: int, full_max: int, min_sec: int = 1):
    """vlq #378: a video Drop is a Short (Flick, ≤ short_max) or a Full video (≤ full_max), measured AFTER trim and speed —
    a longer source is fine when the trimmed window fits (the render worker cuts it). Measured duration (ffprobe) wins over
    the client's claim; without a measurement the trim window is used."""
    if not mf or mf.kind != "video": return
    src = float(mf.duration_sec or 0)
    if edit is not None:
        end = (min(edit.trimEnd, src) if edit.trimEnd else src) if src else edit.trimEnd   # trimEnd 0 = to the end
        eff = max(0.0, end - edit.trimStart) / float(edit.speed or 1)
    else: eff = src
    limit = short_max if fmt == "short" else full_max if fmt == "full" else min(full_max, max(short_max, full_max))
    if eff and eff > limit + 0.5:
        what = "Flicks" if fmt == "short" else "Videos"
        raise HTTPException(400, f"{what} can be up to {limit} seconds — trim it (it is {round(eff)} s now)")
    if eff and eff < min_sec - 0.05: raise HTTPException(400, f"Videos must be at least {min_sec} seconds")

def media_for(db: Session, url: str | None) -> M.MediaFile | None:
    if not url or not url.startswith("/media/"): return None
    return db.get(M.MediaFile, url.split("/")[-1].split(".")[0])

def cleanup_abandoned(max_age_ms: int = 24 * 3600_000) -> int:
    """At startup and every hour: drop unfinished upload sessions older than 24 h and their partial files; and chunks in the bucket whose session is done or gone (an erased account)."""
    from .kvutil import kv_lock, kv_ms
    from .server_bridge import sweep; sweep()
    db = SessionLocal(); n = 0
    try:
        now = M.now_ms(); busy = {k for k, v in db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == LAST)) if (v or {}).get("at", 0) > now - max_age_ms}
        for sid, owner, at in db.execute(select(M.UploadSession.id, M.UploadSession.owner_id, M.UploadSession.at).where(M.UploadSession.done == False, M.UploadSession.at < now - max_age_ms)).all():  # noqa: E712
            if owner in busy and at > now - 7 * 24 * 3600_000: continue      # a big transfer begins all its files at once: while chunks still come, the waiting ones stay (a week at most)
            k = kv_lock(db, FIN, sid, {}); s = None if finishing(k) else db.get(M.UploadSession, sid, populate_existing=True)      # not while complete() is joining it; complete() waits for this row
            if s and not s.done: k.value = {"at": now, "over": True}; drop(db, s); n += 1
            else: db.rollback()
        db.execute(delete(M.KV).where(M.KV.ns.in_((LAST, FIN)), kv_ms("at") < now - max_age_ms).execution_options(synchronize_session=False)); db.commit()
        for key in db.scalars(select(M.KV.key).outerjoin(M.UploadSession, M.UploadSession.id == M.KV.key).where(M.KV.ns == PARTS, (M.UploadSession.id == None) | (M.UploadSession.done == True))).all():  # noqa: E711, E712
            _erase_shared(db, key); db.commit()
    except Exception: db.rollback(); logging.getLogger("vibeloop").exception("unfinished uploads weren't cleaned up")
    finally: db.close()
    return n

# ---------- admin ----------
from .security import require
@router.get("/admin/uploads")
def admin_uploads(q: str = "", limit: int = 100, a: M.User = Depends(perm("ops")), db: Session = Depends(get_db)):
    s = select(M.MediaFile).order_by(M.MediaFile.at.desc()).limit(max(1, min(limit, 100)))
    if q: s = s.where((M.MediaFile.name.ilike(f"%{q[:100]}%")) | (M.MediaFile.id.ilike(f"%{q[:100]}%")))
    out = []; rows = db.scalars(s).all()
    _people = db.scalars(select(M.User).where(M.User.id.in_({m.owner_id for m in rows}))).all() if rows else []      # held in a name: SQLAlchemy forgets rows nobody holds, and then asks for each one again
    for m in rows:
        owner = db.get(M.User, m.owner_id)
        out.append({"id": m.id, "name": m.name, "kind": m.kind, "mime": m.mime, "size": m.size, "owner": owner.handle if owner else None, "at": m.at,
                    "url": f"/media/{m.id}.{ALL_EXT.get(m.mime, 'bin')}", "durationSec": m.duration_sec})
    return out
ALL_EXT = {**{v[1]: k for k, v in ALLOWED.items()}, "image/jpeg": "jpg"}
