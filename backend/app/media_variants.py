"""§4 media variants for downloads (vlq #339; completes vibeloop3's #325/#337 media rights).

When a creator allows downloads on a Drop, the render worker makes, per photo/video item:
  wm   a display-size copy (≤1280 px tall) with the watermark BURNED IN (author handle · VibeLoop, bottom-right).
       The free download serves this file, so "free = watermarked" is true of the file itself, not only a label.
  uhd  when the source is ≥1440 px tall, the original becomes PRIVATE (served only through a signed download link)
       and the public Drop shows a ≤1280 px display copy instead, so the high-resolution file can't be taken from
       the public post. UHD and watermark-free downloads stay per-item paid entitlements (media_rights).
No new dependency: the label is drawn with Pillow (already installed with reportlab) and laid over with ffmpeg.
The watermark discourages re-sharing; it can't stop a determined copier (the app says so).
Jobs: KV ns "mvar" (one per post), processed by the existing render worker loop.
"""
import json, logging, os, secrets, subprocess
from sqlalchemy import String, select
from sqlalchemy.orm import Session
from . import models as M
from .db import SessionLocal

log = logging.getLogger("vibeloop.variants")
NS = "mvar"
PRIVATE_NS = "mediaprivate"   # KV key = media id → this file is a private original (signed links only)
DISPLAY_MAX = 1280
UHD_MIN = 1440
MAX_ATTEMPTS = 3


def ready() -> bool:
    from .render import FFMPEG, FFPROBE
    return bool(FFMPEG and FFPROBE)

def is_private_original(db: Session, media_id: str) -> bool:
    return db.get(M.KV, (PRIVATE_NS, media_id)) is not None

def enqueue(db: Session, p: M.Post) -> bool:
    """Queue variants for a Drop (call before commit). Idempotent; a re-queue re-checks every item."""
    if not p or not (p.media or p.media_url): return False
    job = {"postId": p.id, "status": "queued", "attempts": 0, "at": M.now_ms(), "error": None}
    row = db.get(M.KV, (NS, p.id))
    if row: row.value = job
    else: db.add(M.KV(ns=NS, key=p.id, value=job))
    return True

def _probe(path: str) -> tuple[int, int]:
    from .render import FFPROBE
    out = subprocess.run([FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "json", path],
                         capture_output=True, text=True, timeout=30)
    s = (json.loads(out.stdout or "{}").get("streams") or [{}])[0]
    return int(s.get("width") or 0), int(s.get("height") or 0)

