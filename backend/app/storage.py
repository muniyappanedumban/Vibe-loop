"""Media storage backend (vlq storage-s3). MEDIA_BACKEND=local (default — staging unchanged) | s3.

How s3 mode works (local-first, so a slow or unreachable bucket never fails an upload):
  1. Uploads, the EXIF strip, the blocklist hash, probes, renders and captions all work on a local file in MEDIA_DIR.
  2. Once the media row is committed, commit() copies the file to the bucket and removes the local copy. Files larger than
     S3_SYNC_MAX_MB, and anything S3 refused, are left on disk and picked up by sweep() (the "storage" background loop),
     which retries until the copy is verified. A file is only ever removed locally after its size is confirmed in S3.
  3. GET /media/<id>.<ext> serves from disk while the file is still there, else redirects to a short presigned URL — or
     streams through the API for held media and bearer-authorised requests (see routes_media.serve).
  4. Erasure removes the local file and the object; an S3 delete that fails is queued (kv ns "s3_delete") and retried.
Objects are keyed by media id only (S3_PREFIX + "<id>"): the content type comes from the DB, the original "<id>.<ext>" name
is kept in object metadata (for restore), and no code path has to LIST the bucket to find an extension.
No AWS call is made unless MEDIA_BACKEND=s3. Settings are env (the bucket is infrastructure, not a provider key):
  S3_BUCKET (required) · S3_REGION (ap-south-1) · S3_PREFIX ("media/") · S3_SYNC_MAX_MB (64; 0 = always background)
  MEDIA_KEEP_LOCAL (0; 1 = mirror to S3 but keep serving from disk — safe first step, instant rollback)
  S3_PRESIGN_PUBLIC_SECONDS (600) · S3_PRESIGN_SECONDS (300, private) · S3_SSE (AES256 | aws:kms | bucket) · S3_KMS_KEY_ID
  S3_VERSIONED (0; set 1 only if bucket versioning is on — erasure then deletes every version)
MEDIA_PUBLIC_BASE (CloudFront) is NOT used yet: the provisioned bucket policy lets CloudFront read only public/*, and
publishing public copies there (plus invalidation on takedown) is a follow-up. Runbook: docs/operations/MEDIA_STORAGE.md.
"""
import json, logging, os, secrets, shutil, threading, time

log = logging.getLogger("vibeloop.storage")
from .log_safe import one_line

BACKENDS = ("local", "s3")
DELETE_NS = "s3_delete"         # kv ns: objects still to delete (S3 refused, or an upload was in flight during erasure)
BUSY_DELETE_DELAY_MS = 300_000  # an erase that raced an upload is repeated after this, in case the upload re-created it
TEMP_MAX_AGE_SEC = 3600         # job temp copies left by a worker that died are swept after this
STATUS_TTL_SEC = 30
MIB = 1024 * 1024


# ---------- settings ----------
def backend() -> str: return (os.environ.get("MEDIA_BACKEND") or "local").strip().lower()
def is_s3() -> bool: return backend() == "s3"
def _keep_local() -> bool: return os.environ.get("MEDIA_KEEP_LOCAL", "0").strip() == "1"
def _versioned() -> bool: return os.environ.get("S3_VERSIONED", "0").strip() == "1"

def _int(name: str, default: int, lo: int, hi: int) -> int:
    try: return max(lo, min(hi, int(os.environ.get(name, "") or default)))
    except ValueError: return default

def _prefix() -> str:
    p = os.environ.get("S3_PREFIX", "media/").strip().lstrip("/")
    return p + "/" if p and not p.endswith("/") else p

def _key(name: str) -> str: return _prefix() + name.split(".", 1)[0]   # "<id>.<ext>" or "<id>" → "<prefix><id>"

def _bucket() -> str:
    b = (os.environ.get("S3_BUCKET") or "").strip()
    if not b: raise RuntimeError("MEDIA_BACKEND=s3 needs S3_BUCKET")
    return b

def _media_dir() -> str:
    from .routes_media import MEDIA_DIR
    return MEDIA_DIR

def inside(base: str, name: str) -> str | None:
    """base/name only when it stays inside base (CodeQL path-injection: realpath + base check); None for '..', '/x', links out."""
    root = os.path.realpath(base); p = os.path.realpath(os.path.join(root, name))
    return p if p.startswith(root + os.sep) else None

