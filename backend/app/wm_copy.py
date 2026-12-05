"""The free download carries the watermark in the picture itself (R135 §4; R114 port of 1b429b24a, made smaller; features.burnedWatermark, OFF: the label only, as before).
The copy is made when somebody first asks for it, and kept for 7 days. The Drop itself isn't touched. Where, how big and how strong: the admin's `watermark` settings.
KV wmcopy/<media id> = {owner, src, kind, text, status: queued | running | done | failed, url, tries, at}. Not here: private originals and paid high resolution (payments are off)."""
import json, logging, os, secrets, subprocess
from fastapi import HTTPException
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import SessionLocal
from .feature_registry import META
from .kvutil import kv_lock, kv_ms

BASE["features"].setdefault("burnedWatermark", False); META["burnedWatermark"] = ("glow", "vibeloop2", "normal", ["mediaDownloads"])
NS, KEEP, STUCK, TRIES, TALL = "wmcopy", 7 * 86_400_000, 15 * 60_000, 3, 1280
log = logging.getLogger("vibeloop.wm_copy"); NOTE = "watermark copy"

def own_files():
    """For what a person's uploads take up: a copy made for other people's downloads isn't one."""
    return func.coalesce(M.MediaFile.scan_note, "") != NOTE

def clean(db: Session, mid: str) -> bool:
    """The original is there and may be shown NOW: a copy has no fingerprint of its own, so a block never finds it."""
    return db.scalar(select(M.MediaFile.scan_status).where(M.MediaFile.id == mid)) == "clean"

def link(db: Session, u: M.User, author: M.User | None, m: dict) -> str | None:
    """The address of the watermarked copy; None: the label only (switch off, or the admin has no watermark). Not there yet: 409 and try again."""
    from .entitlements import watermark_for
    from .media_rights import media_id
    from .realtime import feature
    if not author or not feature(db, u, "burnedWatermark") or watermark_for(db, author, "brand")["mark"] == "none": return None
    mid, kind, text = media_id({"url": m["url"]}), m.get("kind") or "image", f"{author.handle} · VibeLoop"[:60]
    if not mid or kind not in ("image", "video"): raise HTTPException(409, "This media can't be downloaded")
    r = kv_lock(db, NS, mid); v = r.value or {}
    if not clean(db, mid): _drop(db, v); db.delete(r); db.commit(); raise HTTPException(409, "This media can't be downloaded")
    if v.get("text") == text and v.get("status") == "done" and db.get(M.MediaFile, v["url"].split("/")[-1].split(".")[0]): r.value = {**v, "at": M.now_ms()}; return v["url"]
    if v.get("text") == text and v.get("status") == "failed" and v["at"] > M.now_ms() - 3_600_000: db.rollback(); raise HTTPException(409, "This media can't be prepared for download")
    if v.get("text") != text or v.get("status") not in ("queued", "running"):
        _drop(db, v); r.value = {"owner": author.id, "src": m["url"], "kind": kind, "text": text, "status": "queued", "tries": 0, "at": M.now_ms()}
    db.commit(); raise HTTPException(409, "Your download is being prepared. Try again in a moment")      # never 503 + Retry-After: the app takes that for maintenance

def _drop(db: Session, v: dict) -> None:
    """An old copy: its row here, its file after the commit's own rules (storage.erase keeps what it can't delete yet)."""
    if not v.get("url"): return
    from . import storage
    name = v["url"].split("/")[-1]
    if f := db.get(M.MediaFile, name.split(".")[0]): db.delete(f); db.flush()
    storage.erase([name], db)

