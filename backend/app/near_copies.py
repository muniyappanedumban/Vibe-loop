"""R71: a photo or video staff removed comes back a little changed (made smaller, saved again, other colours, mirrored, some words on it).
An exact copy is refused already (BlockedHash). Here a file is remembered by how it looks: 256 yes/no answers, "is this point brighter than the next one?".
A new file that looks nearly the same is held and waits for staff in the scan queue (/admin/scan-queue). Nothing is ever deleted by this: two pictures can look alike.
Not found: a small part cut out of the picture, a strongly turned one. A file uploaded in the moment the server stops isn't compared.
Switch features.nearCopies (OFF). FFmpeg reads the pictures; without it nothing happens. Only the answers are kept, never the picture."""
import logging, os, subprocess, time
from concurrent.futures import ThreadPoolExecutor
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import SessionLocal
from .kvutil import kv_ms, kv_put

log = logging.getLogger("vibeloop.near")
BASE["features"].setdefault("nearCopies", False)
NS, HELD, NOTE = "near_copies", "near_held", "waiting for safety check"      # the uploader reads the note: the reason is for staff only (HELD, by media id)
W, H, FRAMES, SAME = 17, 16, 6, 20           # 20 of 256 answers may differ
PLAIN = 40                                   # a plain or evenly shaded picture looks like every other one: not compared
MOST, FRESH, WAITING = 20_000, 60, 200
_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="near")
_known: tuple[float, list] = (0.0, [])


def on(db: Session) -> bool:
    from .config_resolver import resolve
    return resolve(db, None)["features"].get("nearCopies") is True

def look(px: bytes) -> tuple[int, int] | None:
    """One small grey picture → its answers and those of its mirror picture. None: too plain to tell."""
    if len(px) != W * H: return None
    rows = [px[i * W:(i + 1) * W] for i in range(H)]
    def bits(rs): return int("".join("1" if r[x] > r[x + 1] + 1 else "0" for r in rs for x in range(W - 1)), 2)
    a = bits(rows), bits([r[::-1] for r in rows])
    return a if min(x.bit_count() for x in a) >= PLAIN else None

def looks(path: str, kind: str) -> list[tuple[int, int]]:
    """Up to FRAMES pictures of a file: the photo itself, or one every two seconds of a video."""
    vf = f"scale={W}:{H}:flags=area,format=gray"; n = 1
    if kind == "video": vf, n = "fps=1/2," + vf, FRAMES
    try: r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-threads", "1", "-max_pixels", "50000000", "-protocol_whitelist", "file", "-i", path, "-an", "-vf", vf, "-frames:v", str(n), "-f", "rawvideo", "-"], capture_output=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired): return []
    return [x for i in range(n) if (x := look(r.stdout[i * W * H:(i + 1) * W * H]))]

def _of(m: M.MediaFile) -> list[tuple[int, int]]:
    from .routes_trust import _media_dir, media_name
    from .storage import fetch_temp, release_temp
    name = media_name(m); path = os.path.join(_media_dir(), name); tmp = None
    if not os.path.isfile(path): path = tmp = fetch_temp(name)
    try: return looks(path, m.kind) if path else []
    finally: release_temp(tmp)


def remember(db: Session, m: M.MediaFile, label: str):
    """With each file staff (or the scanner) put on the blocklist. Also with the switch off, so that it knows them once it is on. Caller commits."""
    if m.kind not in ("image", "video") or not m.sha256: return
    from .session_end import after_commit
    after_commit(db, _pool.submit, _remember, m.id, label)

def _remember(mid: str, label: str):
    with SessionLocal() as db:
        try:
            m = db.get(M.MediaFile, mid)
            if m and db.get(M.BlockedHash, m.sha256) and (x := _of(m)): db.merge(M.KV(ns=NS, key=m.sha256, value={"looks": [[f"{a:x}", f"{b:x}"] for a, b in x], "label": label[:120], "at": M.now_ms()})); db.commit(); forget_cache()
        except Exception: log.exception("a removed file could not be remembered")

def forget(db: Session, sha: str):
    """Taken off the blocklist. Caller commits."""
    if r := db.get(M.KV, (NS, sha)): db.delete(r)
    forget_cache()

def forget_cache():
    global _known
    _known = (0.0, [])

def known(db: Session) -> list[tuple[int, str, str]]:
    global _known
    if time.monotonic() - _known[0] > FRESH or not _known[0]:
        rows = db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == NS).order_by(kv_ms("at").desc()).limit(MOST)).all()
        _known = (time.monotonic(), [(int(q, 16), k, v.get("label") or "") for k, v in rows for pair in v.get("looks") or [] for q in pair])
    return _known[1]

def match(mine: list[tuple[int, int]], removed: list[tuple[int, str, str]]) -> tuple[str, str] | None:
    """(sha256, label) of the removed file one of these pictures looks like. The removed ones are kept mirrored too."""
    return next(((sha, label) for a, _ in mine for b, sha, label in removed if (a ^ b).bit_count() <= SAME), None)


def held(db: Session, mid: str) -> dict | None:
    """Why a file waits, for staff: {"label", "sha256"} of the removed file it looks like. Only staff decide about it, not the scanner."""
    r = db.get(M.KV, (HELD, mid), populate_existing=True); return dict(r.value) if r else None

def decided(db: Session, mid: str):
    if r := db.get(M.KV, (HELD, mid)): db.delete(r)

def check_later(db: Session, m: M.MediaFile):
    """After an upload. The person doesn't wait for it."""
    if m.kind not in ("image", "video") or not on(db): return
    if _pool._work_queue.qsize() > WAITING: log.warning("too many uploads at once: one wasn't compared"); return
    from .session_end import after_commit
    after_commit(db, _pool.submit, check, m.id)

def check(mid: str) -> bool:
    with SessionLocal() as db:
        try:
            m = db.get(M.MediaFile, mid); hit = match(_of(m), known(db)) if m and m.scan_status != "blocked" and known(db) else None
            if not hit: return False
            m = db.get(M.MediaFile, mid, with_for_update=True, populate_existing=True)
            if not m or m.scan_status == "blocked": return False
            from .routes_trust import incident
            from .security import audit
            sha, label = hit; m.scan_status, m.scan_note = "pending", NOTE; kv_put(db, HELD, m.id, {"label": label, "sha256": sha})
            db.execute(delete(M.KV).where(M.KV.ns == HELD, ~select(M.MediaFile.id).where(M.MediaFile.id == M.KV.key).exists()), execution_options={"synchronize_session": False})      # of files deleted since
            if any(k in label.lower() for k in ("csam", "child")): incident(db, "An upload looks like a file removed for child safety", "critical", "near_copy", f"media={m.id} like={sha}", m.owner_id)
            audit(db, "system", "media.near_copy", f"{m.id} {sha[:16]}"); db.commit(); return True
        except Exception: log.exception("an upload could not be compared"); return False