def _name_re():
    from .routes_media import NAME_RE
    return NAME_RE

def _upload_args(name: str, mime: str | None) -> dict:
    a = {"ContentType": mime or "application/octet-stream", "Metadata": {"name": name}}
    sse = os.environ.get("S3_SSE", "AES256").strip()
    if sse and sse != "bucket":   # "bucket" = send no header, the bucket's default encryption applies
        a["ServerSideEncryption"] = sse
        if sse == "aws:kms" and os.environ.get("S3_KMS_KEY_ID"): a["SSEKMSKeyId"] = os.environ["S3_KMS_KEY_ID"]
    return a

def presign_ttl(public: bool) -> int:
    # Instance-role credentials are only guaranteed for 10 more minutes at signing time, so 600 s is the safe ceiling there.
    return _int("S3_PRESIGN_PUBLIC_SECONDS", 600, 60, 3600) if public else _int("S3_PRESIGN_SECONDS", 300, 30, 3600)

def validate() -> None:
    """Called at API start: refuse to boot with a storage setting that would only fail later, on the first upload."""
    if backend() not in BACKENDS: raise RuntimeError(f"MEDIA_BACKEND must be one of {BACKENDS}, not {backend()!r}")
    if not is_s3(): return
    _bucket()
    if os.environ.get("MEDIA_PUBLIC_BASE", "").strip():
        log.warning("MEDIA_PUBLIC_BASE is set but not used yet: media is served through presigned S3 URLs (see docs/operations/MEDIA_STORAGE.md)")


# ---------- client ----------
_client = None
def client():
    global _client
    if _client is None:
        import boto3
        from botocore.config import Config
        # addressing_style=virtual makes presigned URLs use the REGIONAL host (bucket.s3.<region>.amazonaws.com). The default is
        # the global host, which answers with a redirect for a newly created bucket — and a redirected presigned URL fails.
        _client = boto3.client("s3", region_name=os.environ.get("S3_REGION", "ap-south-1").strip() or "ap-south-1",
                               config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}, connect_timeout=5, read_timeout=30,
                                             retries={"max_attempts": 3, "mode": "standard"}))
    return _client

def _reset():  # tests
    global _client, _status
    _client = None; _status = (0.0, {}); _mirrored.clear()


# ---------- local file helpers ----------
def _quiet_remove(path: str) -> None:
    try: os.remove(path)
    except OSError: pass

def _try_lock(fd: int) -> bool:
    """Exclusive, non-blocking lock on an open file: one uploader per file across threads, processes and containers that
    share the volume. Where flock doesn't exist the lock is skipped (uploads are idempotent, so that is only wasteful)."""
    try: import fcntl
    except ImportError: return True
    try: fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB); return True
    except OSError: return False

def _remote_size(key: str) -> int | None:
    try: return int(client().head_object(Bucket=_bucket(), Key=key)["ContentLength"])
    except Exception as e:
        code = str((getattr(e, "response", None) or {}).get("Error", {}).get("Code", ""))
        if code in ("404", "NoSuchKey", "NotFound"): return None
        raise


# ---------- upload ----------
def push(path: str, name: str, mime: str | None, *, evict: bool, known_new: bool = False) -> str:
    """Copy one FINAL local media file (its row is committed) to the bucket. Returns "uploaded", "present" (already there),
    "busy" (another uploader holds it) or "gone" (no local file). Raises if S3 fails; the local file is then untouched."""
    try: fd = os.open(path, os.O_RDONLY)
    except FileNotFoundError: return "gone"
    try:
        if not _try_lock(fd): return "busy"
        st = os.fstat(fd)
        if st.st_nlink == 0: return "gone"   # another uploader finished and removed it between our open() and lock
        key, state = _key(name), "present"
        if known_new or _remote_size(key) != st.st_size:
            client().upload_file(path, _bucket(), key, ExtraArgs=_upload_args(name, mime)); state = "uploaded"
        if evict:
            if _remote_size(key) != st.st_size: raise RuntimeError(f"{name}: size in S3 differs after upload — local copy kept")
            _quiet_remove(path)   # only ever removed after the copy is verified
        return state
    finally:
        os.close(fd)   # also releases the lock


