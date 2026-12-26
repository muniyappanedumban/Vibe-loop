"""A drawn person over a film, falling shapes, and the small word that says what it is (features.avatarUse, OFF; who may be used: avatar_use.py). Pure drawing: no database, no network, no model.
The mouth follows only how loud the voice is, from four drawn faces of the same person: closed, half open, open, eyes shut. It does not know the words, so it never claims to match them.
The person is one row of pictures with times, as the captions are (studio_render.caption_track): one more input however long the film is."""
import math, os
from array import array

RATE, STEP = 8000, 0.1      # the voice as the mouth hears it: plain numbers, ten looks a second
HALF, OPEN, LONGEST = 0.12, 0.45, 3      # of the loudest tenth; and no mouth stays open longer than three tenths
TALL, SAY, MOST_BIGGER = 0.62, 0.026, 1.5
FALLS = ("petals", "stars", "rain", "confetti", "diyas")


def loud(raw: bytes, rate: int = RATE) -> list[float]:
    """How loud each tenth of a second is, 0 to 1 of the loudest one, from 16-bit single-channel sound."""
    a = array("h", raw[:len(raw) // 2 * 2]); n = int(rate * STEP); out = [math.sqrt(sum(x * x for x in part) / len(part)) if (part := a[i:i + n]) else 0.0 for i in range(0, len(a), n)]
    top = max(out, default=0.0); return [round(x / top, 3) for x in out] if top > 60 else [0.0] * len(out)      # nearly nothing there: silence, not a whisper made big


def mouths(heard: list[float], sec: float, seed: int = 0, fps: int = 30, rest: str = "plain") -> list[tuple[str, int]]:
    """[(which face, how many pictures)], together exactly the planned number. heard: this person's voice from the start of the layer."""
    total = max(1, round(sec * fps)); steps = max(1, math.ceil(sec / STEP - 1e-6)); at = [min(total, round(i * STEP * fps)) for i in range(steps)] + [total]; pose, same = [], 0
    for i in range(steps):
        v = heard[i] if i < len(heard) else 0.0; p = "talk" if v >= OPEN else "half" if v >= HALF else rest
        same = same + 1 if pose and p == pose[-1] else 1
        if p != rest and same > LONGEST: p, same = ("half" if p == "talk" else rest), 1
        pose.append(p)
    i, k = 20 + seed % 11, 0      # a blink of two tenths about every three and a half seconds, in a pause if there is one near
    while i + 1 < steps:
        j = next((x for x in range(i, min(i + 8, steps - 1)) if pose[x] == pose[x + 1] == rest), i); pose[j] = pose[j + 1] = "blink"; k += 1; i = j + 30 + (seed + k * 7) % 11
    out: list[tuple[str, int]] = []
    for i, p in enumerate(pose):
        n = at[i + 1] - at[i]
        if not n: continue
        if out and out[-1][0] == p: out[-1] = (p, out[-1][1] + n)
        else: out.append((p, n))
    return out


def faces(pics: dict, flip: bool = False) -> dict:
    """The five pictures of a person, dressed: clothes that are their own picture lie over every face alike, so the face stays the same."""
    from PIL import Image, ImageOps
    out = {p: im for p, im in pics.items() if p != "over" and im is not None}
    if (o := pics.get("over")) is not None: out = {p: Image.alpha_composite(im, o if o.size == im.size else o.resize(im.size, Image.Resampling.LANCZOS)) for p, im in out.items()}
    out["half"] = Image.blend(out["plain"], out["talk"], 0.5); return {p: ImageOps.mirror(im) for p, im in out.items()} if flip else out


def in_circle(im, box: tuple[int, int, int], d: int, back: str):
    """The head in a circle on one colour. box: left, top and side of the square around the head."""
    from PIL import Image, ImageDraw
    x, y, s = box; big = Image.new("RGBA", (d * 2, d * 2), (0, 0, 0, 0)); ImageDraw.Draw(big).ellipse((0, 0, d * 2 - 1, d * 2 - 1), fill=back); ground = big.resize((d, d), Image.Resampling.LANCZOS)
    head = im.crop((x, y, x + s, y + s)).resize((d, d), Image.Resampling.LANCZOS); out = Image.alpha_composite(ground, head); out.putalpha(ground.getchannel("A")); return out


def track(pics: dict, layer: dict, W: int, H: int, at: float, until: float, heard: list[float] | None, tmp: str, k: int, png: bool, fps: int = 30) -> dict:
    """Writes the five faces in their size and one row that says which is seen when: {path, x, y, wave, row, at, until}."""
    from .studio_render import _pam
    f = faces(pics, bool(layer.get("flip"))); plain = f["plain"]; scale = min(2.0, max(0.3, float(layer.get("scale") or 1))); X, Y = float(layer.get("x", 0.5)), float(layer.get("y", 1)); round_ = layer.get("frame") == "circle"
    if round_:
        b = plain.getchannel("A").getbbox() or (0, 0, *plain.size); s = round(min(b[2] - b[0], (b[3] - b[1]) * 0.75) * 1.04); left = round((b[0] + b[2] - s) / 2); top = b[1] - round(s * 0.04); d = max(2, round(min(min(W, H) * 0.42 * scale, s * MOST_BIGGER)))
        f = {p: in_circle(im, (left, top, s), d, str(layer.get("back") or "#22345F")) for p, im in f.items()}; w, h, y = d, d, round(H * Y - d)
    else:
        h = round(min(H * TALL * scale, plain.height * MOST_BIGGER)); w = max(1, round(plain.width * h / plain.height)); y = round(H * Y - h + H * 0.01)
        from PIL import Image
        f = {p: im.resize((w, h), Image.Resampling.LANCZOS) for p, im in f.items()}
    ext = "png" if png else "pam"; rest = "laugh" if layer.get("rest") == "laugh" and "laugh" in f else "plain"; name = lambda p: f"a{k}-{p}.{ext}"
    for p, im in f.items(): im.save(os.path.join(tmp, name(p)), compress_level=1) if png else _pam(im, os.path.join(tmp, name(p)))
    rows = ["ffconcat version 1.0"]; last = rest
    for p, n in mouths(heard if heard and layer.get("act") != "still" else [], until - at, 7 * (k + 1), fps, rest): rows += [f"file '{name(p)}'", f"duration {n / fps:.6f}"]; last = p
    rows += [f"file '{name(rest)}'", f"duration {1 / fps:.6f}", f"file '{name(last)}'"]; path = os.path.join(tmp, f"a{k}.ffconcat")
    with open(path, "w") as g: g.write("\n".join(rows) + "\n")
    return {"path": path, "x": round(W * X - w / 2), "y": y, "how": None if round_ else "wave", "row": True, "at": at, "until": until}


def label_tile(words: list[str], W: int, H: int):
    """(picture, left, top) of the small word at the upper edge. No font, no film: a film with an own avatar or a made voice is never given without it."""
    from PIL import Image, ImageDraw
    from .studio_render import _font_of
    text = " · ".join(words); px = max(12, round(min(W, H) * SAY)); f = _font_of(text, px)
    if f is None: raise RuntimeError("the small word can't be written: its font is missing")
    w, h = round(f.getlength(text) + px * 1.4), round(px * 1.7); im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im); d.rounded_rectangle((0, 0, w - 1, h - 1), h / 2, fill=(10, 14, 26, 190)); d.text((w / 2, h / 2), text, font=f, anchor="mm", fill=(255, 255, 255, 255))
    return im, round((W - w) / 2), round(H * 0.02)


def places(n: int) -> list[tuple[float, float]]:
    """Where the shapes stand, spread evenly and always the same; the phone uses the same rule (lib/people.ts fallAt)."""
    return [((i + 1) * 0.5698402910 % 1, (i + 1) * 0.7548776662 % 1) for i in range(n)]


def _shape(d, what: str, x: float, y: float, r: float, c: str, turn: float) -> None:
    def pt(a, k): return x + math.cos(turn + a) * k, y + math.sin(turn + a) * k
    if what == "rain": d.line([(x, y - r * 1.4), (x, y + r * 1.4)], fill=c, width=max(1, round(r * 0.28)))
    elif what == "confetti": d.polygon([pt(a, r) for a in (0.45, math.pi - 0.45, math.pi + 0.45, -0.45)], fill=c)
    elif what == "stars": d.polygon([pt(i * math.pi / 5 - math.pi / 2, r if i % 2 == 0 else r * 0.42) for i in range(10)], fill=c)
    elif what == "diyas":
        d.pieslice((x - r, y - r * 0.8, x + r, y + r * 0.8), 0, 180, fill=c); d.polygon([(x - r * 0.24, y - r * 0.1), (x + r * 0.24, y - r * 0.1), (x, y - r * 1.05)], fill="#FFC22E"); d.ellipse((x - r * 0.24, y - r * 0.45, x + r * 0.24, y + r * 0.03), fill="#FFC22E")
    else:      # a petal: an ellipse lying as it falls
        c_, s_ = math.cos(turn), math.sin(turn); d.polygon([(x + r * (math.cos(t) * c_ - 0.5 * math.sin(t) * s_), y + r * (math.cos(t) * s_ + 0.5 * math.sin(t) * c_)) for t in (i * math.pi / 9 for i in range(18))], fill=c)


def fall_tile(what: str, colours: list[str], many: int, W: int, H: int):
    """One clear picture two films tall that is the same again after one film, so it can fall for ever without a jump. None when nothing falls."""
    from PIL import Image, ImageDraw
    if many <= 0 or what not in FALLS: return None
    im = Image.new("RGBA", (W, H * 2), (0, 0, 0, 0)); d = ImageDraw.Draw(im); m = min(W, H)
    for i, (x, y) in enumerate(places(many)):
        r = m * (0.016 + 0.004 * (i % 4))
        for k in (-1, 0, 1, 2): _shape(d, what, x * W, (y + k) * H, r, colours[i % len(colours)], i * 2.4)
    return im
