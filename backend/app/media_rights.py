"""Glow media downloads, watermark-free and UHD entitlements (owner spec 28 Nov §5, vlq #325/#337).

Admin switch features.mediaDownloads (default OFF). Authors choose per post whether downloads are allowed (default off).
  GET  /posts/{pid}/download?item=0&quality=standard|uhd&clean=0|1   signed 5-minute link + watermark label
  GET  /posts/{pid}/download-settings                                  what can be saved, for the app's menu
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
Admin config "downloads" (entitlements.DOWNLOADS, validated there): cleanFree (False) makes clean=1 free for everyone the author lets
save, no purchase; watermarkRequired (True) keeps the watermark on others' standard downloads. The author always gets their own file
clean. "Save with watermark" uses the burned-in copy (wm_copy.py, features.burnedWatermark) when there is one, else the label the app draws.
  GET/PUT /me/downloads-default {allow}   "others may save my media": new Drops take it as their download choice (settings.downloadsDefault,
                                          OFF); the author still changes it per post. A blocked viewer is refused (403).
Download links are not bound to the user: anyone holding one can use it until it expires (5 min).
Never Hush: Hush chat media is private and is not sold."""
import hashlib, hmac, time
from fastapi import APIRouter, Body, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit
from . import watermark as WM

router = APIRouter()
DL_TTL = 300
KINDS = ("clean", "uhd", "repost")
SKU = {"clean": "downloads.watermark_free_download", "uhd": "downloads.uhd_download", "repost": "downloads.watermark_free_repost"}


def _mk() -> bytes:
    """The media-link key, read at call time (R23 LOW-1: never JWT_SECRET)."""
    from . import config as _c
    return _c.MEDIA_LINK_KEY.encode()

def _kv(db, ns, key, default):
    r = db.get(M.KV, (ns, key)); return dict(r.value) if r else default

def dl_sig(name: str, exp: int) -> str:
    return hmac.new(_mk(), f"dl:{name}:{exp}".encode(), hashlib.sha256).hexdigest()[:32]

# Entitlements (KV "mediaent", key "<user>:<media id>") belong to the FILE that was sold, not to a position in a post:
# {"v": 2, "ref": "<postId>:<item>" (display only), "grants": {kind: {orderId: [blockers]}}}. An unlock works while at least
# one order's blocker list is empty, so a refund of one order never touches another order's unlock of the same file.
# Anything not in this shape (an old position key) grants nothing.
def media_id(m: dict | None) -> str | None:
    u = str((m or {}).get("orig") or (m or {}).get("url") or "")
    return u.split("/")[-1].split("?")[0].split(".")[0] if u.startswith("/media/") else None

def ent_key(uid: str, mid: str) -> str: return f"{uid}:{mid}"

def _grants(db: Session, uid: str, mid: str | None) -> dict:
    r = db.get(M.KV, ("mediaent", ent_key(uid, mid))) if mid else None
    return r.value["grants"] if r and isinstance(r.value, dict) and r.value.get("v") == 2 and isinstance(r.value.get("grants"), dict) else {}

def _live(orders: dict | None) -> bool: return any(b == [] for b in (orders or {}).values())

def has(db: Session, u: M.User, p: M.Post, item: int, kind: str) -> bool:
    its = _items(p)
    return p.author_id == u.id or (item < len(its) and _live(_grants(db, u.id, media_id(its[item])).get(kind)))

def under_review(db: Session, u: M.User, p: M.Post, item: int, kind: str) -> bool:
    """Paid for, and held only by a dispute that isn't settled: say "under review", never "refused"."""
    its = _items(p); o = _grants(db, u.id, media_id(its[item])).get(kind) if item < len(its) else None
    return not _live(o) and any(b and all(x.startswith("dispute:") for x in b) for b in (o or {}).values())

def granted(db: Session, uid: str, mid: str, kind: str, order_id: str) -> bool:
    return order_id in (_grants(db, uid, mid).get(kind) or {})

