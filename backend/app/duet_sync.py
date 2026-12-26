"""How well two videos move together (features.duetPlus, OFF): the movement of each, ten times a second, and how alike the two lines are.
Only sums of change between small grey pictures are used: nobody is recognised, and nothing of the pictures is kept."""
import subprocess

RATE, SIDE, MOST = 10, 32, 30      # pictures a second, their size, seconds looked at
LAG = 1.0                           # seconds one of them may be late


def movement(path: str) -> list[float]:
    from .render import FFMPEG
    if not FFMPEG: return []
    raw = subprocess.run([FFMPEG, "-v", "error", "-t", str(MOST), "-i", path, "-vf", f"fps={RATE},scale={SIDE}:{SIDE},format=gray", "-f", "rawvideo", "-"], capture_output=True, timeout=60).stdout
    return energy(raw)


def energy(raw: bytes) -> list[float]:
    import numpy as np
    n = len(raw) // (SIDE * SIDE)
    if n < 2: return []
    f = np.frombuffer(raw[:n * SIDE * SIDE], np.uint8).reshape(n, -1).astype(np.float32)
    return [float(x) for x in np.abs(np.diff(f, axis=0)).mean(axis=1)]


def alike(a: list[float], b: list[float]) -> dict | None:
    """{score: 0-100 as the two are, late: how many thousandths of a second b comes after a (below 0: before)}. None: too short, or one of them hardly moves."""
    import numpy as np
    n = min(len(a), len(b))
    if n < RATE * 2: return None
    x, y = np.array(a[:n]), np.array(b[:n])
    if x.std() < 0.15 or y.std() < 0.15: return None

    def near(lag: int) -> float:
        p, q = (x[:n - lag], y[lag:]) if lag >= 0 else (x[-lag:], y[:n + lag])
        return float(np.corrcoef(p, q)[0, 1]) if p.std() > 0 and q.std() > 0 else 0.0
    most = min(int(LAG * RATE), n // 3); by = {k: near(k) for k in range(-most, most + 1)}
    best = max(by, key=lambda k: (round(by[k], 3), -abs(k)))
    if by[best] < 0.2: best = 0      # nothing in common: no lateness to speak of
    return {"score": max(0, min(100, round(by[0] * 100))), "late": round(best * 1000 / RATE), "fixed": max(0, min(100, round(by[best] * 100)))}


def of(original: str, mine: str) -> dict | None:
    try: return alike(movement(original), movement(mine))
    except Exception:      # a score is an extra: the duet is made without one
        __import__("logging").getLogger(__name__).warning("duet score skipped", exc_info=True); return None