def commit(path: str, name: str, mime: str | None) -> None:
    """Call right AFTER the media row is committed. s3 mode: copy to the bucket now (so other API hosts can serve it) and drop
    the local copy; big files and failures are left for sweep(). Never raises — the upload has already succeeded."""
    if not is_s3(): return
    try:
        if os.path.getsize(path) > _int("S3_SYNC_MAX_MB", 64, 0, 5120) * MIB: return
        push(path, name, mime, evict=not _keep_local(), known_new=True)
    except FileNotFoundError: return
    except Exception as e:
        log.warning("s3 upload of %s deferred to the background sweep (%s)", one_line(name), type(e).__name__)


_mirrored: set[str] = set()   # MEDIA_KEEP_LOCAL=1: names this process has already verified in the bucket

def _media_rows(ids: list[str]) -> dict[str, str]:
    """{media id: mime} for the ids that have a committed row."""
    from sqlalchemy import select
    from .db import SessionLocal
    from . import models as M
    out: dict[str, str] = {}
    db = SessionLocal()
    try:
        for i in range(0, len(ids), 500):
            for mid, mime in db.execute(select(M.MediaFile.id, M.MediaFile.mime).where(M.MediaFile.id.in_(ids[i:i + 500]))): out[mid] = mime
    finally: db.close()
    return out

def local_names() -> list[str]:
    """Media files ("<id>.<ext>") at the top of MEDIA_DIR. Upload parts, render temp files and sub-folders never match."""
    d, rx = _media_dir(), _name_re()
    try: return sorted(n for n in os.listdir(d) if rx.match(n) and os.path.isfile(os.path.join(d, n)))
    except FileNotFoundError: return []


def sweep(limit: int = 200, budget_sec: float = 45.0, tick=None) -> dict | None:
    """One pass of the background uploader (s3 mode): copy committed local media to the bucket, verify, remove the local
    copy (unless MEDIA_KEEP_LOCAL=1), then retry queued deletes. Files without a media row are never touched — they are
    uploads still in progress (or left by a crashed request). Returns the pass summary, or None when there is nothing to
    do here (local mode, or another process on this volume is sweeping)."""
    if not is_s3(): return None
    d, keep, t0 = _media_dir(), _keep_local(), time.time()
    lock = open(os.path.join(d, ".s3sweep.lock"), "a")
    try:
        if not _try_lock(lock.fileno()): return None
        names = [n for n in local_names() if n not in _mirrored]
        rows = _media_rows([n.split(".", 1)[0] for n in names]) if names else {}
        todo = [n for n in names if n.split(".", 1)[0] in rows]
        out = {"at": int(t0 * 1000), "uploaded": 0, "present": 0, "busy": 0, "failed": 0, "pending": 0, "noRow": len(names) - len(todo), "deleted": 0, "error": None}
        done = 0
        for n in todo[:limit]:
            if time.time() - t0 > budget_sec: break
            try:
                state = push(os.path.join(d, n), n, rows[n.split(".", 1)[0]], evict=not keep)
                if state in out: out[state] += 1
                if state != "busy": done += 1
                if keep and state in ("uploaded", "present"): _mirrored.add(n)
            except Exception as e:
                out["failed"] += 1; out["error"] = f"{type(e).__name__}: {str(e)[:160]}"
                if out["failed"] >= 3: break   # the bucket is unreachable: stop this pass, the next one retries
            if tick: tick()
        out["pending"] = len(todo) - done
        try: out["deleted"] = retry_deletes()
        except Exception as e: out["error"] = out["error"] or f"delete retry: {type(e).__name__}"
        if out["failed"]: log.error("s3 sweep: %s failed, %s pending (%s)", out["failed"], out["pending"], out["error"])
        _write_sweep_status(out)
        return out
    finally:
        lock.close()


def storage_loop(stop: threading.Event, every_sec: float = 5.0):
    """Background loop "storage" (every process that runs loops; one sweeper per media volume at a time)."""
    from . import jobs
    while not stop.wait(every_sec):
        try: sweep(tick=lambda: jobs.beat("storage", every_sec))
        except Exception: log.exception("storage sweep failed")