def _write(db: Session, uid: str, mid: str, ref: str | None, change):
    """Copy, change, replace under a row lock: JSON edited in place would not be saved."""
    import copy
    r = db.get(M.KV, ("mediaent", ent_key(uid, mid)), with_for_update=True, populate_existing=True)
    ok = r and isinstance(r.value, dict) and r.value.get("v") == 2
    v = copy.deepcopy(r.value) if ok else {"v": 2, "ref": ref, "grants": {}}
    change(v["grants"])
    if r: r.value = v
    else: db.add(M.KV(ns="mediaent", key=ent_key(uid, mid), value=v))
    db.flush()

def grant(db: Session, uid: str, mid: str, ref: str, kind: str, order_id: str):
    """Called from price_book.on_paid only (verified webhook). Idempotent per order and kind; never lifts a blocker."""
    if granted(db, uid, mid, kind, order_id): return
    _write(db, uid, mid, ref, lambda g: g.setdefault(kind, {}).setdefault(order_id, []))

def block(db: Session, uid: str, mid: str, kind: str, order_id: str, why: str):
    if granted(db, uid, mid, kind, order_id):
        _write(db, uid, mid, None, lambda g: g[kind].update({order_id: sorted({*g[kind][order_id], why})}))

def unblock(db: Session, uid: str, mid: str, kind: str, order_id: str, why: str):
    if granted(db, uid, mid, kind, order_id):
        _write(db, uid, mid, None, lambda g: g[kind].update({order_id: [x for x in g[kind][order_id] if x != why]}))

def _items(p: M.Post) -> list[dict]:
    if p.media: return [m for m in p.media if isinstance(m, dict)]
    return [{"url": p.media_url, "kind": p.media_kind or "image"}] if p.media_url else []

def ref_ok(db: Session, u: M.User, ref: str, code: str | None = None) -> bool:
    """Quote-time check: the buyer can see the post, the author allows downloads and the media item exists. A watermark-free unlock
    also needs the author's mark to be on: with mark "none" the free download is already plain (wm_copy.py), so it would sell nothing."""
    from .routes_feed import can_see
    pid, _, item = ref.partition(":")
    p = db.get(M.Post, pid)
    if not p or p.hidden or p.author_id == u.id or not can_see(db, p, u): return False
    if not _kv(db, "mediadl", pid, {}).get("downloads"): return False
    if code in (SKU["clean"], SKU["repost"]):
        from .entitlements import watermark_for
        a = db.get(M.User, p.author_id)
        if not a or watermark_for(db, a, "brand")["mark"] == "none": return False
    return int(item or 0) < len(_items(p))

def _item(db: Session, ref: str) -> dict | None:
    pid, _, n = ref.partition(":"); p = db.get(M.Post, pid); its = _items(p) if p else []
    return its[int(n)] if n.isascii() and n.isdigit() and int(n) < len(its) else None

def ident(db: Session, ref: str) -> str | None:
    """Media id a "<postId>:<item>" ref means, frozen into the quote. Survives rendering (the source moves to "orig")."""
    return media_id(_item(db, ref))

def _file_ok(db: Session, url: str | None) -> bool:
    from . import storage
    if not url or not str(url).startswith("/media/"): return False
    name = url.split("/")[-1].split("?")[0]; mf = db.get(M.MediaFile, name.split(".")[0])
    if not mf or mf.scan_status != "clean": return False
    from .routes_media import MEDIA_DIR
    import os
    return storage.is_s3() or os.path.isfile(os.path.join(MEDIA_DIR, name))

def deliverable(db: Session, u: M.User, ref: str, kind: str, media: str | None) -> bool:
    """Payment-time check: the very item that was quoted can still be handed over. Anything else is refunded."""
    m = _item(db, ref)
    if not m or not media or media_id(m) != media or not ref_ok(db, u, ref, SKU.get(kind)): return False
    need = [m.get("uhd")] if kind == "uhd" else [m.get("url"), m.get("wm")]   # clean / repost need the watermarked copy to exist
    return all(_file_ok(db, x) for x in need)

