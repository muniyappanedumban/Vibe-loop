"""Media uploads (photos and short videos for posts/stories/chats) + Quick Story creation.
Security: auth required, 5 MB image / 50 MB video cap, type decided by magic bytes (not filename/Content-Type), random server-side names,
files served from a dedicated directory with nosniff. Storage is local disk for dev — use object storage + a CDN in production."""
from typing import Any
import hashlib, hmac, os, re, secrets, time
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Header, Query
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, StreamingResponse
from sqlalchemy import select
from typing import Literal
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit
from .ratelimit import write_limit
from .config import JWT_SECRET, MEDIA_LINK_TTL_SEC

MEDIA_DIR = os.environ.get("MEDIA_DIR", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "media"))
os.makedirs(MEDIA_DIR, exist_ok=True)
from . import storage  # noqa: E402
storage.validate()     # refuse to start with an unknown MEDIA_BACKEND, or s3 without a bucket
MAX_BYTES = 5 * 1024 * 1024        # images
MAX_VIDEO_BYTES = 50 * 1024 * 1024  # videos
MAGIC = [(b"\xff\xd8\xff", "image/jpeg", "jpg"), (b"\x89PNG\r\n\x1a\n", "image/png", "png"), (b"GIF87a", "image/gif", "gif"), (b"GIF89a", "image/gif", "gif")]
router = APIRouter()

def sniff(head: bytes):
    for sig, mime, ext in MAGIC:
        if head.startswith(sig): return mime, ext
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP": return "image/webp", "webp"
    return None

def sniff_video(head: bytes):
    """ISO-BMFF (ftyp box at offset 4): QuickTime brand 'qt  ' → mov, else mp4. EBML header 1A45DFA3 → webm."""
    if head[4:8] == b"ftyp":
        return ("video/quicktime", "mov") if head[8:12] == b"qt  " else ("video/mp4", "mp4")
    if head.startswith(b"\x1a\x45\xdf\xa3"): return "video/webm", "webm"
    return None