def _label_png(text: str, out_w: int, path: str):
    """White text on a soft dark pill, sized to ~40% of the output width."""
    from PIL import Image, ImageDraw, ImageFont
    size = max(12, out_w // 34)
    try: font = ImageFont.load_default(size=size)
    except TypeError: font = ImageFont.load_default()
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    l, t, r, b = probe.textbbox((0, 0), text, font=font)
    pad = size // 2; w, h = (r - l) + 2 * pad, (b - t) + 2 * pad
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=h // 2, fill=(0, 0, 0, 110))
    d.text((pad - l, pad - t), text, font=font, fill=(255, 255, 255, 220))
    img.save(path)

def _out_size(w: int, h: int) -> tuple[int, int]:
    if h <= DISPLAY_MAX: return w - w % 2, h - h % 2
    nw = round(w * DISPLAY_MAX / h); return nw - nw % 2, DISPLAY_MAX

def _cmd(src: str, png: str | None, out: str, kind: str, size: tuple[int, int]) -> list[str]:
    from .render import FFMPEG
    w, h = size
    vf = f"[0:v]scale={w}:{h}[b]" + (";[b][1:v]overlay=W-w-16:H-h-16[o]" if png else "")
    last = "[o]" if png else "[b]"
    cmd = [FFMPEG, "-y", "-v", "error", "-i", src] + (["-i", png] if png else []) + ["-filter_complex", vf, "-map", last]
    if kind == "video":
        cmd += ["-map", "0:a?", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-c:a", "aac", "-movflags", "+faststart"]
    else:
        cmd += ["-frames:v", "1", "-q:v", "3"]
    return cmd + [out]

def _make(db: Session, p: M.Post, src_url: str, kind: str, png: str | None, size: tuple[int, int]) -> str:
    from .render import media_dir, path_of, release, run, _new_media
    ext, mime = ("mp4", "video/mp4") if kind == "video" else ("jpg", "image/jpeg")
    src = path_of(src_url)
    if not src: raise RuntimeError("source file missing")
    tmp = os.path.join(media_dir(), f"var-{secrets.token_hex(6)}.{ext}")
    try: run(_cmd(src, png, tmp, kind, size))
    finally: release(src)
    src_mf = db.get(M.MediaFile, src_url.split("/")[-1].split(".")[0])
    _, url = _new_media(db, p.author_id, tmp, kind, mime, ext, src_mf)
    from . import storage
    name = url.split("/")[-1]; storage.commit(os.path.join(media_dir(), name), name, mime)
    return url

def process(db: Session, row: M.KV) -> str:
    job = dict(row.value); p = db.get(M.Post, job["postId"])
    def finish(status, error=None):
        job.update(status=status, error=error, at=M.now_ms()); row.value = job; db.commit(); return status
    if not p or p.hidden: return finish("dropped", "Post removed")
    if not ready(): return finish("skipped", "ffmpeg isn't installed on this server")
    from .media_rights import _items
    from .render import path_of, release
    items = [dict(m) for m in _items(p)]
    a = db.get(M.User, p.author_id); text = f"{a.handle if a else '@creator'} · VibeLoop"
    png = os.path.join(os.path.dirname(__file__), f".wm-{secrets.token_hex(6)}.png")
    try:
        for m in items:
            url, kind = m.get("orig") or m.get("url"), m.get("kind") or "image"
            if kind not in ("image", "video") or not str(url or "").startswith("/media/") or m.get("wm"): continue
            local = path_of(url)
            if not local: continue
            try: w, h = _probe(local)
            finally: release(local)
            if not w or not h: continue
            size = _out_size(w, h); _label_png(text, size[0], png)
            m["wm"] = _make(db, p, url, kind, png, size)
            # Another Drop showing the same file would go blank if it became private: keep it public then (no UHD for sale).
            shared = db.scalar(select(M.Post.id).where(M.Post.id != p.id, (M.Post.media_url == url) | M.Post.media.cast(String).contains(url.split('/')[-1])).limit(1))
            if h >= UHD_MIN and not m.get("orig") and not shared:               # keep the original private; the public Drop gets a display copy
                m["orig"] = url; m["uhd"] = url
                m["url"] = _make(db, p, url, kind, None, size)
                db.merge(M.KV(ns=PRIVATE_NS, key=url.split("/")[-1].split(".")[0], value={"postId": p.id}))
    except Exception as e:
        job["attempts"] = int(job.get("attempts", 0)) + 1
        log.warning("variants failed for %s (attempt %s): %s", p.id, job["attempts"], e)
        return finish("failed" if job["attempts"] >= MAX_ATTEMPTS else "queued", str(e)[:300])
    finally:
        try: os.remove(png)
        except FileNotFoundError: pass
    return _save(db, p, items, finish)

def _save(db: Session, p: M.Post, items: list[dict], finish) -> str:
    """Lock and re-read the Drop: the author may have edited it while ffmpeg ran. Only add our files to items still there."""
    from .media_rights import _items
    db.refresh(p, with_for_update=True)
    made = {(m.get("orig") or m.get("url")): m for m in items}
    now = []
    for cur in (dict(x) for x in _items(p)):
        m = made.get(cur.get("orig") or cur.get("url"))
        if m: cur.update({k: m[k] for k in ("wm", "orig", "uhd", "url") if m.get(k)})
        now.append(cur)
    kept = {(c.get("orig") or c.get("url")) for c in now}
    for src, m in made.items():      # item removed meanwhile: don't leave its original locked
        if src not in kept and m.get("orig"):
            row = db.get(M.KV, (PRIVATE_NS, src.split("/")[-1].split(".")[0]))
            if row: db.delete(row)
    p.media = now
    if now and now[0].get("url"): p.media_url = now[0]["url"]
    return finish("done")

def run_pending(limit: int = 3) -> int:
    n = 0
    for _ in range(limit):
        db = SessionLocal()
        try:
            q = select(M.KV).where(M.KV.ns == NS, M.KV.value["status"].as_string() == "queued").order_by(M.KV.key).limit(1).with_for_update(skip_locked=True)
            row = db.scalars(q).first()
            if not row: db.rollback(); break
            row.value = {**row.value, "status": "running"}; db.flush()
            process(db, row); n += 1
        except Exception:
            log.exception("variants worker error"); db.rollback()
        finally: db.close()
    return n