def _on(db, u):
    from .realtime import feature
    if not feature(db, u, "mediaDownloads") or not feature(db, u, "postsDownloads"): raise HTTPException(403, "Downloads are switched off")

def _may_save(db: Session, u: M.User, mine: bool) -> bool:
    """R187 §20: your own originals and other people's media are separate permissions (both ON as released)."""
    from .realtime import feature
    return bool(feature(db, u, "downloadOwnOriginal") if mine else feature(db, u, "downloadOthers"))

def _cfg(db: Session, u: M.User) -> dict:
    from .config_resolver import resolve
    from .entitlements import DOWNLOADS
    return {**DOWNLOADS, **(resolve(db, u).get("downloads") or {})}

def _blocked(db: Session, u: M.User, p: M.Post) -> bool:
    from .leaving import blocked_between
    return p.author_id != u.id and blocked_between(db, u.id, p.author_id)

def account_default(u: M.User | None) -> bool:
    return isinstance(u and u.settings, dict) and u.settings.get("downloadsDefault") is True

def inherit(db: Session, u: M.User, p: M.Post):
    """A new Drop takes the author's "others may save my media" (only while downloads are on; the author can change it per post)."""
    from .realtime import feature
    if account_default(u) and feature(db, u, "mediaDownloads"): db.merge(M.KV(ns="mediadl", key=p.id, value={"downloads": True}))