# ---------- delete / erasure ----------
def _delete_remote(names: list[str]) -> list[str]:
    """Delete objects (every version when S3_VERSIONED=1). Returns the names that could NOT be deleted."""
    if not names: return []
    c, b, failed = client(), _bucket(), []
    from .media_sizes import names as smaller
    by_key = {_key(x): n for n in names for x in (n, *smaller(n))}      # a picture's smaller copies go with it
    objs: list[dict] = []
    if _versioned():
        for k, n in by_key.items():
            try:
                for page in c.get_paginator("list_object_versions").paginate(Bucket=b, Prefix=k):
                    objs += [{"Key": k, "VersionId": v["VersionId"]} for v in (page.get("Versions") or []) + (page.get("DeleteMarkers") or []) if v["Key"] == k]
            except Exception as e:
                log.error("s3 list versions of %s failed (%s)", n, type(e).__name__); failed.append(n)
    else:
        objs = [{"Key": k} for k in by_key]
    for i in range(0, len(objs), 1000):
        chunk = objs[i:i + 1000]
        try:
            r = c.delete_objects(Bucket=b, Delete={"Objects": chunk, "Quiet": True})
            for err in r.get("Errors") or []:
                log.error("s3 delete %s failed (%s)", err.get("Key"), err.get("Code")); failed.append(by_key.get(err.get("Key"), err.get("Key")))
        except Exception as e:
            log.error("s3 delete of %s objects failed (%s)", len(chunk), type(e).__name__); failed += [by_key[o["Key"]] for o in chunk]
    return sorted(set(failed))

def delete(name: str) -> bool:
    """Delete one object now. True if it is gone (or we're in local mode)."""
    if not is_s3(): return True
    try: return not _delete_remote([name])
    except Exception as e:
        log.error("s3 delete %s failed (%s)", name, type(e).__name__); return False

def _queue_delete(db, name: str, busy: bool) -> None:
    from . import models as M
    key = name.split(".", 1)[0][:80]; val = {"name": name, "at": M.now_ms(), "busy": busy}
    row = db.get(M.KV, (DELETE_NS, key))
    if row: row.value = val
    else: db.add(M.KV(ns=DELETE_NS, key=key, value=val))

def erase(names: list[str], db=None) -> None:
    """Erasure of stored media: local files and (s3 mode) their objects. `db` is the caller's session: anything S3 could not
    delete — or whose upload was in flight — is queued there and retried by the sweep, so erasure can't silently half-fail."""
    d, busy = _media_dir(), set()
    from .media_sizes import forget
    for n in names:
        forget(n); p = inside(d, n)
        if p is None: continue
        try: fd = os.open(p, os.O_RDONLY)
        except OSError: continue
        try:
            if not _try_lock(fd): busy.add(n)   # an upload of this file is running: it may re-create the object after our delete
            _quiet_remove(p)
        finally: os.close(fd)
    if not is_s3(): return
    try: failed = set(_delete_remote(list(names)))
    except Exception as e:
        log.error("s3 erase failed (%s)", type(e).__name__); failed = set(names)
    if db is None:
        if failed or busy: log.error("s3 erase: %s object(s) not confirmed deleted and no session to queue them", len(failed | busy))
        return
    for n in failed | busy: _queue_delete(db, n, busy=n in busy and n not in failed)

def retry_deletes(limit: int = 200) -> int:
    """Sweep step: delete queued objects. Rows queued because an upload was in flight wait BUSY_DELETE_DELAY_MS first."""
    from sqlalchemy import select
    from .db import SessionLocal
    from . import models as M
    db = SessionLocal(); n = 0
    try:
        now = M.now_ms()
        rows = [r for r in db.scalars(select(M.KV).where(M.KV.ns == DELETE_NS).limit(limit))
                if not (r.value or {}).get("busy") or now - int((r.value or {}).get("at", 0)) >= BUSY_DELETE_DELAY_MS]
        if not rows: return 0
        failed = set(_delete_remote([(r.value or {}).get("name") or r.key for r in rows]))
        for r in rows:
            if ((r.value or {}).get("name") or r.key) not in failed: db.delete(r); n += 1
        db.commit(); return n
    except Exception:
        db.rollback(); raise
    finally: db.close()

