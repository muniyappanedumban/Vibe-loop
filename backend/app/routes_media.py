"""Media uploads (photos and short videos for posts/stories/chats) + Quick Story creation.
Security: auth required, 5 MB image / 50 MB video cap, type decided by magic bytes (not filename/Content-Type), random server-side names,
files served from a dedicated directory with nosniff. Storage is local disk for dev — use object storage + a CDN in production."""
from typing import Any, Literal
import hashlib, hmac, os, re, secrets, time
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Header, Query
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response, StreamingResponse
from sqlalchemy import func, or_, select
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .serial import safe_place as _safe_place, no_coords as _no_coords  # a place is a name, never a position (#64)
from .db import get_db
from . import models as M
from .security import current_user, audit
from .perms import perm
from .ratelimit import write_limit
from .config import MEDIA_LINK_TTL_SEC, STORE_LINK_TTL_SEC

MEDIA_DIR = os.environ.get("MEDIA_DIR", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "media"))
os.makedirs(MEDIA_DIR, exist_ok=True)
from . import storage  # noqa: E402
def _count(n) -> None:
    from .media_costs import count_out; count_out(int(n or 0))      # traffic for the cost model (kept only while mediaCostModel is on)
def _size(p: str) -> int:
    try: return os.path.getsize(p)
    except OSError: return 0
storage.validate()     # refuse to start with an unknown MEDIA_BACKEND, or s3 without a bucket
MAX_BYTES = 5 * 1024 * 1024        # images
MAX_VIDEO_BYTES = 50 * 1024 * 1024  # videos
from .config_resolver import BASE as _BASE      # UX step 3 (7 Dec): photo and video upload switches; released = ON (uploads work today)
from .feature_registry import META as _META
_BASE["features"].setdefault("photoUploads", True); _BASE["features"].setdefault("videoUploads", True)
_META["photoUploads"] = ("core", "vibeloop5", "normal", []); _META["videoUploads"] = ("core", "vibeloop5", "normal", [])
MAGIC = [(b"\xff\xd8\xff", "image/jpeg", "jpg"), (b"\x89PNG\r\n\x1a\n", "image/png", "png"), (b"GIF87a", "image/gif", "gif"), (b"GIF89a", "image/gif", "gif")]
router = APIRouter()


def _mk() -> bytes:
    """The media-link key, read at call time (R23 LOW-1: never JWT_SECRET)."""
    from . import config as _c
    return _c.MEDIA_LINK_KEY.encode()

def sniff(head: bytes):
    for sig, mime, ext in MAGIC:
        if head.startswith(sig): return mime, ext
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP": return "image/webp", "webp"
    return None

def sniff_video(head: bytes):
    """ISO-BMFF (ftyp box at offset 4): QuickTime brand 'qt  ' → mov, else mp4. EBML header 1A45DFA3 → webm."""
    if head[4:8] == b"ftyp":
        if head[8:12] in (b"heic", b"heix", b"hevc", b"heim", b"heis", b"mif1", b"msf1", b"avif", b"avis"): return None      # a photo in a film's box (HEIC, AVIF), with its position: not a video
        return ("video/quicktime", "mov") if head[8:12] == b"qt  " else ("video/mp4", "mp4")
    if head.startswith(b"\x1a\x45\xdf\xa3"): return "video/webm", "webm"
    return None

