"""Films, photos and recordings uploaded before uploads were cleaned can still say where they were made. This tool for operators finds them and cleans them.
NOTHING CALLS IT. It changes files only with --apply AND MEDIA_POSITIONS_APPLY=1, which is the owner's decision. Runbook: docs/operations/MEDIA_STORAGE.md.

  python -m app.media_positions                 # counts; changes nothing (with MEDIA_BACKEND=s3 every file is downloaded once to look at it)
  python -m app.media_positions --status        # how far the cleaning is
  python -m app.media_positions --apply         # cleans the next 50 files (--limit), one at a time; the next run continues there
  python -m app.media_positions --apply --again # tries those that failed again

Ctrl-C or SIGTERM stops after the file in hand. Every file is cleaned as a copy; the copy is checked (same picture, same sound, same length, no position), and only then does
it take the place of the original. Left alone: files under an evidence hold, held back or blocked ones. A bucket that keeps old versions keeps the old file too: see the runbook."""
import argparse, json, mmap, os, shutil, signal, struct, subprocess, sys
from sqlalchemy import or_, select
from . import models as M, storage
from .db import SessionLocal
from .media_privacy import strip_file, strip_image

TYPES = ("image/jpeg", "image/png", "image/webp")
OWNER_GONE = "owner deleted"      # routes_trust.erase_user


# ---------- one file ----------
def _turned(b: bytes) -> int:
    """How a JPEG says it is to be turned (EXIF orientation, 1 = not at all)."""
    i = 2
    while i + 10 <= len(b) and b[i] == 0xFF and b[i + 1] not in (0xDA, 0xD9):
        n = struct.unpack(">H", b[i + 2:i + 4])[0]; t = b[i + 10:i + 2 + n]
        if b[i + 1] == 0xE1 and b[i + 4:i + 10] == b"Exif\0\0" and len(t) >= 8:
            e = "<" if t[:2] == b"II" else ">"; at = struct.unpack(e + "I", t[4:8])[0]
            if at + 2 > len(t): return 1
            for k in range(struct.unpack(e + "H", t[at:at + 2])[0]):
                f = t[at + 2 + 12 * k:at + 14 + 12 * k]
                if len(f) == 12 and struct.unpack(e + "H", f[:2])[0] == 0x0112:
                    v = struct.unpack(e + "H", f[8:10])[0]; return v if 1 <= v <= 8 else 1
            return 1
        i += 2 + n
    return 1

def clean_image(b: bytes, mime: str) -> bytes:
    """Like an upload, but a JPEG keeps the way it is turned: people know this picture the right way up."""
    out = strip_image(b, mime)
    if mime != "image/jpeg" or out == b or (t := _turned(b)) == 1: return out
    tiff = b"MM\0*" + struct.pack(">IHHHIHHI", 8, 1, 0x0112, 3, 1, t, 0, 0)
    return out[:2] + b"\xff\xe1" + struct.pack(">H", 8 + len(tiff)) + b"Exif\0\0" + tiff + out[2:]

def probe(path: str) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", path], capture_output=True, timeout=120)
    if r.returncode: raise RuntimeError("ffprobe can't read it")
    return json.loads(r.stdout)

