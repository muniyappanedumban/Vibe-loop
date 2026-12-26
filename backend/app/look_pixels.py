"""A new filter (owner 26 Dec 2026, data/new_looks.json) put into the pixels of a saved photo, the way the app draws it (mobile lib/newLooks.ts + TrueLook.tsx):
one colour matrix by the CSS definitions, then washes that multiply or screen, dark edges and film grain. tests/test_new_looks.py holds the numbers of both.
A frame, a blur or a moving part is drawn by the app only: `apply` says so with False, it is never guessed."""
import math
from PIL import Image, ImageChops
from .filter_catalog import looks_file


def split(key: str | None) -> tuple[str, float]:
    k, _, v = (key or "").partition("@")
    try: return k, min(1.0, max(0.0, float(v))) if v else 1.0
    except ValueError: return k, 1.0

def row(key: str, old: bool) -> tuple[list, str] | None:
    """(the look's numbers, its frame). `old`: a retired key gives the look it is drawn with now."""
    d = looks_file(); to = key if not old else d["old"].get(key, key); k, _, frame = to.partition("+")
    r = next((x for x in d["rows"] if x[0] == k), None)
    return (r, frame or r[12]) if r and (r[0] != "none" or frame) else None

def _mul(a, b): return [[sum(a[i][n] * b[n][j] for n in range(3)) + (a[i][3] if j == 3 else 0) for j in range(4)] for i in range(3)]

def matrix(r: list, t: float = 1.0) -> list[list[float]]:
    """3 rows of r, g, b and what is added (0 to 1)."""
    mix = lambda a, b: a + (b - a) * t
    b, c, s, h, sp, gr = mix(1, r[3]), mix(1, r[4]), mix(1, r[5]), math.radians(r[6] * t), 1 - r[7] * t, 1 - r[8] * t; o = .5 - .5 * c; C, S = math.cos(h), math.sin(h)
    steps = [
        [[c, 0, 0, o], [0, c, 0, o], [0, 0, c, o]],
        [[.213 + .787 * s, .715 - .715 * s, .072 - .072 * s, 0], [.213 - .213 * s, .715 + .285 * s, .072 - .072 * s, 0], [.213 - .213 * s, .715 - .715 * s, .072 + .928 * s, 0]],
        [[.213 + C * .787 - S * .213, .715 - C * .715 - S * .715, .072 - C * .072 + S * .928, 0], [.213 - C * .213 + S * .143, .715 + C * .285 + S * .14, .072 - C * .072 - S * .283, 0], [.213 - C * .213 - S * .787, .715 - C * .715 + S * .715, .072 + C * .928 + S * .072, 0]],
        [[.393 + .607 * sp, .769 - .769 * sp, .189 - .189 * sp, 0], [.349 - .349 * sp, .686 + .314 * sp, .168 - .168 * sp, 0], [.272 - .272 * sp, .534 - .534 * sp, .131 + .869 * sp, 0]],
        [[.2126 + .7874 * gr, .7152 - .7152 * gr, .0722 - .0722 * gr, 0], [.2126 - .2126 * gr, .7152 + .2848 * gr, .0722 - .0722 * gr, 0], [.2126 - .2126 * gr, .7152 - .7152 * gr, .0722 + .9278 * gr, 0]]]
    m = [[b, 0, 0, 0], [0, b, 0, 0], [0, 0, b, 0]]
    for x in steps: m = _mul(x, m)
    return m

def apply(img: Image.Image, key: str, old: bool = False) -> tuple[Image.Image, bool] | None:
    """(the picture with the look, whether everything of it is in there). None: not one of the new looks."""
    k, t = split(key); hit = row(k, old)
    if not hit: return None
    r, frame = hit; alpha = img.getchannel("A") if img.mode == "RGBA" else None; m = matrix(r, t)
    out = img.convert("RGB").convert("RGB", tuple(v if j < 3 else v * 255 for line in m for j, v in enumerate(line)))
    for w in filter(None, (r[9] or "").split("+")):
        colour, a, how = w.split("@"); over = Image.new("RGB", out.size, colour)
        out = Image.blend(out, (ImageChops.multiply if how == "multiply" else ImageChops.screen)(out, over), float(a) * t)
    if r[10] * t > 0:
        n = 64; edge = Image.new("L", (n, n)); edge.putdata([round(255 * min(.8, r[10] * t) * min(1, max(0, (math.hypot((x + .5) / n - .5, (y + .5) / n - .5) / .72 - .5) / .5))) for y in range(n) for x in range(n)])
        out = Image.composite(Image.new("RGB", out.size, "black"), out, edge.resize(out.size, Image.Resampling.BICUBIC))
    if r[11] * t > 0:
        tile = Image.effect_noise((256, 256), 60); g = Image.new("L", out.size)
        for y in range(0, out.height, 256):
            for x in range(0, out.width, 256): g.paste(tile, (x, y))
        out = Image.blend(out, Image.merge("RGB", (g, g, g)), min(.5, r[11] * t) * .5)
    out = out.convert("RGBA")
    if alpha: out.putalpha(alpha)
    return out, not frame and not r[13]
