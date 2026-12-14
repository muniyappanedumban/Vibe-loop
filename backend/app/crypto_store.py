"""Secrets at rest: Fernet with a key from env MASTER_KEY. Rotation (R97): set the new key as MASTER_KEY and the old one as
MASTER_KEY_PREVIOUS; values decrypt with either and new writes use the new key; then run the owner's re-encrypt job
(POST /admin/security/reencrypt) and remove MASTER_KEY_PREVIOUS once it reports 0 left. Run it on STAGING first, only after a fresh
backup, and only on the owner's word; it rewrites every encrypted value. In dev, a key file backend/.master_key is generated (gitignored) and a warning logged.
Never log or return plaintext secrets — use mask()."""
import base64, hashlib, logging, os
from cryptography.fernet import Fernet, InvalidToken, MultiFernet

log = logging.getLogger("vibeloop.crypto")
KEY_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".master_key")
PREFIX = "enc:"
_fernet: MultiFernet | None = None

def _as_key(raw: str) -> bytes:
    try:
        k = raw.encode(); Fernet(k); return k
    except (ValueError, TypeError):
        return base64.urlsafe_b64encode(hashlib.sha256(raw.encode()).digest())  # any passphrase → a valid 32-byte key


def _dev_key(path: str | None = None, tries: int = 100) -> str:
    """The dev key file's key, made once. Several workers (or test processes) may start at the same moment: a new key is written to a
    file of its own and then LINKED to the name, which only one of them can do (FileExistsError for the others). So the file is never
    half-written when it is read, and an existing key is never overwritten: whoever loses reads the winner's key."""
    import secrets, time
    path = path or KEY_FILE
    for _ in range(tries):
        try:
            with open(path, "rb") as f: raw = f.read().decode().strip()
            if raw: return raw
            time.sleep(0.02); continue      # an older way of writing it is still in progress: wait for its words
        except FileNotFoundError: pass
        tmp = f"{path}.{os.getpid()}.{secrets.token_hex(4)}"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            new = Fernet.generate_key().decode()
            with os.fdopen(fd, "w") as f: f.write(new); f.flush(); os.fsync(f.fileno())
            try: os.link(tmp, path); return new
            except FileExistsError: continue      # another one was first: read its key
            except OSError:      # no hard links on this disk (some mounts, FAT): one writer at a time, as before
                try: fd2 = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                except FileExistsError: continue
                with os.fdopen(fd2, "w") as f: f.write(new); f.flush(); os.fsync(f.fileno())
                return new
        finally:
            try: os.unlink(tmp)
            except FileNotFoundError: pass
    raise RuntimeError(f"The dev key file {path} stays empty or can't be made: delete it if it is empty (only in development), or set MASTER_KEY")


def _load_key() -> bytes:
    raw = os.environ.get("MASTER_KEY")
    if not raw:
        raw = _dev_key()
        log.warning("MASTER_KEY is not set — using the dev key file backend/.master_key. Set MASTER_KEY in any shared or production environment.")
    return _as_key(raw)

def fernet() -> MultiFernet:
    """The current key first (encrypts), then MASTER_KEY_PREVIOUS if set (still decrypts during a rotation)."""
    global _fernet
    if _fernet is None:
        keys = [Fernet(_load_key())]
        if (old := os.environ.get("MASTER_KEY_PREVIOUS")): keys.append(Fernet(_as_key(old)))
        _fernet = MultiFernet(keys)
    return _fernet

def reset():
    """Forget the loaded keys (after an env change in tests or a rotation)."""
    global _fernet
    _fernet = None

def rotate(token: str) -> str | None:
    """Re-encrypt one stored value under the current key; None if it can't be read with any key."""
    if not token or not token.startswith(PREFIX): return None
    try: return PREFIX + fernet().rotate(token[len(PREFIX):].encode()).decode()
    except InvalidToken: return None

def encrypt(plain: str) -> str: return PREFIX + fernet().encrypt(plain.encode()).decode()

def decrypt(token: str | None) -> str | None:
    if not token: return None
    if not token.startswith(PREFIX): return None
    try: return fernet().decrypt(token[len(PREFIX):].encode()).decode()
    except InvalidToken:
        log.error("A stored secret could not be decrypted (MASTER_KEY changed?)"); return None

def mask(plain: str | None) -> str | None:
    if not plain: return None
    return "••••" + plain[-4:] if len(plain) > 4 else "••••"