def pending_deletes() -> int | None:
    from sqlalchemy import select, func
    from .db import SessionLocal
    from . import models as M
    db = SessionLocal()
    try: return int(db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == DELETE_NS)) or 0)
    except Exception: return None
    finally: db.close()


# ---------- read ----------
def exists(name: str) -> bool:
    if not is_s3(): return False
    try: return _remote_size(_key(name)) is not None
    except Exception: return False

def present(name: str) -> bool:
    """The file is stored: in the bucket (s3 mode) or at the top of the media folder (local mode)."""
    if is_s3(): return exists(name)
    return bool(_name_re().match(name)) and os.path.isfile(os.path.join(_media_dir(), name))

def url(name: str, *, public: bool, content_type: str | None = None, disposition: str | None = None, cache_control: str | None = None,
        ttl: int | None = None) -> str:
    """Presigned GET for one object (s3 mode). The response type, disposition and cache policy are pinned in the signature,
    so the DB's sniffed type wins over whatever the object carries."""
    params = {"Bucket": _bucket(), "Key": _key(name)}
    if content_type: params["ResponseContentType"] = content_type
    if disposition: params["ResponseContentDisposition"] = disposition
    if cache_control: params["ResponseCacheControl"] = cache_control
    return client().generate_presigned_url("get_object", Params=params, ExpiresIn=max(1, int(ttl)) if ttl is not None else presign_ttl(public))