def size_of(path: str) -> tuple[int, int]:
    from .render import FFPROBE
    out = subprocess.run([FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:stream_side_data=rotation", "-of", "json", path], capture_output=True, text=True, timeout=30)
    s = json.loads(out.stdout)["streams"][0]; w, h = int(s["width"]), int(s["height"])
    if any(abs(int(d.get("rotation") or 0)) % 180 == 90 for d in s.get("side_data_list") or []): w, h = h, w      # a phone's upright video
    if h > TALL: w, h = round(w * TALL / h), TALL
    return max(2, w - w % 2), max(2, h - h % 2)

def label_png(text: str, wide: int, strength: float, path: str) -> None:
    """White on a soft dark pill, `wide` pixels across."""
    from PIL import Image, ImageDraw, ImageFont
    f = ImageFont.load_default(size=40); x0, y0, x1, y1 = ImageDraw.Draw(Image.new("RGBA", (1, 1))).textbbox((0, 0), text, font=f); pad = 20
    img = Image.new("RGBA", (int(x1 - x0) + 2 * pad, int(y1 - y0) + 2 * pad)); d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, img.width - 1, img.height - 1), radius=img.height // 2, fill=(0, 0, 0, int(130 * strength))); d.text((pad - x0, pad - y0), text, font=f, fill=(255, 255, 255, int(255 * strength)))
    img.resize((wide, max(1, round(img.height * wide / img.width)))).save(path)

AT = {"top_left": "16:16", "top_right": "W-w-16:16", "bottom_left": "16:H-h-16", "bottom_right": "W-w-16:H-h-16", "center": "(W-w)/2:(H-h)/2"}

def burn(src: str, out: str, kind: str, text: str, w: dict) -> None:
    """w: position, opacity, size (part of the width; a name must stay readable, so at least a quarter)."""
    from .render import FFMPEG, run
    wd, ht = size_of(src); png = out + ".png"
    try:
        label_png(text, max(60, int(wd * max(0.25, w["size"]))), max(0.2, w["opacity"]), png)
        run([FFMPEG, "-y", "-v", "error", "-i", src, "-i", png, "-filter_complex", f"[0:v]scale={wd}:{ht}[b];[b][1:v]overlay={AT[w['position']]}[o]", "-map", "[o]",
             *(["-map", "0:a?", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-c:a", "aac", "-movflags", "+faststart"] if kind == "video" else ["-frames:v", "1", "-q:v", "3"]), "-map_metadata", "-1", out])      # -1: no place or device goes with it
    finally:
        if os.path.exists(png): os.remove(png)

def process(db: Session, key: str) -> str:
    from . import storage
    from .entitlements import watermark_for
    from .render import _new_media, media_dir, path_of, release
    v = dict(db.get(M.KV, (NS, key)).value); ext, mime = ("mp4", "video/mp4") if v["kind"] == "video" else ("jpg", "image/jpeg"); src = None
    tmp = os.path.join(media_dir(), f"wm-{secrets.token_hex(6)}.{ext}"); new = None
    try:
        a = db.get(M.User, v["owner"]); w = watermark_for(db, a, "brand"); src = path_of(v["src"])
        if not src or w["mark"] == "none" or not clean(db, key): raise RuntimeError("no source, not shown any more, or no watermark any more")
        db.commit()      # nothing is held while ffmpeg works
        burn(src, tmp, v["kind"], v["text"], w); sf = db.get(M.MediaFile, key, populate_existing=True)
        if not sf or sf.scan_status != "clean": raise RuntimeError("the original is gone or blocked")
        f, new = _new_media(db, v["owner"], tmp, v["kind"], mime, ext, sf); f.public, f.scan_note = False, NOTE; db.flush()      # only by a signed download link
        v |= {"status": "done", "url": new}
    except Exception as e:
        db.rollback(); log.warning("watermark copy of %s: %s", key, e); v["tries"] += 1; v["status"] = "failed" if v["tries"] >= TRIES else "queued"
    finally:
        release(src)
        if os.path.exists(tmp): os.remove(tmp)
    r = kv_lock(db, NS, key)
    if (r.value or {}).get("text") != v["text"]:
        _drop(db, v)
        if not r.value: db.delete(r)
        db.commit(); return "dropped"      # asked for anew meanwhile, or the account is gone
    r.value = {**v, "at": M.now_ms()}; db.commit()
    if new: name = new.split("/")[-1]; storage.commit(os.path.join(media_dir(), name), name, mime)
    return v["status"]

def run_pending(limit: int = 2) -> int:
    """From the render loop. Two workers: each job is one's; one that died is taken again after 15 minutes."""
    from .render import FFMPEG, FFPROBE
    if not FFMPEG or not FFPROBE: return 0
    n = 0; S = M.KV.value["status"].as_string()
    while n < limit:
        with SessionLocal() as db:
            from .ai_stop import stopped
            if stopped(db): return n      # the media emergency stop: what waits stays queued
            r = db.scalar(select(M.KV).where(M.KV.ns == NS, or_(S == "queued", and_(S == "running", kv_ms("at") < M.now_ms() - STUCK))).order_by(kv_ms("at")).limit(1).with_for_update(skip_locked=True))
            if not r: return n
            key = r.key; r.value = {**r.value, "status": "running", "at": M.now_ms()}; db.commit(); process(db, key); n += 1
    return n

def sweep() -> int:
    """Copies nobody asked for in 7 days, and those whose original is gone or may not be shown any more."""
    with SessionLocal() as db:
        ok = select(M.MediaFile.id).where(M.MediaFile.id == M.KV.key, M.MediaFile.scan_status == "clean").exists()
        rows = db.scalars(select(M.KV).where(M.KV.ns == NS, or_(kv_ms("at") < M.now_ms() - KEEP, ~ok)).limit(200).with_for_update(skip_locked=True)).all()
        for r in rows: _drop(db, r.value); db.delete(r)
        db.commit(); return len(rows)