def _film_tells(path: str, mime: str, p: dict) -> bool:
    if any(s.get("codec_type") not in ("video", "audio") for s in p["streams"]): return True      # tracks with a position for every second
    keys = {k.lower() for x in (p["format"], *p["streams"]) for k in x.get("tags") or {}}
    if any("location" in k or k == "xyz" for k in keys) or (mime == "audio/mp4" and "title" in keys): return True      # phones name a recording after the place
    with open(path, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as m: return m.find(b"GPSLatitude") >= 0

def tells(path: str, mime: str) -> bool:
    """Is there something in it the cleaning would take away?"""
    if mime.startswith("image/"):
        with open(path, "rb") as f: b = f.read()
        return clean_image(b, mime) != b
    return _film_tells(path, mime, probe(path))

def _same(a: dict, b: dict) -> bool:
    def look(p): return sorted((s["codec_type"], s.get("codec_name"), s.get("width"), s.get("height")) for s in p["streams"] if s.get("codec_type") in ("video", "audio") and not (s.get("disposition") or {}).get("attached_pic"))
    return look(a) == look(b) and abs(float(a["format"].get("duration") or 0) - float(b["format"].get("duration") or 0)) <= 0.5

def clean_copy(src: str, copy: str, mime: str) -> None:
    """Writes the cleaned copy, or raises. `src` is only read."""
    if mime.startswith("image/"):
        with open(src, "rb") as f: b = f.read()
        out = clean_image(b, mime)
        if strip_image(out, mime) != strip_image(b, mime) or not out: raise RuntimeError("the picture would change")
        with open(copy, "wb") as f: f.write(out)
        return
    shutil.copyfile(src, copy); strip_file(copy, mime); p = probe(copy)
    if not _same(probe(src), p): raise RuntimeError("picture, sound or length differ")
    if _film_tells(copy, mime, p): raise RuntimeError("a position is left")


# ---------- how far we are ----------
def _dir() -> str: d = os.path.join(storage._media_dir(), ".positions"); os.makedirs(d, exist_ok=True); return d

def state() -> dict:
    try:
        with open(os.path.join(_dir(), "state.json"), encoding="utf-8") as f: return json.load(f)
    except FileNotFoundError: return {"after": "", "looked": 0, "cleaned": 0, "failed": {}, "last": []}

def _save(s: dict) -> None:
    p = os.path.join(_dir(), "state.json")
    with open(p + ".tmp", "w", encoding="utf-8") as f: json.dump(s, f)
    os.replace(p + ".tmp", p)


# ---------- all files ----------
def _wanted(): return or_(M.MediaFile.mime.in_(TYPES), M.MediaFile.mime.startswith("video/"), M.MediaFile.mime == "audio/mp4")

def _next(after: str, n: int) -> list[str]:
    with SessionLocal() as db: return list(db.scalars(select(M.MediaFile.id).where(M.MediaFile.id > after, M.MediaFile.scan_status == "clean", _wanted()).order_by(M.MediaFile.id).limit(n)))

def _gone(mf) -> bool: return mf is None or mf.scan_note == OWNER_GONE or not mf.size

def _open(name: str) -> tuple[str | None, str | None]:
    """(path to read, temp copy to release)"""
    p = os.path.join(storage._media_dir(), name)
    if os.path.isfile(p): return p, None
    t = storage.fetch_temp(name)
    if not t and storage.is_s3() and storage._remote_size(storage._key(name)) is not None: raise RuntimeError("the bucket didn't hand it over")
    return t, t

def look(mid: str) -> str:
    """Reads only: yes | no | skipped | missing."""
    from .child_safety import media_on_hold
    from .routes_trust import media_name
    with SessionLocal() as db:
        mf = db.get(M.MediaFile, mid)
        if _gone(mf) or media_on_hold(db, mid): return "skipped"
        name, mime = media_name(mf), mf.mime
    src, tmp = _open(name)
    if not src: return "missing"
    try: return "yes" if tells(src, mime) else "no"
    finally: storage.release_temp(tmp)

def clean(mid: str) -> str:
    """One file: cleaned | no | skipped | missing. The row is locked until the new file stands, so that deleting it waits."""
    from .child_safety import media_on_hold
    from .routes_trust import media_name
    if (r := look(mid)) != "yes": return r
    with SessionLocal() as db:
        mf = db.get(M.MediaFile, mid); name, mime = media_name(mf), mf.mime
        src, tmp = _open(name); copy = os.path.join(_dir(), name)
        if not src: return "missing"
        fd = None
        try:
            if shutil.disk_usage(_dir()).free < 3 * os.path.getsize(src) + (1 << 30): raise RuntimeError("too little room on the disk")
            clean_copy(src, copy, mime); db.rollback()      # the long part is done without a lock
            mf = db.scalar(select(M.MediaFile).where(M.MediaFile.id == mid).with_for_update())
            if _gone(mf) or mf.scan_status != "clean" or media_on_hold(db, mid): return "skipped"
            here = os.path.join(storage._media_dir(), name)
            if os.path.isfile(here):
                fd = os.open(here, os.O_RDONLY)
                if not storage._try_lock(fd): raise RuntimeError("being copied to the bucket")
            elif not tmp or not storage.exists(name): return "missing"
            if storage.is_s3():
                storage.push(copy, name, mime, evict=False, known_new=True)
                if storage._remote_size(storage._key(name)) != os.path.getsize(copy): raise RuntimeError("the bucket has another size")
            mf.size = os.path.getsize(copy)
            if fd is not None:
                shutil.copymode(here, copy); os.replace(copy, here)
            db.commit(); return "cleaned"
        finally:
            if fd is not None: os.close(fd)
            if os.path.exists(copy): os.remove(copy)
            storage.release_temp(tmp)

def still_wanted(ids: list[str]) -> None:
    """Deleted by its owner in the very moment it was put back: deleted again."""
    from .child_safety import media_on_hold
    from .routes_trust import media_name
    with SessionLocal() as db:
        for x in ids:
            mid = x.split(".")[0]; mf = db.get(M.MediaFile, mid)
            if _gone(mf) and not media_on_hold(db, mid): storage.erase([media_name(mf) if mf else x], db)
        db.commit()


# ---------- the tool ----------
_stop = False
def _halt(*_):
    global _stop
    _stop = True

def count(limit: int | None) -> int:
    n = {"yes": 0, "no": 0, "skipped": 0, "missing": 0, "failed": 0}; after = ""
    while not _stop and (ids := _next(after, min(200, limit - sum(n.values())) if limit else 200)):
        for mid in ids:
            if _stop: break
            try: n[look(mid)] += 1
            except Exception as e: n["failed"] += 1; print(f"can't read {mid}: {type(e).__name__}: {e}", file=sys.stderr)
        after = ids[-1]
        if limit and sum(n.values()) >= limit: break
    print(("STOPPED EARLY · " if _stop else "") + f"nothing changed · to clean {n['yes']} · clean {n['no']} · left alone {n['skipped']} · no file {n['missing']} · unreadable {n['failed']}")
    return 1 if n["failed"] else 0

def apply(limit: int, again: bool) -> int:
    s = state(); still_wanted(s["last"]); s["last"] = []; bad = 0
    ids = list(s["failed"])[:limit] if again else _next(s["after"], limit)
    from .routes_trust import media_name
    for mid in ids:
        if _stop: break
        try:
            r = clean(mid); s["failed"].pop(mid, None)
            if r == "cleaned":
                s["cleaned"] += 1
                with SessionLocal() as db: mf = db.get(M.MediaFile, mid); s["last"].append(media_name(mf) if mf else mid)
        except Exception as e: bad += 1; s["failed"][mid] = f"{type(e).__name__}: {str(e)[:120]}"; print(f"left as it was {mid}: {s['failed'][mid]}", file=sys.stderr)
        if not again: s["after"] = mid; s["looked"] += 1
        _save(s)
    still_wanted(s["last"])
    print(f"looked at {s['looked']} · cleaned {s['cleaned']} · failed {len(s['failed'])} · " + ("that was the last" if not again and not _stop and len(ids) < limit else "run it again to go on"))
    return 1 if bad else 0

def main(argv=None) -> int:
    global _stop
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true"); ap.add_argument("--again", action="store_true"); ap.add_argument("--status", action="store_true"); ap.add_argument("--limit", type=int)
    a = ap.parse_args(argv); _stop = False
    if a.limit is not None and a.limit < 1: ap.error("--limit starts at 1")
    if a.status: print(json.dumps(state(), indent=1)); return 0
    if a.again and not a.apply: ap.error("--again goes with --apply")
    if a.apply and os.environ.get("MEDIA_POSITIONS_APPLY") != "1": print("OFF: changing files needs the owner's word and MEDIA_POSITIONS_APPLY=1. Nothing changed.", file=sys.stderr); return 2
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")): print("ffmpeg and ffprobe are needed. Nothing changed.", file=sys.stderr); return 2
    was = {x: signal.signal(x, _halt) for x in (signal.SIGINT, signal.SIGTERM)}
    try:
        if not a.apply: return count(a.limit)
        with open(os.path.join(_dir(), "lock"), "a") as f:
            if not storage._try_lock(f.fileno()): print("Already running. Nothing changed.", file=sys.stderr); return 2
            return apply(a.limit or 50, a.again)
    finally:
        for x, h in was.items(): signal.signal(x, h)


if __name__ == "__main__":
    sys.exit(main())