@router.post("/media")
def upload(file: UploadFile = File(...), videoType: str | None = Query(default=None, pattern="^(shorts|story|vlog|promotion|job|other)$"), u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    from .user_app import setting
    pmax = max(1, min(int(setting(db, "limits.photoUploadMaxMB", u) or 5), 50)) * 1024 * 1024        # R96: admin keys, clamped both ends (read into memory)
    vmax = max(1, min(int(setting(db, "limits.videoUploadMaxMB", u) or 50), 200)) * 1024 * 1024
    # UX (bg vibeloop2 LOW): decide from the first bytes, so a refused upload is never read in full. The rest is read only when it is allowed.
    head = file.file.read(16)
    if (t := sniff(head)): kind = "image"
    elif (t := sniff_video(head)): kind = "video"
    else: raise HTTPException(415, "Only JPEG, PNG, WebP or GIF images, or MP4, MOV or WebM videos are allowed")
    allowed = setting(db, "limits.allowedPhotoFormats" if kind == "image" else "limits.allowedVideoFormats", u) or []      # UX 7 Dec: the admin's formats, refused on the server
    fmt = {"image": {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp", "image/gif": "gif"}, "video": {"video/mp4": "mp4", "video/quicktime": "mov", "video/webm": "webm"}}[kind][t[0]]
    if fmt not in allowed: raise HTTPException(415, f"This {kind} format ({fmt}) is switched off for uploads")
    from .realtime import feature as _feature
    if not _feature(db, u, "photoUploads" if kind == "image" else "videoUploads"): raise HTTPException(403, f"{kind.capitalize()} uploads are switched off")      # UX step 3: refused before anything is kept, and before the body is read
    file.file.seek(0)
    data = file.file.read(max(pmax, vmax) + 1)      # not async: ffprobe, the scan and the bucket would stop the whole process meanwhile
    from .media_ready import need as can_process; can_process(db, kind)      # gap L1544: never keep an upload that can't be processed (switch, OFF)
    if kind == "image" and len(data) > pmax: raise HTTPException(413, f"Photos must be {pmax // 1048576} MB or smaller")
    if kind == "video" and len(data) > vmax: raise HTTPException(413, f"Videos must be {vmax // 1048576} MB or smaller")
    from .transfer_limits import caps
    if len(data) > (c := caps(db, u))["available"]: raise HTTPException(413, f"Not enough storage left ({c['available'] // 1_000_000:,} MB free of {c['quota'] // 10**9} GB) — delete old files first")   # as a resumable upload
    mid = secrets.token_hex(12); mime, ext = t
    db.commit()      # nothing is held while the file is written, measured and cleaned
    final = os.path.join(MEDIA_DIR, f"{mid}.{ext}")
    with open(final, "wb") as f: f.write(data)
    dur = None
    if kind == "video":
        from .routes_uploads import probe_duration
        dur = probe_duration(os.path.join(MEDIA_DIR, f"{mid}.{ext}"))
    if videoType:
        from .routes_uploads import type_check
        try: type_check(db, u, videoType, dur if kind == "video" else None)
        except HTTPException: os.remove(os.path.join(MEDIA_DIR, f"{mid}.{ext}")); raise      # nothing of a refused upload stays
    db.commit()
    from .media_privacy import strip_file
    from .routes_trust import on_new_media, sha256_file
    sha = sha256_file(final)      # the blocklist knows the original bytes
    from . import edited_signs as ES
    says = ES.at_upload(db, u, final, mime)      # what the file itself says, before its notes go (editedSigns, OFF), as in routes_uploads
    strip_file(final, mime); ES.put_mark(db, u, final, mime, says)       # then EXIF/GPS removed
    mf = M.MediaFile(id=mid, owner_id=u.id, mime=mime, size=os.path.getsize(final), kind=kind, name=(file.filename or "")[:200] or None, duration_sec=dur); db.add(mf); ES.keep(db, mf, says)
    on_new_media(db, mf, final, u, sha)
    audit(db, u.handle, "media.upload", f"{mid} {mime} {len(data)}B"); db.commit()
    storage.commit(os.path.join(MEDIA_DIR, f"{mid}.{ext}"), f"{mid}.{ext}", mime)   # s3 mode: row first, then the bucket (never an object without a row)
    from .media_links import link
    return {"url": f"/media/{mid}.{ext}", "view": link(db, f"/media/{mid}.{ext}", u.id), "id": mid, "mime": mime, "size": len(data), "kind": kind}

NAME_RE = re.compile(r"^([A-Za-z0-9]{1,40})\.([a-z0-9]{1,5})$")  # <random id>.<ext> only — no separators, no dot-dot, no NUL

def _eq(a: str | None, b: str) -> bool:
    """Constant-time compare that also survives non-ASCII input (hmac.compare_digest raises on it → 500)."""
    return hmac.compare_digest((a or "").encode("utf-8", "replace"), b.encode())

def _media_sig(name: str, exp: int) -> str:
    return hmac.new(_mk(), f"media:{name}:{exp}".encode(), hashlib.sha256).hexdigest()[:32]

def window_end(ttl: int) -> int:
    """The end of the current window: the same link for everybody in it (so a phone's cache can keep it). Lives at least ttl/4 and at most 1.25 × ttl."""
    ttl = max(60, int(ttl)); now = int(time.time()); end = (now // ttl + 1) * ttl
    return end + ttl if end - now < ttl // 4 else end      # less than a quarter left: the next window, so a link lives at least ttl/4 and at most 1.25 × ttl

GROUP_LINK_TTL_SEC = 300   # R23 (c): a group file's link lives one 5-minute window, and is checked against the member list at every opening.
#   Keep it a few minutes at most (vibeloop5 LOW-2): the link is bound to the member, not to the sign-in, so whoever they pass it to can open it until then.


def _grp_sig(name: str, viewer: str, conv: str, exp: int) -> str:
    return hmac.new(_mk(), f"grp:{name}:{viewer}:{conv}:{exp}".encode(), hashlib.sha256).hexdigest()[:32]


def _choir_sig(name: str, viewer: str, conv: str, exp: int) -> str:
    return hmac.new(_mk(), f"choir:{name}:{viewer}:{conv}:{exp}".encode(), hashlib.sha256).hexdigest()[:32]


def choir_link_ok(db: Session, m: M.MediaFile, name: str, gc: str | None, gv: str | None, exp: int | None, gsig: str | None) -> bool:
    """A voice given for the choir of a chat (engine_chat): signed for this listener and chat, and asked again at every opening."""
    if not (gc and gv and exp and gsig and exp >= time.time()) or m.view_once or not _eq(gsig, _choir_sig(name, gv, gc, exp)): return False
    from .engine_chat import choir_may
    return choir_may(db, m, name, gc, gv)


def members_only(db: Session | None) -> bool:
    """R23 (c), features.groupMediaLinks (OFF by default): a group's files open only for its CURRENT members, by a link bound to that member."""
    if db is None: return False
    from .realtime import feature
    return feature(db, None, "groupMediaLinks")


def _group_only(db: Session, mid: str) -> bool:
    """Every conversation this file was sent into is a group (then a link that names no member never opens it)."""
    convs = db.scalars(select(M.MediaGrant.conv_id).where(M.MediaGrant.media_id == mid).limit(50)).all()
    return bool(convs) and not db.scalar(select(M.Conv.id).where(M.Conv.id.in_(convs), or_(M.Conv.group == False, M.Conv.id.startswith("mv-", autoescape=True))).limit(1))  # noqa: E712  (mv-: a person's own Mood and friend-photo shelf, no group)


def group_link_ok(db: Session, m: M.MediaFile, name: str, gc: str | None, gv: str | None, exp: int | None, gsig: str | None) -> bool:
    """A member link: signed for this member and group, not ended, AND the member is still in the group, not suspended, and the file was sent there."""
    if not (gc and gv and exp and gsig and exp >= time.time()) or m.view_once: return False
    if not _eq(gsig, _grp_sig(name, gv, gc, exp)): return False
    c = db.get(M.Conv, gc); who = db.get(M.User, gv)
    if not c or not c.group or gv not in (c.members or []) or not who or who.suspended: return False
    return db.get(M.MediaGrant, (m.id, gc)) is not None


def signed_attachment(att: dict | None, ttl: int | None = None, db: Session | None = None, viewer: str | None = None, conv: "M.Conv | None" = None) -> dict | None:
    """Chat attachment as returned to conv members: url carries an expiring signature so it opens outside the app
    (system browser / share sheet) without the bearer header. Expiry is bucketed to the TTL so URLs stay cacheable.
    R23 (c): in a group, with features.groupMediaLinks ON, the link names the member and the group (5 minutes; re-checked at every opening)."""
    if not att or not str(att.get("url", "")).startswith("/media/"): return att
    if str(att.get("poster") or "").startswith("/media/"):      # CALLS_15DEC #13: a video's cover is private too, signed the same way
        att = {**att, "poster": signed_attachment({"url": att["poster"]}, ttl, db, viewer, conv)["url"]}
    name = att["url"].split("/")[-1].split("?")[0]
    if viewer and conv is not None and conv.group and members_only(db):
        exp = window_end(GROUP_LINK_TTL_SEC)
        return {**att, "url": f"/media/{name}?exp={exp}&gc={conv.id}&gv={viewer}&gsig={_grp_sig(name, viewer, conv.id, exp)}"}
    exp = window_end(MEDIA_LINK_TTL_SEC if ttl is None else ttl)      # access that ends: a link given before stops within one window
    return {**att, "url": f"/media/{name}?exp={exp}&sig={_media_sig(name, exp)}"}

def _scan_sig(name: str, exp: int) -> str:
    """Scanner-only link (Admin → Plugs "scanner"): may read media that is still held for its safety check. A chat/snap
    signature never can — those keep the hold."""
    return hmac.new(_mk(), f"scan:{name}:{exp}".encode(), hashlib.sha256).hexdigest()[:32]

def scan_link(name: str, ttl_sec: int = 600) -> str:
    exp = int(time.time()) + ttl_sec
    return f"/media/{name}?exp={exp}&sig={_scan_sig(name, exp)}"

SNAP_TTL_SEC = 60
def _snap_sig(name: str, exp: int) -> str:
    return hmac.new(_mk(), f"snap:{name}:{exp}".encode(), hashlib.sha256).hexdigest()[:32]

def own_snap_link(url: str) -> str | None:
    """The sender's own Zap, for showing it in their chat: a snap signature (the only kind view-once media takes), as long as an attachment's link lives."""
    if not url.startswith("/media/"): return None
    name = url.split("/")[-1].split("?")[0]; exp = window_end(MEDIA_LINK_TTL_SEC)
    return f"/media/{name}?exp={exp}&sig={_snap_sig(name, exp)}"

def snap_link(url: str, show_sec: int = 0) -> str | None:
    """One-time Moment open → a link valid for 60 s, or for the Moment's show time if longer (max 1 h), signed in its own namespace."""
    if not url.startswith("/media/"): return None
    name = url.split("/")[-1].split("?")[0]; exp = int(time.time()) + max(SNAP_TTL_SEC, min(3600, int(show_sec or 0)) + 5)
    return f"/media/{name}?exp={exp}&sig={_snap_sig(name, exp)}"

def _viewer_id(db: Session, authorization: str) -> str | None:
    from .routes_config import optional_user
    u = optional_user(db, authorization) if authorization else None
    return u.id if u else None

def signed_ok(m: M.MediaFile, name: str, exp: int | None, sig: str | None, db: Session | None = None) -> bool:
    """A live attachment signature. View-once media: only a live snap signature (made when the Zap is opened, 60 s), never an attachment's, whoever made one.
    R23 (c): a file sent only into groups takes no member-less link while features.groupMediaLinks is ON (a removed member's old link stops)."""
    if not (exp and sig and exp >= time.time()): return False
    if m.view_once: return _eq(sig, _snap_sig(name, exp))      # view-once: only its own short link (next round), never a download link
    if _eq(sig, _media_sig(name, exp)): return not (members_only(db) and _group_only(db, m.id))
    from .media_rights import dl_sig  # §5 download links (own namespace, 5 min)
    return _eq(sig, dl_sig(name, exp))

# R114 port (old fa9b47ed3): Kiosk paid files. A file that is sold (a product with a price) is private whatever else it is used
# for: only its owner or a signed, expiring link (the buyer's) opens it, so a copied raw /media URL of a file that was once
# public stops working. Marker: KV ("paidMedia", <media id>). Members-only post media are R105's "audience" files (media_scope).
def _mid(url: str | None) -> str | None:
    return url.split("/")[-1].split("?")[0].split(".")[0] if url and url.startswith("/media/") else None

_PAID_READY = False

def is_paid(db: Session, mid: str) -> bool:
    """The first call in a process marks the files of paid products that existed before this rule (once, KV marker)."""
    global _PAID_READY
    if not _PAID_READY:
        try:
            if not db.get(M.KV, ("paidMedia", "_backfilled")) or db.scalar(select(func.pg_try_advisory_xact_lock(func.hashtextextended("paidMedia", 0)))):
                with db.begin_nested(): backfill_paid(db)
                db.commit(); _PAID_READY = True      # else another request is at it: the marks stay as they are, so nothing opens too early
        except Exception as e:
            __import__("logging").getLogger("vibeloop").warning("paid media backfill not done (%s)", type(e).__name__)
    return db.get(M.KV, ("paidMedia", mid)) is not None

def sync_paid(db: Session, urls: list[str | None]):
    """Mark or unmark each file: paid while at least one product with a price sells it."""
    from .kvutil import kv_put
    for url in dict.fromkeys(u for u in urls if u):
        if not (mid := _mid(url)): continue
        sold = db.scalar(select(M.Product.id).where(M.Product.media_url == url, M.Product.price > 0).limit(1)) is not None
        r = db.get(M.KV, ("paidMedia", mid))
        if sold and not r: kv_put(db, "paidMedia", mid, {"at": M.now_ms()})      # an upsert: two saves at once can't fail
        elif not sold and r: db.delete(r)
    db.flush()

def unmark_members(db: Session):
    """Once. The released version marked members-only files as paid, which here would shut paying members out (their viewer link isn't a buyer's link).
    The order matters: first record who each file is for (media_scope), then take the mark off, so no file is ever open to everybody in between."""
    from . import media_scope as MS
    from .kvutil import kv_put
    if db.get(M.KV, ("paidMedia", "_members")): return
    for p in db.scalars(select(M.Post).where(M.Post.audience == "members")).all():
        MS.recompute(db, MS._set_uses(db, "post", p.id, p.author_id, MS._post_files(p), MS._post_audience(db, p))); db.flush()
        sync_paid(db, [p.media_url, *[x.get("url") for x in (p.media or []) if isinstance(x, dict)]])
    kv_put(db, "paidMedia", "_members", {"at": M.now_ms()}); db.flush()

def backfill_paid(db: Session):
    unmark_members(db)
    if db.get(M.KV, ("paidMedia", "_backfilled")): return
    sync_paid(db, list(db.scalars(select(M.Product.media_url).where(M.Product.price > 0, M.Product.media_url.isnot(None)))))
    from .kvutil import kv_put; kv_put(db, "paidMedia", "_backfilled", {"at": M.now_ms()}); db.flush()

def can_read_private(db: Session, m: M.MediaFile, name: str, authorization: str, exp: int | None, sig: str | None,
                     gc: str | None = None, gv: str | None = None, gsig: str | None = None) -> bool:
    if signed_ok(m, name, exp, sig, db) or group_link_ok(db, m, name, gc, gv, exp, gsig) or choir_link_ok(db, m, name, gc, gv, exp, gsig): return True
    uid = _viewer_id(db, authorization)
    if not uid: return False
    if uid == m.owner_id: return True
    if m.view_once: return False  # snaps: never via conv membership
    convs = db.scalars(select(M.MediaGrant.conv_id).where(M.MediaGrant.media_id == m.id)).all()
    return bool(convs) and db.scalar(select(M.Conv.id).where(M.Conv.id.in_(convs), M.has_member(M.Conv.members, uid)).limit(1)) is not None

def _file(db: Session, name: str):
    """The media row and its local path, or 404. (m, mid, ext, path, on_disk)"""
    mt = NAME_RE.match(name)
    if not mt: raise HTTPException(404, "Not found")
    mid, ext = mt.groups()
    m = db.get(M.MediaFile, mid)
    path = storage.inside(MEDIA_DIR, f"{mid}.{ext}")
    if path is None: raise HTTPException(404, "Not found")
    on_disk = os.path.isfile(path)   # s3 mode: only files not yet copied to the bucket (or MEDIA_KEEP_LOCAL=1) are still here
    if not m or os.path.dirname(os.path.abspath(path)) != os.path.abspath(MEDIA_DIR) or not (on_disk or storage.is_s3()): raise HTTPException(404, "Not found")
    return m, mid, ext, path, on_disk


def _narrowed(db: Session, m, name: str, v, exp, vsig, authorization: str, sig=None) -> bool:
    """Piece two: published, but for whom? Only `everyone` opens for anybody; else the content's own rule for this viewer, now.
    True when the file is open to some people only (then treated as private); 404 when this viewer isn't one of them."""
    from . import media_scope as MS
    if MS.is_open(db, m): return False
    from .media_rights import dl_sig      # a save link (5 min) was made after asking "may this person see and save it": a phone's download sends no sign-in
    if exp and sig and exp >= time.time() and not m.view_once and _eq(sig, dl_sig(name, exp)): return True
    who = MS.signed_viewer(name, v, exp, vsig) or _viewer_id(db, authorization)
    if not who or not MS.may_view(db, m, who): raise HTTPException(404, "Not found")
    return True


def _staff_review(db: Session, m, authorization: str) -> bool:
    """A private file this viewer can't read otherwise. Still held for its check or blocked, and never sent to anybody: staff look
    at it (can_view_held, below). A clean one isn't opened by a staff role: the case's own answer has a signed link. A case file
    (evidence, proof) never: staff open it through its case (media_cases). Others: only who decides about held files
    (moderation.write), audited, never cached."""
    review = m.scan_status != "clean" and not m.view_once and db.scalar(select(M.MediaGrant.conv_id).where(M.MediaGrant.media_id == m.id).limit(1)) is None
    if review:
        from .media_publish import is_proof
        from .perms import user_perms
        from .security import signed_in
        staff = signed_in(db, authorization)
        review = staff is not None and not is_proof(db, m) and "moderation.write" in user_perms(db, staff)
        if review: audit(db, staff.handle, "media.held_view", m.id); db.commit()
    return review


def _access(db: Session, m, name: str, authorization: str, exp, sig, v, vsig, gc, gv, gsig) -> tuple[bool, bool]:
    """Every rule about who may open this file, in the order it always ran. → (private, scanner); 404 when not allowed
    (404, not 403: don't confirm existence)."""
    if m.kind == "sealed":      # an encrypted chat file opens only for its sender and the chat it was sent into through sealed_files, whatever else it was attached to
        from .routes_chat import sealed_reader
        if not sealed_reader(db, m, _viewer_id(db, authorization)): raise HTTPException(404, "Not found")
    private = m.view_once or not m.public or is_paid(db, m.id)   # R114 port: a sold file too. whatever wasn't published: sent in a chat or not (a draft, a proof, evidence, a paid file)
    narrow = _narrowed(db, m, name, v, exp, vsig, authorization, sig) if not private else False
    scanner = bool(exp and sig and exp >= time.time() and _eq(sig, _scan_sig(name, exp)))   # the Scanner plug's own link
    if private and not scanner and not can_read_private(db, m, name, authorization, exp, sig, gc, gv, gsig):
        if not _staff_review(db, m, authorization): raise HTTPException(404, "Not found")
    if m.scan_status != "clean" and not scanner:
        from .routes_trust import can_view_held
        if not can_view_held(db, m, authorization): raise HTTPException(404, "Not found")  # held for a safety check, or removed
    return private or narrow, scanner      # from here on a narrowed file is treated as private: no shared cache, never a public S3 link


def _headers(m, mid: str, ext: str, private: bool, scanner: bool) -> dict:
    hdr = {"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store" if m.view_once or scanner or m.scan_status != "clean" else "private, max-age=3600" if private else "public, max-age=86400",
           "Content-Security-Policy": "default-src 'none'; media-src 'self'; img-src 'self'; sandbox", "Cross-Origin-Resource-Policy": "same-site"}
    if m.kind not in ("image", "video"):  # documents/audio/anything else download, never render inline
        safe = "".join(ch for ch in (m.name or f"{mid}.{ext}") if ch.isalnum() or ch in "._- ")[:120] or "file"
        hdr["Content-Disposition"] = f'attachment; filename="{safe}"'
    return hdr


def _bucket_reply(name: str, small, part: str, mime: str, hdr: dict, private: bool, via_api: bool, view_once: bool, signed: bool, exp):
    """s3 mode: every check has passed and the file is in the bucket (or a smaller copy is)."""
    if via_api:
        # Held media, the scanner, and private reads authorised by a bearer token stream through the API: a fetch() that
        # sends Authorization can't follow a cross-origin redirect to S3, and media under review never gets a shareable URL.
        if re.fullmatch(r"bytes=(\d+-\d*|-\d+)", part):
            p = storage.open_range(small or name, part)
            if p == "beyond": return JSONResponse({"detail": "Not available"}, status_code=416)
            if not p: return JSONResponse({"detail": "Not found"}, status_code=404)
            _count(p[1]); return StreamingResponse(p[0], status_code=206 if p[2] else 200, media_type=mime, headers={**hdr, "Accept-Ranges": "bytes", "Content-Length": str(p[1]), **({"Content-Range": p[2]} if p[2] else {})})
        got = storage.open_stream(small or name)
        if not got: return JSONResponse({"detail": "Not found"}, status_code=404)
        _count(got[1]); return StreamingResponse(got[0], media_type=mime, headers={**hdr, "Accept-Ranges": "bytes", "Content-Length": str(got[1])})
    ttl = max(1, min(3605, int(exp - time.time()))) if view_once else max(1, min(storage.presign_ttl(False), int(exp - time.time()))) if signed and exp else None   # a Zap/Moment link never outlives its own expiry (≤ 1 h); never longer than the usual presign, never outlives the link it came from
    target = storage.url(small or name, public=not private, content_type=mime, disposition=hdr.get("Content-Disposition"), cache_control=hdr["Cache-Control"], ttl=ttl)
    age = storage.redirect_max_age(not private)
    return RedirectResponse(target, status_code=307, headers={"Cache-Control": f"public, max-age={age}" if age else "no-store", "X-Content-Type-Options": "nosniff"})


def _unchanged(path: str, asked: str, hdr: dict):
    """The caller kept this file and asks if it is still the same (If-None-Match): then a short "yes" (304), not the whole file again.
    Asked only after every check about who may open it. The mark is the one FileResponse sends: time and size, so a rewritten file is a new one."""
    if not asked or hdr["Cache-Control"] == "no-store": return None
    try: st = os.stat(path)
    except OSError: return None
    mark = FileResponse(path, stat_result=st).headers["etag"]
    if mark not in [x.strip().removeprefix("W/") for x in asked.split(",")]: return None
    return Response(status_code=304, headers={**hdr, "ETag": mark})


@router.get("/media/{name}")
def serve(name: str, w: int | None = Query(default=None, ge=1, le=10000), exp: int | None = Query(default=None), sig: str | None = Query(default=None, max_length=64),
          v: str | None = Query(default=None, max_length=40), vsig: str | None = Query(default=None, max_length=64),
          gc: str | None = Query(default=None, max_length=40), gv: str | None = Query(default=None, max_length=40), gsig: str | None = Query(default=None, max_length=64),
          authorization: str = Header(default=""), part: str = Header(default="", alias="Range"), if_none_match: str = Header(default="", max_length=400), db: Session = Depends(get_db)):
    m, mid, ext, path, on_disk = _file(db, name)
    private, scanner = _access(db, m, name, authorization, exp, sig, v, vsig, gc, gv, gsig)
    hdr = _headers(m, mid, ext, private, scanner)
    if gc and gv and exp and gsig and _eq(gsig, _choir_sig(name, gv, gc, exp)): hdr["Cache-Control"] = "no-store"      # a voice of a choir can be taken back at any moment: no copy stays with the listener
    small = None      # a smaller copy of the picture (media_sizes), by the same rules: every check above has passed
    if w and m.kind == "image" and not m.view_once and not scanner and m.scan_status == "clean":
        from . import media_sizes
        small = media_sizes.get(db, m, name, w)
    if not storage.is_s3():   # local mode: exactly as before
        if small:
            from . import media_sizes
            path = media_sizes.path(small)
        same = _unchanged(path, if_none_match, hdr)
        if same: return same
        _count(_size(path)); return FileResponse(path, media_type=m.mime, headers=hdr)
    # ---- s3 mode: every check above has passed; the file is on disk (not copied yet / kept) or already in the bucket ----
    mime, view_once, signed = m.mime, m.view_once, signed_ok(m, name, exp, sig, db)
    via_api = scanner or bool(authorization) or m.scan_status != "clean" or (private and not signed)      # with a sign-in never a redirect: a player would carry it to the other host, and S3 refuses a signed link that comes with one
    def from_bucket(): return _bucket_reply(name, small, part, mime, hdr, private, via_api, view_once, signed, exp)
    same = _unchanged(path, if_none_match, hdr) if on_disk and not small else None
    if same: return same
    return DiskOrBucket(path, from_bucket, media_type=mime, headers=hdr) if on_disk and not small else from_bucket()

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

from . import look_recipe
from .look_recipe import Recipe
from .layers import BLINK_MAX, Sticker
class SparkIn(BaseModel):
    id: str | None = Field(default=None, pattern=r"^[\w-]{3,40}$"); text: str = Field(default="", max_length=200); hue: int = 260; lens: str | None = None; mediaUrl: str | None = Field(default=None, pattern=r"^/media/[\w.-]+$")
    place: str | None = Field(default=None, max_length=120); hours: int = 24; close: bool = False
    chainOf: str | None = Field(default=None, max_length=40); chainOpen: bool = False  # Blink Chains
    # Who sees it. Taken as they come, so that a choice this server can't carry out is REFUSED (blink_choice), never dropped: dropped, it would be public.
    audience: Any = None; include: Any = None; hideFrom: Any = None; audienceIds: Any = None; visibility: Any = None; exclude: Any = None
    recipe: Recipe | None = None  # lens strength
    layers: list[Sticker] | None = Field(default=None, max_length=BLINK_MAX)  # text and art over the Blink
    views: Literal[1, 3, 5] | None = None; showSec: Literal[1, 3, 5, 10] | None = None   # blink_limits.py
    cardOf: str | None = Field(default=None, max_length=40)   # a post card: the post it carries (reposts.py, postCards)

from .config_resolver import BASE as _BASE  # noqa: E402
_BASE["features"].setdefault("blinkChoose", False)   # choosing who sees a Blink (EM-13-072): off until it is switched on
BLINK_CHOICES = ("audienceIds", "visibility", "exclude")   # other words for a choice, which this server doesn't have
MAX_PICKED = 200
BLINK_NOT_YET = "Choosing who sees a story isn't available yet. Nothing was posted."
BLINK_OUT = "This story was posted before, and the choice of who sees it did not count: everyone who can see your stories can see it. Delete it if you don't want that."
BLINK_CHAIN = "Frames of this chain are seen by everyone who can see the chain. Nothing was posted."
BLINK_PICK = "Pick the people who may see it. Nothing was posted."
def _picked(db: Session, u: M.User, v) -> list[str] | None:
    """A list of people who exist, without oneself; None when it isn't one."""
    if not isinstance(v, list) or len(v) > MAX_PICKED or any(not isinstance(x, str) or not x for x in v): return None
    ids = list(dict.fromkeys(x for x in v if x != u.id))
    return ids if len(set(db.scalars(select(M.User.id).where(M.User.id.in_(ids or [""]))))) == len(ids) else None
def blink_choice(db: Session, b: SparkIn, u: M.User) -> tuple[list[str] | None, list[str] | None]:
    """Before anything else is done: who may see it -> (only these, never these). Refuses what can't be carried out; of two answers that differ, the narrower counts."""
    from .realtime import feature
    empty = lambda v: v is None or v == []  # noqa: E731
    wants = b.audience == "custom" or not empty(b.include) or not empty(b.hideFrom)
    ok = (b.audience is None or (isinstance(b.audience, str) and b.audience in ("everyone", "close", "custom"))) and all(empty(getattr(b, k)) for k in BLINK_CHOICES) and (empty(b.include) or b.audience == "custom")
    inc = hid = None
    if ok and wants:
        ok = feature(db, u, "blinkChoose")
        if ok:
            inc, hid = (_picked(db, u, b.include) if b.audience == "custom" else None), (None if empty(b.hideFrom) else _picked(db, u, b.hideFrom))
            if (b.audience == "custom" and not inc) or (not empty(b.hideFrom) and hid is None): raise HTTPException(422, BLINK_PICK)
    if not ok:
        ex = db.get(M.Spark, b.id) if b.id else None
        if ex and ex.author_id == u.id: raise HTTPException(409, BLINK_OUT)   # an older server took it: "nothing was posted" would be untrue
        raise HTTPException(422, BLINK_NOT_YET)
    if b.audience == "close": b.close = True
    if b.chainOf and (inc is not None or hid): raise HTTPException(422, BLINK_CHAIN)
    from .more_glow import hide_too
    return inc, hide_too(db, u, hid)      # and the people hidden from all of this person's stories
def private_blink(close, include, hide) -> bool:
    """Not for everybody: its photo is reached only through the Blink."""
    return bool(close) or include is not None or bool(hide)

@router.post("/sparks")
def create_spark(b: SparkIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .v2common import publishing_open; publishing_open(db)
    from .routes_trust import assert_not_restricted; assert_not_restricted(u)      # as for a Drop: a limited account posts nothing new for everybody
    from . import blink_limits as BL
    from .v2common import LENS_KEYS
    from .routes_uploads import media_for, check_video_length
    from . import publish_rules as PR
    if PR.on(db): PR.check_blink(db, b.mediaUrl)   # R187 s18: a Blink takes one photo or one video (features.publishRules, OFF)
    inc, hid = blink_choice(db, b, u)
    if b.id and (ex := db.get(M.Spark, b.id)):
        if ex.author_id != u.id: raise HTTPException(409, "Id in use")
        if (ex.include_ids, ex.hide_from) != (inc, hid) or (b.close and not ex.close): raise HTTPException(409, BLINK_OUT)   # the one that is out has another audience than this one asks for
        if not BL.same(db, ex, b): raise HTTPException(409, "This story was posted before with another view limit. Delete it if you don't want that.")
        return {**spark_out(ex), **look_recipe.blinks(db, u, [ex]).get(ex.id, {}), **BL.tray(db, u, [ex]).get(ex.id, {})}
    if b.hours not in (1, 6, 12, 24): raise HTTPException(400, "Story timer must be 1, 6, 12 or 24 hours")
    if not b.text.strip() and not b.mediaUrl: raise HTTPException(400, "Write something or add a photo or video")      # words are optional with a photo or video
    card = __import__("app.reposts", fromlist=["card_post"]).card_post(db, b.cardOf, u) if b.cardOf else None
    if card and not b.mediaUrl: raise HTTPException(400, "A post card needs its picture")
    from . import filter_catalog as FC
    if b.lens and b.lens not in LENS_KEYS and not FC.usable(db, u, b.lens): raise HTTPException(400, "Unknown lens")
    if b.lens and not FC.allowed(db, u, b.lens): raise HTTPException(400, "This look is turned off")
    from .user_app import get as ua_get
    from .config_resolver import resolve as _resolve
    ucfg = _resolve(db, u)
    if b.hours > (bh := ua_get(ucfg, "limits.blinkHours")): raise HTTPException(400, f"Blinks last at most {bh} hours")
    if b.lens and b.lens != "none" and b.lens in LENS_KEYS and b.lens not in ua_get(ucfg, "defaults.glow.lenses"): raise HTTPException(400, "This lens is turned off")
    check_video_length(media_for(db, b.mediaUrl), ua_get(ucfg, "limits.blinkVideoMaxSec"))
    look = look_recipe.check(db, u, b.recipe, b.lens, bool(b.mediaUrl)); layers = look_recipe.check_layers(db, u, b.layers, not b.close)
    chain_id = None
    if b.chainOpen and not b.chainOf and inc is None:
        from .photo_paper_extras import may_start; may_start(db, u)
    if b.chainOf:
        from .routes_signature import check_chain_join
        root = check_chain_join(db, u, b.chainOf); chain_id = root.id
        if b.close and not root.close: raise HTTPException(422, BLINK_CHAIN)   # a chain shows all its frames to the same people
        b.close = root.close; b.hours = 24
        if root.include_ids is not None: inc = [x for x in dict.fromkeys([*root.include_ids, root.author_id]) if x != u.id]   # a frame of a chain for chosen people shows to them and its starter: its file stays private too
        hid = root.hide_from or None
    limit = BL.check(db, u, b)
    if limit: BL.close_file(db, u, b.mediaUrl)
    elif private_blink(b.close, inc, hid): close_media(db, b.mediaUrl, u)
    else: mark_public(db, b.mediaUrl, u)
    s = M.Spark(id=b.id or M.nid("s"), author_id=u.id, hue=b.hue, text=b.text, lens=b.lens, media_url=b.mediaUrl, place=_no_coords(b.place), close=b.close, include_ids=inc, hide_from=hid,
                expires_at=(root.expires_at if chain_id else M.now_ms() + b.hours * 3_600_000), chain_id=chain_id, chain_open=bool(b.chainOpen and not chain_id))
    db.add(s); look_recipe.put_blink(db, s.id, look, layers)
    if limit: BL.put(db, s, limit)
    if card: __import__("app.reposts", fromlist=["keep_card"]).keep_card(db, s, card)
    audit(db, u.handle, "spark.create", f"{b.hours}h"); db.commit()
    return {**spark_out(s), **look_recipe.blinks(db, u, [s]).get(s.id, {}), **BL.tray(db, u, [s]).get(s.id, {}), **({"card": {"of": card.id}} if card else {})}

def revault_chain_frames(db: Session, limit: int = 200, dry: bool = False) -> int:
    """Repair (vibeloop8, after the fix in 0cafa8cdb): a frame added before that fix to a chain for chosen people had no audience of
    its own and its file was public. Give it the chain's people (plus the chain's author) and take its file back into the vault.
    A one-time staff action (admin, audited, behind features.chainFrameRepair): it changes stored rows and files."""
    from sqlalchemy.orm import aliased
    from .routes_uploads import media_for
    from .routes_chat import vault_media
    root = aliased(M.Spark)
    rows = db.execute(select(M.Spark, root).join(root, root.id == M.Spark.chain_id).where(M.Spark.include_ids.is_(None), root.include_ids.isnot(None)).limit(limit)).all()
    if dry: return len(rows)
    for f, r in rows:
        f.include_ids = [x for x in dict.fromkeys([*r.include_ids, r.author_id]) if x != f.author_id]; f.hide_from = f.hide_from or r.hide_from
        mf = media_for(db, f.media_url) if f.media_url else None
        a = db.get(M.User, f.author_id)
        if mf and a and mf.owner_id == a.id and not mf.view_once: mf.public = False; vault_media(db, mf, a)
    db.commit(); return len(rows)

def close_media(db: Session, url: str | None, u: M.User):
    """A Blink for close friends keeps its file private, like a Mood: the author, and signed links given to those who may see it."""
    if not url: return
    from .routes_uploads import media_for
    from .routes_chat import vault_media
    mf = media_for(db, url)
    if not mf or mf.owner_id != u.id: raise HTTPException(400, "Upload the media first")
    if mf.view_once: raise HTTPException(400, "A picture meant to be seen once can't be reused")
    if mf.public: raise HTTPException(400, "That file is already public. Upload it fresh for a close friends Blink")
    vault_media(db, mf, u)

def blink_url(s: M.Spark) -> str | None:
    """Call it only for somebody who may see this Blink."""
    return signed_attachment({"url": s.media_url})["url"] if s.media_url and private_blink(s.close, s.include_ids, s.hide_from) else s.media_url

def spark_out(s: M.Spark) -> dict:
    return {"audience": "custom" if s.include_ids is not None else "close" if s.close else "everyone", "includeCount": len(s.include_ids or []), "hideFromCount": len(s.hide_from or []),
            "id": s.id, "by": "me", "hue": s.hue, "text": s.text, "poll": None, "close": s.close, "at": s.at, "lens": s.lens, "mediaUrl": blink_url(s), "place": _safe_place(s.place), "expiresAt": s.expires_at, "chainId": s.chain_id, "chainOpen": bool(s.chain_open)}


@router.get("/admin/blinks/revault-frames")
def revault_count(a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    """Dry run: how many older chain frames would be mended (up to 200 at a time). Changes nothing."""
    return {"count": revault_chain_frames(db, dry=True)}


@router.post("/admin/blinks/revault-frames")
def revault_run(a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    """Mend them: only with features.chainFrameRepair on (owner's approval), audited with the count."""
    from .realtime import feature
    if feature(db, a, "chainFrameRepair") is not True: raise HTTPException(403, "This repair is switched off")
    n = revault_chain_frames(db)
    audit(db, a.handle, "blink.revault_frames", str(n)); db.commit()
    return {"mended": n}
