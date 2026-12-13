"""Smaller copies of pictures: GET /media/<name>?w=<pixels>. Switch: features.mediaSizes (OFF).
serve() decides who may open the file, exactly as for the full picture, and only then asks here. A copy is made by FFmpeg (as videos are) when first asked for, in three fixed
sizes, and stored: on disk in MEDIA_DIR/.sizes, or in the bucket. It has no row and no address of its own, and storage deletes it with the picture.
Whatever can't be made smaller (already small, moving, unreadable) gets an empty copy once, meaning "send the full picture". Busy or without FFmpeg: the full picture too."""
import logging, os, re, secrets, shutil, subprocess, threading, time
from sqlalchemy.orm import Session
from . import models as M, storage

log = logging.getLogger("vibeloop")
SIZES = (160, 720, 1280)      # pixels of the shorter side (the app's lib/sized.ts asks for these)
KINDS = {"image/jpeg": ("jpeg_pipe", ["-q:v", "3"]), "image/png": ("png_pipe", []), "image/webp": ("webp_pipe", ["-quality", "82"])}
NAME = re.compile(r"([A-Za-z0-9]{1,40})\.(jpe?g|png|webp)")
EXT = {"image/jpeg": ("jpg", "jpeg"), "image/png": ("png",), "image/webp": ("webp",)}
TIMEOUT, MAX_PIXELS = 8, 60_000_000
_room = threading.BoundedSemaphore(2)      # per process: pictures never take every core
_known: dict[str, bool] = {}               # bucket only: copy → has a picture in it; saves asking the bucket every time
_on = [0.0, False]

def names(name: str) -> list[str]:
    m = NAME.fullmatch(name); return [f"{m[1]}_{w}.{m[2]}" for w in SIZES] if m else []

def path(copy: str) -> str:
    p = storage.inside(os.path.join(storage._media_dir(), ".sizes"), copy)
    if p is None: raise ValueError("bad size name")
    return p

def forget(name: str) -> None:
    for c in names(name): storage._quiet_remove(path(c)); _known.pop(c, None)

def _switched_on(db: Session) -> bool:
    if time.time() - _on[0] > 30:
        from .realtime import feature
        _on[:] = [time.time(), feature(db, None, "mediaSizes")]
    return _on[1]

def _stored(copy: str) -> bool | None:
    """True: there is a smaller picture. False: send the full one. None: not made yet."""
    if not storage.is_s3():
        try: return os.path.getsize(path(copy)) > 0
        except OSError: return None
    if copy not in _known:
        n = storage._remote_size(storage._key(copy))
        if n is None: return None
        if len(_known) > 100_000: _known.clear()
        _known[copy] = n > 0
    return _known[copy]

def _moving(src: str) -> bool:
    with open(src, "rb") as f: head = f.read(65536)
    return b"acTL" in head or (head[8:12] == b"WEBP" and b"ANIM" in head[:256])

def _make(src: str, out: str, mime: str, w: int) -> None:
    """Writes `out`: the smaller picture, or nothing in it when there is no gain."""
    ff, (demux, q) = shutil.which("ffmpeg"), KINDS[mime]; ext = out.rsplit(".", 1)[1]; tmp = f"{out}.{secrets.token_hex(4)}.{ext}"
    vf = f"scale=w='if(gt(iw,ih),-1,min({w},iw))':h='if(gt(iw,ih),min({w},ih),-1)'"
    try:
        ok = not _moving(src) and subprocess.run([ff, "-v", "error", "-y", "-nostdin", "-threads", "1", "-max_pixels", str(MAX_PIXELS), "-protocol_whitelist", "file", "-f", demux, "-i", src,
                                                  "-map_metadata", "-1", "-frames:v", "1", "-vf", vf, *q, "-update", "1", "-f", "image2", tmp], capture_output=True, timeout=TIMEOUT).returncode == 0
        if not ok or not os.path.getsize(tmp) or os.path.getsize(tmp) > 0.8 * os.path.getsize(src): open(tmp, "wb").close()
    except (subprocess.TimeoutExpired, OSError): open(tmp, "wb").close()
    os.replace(tmp, out)

def get(db: Session, m: M.MediaFile, name: str, w: int) -> str | None:
    """The stored copy to send instead of `name`, or None: the full picture. Never raises: a picture is always sent."""
    side = next((s for s in SIZES if s >= w), None); mt = NAME.fullmatch(name)
    if not side or not mt or m.mime not in KINDS or mt[2] not in EXT[m.mime]: return None      # in the bucket a PNG also opens as <id>.jpg
    copy = f"{mt[1]}_{side}.{mt[2]}"
    try:
        have = _stored(copy)
        if have is not None: return copy if have else None
        if not shutil.which("ffmpeg") or not _switched_on(db) or not _room.acquire(blocking=False): return None
    except Exception as e:
        log.warning("smaller picture: %s", type(e).__name__); return None
    tmp = None
    try:
        mid, mime = m.id, m.mime; db.close()      # no database connection is held while FFmpeg works
        out = path(copy); os.makedirs(os.path.dirname(out), exist_ok=True)
        tmp = storage.fetch_temp(name) if storage.is_s3() else None; src = tmp or storage.inside(storage._media_dir(), name)
        if not src or not os.path.isfile(src): return None
        _make(src, out, mime, side); good = os.path.getsize(out) > 0
        if storage.is_s3():
            try: storage.client().upload_file(out, storage._bucket(), storage._key(copy), ExtraArgs=storage._upload_args(copy, mime))
            finally: storage._quiet_remove(out)
            _known[copy] = good
        now = db.get(M.MediaFile, mid)
        if now is None or now.scan_status != "clean" or not now.size:      # erased or blocked meanwhile (an erased account's rows stay): only our copies go, the original may be kept as evidence
            forget(name)
            if storage.is_s3(): storage._delete_remote([copy])
            return None
        return copy if good else None
    except Exception as e:
        log.warning("smaller picture: %s", type(e).__name__); return None
    finally:
        _room.release(); storage.release_temp(tmp)