@router.post("/media")
async def upload(file: UploadFile = File(...), u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    data = await file.read(MAX_VIDEO_BYTES + 1)
    if (t := sniff(data[:16])): kind = "image"
    elif (t := sniff_video(data[:16])): kind = "video"
    else: raise HTTPException(415, "Only JPEG, PNG, WebP or GIF images, or MP4, MOV or WebM videos are allowed")
    if kind == "image" and len(data) > MAX_BYTES: raise HTTPException(413, "Photos must be 5 MB or smaller")
    if len(data) > MAX_VIDEO_BYTES: raise HTTPException(413, "Videos must be 50 MB or smaller")
    mid = secrets.token_hex(12); mime, ext = t
    with open(os.path.join(MEDIA_DIR, f"{mid}.{ext}"), "wb") as f: f.write(data)
    dur = None
    if kind == "video":
        from .routes_uploads import probe_duration
        dur = probe_duration(os.path.join(MEDIA_DIR, f"{mid}.{ext}"))
    mf = M.MediaFile(id=mid, owner_id=u.id, mime=mime, size=len(data), kind=kind, name=(file.filename or "")[:200] or None, duration_sec=dur); db.add(mf)
    from .routes_trust import on_new_media
    on_new_media(db, mf, os.path.join(MEDIA_DIR, f"{mid}.{ext}"), u)   # hash blocklist + scan see the ORIGINAL bytes
    from .media_privacy import strip_file
    if strip_file(os.path.join(MEDIA_DIR, f"{mid}.{ext}"), mime): mf.size = os.path.getsize(os.path.join(MEDIA_DIR, f"{mid}.{ext}"))   # then EXIF/GPS removed
    audit(db, u.handle, "media.upload", f"{mid} {mime} {len(data)}B"); db.commit()
    storage.commit(os.path.join(MEDIA_DIR, f"{mid}.{ext}"), f"{mid}.{ext}", mime)   # s3 mode: row first, then the bucket (never an object without a row)
    return {"url": f"/media/{mid}.{ext}", "id": mid, "mime": mime, "size": len(data), "kind": kind}

NAME_RE = re.compile(r"^([A-Za-z0-9]{1,40})\.([a-z0-9]{1,5})$")  # <random id>.<ext> only — no separators, no dot-dot, no NUL

def _eq(a: str | None, b: str) -> bool:
    """Constant-time compare that also survives non-ASCII input (hmac.compare_digest raises on it → 500)."""
    return hmac.compare_digest((a or "").encode("utf-8", "replace"), b.encode())

def _media_sig(name: str, exp: int) -> str:
    return hmac.new(JWT_SECRET.encode(), f"media:{name}:{exp}".encode(), hashlib.sha256).hexdigest()[:32]

def signed_attachment(att: dict | None) -> dict | None:
    """Chat attachment as returned to conv members: url carries an expiring signature so it opens outside the app
    (system browser / share sheet) without the bearer header. Expiry is bucketed to the TTL so URLs stay cacheable."""
    if not att or not str(att.get("url", "")).startswith("/media/"): return att
    name = att["url"].split("/")[-1]; ttl = max(60, MEDIA_LINK_TTL_SEC)
    exp = (int(time.time()) // ttl + 2) * ttl
    return {**att, "url": f"/media/{name}?exp={exp}&sig={_media_sig(name, exp)}"}

def _scan_sig(name: str, exp: int) -> str:
    """Scanner-only link (Admin → Plugs "scanner"): may read media that is still held for its safety check. A chat/snap
    signature never can — those keep the hold."""
    return hmac.new(JWT_SECRET.encode(), f"scan:{name}:{exp}".encode(), hashlib.sha256).hexdigest()[:32]

def scan_link(name: str, ttl_sec: int = 600) -> str:
    exp = int(time.time()) + ttl_sec
    return f"/media/{name}?exp={exp}&sig={_scan_sig(name, exp)}"

SNAP_TTL_SEC = 60
def _snap_sig(name: str, exp: int) -> str:
    return hmac.new(JWT_SECRET.encode(), f"snap:{name}:{exp}".encode(), hashlib.sha256).hexdigest()[:32]

def snap_link(url: str) -> str | None:
    """One-time snap open → a link valid for 60 s (signed in its own namespace)."""
    if not url.startswith("/media/"): return None
    name = url.split("/")[-1].split("?")[0]; exp = int(time.time()) + SNAP_TTL_SEC
    return f"/media/{name}?exp={exp}&sig={_snap_sig(name, exp)}"

def _viewer_id(db: Session, authorization: str) -> str | None:
    from .routes_config import optional_user
    u = optional_user(db, authorization) if authorization else None
    return u.id if u else None

def signed_ok(m: M.MediaFile, name: str, exp: int | None, sig: str | None) -> bool:
    """A live attachment signature — or, for view-once media, a live snap signature."""
    if not (exp and sig and exp >= time.time()): return False
    return _eq(sig, _media_sig(name, exp)) or (m.view_once and _eq(sig, _snap_sig(name, exp)))

def _mid(url: str | None) -> str | None:
    return url.split("/")[-1].split("?")[0].split(".")[0] if url and url.startswith("/media/") else None

_PAID_READY = False

def is_paid(db: Session, mid: str) -> bool:
    """Paid content (Kiosk paid files, members-only post media): only the owner or a signed, expiring link may read it —
    a copied raw /media URL no longer opens for anyone else. The first call in a process backfills older items once."""
    global _PAID_READY
    if not _PAID_READY:
        try:
            with db.begin_nested(): backfill_paid(db)
            db.commit(); _PAID_READY = True
        except Exception:
            db.rollback()
    return db.get(M.KV, ("paidMedia", mid)) is not None

def set_paid(db: Session, urls: list[str | None], on: bool, why: str = ""):
    for u in urls:
        if not (mid := _mid(u)): continue
        r = db.get(M.KV, ("paidMedia", mid))
        if on and not r:
            from .kvutil import kv_put; kv_put(db, "paidMedia", mid, {"why": why[:60]})  # upsert: two edits at once can't 500
        elif not on and r: db.delete(r)

def backfill_paid(db: Session):
    """Once: mark the files of paid products and members-only posts that existed before this rule (KV marker)."""
    if db.get(M.KV, ("paidMedia", "_backfilled")): return
    for url, pid in db.execute(select(M.Product.media_url, M.Product.id).where(M.Product.price > 0, M.Product.media_url.isnot(None))).all():
        set_paid(db, [url], True, f"product {pid}")
    for p in db.scalars(select(M.Post).where(M.Post.audience == "members")):
        set_paid(db, [p.media_url, *[x.get("url") for x in (p.media or [])]], True, f"post {p.id}")
    from .kvutil import kv_put; kv_put(db, "paidMedia", "_backfilled", {"at": M.now_ms()}); db.flush()

def signed_url(url: str | None) -> str | None:
    return (signed_attachment({"url": url}) or {}).get("url") if url else url

def can_read_private(db: Session, m: M.MediaFile, name: str, authorization: str, exp: int | None, sig: str | None) -> bool:
    if signed_ok(m, name, exp, sig): return True
    uid = _viewer_id(db, authorization)
    if not uid: return False
    if uid == m.owner_id: return True
    if m.view_once: return False  # snaps: never via conv membership
    convs = db.scalars(select(M.MediaGrant.conv_id).where(M.MediaGrant.media_id == m.id)).all()
    return bool(convs) and db.scalar(select(M.Conv.id).where(M.Conv.id.in_(convs), M.has_member(M.Conv.members, uid)).limit(1)) is not None

@router.get("/media/{name}")
def serve(name: str, exp: int | None = Query(default=None), sig: str | None = Query(default=None, max_length=64),
          authorization: str = Header(default=""), db: Session = Depends(get_db)):
    mt = NAME_RE.match(name)
    if not mt: raise HTTPException(404, "Not found")
    mid, ext = mt.groups()
    m = db.get(M.MediaFile, mid)
    path = os.path.join(MEDIA_DIR, f"{mid}.{ext}")
    on_disk = os.path.isfile(path)   # s3 mode: only files not yet copied to the bucket (or MEDIA_KEEP_LOCAL=1) are still here
    if not m or os.path.dirname(os.path.abspath(path)) != os.path.abspath(MEDIA_DIR) or not (on_disk or storage.is_s3()): raise HTTPException(404, "Not found")
    private = m.view_once or is_paid(db, m.id) or (not m.public and db.scalar(select(M.MediaGrant.conv_id).where(M.MediaGrant.media_id == m.id).limit(1)) is not None)
    scanner = bool(exp and sig and exp >= time.time() and _eq(sig, _scan_sig(name, exp)))   # the Scanner plug's own link
    if private and not scanner and not can_read_private(db, m, name, authorization, exp, sig): raise HTTPException(404, "Not found")  # 404, not 403: don't confirm existence
    if m.scan_status != "clean" and not scanner:
        from .routes_trust import can_view_held
        if not can_view_held(db, m, authorization): raise HTTPException(404, "Not found")  # held for a safety check, or removed
    hdr = {"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store" if m.view_once or scanner else "private, max-age=3600" if private else "public, max-age=86400",
           "Content-Security-Policy": "default-src 'none'; media-src 'self'; img-src 'self'; sandbox", "Cross-Origin-Resource-Policy": "same-site"}
    if m.kind not in ("image", "video"):  # documents/audio/anything else download, never render inline
        safe = "".join(ch for ch in (m.name or f"{mid}.{ext}") if ch.isalnum() or ch in "._- ")[:120] or "file"
        hdr["Content-Disposition"] = f'attachment; filename="{safe}"'
    if not storage.is_s3(): return FileResponse(path, media_type=m.mime, headers=hdr)   # local mode: exactly as before
    # ---- s3 mode: every check above has passed; the file is on disk (not copied yet / kept) or already in the bucket ----
    mime, view_once, signed = m.mime, m.view_once, signed_ok(m, name, exp, sig)
    via_api = scanner or m.scan_status != "clean" or (private and not signed)
    def from_bucket():
        if via_api:
            # Held media, the scanner, and private reads authorised by a bearer token stream through the API: a fetch() that
            # sends Authorization can't follow a cross-origin redirect to S3, and media under review never gets a shareable URL.
            got = storage.open_stream(name)
            if not got: return JSONResponse({"detail": "Not found"}, status_code=404)
            return StreamingResponse(got[0], media_type=mime, headers={**hdr, "Content-Length": str(got[1])})
        ttl = max(1, min(SNAP_TTL_SEC, int(exp - time.time()))) if view_once else None   # a snap link never outlives its 60 s
        target = storage.url(name, public=not private, content_type=mime, disposition=hdr.get("Content-Disposition"), cache_control=hdr["Cache-Control"], ttl=ttl)
        age = storage.redirect_max_age(not private)
        return RedirectResponse(target, status_code=307, headers={"Cache-Control": f"public, max-age={age}" if age else "no-store", "X-Content-Type-Options": "nosniff"})
    return DiskOrBucket(path, from_bucket, media_type=mime, headers=hdr) if on_disk else from_bucket()

class DiskOrBucket(FileResponse):
    """s3 mode: the background sweep can move a file to the bucket between our on-disk check and the send. If the file is
    gone before anything was sent, answer from the bucket instead of failing (the object is verified there before removal)."""
    def __init__(self, path: str, fallback, **kw):
        super().__init__(path, **kw); self._fallback = fallback
    async def __call__(self, scope, receive, send):
        started = False
        async def tracked(message):
            nonlocal started
            started = True; await send(message)
        try: await super().__call__(scope, receive, tracked)
        except (RuntimeError, FileNotFoundError):
            if started or os.path.exists(self.path): raise
            import anyio
            await (await anyio.to_thread.run_sync(self._fallback))(scope, receive, send)   # S3 calls block: keep them off the event loop

def mark_public(db: Session, url: str | None, u: M.User):
    """Media used in public content (posts, stories, avatars, products) is served to anyone — but only the uploader can
    publish a file. Someone else's private chat attachment can't be made public by referencing its URL (IDOR guard)."""
    if not url or not url.startswith("/media/"): return
    mf = db.get(M.MediaFile, url.split("/")[-1].split(".")[0].split("?")[0])
    if not mf: return
    from .media_publish import publish
    publish(db, mf, u.id)   # own file, or one that is public already; somebody else's private file is refused, sent in a chat or not

class SparkIn(BaseModel):
    id: str | None = Field(default=None, pattern=r"^[\w-]{3,40}$"); text: str = Field(min_length=1, max_length=200); hue: int = 260; lens: str | None = None; mediaUrl: str | None = Field(default=None, pattern=r"^/media/[\w.-]+$")
    place: str | None = Field(default=None, max_length=120); hours: int = 24; close: bool = False
    chainOf: str | None = Field(default=None, max_length=40); chainOpen: bool = False  # Blink Chains
    # Who sees it. Taken as they come, so that a choice this server can't carry out is REFUSED (blink_choice), never dropped: dropped, it would be public.
    # EM-13-072 (#365): audience everyone | close | custom, include (custom only) and hideFrom are carried out (blink_audience.py).
    audience: Any = None; include: Any = None; hideFrom: Any = None; audienceIds: Any = None; visibility: Any = None; exclude: Any = None

BLINK_CHOICES = ("audienceIds", "visibility", "exclude")   # not carried out by this server: refused
BLINK_NOT_YET = "Choosing who sees a Blink isn't available yet. Nothing was posted."
BLINK_BAD = "Who sees this Blink isn't clear. Nothing was posted."
BLINK_OUT = "This Blink was posted before, and the choice of who sees it did not count: everyone who can see your Blinks can see it. Delete it if you don't want that."
BLINK_CHAIN = "Frames of this chain are seen by everyone who can see the chain. Nothing was posted."
def _ids(v) -> bool: return v is None or (isinstance(v, list) and all(isinstance(x, str) and x for x in v))
def blink_choice(db: Session, b: SparkIn, u: M.User):
    """Before anything else is done. Refuses what can't be carried out or isn't clear; of two answers that differ, the narrower counts."""
    if any(getattr(b, k) is not None and getattr(b, k) != [] for k in BLINK_CHOICES):
        ex = db.get(M.Spark, b.id) if b.id else None
        if ex and ex.author_id == u.id: raise HTTPException(409, BLINK_OUT)   # an older server took it: "nothing was posted" would be untrue
        raise HTTPException(422, BLINK_NOT_YET)
    if not (b.audience is None or (isinstance(b.audience, str) and b.audience in ("everyone", "close", "custom"))) or not _ids(b.include) or not _ids(b.hideFrom):
        raise HTTPException(422, BLINK_BAD)
    b.include, b.hideFrom = b.include or [], b.hideFrom or []
    if b.include and b.audience != "custom": raise HTTPException(422, BLINK_BAD)   # people to include only make sense for a custom audience
    if b.audience == "custom" and b.close: raise HTTPException(422, BLINK_BAD)      # close friends or the people picked: not both
    if b.audience == "close": b.close = True

@router.post("/sparks")
def create_spark(b: SparkIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .v2common import LENS_KEYS
    from .routes_uploads import media_for, check_video_length
    blink_choice(db, b, u)
    if b.id and (ex := db.get(M.Spark, b.id)):
        if ex.author_id != u.id: raise HTTPException(409, "Id in use")
        return spark_out(ex)
    if b.hours not in (1, 6, 12, 24): raise HTTPException(400, "Story timer must be 1, 6, 12 or 24 hours")
    if b.lens and b.lens not in LENS_KEYS: raise HTTPException(400, "Unknown lens")
    from .user_app import get as ua_get
    from .config_resolver import resolve as _resolve
    ucfg = _resolve(db, u)
    if b.hours > (bh := ua_get(ucfg, "limits.blinkHours")): raise HTTPException(400, f"Blinks last at most {bh} hours")
    if b.lens and b.lens != "none" and b.lens not in ua_get(ucfg, "defaults.glow.lenses"): raise HTTPException(400, "This lens is turned off")
    check_video_length(media_for(db, b.mediaUrl), ua_get(ucfg, "limits.blinkVideoMaxSec"))
    mark_public(db, b.mediaUrl, u)
    from . import blink_audience as BA
    aud = "close" if b.close else (b.audience or "everyone")   # blink_choice: audience "close" set b.close; the narrower one counts
    aud, inc, hid = BA.clean(db, u, aud, b.include, b.hideFrom)
    b.close = aud == "close"
    chain_id = None
    if b.chainOf:
        from .routes_signature import check_chain_join
        root = check_chain_join(db, u, b.chainOf); chain_id = root.id
        if b.close and not root.close: raise HTTPException(422, BLINK_CHAIN)   # a chain shows all its frames to the same people
        if (b.audience == "custom" or b.hideFrom) and (aud, inc, hid) != (root.audience or ("close" if root.close else "everyone"), list(root.include_ids or []), list(root.hide_from or [])):
            raise HTTPException(422, BLINK_CHAIN)
        b.close = root.close; b.hours = 24
    if chain_id:  # a chain frame shares the root's audience
        aud, inc, hid = root.audience or ("close" if root.close else "everyone"), list(root.include_ids or []), list(root.hide_from or [])
    s = M.Spark(id=b.id or M.nid("s"), author_id=u.id, hue=b.hue, text=b.text, lens=b.lens, media_url=b.mediaUrl, place=b.place, close=b.close,
                audience=aud, include_ids=inc, hide_from=hid,
                expires_at=(root.expires_at if chain_id else M.now_ms() + b.hours * 3_600_000), chain_id=chain_id, chain_open=bool(b.chainOpen and not chain_id))
    db.add(s); audit(db, u.handle, "spark.create", f"{b.hours}h"); db.commit()
    return spark_out(s)

def spark_out(s: M.Spark) -> dict:
    return {"audience": s.audience or ("close" if s.close else "everyone"), "includeCount": len(s.include_ids or []), "hideFromCount": len(s.hide_from or []),"id": s.id, "by": "me", "hue": s.hue, "text": s.text, "poll": None, "close": s.close, "at": s.at, "lens": s.lens, "mediaUrl": s.media_url, "place": s.place, "expiresAt": s.expires_at, "chainId": s.chain_id, "chainOpen": bool(s.chain_open)}