@router.get("/posts/{pid}/download")
def download(pid: str, item: int = Query(0, ge=0, le=20), quality: str = Query("standard", pattern="^(standard|uhd)$"),
             clean: bool = False, edited: bool = False, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .routes_feed import can_see
    p = db.get(M.Post, pid)
    if not p or p.hidden or not can_see(db, p, u) or _blocked(db, u, p): raise HTTPException(404, "Post not found")      # blocked: 404 like anyone who can't see it
    if p.author_id != u.id and not _kv(db, "mediadl", pid, {}).get("downloads"): raise HTTPException(403, "The creator hasn't allowed downloads")
    mine, cfg = p.author_id == u.id, _cfg(db, u)
    its = _items(p)
    if item >= len(its): raise HTTPException(404, "No such media")
    if edited:      # R187 §20: the author's own photo as shown, with its text, stickers and edit
        from . import layer_export as LE
        if not mine or not LE.edited_on(db, u): raise HTTPException(404, "Not available")
        r = LE.edited_copy(db, u, p, item); name = r["url"].split("/")[-1]; exp = int(time.time()) + DL_TTL
        audit(db, u.handle, "media.download", f"{pid}:{item} edited"); db.commit()
        return {"url": f"/media/{name}?exp={exp}&sig={dl_sig(name, exp)}", "expiresIn": DL_TTL, "quality": quality, "watermark": None, "watermarkNote": None, "burnedIn": False,
                "edited": True, "skipped": r["skipped"], "notApplied": r["notApplied"]}
    if not _may_save(db, u, mine): raise HTTPException(403, "Downloads are switched off")
    m = its[item]; url = m.get("uhd") if quality == "uhd" else m.get("url")
    if quality == "uhd" and not url: raise HTTPException(409, "No high-resolution original exists for this media")
    if not url or not str(url).startswith("/media/"): raise HTTPException(409, "This media can't be downloaded")
    for need, kind in ((clean, "clean"), (quality == "uhd", "uhd")):
        if need and not has(db, u, p, item, kind) and not (kind == "clean" and cfg["cleanFree"]):
            if under_review(db, u, p, item, kind): raise HTTPException(409, "Your payment for this is under review. Your unlock is paused, not refused; we'll tell you when it's decided. You don't need to pay again.")
            raise HTTPException(402, {"message": "Unlock needed", "kind": kind, "sku": SKU[kind], "ref": f"{pid}:{item}"})
    a = db.get(M.User, p.author_id); burned = None
    marked = not clean and not mine and cfg["watermarkRequired"]      # the author's own file is always clean
    if marked and quality == "standard":
        from . import wm_copy; burned = wm_copy.link(db, u, a, m, p)      # the watermark is in the picture (OFF: the label only)
    name = (burned or url).split("/")[-1].split("?")[0]; exp = int(time.time()) + DL_TTL
    look = WM.look_of(db, a, p) if marked and a else None; marked = marked and (a is None or look is not None)      # the admin or the creator switched the mark off
    wm = None if not marked else WM.label(WM.text_of(look) if look else "@creator · LoopVib", u.handle, f"{pid[-6:]}-{item}")
    audit(db, u.handle, "media.download", f"{pid}:{item} {quality} clean={int(not marked)}{' free' if clean and not mine and cfg['cleanFree'] and not has(db, u, p, item, 'clean') else ''}"); db.commit()
    return {"url": f"/media/{name}?exp={exp}&sig={dl_sig(name, exp)}", "expiresIn": DL_TTL, "quality": quality,
            "watermark": wm, "watermarkNote": WM.NOTE if wm else None, "burnedIn": bool(burned)}

@router.get("/posts/{pid}/download-settings")
def options(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What the app offers: saving only where download() would allow it. clean / uhd: only what this person already has."""
    _on(db, u)
    from .routes_feed import can_see
    p = db.get(M.Post, pid)
    if not p or p.hidden or not can_see(db, p, u) or _blocked(db, u, p): raise HTTPException(404, "Post not found")      # blocked: 404 like anyone who can't see it
    mine = p.author_id == u.id; allowed = bool(_kv(db, "mediadl", pid, {}).get("downloads")); free = _cfg(db, u)["cleanFree"]
    from . import layer_export as LE
    orig, ed = _may_save(db, u, mine), mine and LE.edited_on(db, u)
    items = [{"item": i, "kind": m.get("kind") or "image", "clean": mine or free or has(db, u, p, i, "clean"), "uhd": bool(m.get("uhd")) and has(db, u, p, i, "uhd"),
              "review": not mine and any(under_review(db, u, p, i, k) for k in ("clean", "uhd")), "original": orig, "edited": ed and LE.has_edit(p, i, m)}
             for i, m in enumerate(_items(p)) if str(m.get("url") or "").startswith("/media/")] if mine or allowed else []
    items = [x for x in items if x["original"] or x["edited"]]
    from .clean_saves import offer
    return {"mine": mine, "downloads": allowed, "items": items, "cleanFree": bool(free), **({"cleanOffer": c} if not mine and not free and (c := offer(db, u, pid, items)) else {})}

class DlSettings(BaseModel): downloads: bool

@router.put("/posts/{pid}/download-settings")
def settings(pid: str, b: DlSettings, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)      # UX step 2: refused with the downloads switch OFF, before the post is looked at
    p = db.get(M.Post, pid)
    if not p or p.author_id != u.id: raise HTTPException(404, "Post not found")
    db.merge(M.KV(ns="mediadl", key=pid, value={"downloads": b.downloads})); audit(db, u.handle, "media.download_settings", f"{pid} {b.downloads}")
    db.commit(); return {"downloads": b.downloads}

@router.get("/me/downloads-default")
def get_default(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); return {"allow": account_default(u)}

@router.put("/me/downloads-default")
def put_default(allow: bool = Body(..., embed=True), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .private_account import fresh_settings
    u = fresh_settings(db, u); u.settings = {**(u.settings or {}), "downloadsDefault": bool(allow)}
    audit(db, u.handle, "media.downloads_default", str(bool(allow))); db.commit(); return {"allow": bool(allow)}

@router.get("/me/media-entitlements")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from sqlalchemy import select
    rows = db.scalars(select(M.KV).where(M.KV.ns == "mediaent", M.KV.key.startswith(f"{u.id}:", autoescape=True))).all()
    return [{"ref": r.value.get("ref"), **{k: _live(r.value["grants"].get(k)) for k in KINDS}} for r in rows
            if isinstance(r.value, dict) and r.value.get("v") == 2]
