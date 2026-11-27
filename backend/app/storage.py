"""Media storage backend (vlq: storage-s3). MEDIA_BACKEND=local (default — staging unchanged) | s3.

Processing (scan, EXIF strip, probe, render) always works on the local file in MEDIA_DIR. In s3 mode `commit()` then
writes the finished object through to S3 (local copy kept as a cache in this first slice, so render/captions keep
working), `url()` gives a CloudFront URL for public media or a short presigned GET for private media, and `delete()`
removes the object (erasure). No AWS call is made unless MEDIA_BACKEND=s3.

  S3_BUCKET            bucket name (required for s3)
  S3_REGION            default ap-south-1
  S3_PREFIX            key prefix, default "media/"
  MEDIA_PUBLIC_BASE    CloudFront base URL for public media (optional; presigned URLs otherwise)
  S3_PRESIGN_SECONDS   default 300
"""
import os, logging

log = logging.getLogger("vibeloop.storage")


def backend() -> str: return (os.environ.get("MEDIA_BACKEND") or "local").strip().lower()
def is_s3() -> bool: return backend() == "s3"
def _key(name: str) -> str: return (os.environ.get("S3_PREFIX", "media/") or "") + name

_client = None
def client():
    global _client
    if _client is None:
        import boto3
        _client = boto3.client("s3", region_name=os.environ.get("S3_REGION", "ap-south-1"))
    return _client
def _reset():  # tests
    global _client; _client = None

def _bucket() -> str:
    b = os.environ.get("S3_BUCKET")
    if not b: raise RuntimeError("MEDIA_BACKEND=s3 needs S3_BUCKET")
    return b


def commit(path: str, name: str, mime: str | None) -> None:
    """Called after a media file is final on local disk. Local mode: nothing to do."""
    if not is_s3() or not os.path.isfile(path): return
    extra = {"ContentType": mime or "application/octet-stream", "ServerSideEncryption": "AES256"}
    client().upload_file(path, _bucket(), _key(name), ExtraArgs=extra)


def delete(name: str) -> None:
    if not is_s3(): return
    try: client().delete_object(Bucket=_bucket(), Key=_key(name))
    except Exception as e: log.warning("s3 delete %s failed (%s)", name, type(e).__name__)


def exists(name: str) -> bool:
    if not is_s3(): return False
    try: client().head_object(Bucket=_bucket(), Key=_key(name)); return True
    except Exception: return False


def ensure_local(path: str, name: str) -> bool:
    """Make sure the local cache has the file (downloads from S3 in s3 mode). True if the file is on disk."""
    if os.path.isfile(path): return True
    if not is_s3(): return False
    try: client().download_file(_bucket(), _key(name), path); return True
    except Exception: return False


def url(name: str, public: bool, disposition: str | None = None) -> str | None:
    """Redirect target in s3 mode, else None (serve from disk)."""
    if not is_s3(): return None
    base = os.environ.get("MEDIA_PUBLIC_BASE", "").rstrip("/")
    if public and base and not disposition: return f"{base}/{_key(name)}"
    params = {"Bucket": _bucket(), "Key": _key(name)}
    if disposition: params["ResponseContentDisposition"] = disposition
    return client().generate_presigned_url("get_object", Params=params, ExpiresIn=int(os.environ.get("S3_PRESIGN_SECONDS", "300")))
