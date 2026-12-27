"""Where the sealed ID files lie (R123 trust vault). Until now: one host's own disk (TRUST_BLOB_DIR). With two to four servers behind one
address, the staff member answered by another server could not open them (27 Dec). With TRUST_IN_BUCKET=1 and MEDIA_BACKEND=s3 the sealed
bytes also go to the bucket under their own prefix (TRUST_S3_PREFIX, default trust/), and a read that finds nothing on this disk asks the bucket.
The bytes are Fernet-sealed before they get here (trust.upload), so the bucket never holds a readable picture. The disk copy stays while
MEDIA_KEEP_LOCAL=1, as for media. Deleting deletes both; a bucket delete that fails is said, never swallowed (retention must be true)."""
import logging, os
from . import storage

log = logging.getLogger("vibeloop.trust")


def on() -> bool: return os.environ.get("TRUST_IN_BUCKET", "0").strip() == "1" and storage.is_s3()

def _prefix() -> str:
    p = os.environ.get("TRUST_S3_PREFIX", "trust/").strip().lstrip("/")
    return p + "/" if p and not p.endswith("/") else p

def key(name: str) -> str: return _prefix() + name


def put(name: str, sealed: bytes) -> str:
    """Into the bucket, if it is on. Raises if the bucket refuses: the caller keeps the disk copy and says so. → "bucket" or "disk"."""
    if not on(): return "disk"
    storage.client().put_object(Bucket=storage._bucket(), Key=key(name), Body=sealed, ContentType="application/octet-stream", ServerSideEncryption="AES256")
    return "bucket"


def get(name: str) -> bytes | None:
    """The sealed bytes from the bucket, None when it is off or has none."""
    if not on(): return None
    try: return storage.client().get_object(Bucket=storage._bucket(), Key=key(name))["Body"].read()
    except Exception as e:
        if type(e).__name__ in ("NoSuchKey", "ClientError") and "NoSuchKey" in str(e) or type(e).__name__ == "NoSuchKey": return None
        raise


def delete(name: str) -> None:
    """Out of the bucket too. Raises when the bucket refuses, so the retention sweep tries again instead of calling it deleted."""
    if not on(): return
    storage.client().delete_object(Bucket=storage._bucket(), Key=key(name))
