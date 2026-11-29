"""Glow media downloads, watermark-free and UHD entitlements (owner spec 28 Nov §5, vlq #325/#337).

Admin switch features.mediaDownloads (default OFF). Authors choose per post whether downloads are allowed (default off).
  GET  /posts/{pid}/download?item=0&quality=standard|uhd&clean=0|1   signed 5-minute link + watermark label
  PUT  /posts/{pid}/download-settings {downloads}                       author only
  GET  /me/media-entitlements                                          what I've unlocked
Rules:
- Standard download is free and always carries the watermark label.
- clean=1 (no watermark), quality=uhd, and watermark-free repost are each a separate entitlement per media item,
  bought as price-book SKUs (section "downloads", PROPOSED → disabled until the owner approves an amount) and granted
  only from the verified payment webhook (price_book.on_paid). The author never needs one for their own media.
- UHD only when a genuine high-resolution variant exists (media item "uhd" set by the render worker, §4); otherwise 409.
- Links are signed in their own "dl" namespace and expire after 5 minutes; editing the URL (quality, item, expiry)
  breaks the signature. Honest limit: a PUBLIC post's display file is still reachable at its public URL; a truly
  watermark-free/UHD-only-for-payers file needs the §4 burned-in derivatives with private originals (vibeloop1 lane).
Download links are not bound to the user: anyone holding one can use it until it expires (5 min).
Never Hush: Hush chat media is private and is not sold."""
import hashlib, hmac, time
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit
from .config import JWT_SECRET
from . import watermark as WM

router = APIRouter()
DL_TTL = 300
KINDS = ("clean", "uhd", "repost")
SKU = {"clean": "downloads.watermark_free_download", "uhd": "downloads.uhd_download", "repost": "downloads.watermark_free_repost"}

def _kv(db, ns, key, default):
    r = db.get(M.KV, (ns, key)); return dict(r.value) if r else default

def dl_sig(name: str, exp: int) -> str:
    return hmac.new(JWT_SECRET.encode(), f"dl:{name}:{exp}".encode(), hashlib.sha256).hexdigest()[:32]

def ent_key(uid: str, pid: str, item: int) -> str: return f"{uid}:{pid}:{item}"

def has(db: Session, u: M.User, p: M.Post, item: int, kind: str) -> bool:
    return p.author_id == u.id or bool(_kv(db, "mediaent", ent_key(u.id, p.id, item), {}).get(kind))

def grant(db: Session, uid: str, ref: str, kind: str, order_id: str):
    """ref = "<postId>:<item>". Called from price_book.on_paid only (verified webhook). Idempotent per order."""
    pid, _, item = ref.partition(":")
    k = ent_key(uid, pid, int(item or 0)); cur = _kv(db, "mediaent", k, {})
    if order_id in cur.get("orders", []): return
    cur[kind] = True; cur["orders"] = [*cur.get("orders", []), order_id][-20:]
    db.merge(M.KV(ns="mediaent", key=k, value=cur)); db.flush()

def _items(p: M.Post) -> list[dict]:
    if p.media: return [m for m in p.media if isinstance(m, dict)]
    return [{"url": p.media_url, "kind": p.media_kind or "image"}] if p.media_url else []

def ref_ok(db: Session, u: M.User, ref: str, kind: str | None = None) -> bool:
    """Quote-time check: the buyer can see the post, the author allows downloads, the media item exists, and the file being
    sold exists NOW (kind): nobody may pay first and be refused afterwards. Watermark-free lines need the burned-in copy."""
    from .routes_feed import can_see
    pid, _, item = ref.partition(":")
    p = db.get(M.Post, pid)
    if not p or p.hidden or p.author_id == u.id or not can_see(db, p, u): return False
    if not _kv(db, "mediadl", pid, {}).get("downloads"): return False
    its = _items(p); n = item or "0"
    if not (n.isascii() and n.isdigit()) or int(n) >= len(its): return False
    need = {"clean": "wm", "repost": "wm", "uhd": "uhd"}.get(kind or "")
    return not need or bool(its[int(n)].get(need))

def _on(db, u):
    from .realtime import feature
    if not feature(db, u, "mediaDownloads"): raise HTTPException(403, "Downloads are switched off")

@router.get("/posts/{pid}/download")
def download(pid: str, item: int = Query(0, ge=0, le=20), quality: str = Query("standard", pattern="^(standard|uhd)$"),
             clean: bool = False, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .routes_feed import can_see
    p = db.get(M.Post, pid)
    if not p or p.hidden or not can_see(db, p, u): raise HTTPException(404, "Post not found")
    if p.author_id != u.id and not _kv(db, "mediadl", pid, {}).get("downloads"): raise HTTPException(403, "The creator hasn't allowed downloads")
    its = _items(p)
    if item >= len(its): raise HTTPException(404, "No such media")
    m = its[item]; url = m.get("uhd") if quality == "uhd" else m.get("url")
    if quality == "uhd" and not url: raise HTTPException(409, "No high-resolution original exists for this media")
    burned = False
    if quality != "uhd" and not clean:
        if m.get("wm"): url, burned = m["wm"], True            # free download = the burned-in watermark copy
    if not url or not str(url).startswith("/media/"): raise HTTPException(409, "This media can't be downloaded")
    for need, kind in ((clean, "clean"), (quality == "uhd", "uhd")):
        if need and not has(db, u, p, item, kind):
            raise HTTPException(402, {"message": "Unlock needed", "kind": kind, "sku": SKU[kind], "ref": f"{pid}:{item}"})
    if clean and p.author_id != u.id and not m.get("wm"):   # never sell "watermark-free" before a watermarked copy exists
        raise HTTPException(409, "This download is still being prepared — try again in a minute")
    name = url.split("/")[-1].split("?")[0]; exp = int(time.time()) + DL_TTL
    a = db.get(M.User, p.author_id)
    wm = None if clean or burned else WM.label(a.handle if a else "@creator", u.handle, f"{pid[-6:]}-{item}")
    audit(db, u.handle, "media.download", f"{pid}:{item} {quality} clean={int(clean)}"); db.commit()
    return {"url": f"/media/{name}?exp={exp}&sig={dl_sig(name, exp)}", "expiresIn": DL_TTL, "quality": quality,
            "watermark": wm, "watermarkNote": WM.NOTE if (wm or burned) else None, "burnedIn": burned}

class DlSettings(BaseModel): downloads: bool

@router.put("/posts/{pid}/download-settings")
def settings(pid: str, b: DlSettings, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.get(M.Post, pid)
    if not p or p.author_id != u.id: raise HTTPException(404, "Post not found")
    db.merge(M.KV(ns="mediadl", key=pid, value={"downloads": b.downloads})); audit(db, u.handle, "media.download_settings", f"{pid} {b.downloads}")
    if b.downloads:
        from . import media_variants as MV; MV.enqueue(db, p)   # §4: burned-in watermark copy + private UHD original
    db.commit(); return {"downloads": b.downloads}

@router.get("/me/media-entitlements")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from sqlalchemy import select
    rows = db.scalars(select(M.KV).where(M.KV.ns == "mediaent", M.KV.key.like(f"{u.id}:%"))).all()
    return [{"ref": r.key.split(":", 1)[1], **{k: bool(r.value.get(k)) for k in KINDS}} for r in rows]
