"""Reads the words in a photo (owner's yes 16 Dec 2026 to a free program for this): Tesseract, a program on our own server. No model service, no key, nothing is sent anywhere.

  words(path or bytes) -> the text, "" when there is none, None when it can't be read here (the program isn't installed, or it took too long)
One helper for all: papers of a store, a courier's slip, and text in a person's own photo. One picture at a time on the whole server, 20 seconds at most, a small grey copy in memory:
nothing is written to the disk. Nothing of the text is logged. The caller says "can't read it now, type it yourself" for None."""
import fcntl, logging, os, shutil, subprocess, time

log = logging.getLogger("vibeloop.read_text"); LIMIT = 20; SIDE = 2000; LANGS = ("eng", "tam", "hin"); _have: list[str] | None = None

def program() -> str | None: return shutil.which("tesseract")
def languages() -> list[str]:
    """Which of our languages the program on this server knows. Asked once."""
    global _have
    if _have is None:
        p = program()
        try: got = subprocess.run([p, "--list-langs"], capture_output=True, timeout=10, check=False).stdout.decode("utf-8", "replace").split() if p else []
        except (OSError, subprocess.SubprocessError): got = []
        _have = [x for x in LANGS if x in got]
    return _have

def _small(src: str | bytes) -> bytes:
    import io
    from PIL import Image, ImageOps
    from . import image_limits  # noqa: F401  a picture that is too big is refused
    from .magic_edit import TURNS
    with Image.open(io.BytesIO(src) if isinstance(src, bytes) else src) as i:
        i.draft("L", (SIDE, SIDE)); turn = TURNS.get(i.getexif().get(274, 1)); g = i.convert("L"); g = ImageOps.autocontrast(g); g.thumbnail((SIDE, SIDE)); g = g.transpose(Image.Transpose[turn]) if turn else g; out = io.BytesIO(); g.save(out, "PNG"); return out.getvalue()

def words(src: str | bytes) -> str | None:
    from .render import media_dir
    p, have = program(), languages()
    if not p or not have: return None
    lock = open(os.path.join(media_dir(), ".read_text.lock"), "a"); end = time.monotonic() + LIMIT
    try:
        while True:      # one at a time, over all workers of this server
            try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB); break
            except OSError:
                if time.monotonic() > end: return None
                time.sleep(0.2)
        r = subprocess.run([p, "stdin", "stdout", "-l", "+".join(have), "--psm", "3"], input=_small(src), capture_output=True, timeout=LIMIT, check=False, env={"PATH": os.environ.get("PATH", ""), "OMP_THREAD_LIMIT": "1", **({"TESSDATA_PREFIX": os.environ["TESSDATA_PREFIX"]} if "TESSDATA_PREFIX" in os.environ else {})})
        return r.stdout.decode("utf-8", "replace").replace("\x0c", "").strip()[:20_000] if r.returncode == 0 else None
    except (OSError, subprocess.SubprocessError, ValueError): log.warning("a picture could not be read"); return None
    finally: lock.close()