def redirect_max_age(public: bool) -> int:
    """How long a client may reuse our 307 for PUBLIC media (so its HTTP cache can reuse the same S3 URL): at most half the
    URL's life, so a reused redirect never points at an expired URL. Private redirects are never cached."""
    return min(300, presign_ttl(True) // 2) if public else 0

def open_stream(name: str):
    """(byte chunks, length) to stream an object through the API, or None if it isn't in the bucket."""
    try: o = client().get_object(Bucket=_bucket(), Key=_key(name))
    except Exception as e:
        log.warning("s3 read %s failed (%s)", one_line(name), type(e).__name__); return None
    body = o["Body"]
    def chunks():
        try: yield from body.iter_chunks(1 << 16)
        finally: body.close()
    return chunks(), int(o.get("ContentLength") or 0)

def open_range(name: str, rng: str):
    """A part of an object (a player asks for video and sound in parts, and an iPhone plays nothing without): (byte chunks, length, Content-Range). "beyond": it starts after the end. None: not in the bucket."""
    try: o = client().get_object(Bucket=_bucket(), Key=_key(name), Range=rng)
    except Exception as e:
        if str(((getattr(e, "response", None) or {}).get("Error") or {}).get("Code")) == "InvalidRange": return "beyond"
        log.warning("s3 read %s failed (%s)", one_line(name), type(e).__name__); return None
    body = o["Body"]
    def chunks():
        try: yield from body.iter_chunks(1 << 16)
        finally: body.close()
    return chunks(), int(o.get("ContentLength") or 0), str(o.get("ContentRange") or "")


# ---------- chunks of unfinished uploads (routes_uploads) ----------
def put_part(name: str, data: bytes) -> None:
    client().put_object(Bucket=_bucket(), Key=_key(name), Body=data, **_upload_args(name, None))

def join_parts(names: list[str], path: str) -> None:
    """All chunks in order into one local file; it is only there once it is whole."""
    tmp = f"{path}.{secrets.token_hex(4)}"
    try:
        with open(tmp, "wb") as f:
            for n in names:      # one after the other, appended: download_fileobj seeks to each part's own offset from the start and would write over the one before
                body = client().get_object(Bucket=_bucket(), Key=_key(n))["Body"]
                try: shutil.copyfileobj(body, f, 1 << 20)
                finally: body.close()
        os.replace(tmp, path)
    finally: _quiet_remove(tmp)


# ---------- temp copies for jobs (ffmpeg, whisper) ----------
def _temp_dir() -> str:
    d = os.path.join(_media_dir(), ".s3tmp"); os.makedirs(d, exist_ok=True); return d

def fetch_temp(name: str) -> str | None:
    """s3 mode: a private copy of one media file for a job — a hard link while the file is still local (so the sweep can
    remove the original mid-job), else a download. The caller must release_temp() it. None if the file is nowhere."""
    if not is_s3(): return None
    d, now = _temp_dir(), time.time()
    for f in os.listdir(d):   # copies left by a worker that died mid-job
        p = os.path.join(d, f)
        try:
            if now - os.stat(p).st_ctime > TEMP_MAX_AGE_SEC: os.remove(p)   # ctime: a hard link keeps the original's mtime
        except OSError: pass
    tmp, src = inside(d, f"{secrets.token_hex(6)}-{name}"), inside(_media_dir(), name)
    if tmp is None or src is None: return None
    try: os.link(src, tmp); return tmp
    except FileNotFoundError: pass
    except OSError:   # filesystem without hard links
        try:
            import shutil
            shutil.copyfile(src, tmp); return tmp
        except OSError: _quiet_remove(tmp)
    try: client().download_file(_bucket(), _key(name), tmp); return tmp
    except Exception as e:
        log.warning("s3 fetch %s failed (%s)", one_line(name), type(e).__name__); _quiet_remove(tmp); return None

def release_temp(path: str | None) -> None:
    """Remove a fetch_temp() copy. Anything outside the temp folder (a real MEDIA_DIR file) is left alone."""
    if path and os.path.dirname(os.path.abspath(path)) == os.path.abspath(os.path.join(_media_dir(), ".s3tmp")): _quiet_remove(path)


# ---------- status (vitals, alerts) ----------
_status: tuple[float, dict] = (0.0, {})

def _sweep_status_path() -> str: return os.path.join(_media_dir(), ".s3sweep.json")

def _write_sweep_status(out: dict) -> None:
    """Last pass summary on the shared media volume, so the API container can report what the worker's sweep did."""
    p = _sweep_status_path(); tmp = f"{p}.{os.getpid()}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f: json.dump(out, f)
        os.replace(tmp, p)
    except OSError: _quiet_remove(tmp)

def status(fresh: bool = False) -> dict:
    """For /admin/vitals and the media_storage alert. Never raises; cached for STATUS_TTL_SEC (it calls S3 once)."""
    global _status
    if not is_s3(): return {"backend": backend(), "ok": True}
    at, cached = _status
    if cached and not fresh and time.time() - at < STATUS_TTL_SEC: return cached
    out = {"backend": "s3", "bucket": os.environ.get("S3_BUCKET", ""), "region": os.environ.get("S3_REGION", "ap-south-1"), "prefix": _prefix(),
           "keepLocal": _keep_local(), "versioned": _versioned(), "cdn": "not used yet" if os.environ.get("MEDIA_PUBLIC_BASE", "").strip() else None}
    try: client().head_bucket(Bucket=_bucket()); out["ok"] = True
    except Exception as e: out.update(ok=False, error=type(e).__name__)
    out["localFiles"] = len(local_names())   # with keepLocal off: files still waiting for the sweep (plus uploads in progress)
    out["pendingDeletes"] = pending_deletes()
    try:
        with open(_sweep_status_path(), encoding="utf-8") as f: sw = json.load(f)
        sw["ageSec"] = max(0, int(time.time() - sw.get("at", 0) / 1000)); out["sweep"] = sw
    except (OSError, ValueError): out["sweep"] = None
    _status = (time.time(), out)
    return out

def healthy(st: dict) -> tuple[bool, str]:
    """Alert rule input: is media storage working? (bucket answers, the sweep isn't failing, no erasure delete stuck)."""
    if st.get("backend") != "s3": return True, "local disk"
    if not st.get("ok"): return False, f"bucket {st.get('bucket')} unreachable ({st.get('error')})"
    sw = st.get("sweep") or {}
    if sw.get("failed"): return False, f"background upload failing: {sw.get('error')} · {sw.get('pending')} file(s) waiting"
    if (st.get("pendingDeletes") or 0) > 0 and sw.get("ageSec", 0) > 900: return False, f"{st['pendingDeletes']} erasure delete(s) queued and the sweep last ran {sw['ageSec']} s ago"
    return True, f"s3://{st.get('bucket')}/{st.get('prefix')} · {st.get('localFiles')} local file(s)"
