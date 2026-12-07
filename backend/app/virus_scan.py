"""B/24: shared documents and archives go through a virus scanner (ClamAV's clamd) before anybody can open them.
OFF until CLAMD_ADDR (host:port, on the private network only: clamd has no password) is set; no scanner is bundled.
Photos, videos and voice notes aren't scanned, nor is anything above CLAMD_MAX_MB, which must not exceed clamd's own StreamMaxLength (25 MB as delivered)."""
import os, socket, struct, threading, time

BLOCK = 1 << 16
SLOTS = threading.BoundedSemaphore(4)      # each scan holds a database connection and a thread: a hanging scanner must not take them all


class Unavailable(Exception): """The scanner gave no verdict."""


def address() -> tuple[str, int] | None:
    a = os.environ.get("CLAMD_ADDR", "").strip()
    if not a: return None
    host, _, port = a.rpartition(":"); return (host or a, int(port) if host else 3310)


def too_big(size: int) -> bool: return size > int(os.environ.get("CLAMD_MAX_MB", "25")) * 1024 * 1024


def scan(path: str, seconds: float = 15) -> str | None:
    if not SLOTS.acquire(blocking=False): raise Unavailable("busy")
    try: return _scan(path, seconds)
    finally: SLOTS.release()


def _scan(path: str, seconds: float) -> str | None:
    """None: clean. Otherwise the name of what was found. Never "clean" without the scanner saying so."""
    end = time.monotonic() + seconds
    def left() -> float:
        if (t := end - time.monotonic()) <= 0: raise Unavailable("too slow")
        return t
    try:
        with socket.create_connection(address(), timeout=min(3, seconds)) as s, open(path, "rb") as f:
            s.sendall(b"zINSTREAM\0")
            while b := f.read(BLOCK): s.settimeout(left()); s.sendall(struct.pack("!I", len(b)) + b)
            s.sendall(struct.pack("!I", 0)); said = b""
            while not said.endswith(b"\0") and len(said) < 1000:
                s.settimeout(left())
                if not (b := s.recv(1000)): break
                said += b
    except OSError as e: raise Unavailable(type(e).__name__) from e
    t = said.rstrip(b"\0\n").decode("utf-8", "replace")
    if t == "stream: OK": return None
    if t.startswith("stream: ") and t.endswith(" FOUND"): return t[8:-6][:80]
    raise Unavailable(t[:80] or "no answer")
