"""Creator Studio 1.0, part 1: makes a project (studio_project.py) into one video, on the Studio queue's FFmpeg (studio_ffmpeg.py).

Clip by clip, then together: every clip becomes a piece of exactly as many pictures as planned, clips that flow into each other are joined, and
one last pass lays the extra clips, the texts, the captions, the sounds and the mark on it. So memory stays small however long the project
is, the person sees how far it is, and it can be stopped between and during steps. Words are drawn by us as pictures (every Indian script, the
word being said in its own colour); no word of a person ever reaches a command. Commands are lists, never a shell line; inputs are only
files on this disk, only real media containers. The finished file is looked over before it is given: length, sound and picture, black parts, loudness."""
import os, re, secrets, shutil, subprocess, tempfile, time
from . import models as M
from . import studio_ffmpeg as SF
from .studio_project import DOC, FPS, SHAPES, Clip, Project, files, items, meets, seconds

ARATE = 48000
STEP_MOST = int(os.environ.get("STUDIO_STEP_SEC", "1800"))
DISK_LEFT = 2 * 1024 ** 3      # a job never fills the server's disk
WORDS_MOST = 4000
XF = {"fade": "fade", "black": "fadeblack", "slide": "slideleft", "wipe": "wiperight"}
CAP_AT = {"top": 0.07, "middle": 0.36, "bottom": 0.64}; CAP_H = 0.28; CAP_SIZE = {"small": 0.045, "medium": 0.06, "big": 0.08}


class Run:
    """One job's steps: each has a time limit, says how far the whole is, and ends at once when the person stops the job."""
    def __init__(self, jid: str, b: str, steps: int): self.jid, self.b, self.steps, self.n, self.seen = jid, b, max(1, steps), 0, 0.0

    def ask(self) -> None:
        from .db import SessionLocal
        from .studio_jobs import NS, Cancelled
        with SessionLocal() as db:
            r = db.get(M.KV, (NS, self.jid), with_for_update=True)
            if not r or r.value.get("status") != "running": raise Cancelled()      # stopped, or the account is gone
            r.value = {**r.value, "progress": round(min(0.99, self.n / self.steps), 2)}; db.commit()
        self.seen = time.monotonic()

    def go(self, args: list[str]) -> str:
        self.ask(); start = time.monotonic()
        with tempfile.TemporaryFile() as err:
            p = subprocess.Popen([self.b, "-hide_banner", "-nostdin", "-y", *args], stdout=subprocess.DEVNULL, stderr=err)
            try:
                while True:
                    try: p.wait(timeout=1); break
                    except subprocess.TimeoutExpired: pass
                    if time.monotonic() - start > STEP_MOST: raise TimeoutError("a step took too long")
                    if time.monotonic() - self.seen > 3: self.ask()
            finally:
                if p.poll() is None: p.kill(); p.wait()
            err.seek(0, 2); size = err.tell(); err.seek(max(0, size - 400_000)); text = err.read().decode("utf-8", "replace")
        if p.returncode: raise RuntimeError(f"engine step {self.n + 1} ended with {p.returncode}: {text[-300:]}")
        self.n += 1; return text


def canvas(shape: str, short: int) -> tuple[int, int]:
    a, b = SHAPES[shape]; s = short / min(a, b); return round(a * s / 2) * 2, round(b * s / 2) * 2


def look_vf(c: Clip) -> str:
    from .studio_more import colour_vf
    lk, f = c.look, []
    if lk.light or lk.colour: f.append(f"hue=b={lk.light / 100 * 2.5:.3f}:s={1 + lk.colour / 100:.3f}")
    if lk.contrast:
        k = abs(lk.contrast) / 100 * 0.22; names = ("rimin", "gimin", "bimin", "rimax", "gimax", "bimax") if lk.contrast > 0 else ("romin", "gomin", "bomin", "romax", "gomax", "bomax")
        f.append("colorlevels=" + ":".join(f"{n}={k:.3f}" if n.endswith("min") else f"{n}={1 - k:.3f}" for n in names))
    if x := colour_vf({"temp": lk.temp, "tint": lk.tint}, None): f.append(x)
    return ",".join(f)


def clip_vf(c: Clip, W: int, H: int, fit: str, way: str | None = None) -> str:
    """[0:v] → [v]: turned, sped, zoomed, coloured, and laid on the film's shape. Exactly the planned number of pictures. way: the part that follows a face or thing (studio_follow.crop)."""
    n = round(c.length * FPS); f = []
    if c.turn: f.append({90: "transpose=clock", 180: "hflip,vflip", 270: "transpose=cclock"}[c.turn])
    if c.flip: f.append("hflip")
    if c.steady and c.kind == "video": f.append("deshake=rx=32:ry=32:edge=mirror")
    f.append("setpts=PTS-STARTPTS")
    if c.reverse and c.kind == "video": f.append("reverse,setpts=PTS-STARTPTS")
    if c.kind == "video" and c.speed != 1: f.append(f"setpts=PTS/{c.speed:g}")
    f.append(f"fps={FPS}" if c.kind != "still" else f"trim=end_frame=1,fps={FPS}")
    moving = c.zoomTo is not None and abs(c.zoomTo - c.zoom) > 0.01 and not way
    if way: f.append(way)
    elif c.zoom > 1 and not moving: f.append(f"crop=trunc(iw/{c.zoom:g}/2)*2:trunc(ih/{c.zoom:g}/2)*2:(iw-ow)*{c.x:.3f}:(ih-oh)*{c.y:.3f}")
    if lk := look_vf(c): f.append(lk)
    g = "[0:v:0]" + ",".join(f)
    if fit == "fill": g += f",scale={W}:{H}:force_original_aspect_ratio=increase:flags=bicubic,crop={W}:{H}:(iw-{W})*{c.x:.3f}:(ih-{H})*{c.y:.3f}"
    elif fit == "fit": g += f",scale={W}:{H}:force_original_aspect_ratio=decrease:force_divisible_by=2:flags=bicubic,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2"
    else: g += (f",split[a][b];[b]scale={W // 8 * 2}:{H // 8 * 2}:force_original_aspect_ratio=increase,crop={W // 8 * 2}:{H // 8 * 2},gblur=sigma=12,scale={W}:{H}[back];"
                f"[a]scale={W}:{H}:force_original_aspect_ratio=decrease:force_divisible_by=2:flags=bicubic[front];[back][front]overlay=(W-w)/2:(H-h)/2")
    if moving:      # a slow zoom, worked out on a picture twice the size so it glides
        g += f",scale={W * 2}:{H * 2},zoompan=z='{c.zoom:g}+({c.zoomTo - c.zoom:.4f})*on/{max(1, n - 1)}':x='(iw-iw/zoom)*{c.x:.3f}':y='(ih-ih/zoom)*{c.y:.3f}':d=1:s={W}x{H}:fps={FPS}"
    return g + f",setsar=1,tpad=stop=-1:stop_mode=clone,trim=end_frame={n},setpts=N/{FPS}/TB,format=yuv420p[v]"


def clip_af(c: Clip, heard: bool) -> str:
    from .render import atempo
    d = c.length
    if not heard or c.kind != "video" or c.sound == 0: return f"anullsrc=r={ARATE}:cl=stereo,atrim=duration={d:.4f}[a]"
    f = ["asetpts=PTS-STARTPTS"]
    if c.reverse: f.append("areverse,asetpts=PTS-STARTPTS")
    if c.speed != 1: f.append(atempo(c.speed))
    if c.clean: f.append("highpass=f=80,afftdn=nf=-25")
    if c.sound != 1: f.append(f"volume={c.sound:.2f}")
    f += [f"aresample={ARATE}:async=1:first_pts=0", "aformat=sample_fmts=s16:channel_layouts=stereo", f"apad,atrim=duration={d:.4f}"]
    if c.fadeIn: f.append(f"afade=t=in:d={min(c.fadeIn, d):.2f}")
    if c.fadeOut: o = min(c.fadeOut, d); f.append(f"afade=t=out:st={d - o:.3f}:d={o:.2f}")
    return "[0:a:0]" + ",".join(f) + "[a]"


def mid_codec() -> list[str]: return ["-c:v", "mpeg4", "-q:v", "1", "-qmin", "1", "-c:a", "pcm_s16le", "-ar", str(ARATE), "-ac", "2", "-f", "matroska"]      # between the steps only: nearly nothing is lost


def clip_args(c: Clip, src: str, out: str, W: int, H: int, fit: str, heard: bool, way: str | None = None) -> list[str]:
    if c.kind == "photo": inp = ["-loop", "1", "-framerate", str(FPS), "-t", f"{c.length + 0.1:.3f}", "-protocol_whitelist", "file", "-i", src]
    else: inp = ["-ss", f"{c.start:.3f}", "-t", f"{1 if c.kind == 'still' else c.end - c.start:.3f}", *SF.ONLY, "-i", src]
    return [*inp, "-filter_complex", clip_vf(c, W, H, fit, way) + ";" + clip_af(c, heard), "-map", "[v]", "-map", "[a]", "-map_metadata", "-1", *mid_codec(), out]


def join_args(parts: list[tuple[str, float, str]], over: list[float], out: str) -> list[str]:
    """Clips that flow into each other: (file, seconds, how it meets the next)."""
    inp = [x for p, _, _ in parts for x in (*SF.ONLY, "-i", p)]; g, v, a, at = [], "[0:v]", "[0:a]", 0.0
    for i in range(1, len(parts)):
        at += parts[i - 1][1] - over[i - 1]
        g += [f"{v}[{i}:v]xfade=transition={XF[parts[i - 1][2]]}:duration={over[i - 1]:.4f}:offset={at:.4f}[v{i}]", f"{a}[{i}:a]acrossfade=d={over[i - 1]:.4f}[a{i}]"]; v, a = f"[v{i}]", f"[a{i}]"
    return [*inp, "-filter_complex", ";".join(g), "-map", v, "-map", a, *mid_codec(), out]


# ---- words -------------------------------------------------------------------------------------------------------------------------------

def _font_of(text: str, px: int):
    from PIL import ImageFont
    from .timeline_render import font_for
    p = font_for(text); return ImageFont.truetype(p, px) if p else None


def in_order(row: list[int], rtl: list[bool]) -> list[int]:
    """The words of one line from left to right: an Urdu run reads from the right, English inside it still from the left."""
    if not any(rtl[i] for i in row): return row
    base, runs = rtl[row[0]], []
    for i in row:
        if runs and rtl[runs[-1][0]] == rtl[i]: runs[-1].append(i)
        else: runs.append([i])
    return [i for r in (reversed(runs) if base else runs) for i in (reversed(r) if rtl[r[0]] else r)]


def draw_caption(words: list[str], W: int, H: int, look, now: int | None = None, second: int | None = None, upto: int | None = None):
    """The strip with this caption on it, or None when a letter's font isn't here. Always whole: more words mean smaller letters, never cut ones. second: where the second language begins, on a line of its own. upto: only the first so many words are there yet, each already in its place."""
    from PIL import Image, ImageDraw
    from .layer_export import _hex
    from .timeline_render import RTL
    rtl = [bool(RTL.search(w)) for w in words]; sh = round(H * CAP_H / 2) * 2; room = W * 0.88; px = round(min(W, H * 0.75) * CAP_SIZE[look.size] * 1.2)
    while True:
        fonts = [_font_of(w, px) for w in words]
        if any(f is None for f in fonts): return None
        gap = px * 0.28; wide = [f.getlength(w) for f, w in zip(fonts, words)]; rows, row, x = [], [], 0.0
        for i, w in enumerate(wide):
            if row and (x + w > room or i == second): rows.append(row); row, x = [], 0.0
            row.append(i); x += w + gap
        rows.append(row); lh = px * 1.5
        if px <= 10 or (len(rows) <= (2 + (second is not None) if px > H * 0.026 else 4) and lh * len(rows) <= sh and max(wide) <= room): break
        px = max(10, int(px * 0.92))
    im = Image.new("RGBA", (W, sh), (0, 0, 0, 0)); d = ImageDraw.Draw(im); top = {"top": 0, "middle": (sh - lh * len(rows)) / 2, "bottom": sh - lh * len(rows)}[look.place]
    for k, row in enumerate(rows):
        tot = sum(wide[i] for i in row) + gap * (len(row) - 1); x = (W - tot) / 2; y = top + lh * k + lh * 0.72
        if look.box and (upto is None or row[0] < upto or (second is not None and row[0] >= second)): d.rounded_rectangle((x - px * 0.35, top + lh * k, x + tot + px * 0.35, top + lh * (k + 1)), px * 0.25, fill=(0, 0, 0, 165))
        for i in in_order(row, rtl):
            if upto is not None and upto <= i < (second if second is not None else len(words)): x += wide[i] + gap; continue
            d.text((x, y), words[i], font=fonts[i], anchor="ls", fill=_hex(look.mark if look.mark and i == now else look.colour), **({} if look.box else {"stroke_width": max(1, px // 14), "stroke_fill": (0, 0, 0, 220)})); x += wide[i] + gap
    return im


def caption_steps(p: Project, total: float, words_too: bool) -> list[tuple[float, float, list[str], int | None, int | None]]:
    """(from, to, words, the word being said) in order, never two at once. A second line is shown under the first."""
    out, last = [], 0.0
    for c in sorted(items(p, "captions"), key=lambda i: i.at):
        x = c.model_extra or {}; a, z = max(c.at, last), min(c.until, total); ws = " ".join(str(x.get("text") or "").split())[:300].split()
        if not ws or z - a < 1 / FPS: continue
        alt = " ".join(str(x.get("alt") or "").split())[:300].split(); said = [w for w in x.get("words") or [] if isinstance(w, dict)] if words_too and p.captions.mark else []; two = len(ws) if alt else None
        times = []
        if len(said) == len(ws):
            try: times = [min(z, max(a, float(w["at"]))) for w in said]
            except (KeyError, TypeError, ValueError): times = []
        if times and times == sorted(times):
            if times[0] > a: out.append((a, times[0], ws + alt, None, two))
            out += [(s, e, ws + alt, i, two) for i, (s, e) in enumerate(zip(times, [*times[1:], z])) if e > s]
        else: out.append((a, z, ws + alt, None, two))
        last = z
    return out


def word_times(x: dict, a: float, z: float, n: int) -> list[float]:
    """When each word comes: as it was heard, else evenly, a little faster than one reads."""
    said = [w for w in x.get("words") or [] if isinstance(w, dict)]
    if len(said) == n:
        try:
            t = [min(z, max(a, float(w["at"]))) for w in said]
            if t == sorted(t): return [a, *t[1:]]
        except (KeyError, TypeError, ValueError): pass
    step = min(0.4, (z - a) / n); return [a + i * step for i in range(n)]


def moving_steps(p: Project, total: float) -> list[dict]:
    """The captions with the way they come (CaptionLook.move), as pictures in order: which words, and how big, how low and how clear."""
    how, out, last = p.captions.move, [], 0.0; one = 1 / FPS
    if how in ("pop", "rise"):
        was = None; shapes = [(0.7, 0, 0.5), (0.9, 0, 1), (1.08, 0, 1), (1.04, 0, 1)] if how == "pop" else [(1, (6 - k) / 6, (k + 1) / 7) for k in range(6)]
        for a, z, ws, now, two in caption_steps(p, total, True):
            new = was is None or was[1] != ws or a - was[0] > one; was = (z, ws); t = a
            if new:
                for big, low, see in shapes:
                    if t + one < z: out.append({"at": t, "until": t + one, "ws": ws, "now": now, "two": two, "big": big, "low": low, "see": see}); t += one
            out.append({"at": t, "until": z, "ws": ws, "now": now, "two": two})
        return out
    for c in sorted(items(p, "captions"), key=lambda i: i.at):
        x = c.model_extra or {}; a, z = max(c.at, last), min(c.until, total); ws = " ".join(str(x.get("text") or "").split())[:300].split()
        if not ws or z - a < one: continue
        alt = " ".join(str(x.get("alt") or "").split())[:300].split(); times = word_times(x, a, z, len(ws)) if how == "type" or len(x.get("words") or []) == len(ws) else [a + i * (z - a) / len(ws) for i in range(len(ws))]
        for i, (s, e) in enumerate(zip(times, [*times[1:], z])):
            if e - s >= one / 2: out.append({"at": s, "until": e, "now": i if how == "type" and p.captions.mark else None, **({"ws": ws + alt, "two": len(ws) if alt else None, "upto": i + 1} if how == "type" else {"ws": [ws[i], *alt], "two": 1 if alt else None})})
        last = z
    return out


def arrive(im, big: float, low: float, see: float, px: int):
    """One picture of a caption on its way in: smaller or bigger around its own middle, lower, or not yet clear."""
    from PIL import Image
    box = im.getbbox()
    if not box: return im
    cut = im.crop(box); out = Image.new("RGBA", im.size, (0, 0, 0, 0)); w, h = max(1, round(cut.width * big)), max(1, round(cut.height * big))
    if big != 1: cut = cut.resize((w, h), Image.Resampling.BILINEAR)
    if see < 1: cut.putalpha(cut.getchannel("A").point(lambda v: round(v * see)))
    out.paste(cut, (round((box[0] + box[2] - w) / 2), round((box[1] + box[3] - h) / 2 + low * px))); return out


def _pam(im, path: str) -> None:
    with open(path, "wb") as f: f.write(f"P7\nWIDTH {im.width}\nHEIGHT {im.height}\nDEPTH 4\nMAXVAL 255\nTUPLTYPE RGB_ALPHA\nENDHDR\n".encode() + im.tobytes())


def caption_track(p: Project, W: int, H: int, total: float, tmp: str, png: bool) -> tuple[str | None, int]:
    """The captions as a row of pictures with their times (one input however many there are), and how many couldn't be drawn."""
    from PIL import Image
    steps = caption_steps(p, total, words_too=png)
    if len(steps) > WORDS_MOST: steps = caption_steps(p, total, words_too=False)
    if not steps: return None, 0
    steps = [{"at": a, "until": z, "ws": ws, "now": now, "two": two} for a, z, ws, now, two in steps]
    if png and p.captions.move != "none" and len(more := moving_steps(p, total)) <= WORDS_MOST: steps = more      # a very long film keeps its captions, standing still
    ext = "png" if png else "pam"; save = (lambda im, x: im.save(x, compress_level=1)) if png else _pam
    none = os.path.join(tmp, f"w-none.{ext}"); save(Image.new("RGBA", (W, round(H * CAP_H / 2) * 2), (0, 0, 0, 0)), none)
    rows, at, missed = ["ffconcat version 1.0"], 0, 0
    def add(path: str, n: int): rows.extend([f"file '{os.path.basename(path)}'", f"duration {n / FPS:.6f}"])
    whole: dict = {}
    for k, x in enumerate(steps):
        s, e = max(at, round(x["at"] * FPS)), round(x["until"] * FPS)
        if e <= s: continue
        key = (tuple(x["ws"]), x["now"], x["two"], x.get("upto"))
        if key not in whole: whole = {key: draw_caption(x["ws"], W, H, p.captions, x["now"], x["two"], x.get("upto"))}
        im = whole[key]
        if im is not None and "big" in x: im = arrive(im, x["big"], x["low"], x["see"], round(min(W, H) * 0.03))
        if im is None: missed += 1; continue
        if s > at: add(none, s - at)
        f = os.path.join(tmp, f"w-{k}.{ext}"); save(im, f); add(f, e - s); at = e
    if at == 0: return None, missed
    add(none, FPS); rows.append(f"file '{os.path.basename(none)}'"); path = os.path.join(tmp, "words.ffconcat")
    with open(path, "w") as f: f.write("\n".join(rows) + "\n")
    return path, missed


def glide(a: float, b: float, at: float, until: float) -> str:
    """From one place to another over its whole time, as a sum the engine works out for every picture."""
    return f"({a:.4f}+({b - a:.4f})*min(1,max(0,(t-{at:.4f})/{max(0.1, until - at):.4f})))" if abs(a - b) > 0.001 else f"{a:.4f}"


def bar_or_arrow(la: dict, W: int, H: int):
    """A name bar (a name and a small line, on a colour) or an arrow with a word at its end: (picture, left, top, how it comes), or None when a letter's font isn't here."""
    from PIL import Image, ImageDraw
    from .layer_export import _hex
    from .timeline_render import _num as n
    col = la.get("color") if re.fullmatch(r"#[0-9A-Fa-f]{6}", str(la.get("color") or "")) else "#1F3FBF"; rgb = _hex(col)[:3]; ink = (12, 18, 36, 255) if sum(a * b for a, b in zip(rgb, (0.299, 0.587, 0.114))) > 150 else (255, 255, 255, 255)
    k = n(la.get("scale"), 0.3, 3, 1); big = " ".join(str(la.get("value") or "").split())[:60]; px = max(10, round(min(W, H) * 0.05 * k)); x, y = n(la.get("x"), 0, 1, 0.5), n(la.get("y"), 0, 1, 0.5)
    def fit(text, size, room):
        while True:
            f = _font_of(text, size)
            if f is None or size <= 10 or f.getlength(text) <= room: return f, (f.getlength(text) if f else 0), size
            size = max(10, int(size * 0.92))
    if la.get("kind") == "name":
        small = " ".join(str(la.get("line") or "").split())[:80]; f, w, px = fit(big or " ", px, W * 0.78); g, v, sx = fit(small, round(px * 0.62), W * 0.78) if small else (None, 0, 0)
        if f is None or (small and g is None): return None
        pad = round(px * 0.55); w, h = round(max(w, v) + pad * 2.4), round(px * 1.45 + (sx * 1.45 if small else 0) + pad * 0.7); im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rounded_rectangle((0, 0, w - 1, h - 1), round(px * 0.35), fill=(*rgb, 235)); d.rounded_rectangle((pad * 0.4, pad * 0.55, pad * 0.4 + max(3, px // 9), h - pad * 0.55), px // 12, fill=ink)
        d.text((pad * 1.1, pad * 0.35 + px * 1.06), big, font=f, anchor="ls", fill=ink)
        if small: d.text((pad * 1.1, pad * 0.35 + px * 1.45 + sx * 1.0), small, font=g, anchor="ls", fill=(*ink[:3], 225))
        edge = round(W * 0.05); return im, edge if la.get("side") != "right" else W - edge - w, min(H - h, max(0, round(H * y - h / 2))), "right" if la.get("side") == "right" else "left"
    side = la.get("from") if la.get("from") in ("left", "right", "top", "bottom") else "bottom"; L, t = round(px * 2.6), max(4, round(px * 0.28)); f, w, px2 = fit(big, round(px * 0.8), W * 0.7) if big else (None, 0, 0)
    if big and f is None: return None
    bw, bh = (round(w + px2 * 0.9), round(px2 * 1.6)) if big else (0, 0); across = side in ("left", "right"); m = t * 3
    cw, ch = (L + bw + m, max(bh, t * 5) + m) if across else (max(bw, t * 5) + m, L + bh + m); im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    u, o = {"left": (1, 0), "right": (-1, 0), "top": (0, 1), "bottom": (0, -1)}[side]      # the way it points
    tip = (cw - m // 2 if u > 0 else m // 2 if u < 0 else cw / 2, ch - m // 2 if o > 0 else m // 2 if o < 0 else ch / 2); tail = (tip[0] - u * (L - t), tip[1] - o * (L - t)); neck = (tip[0] - u * t * 2.6, tip[1] - o * t * 2.6)
    head = [tip, (neck[0] + o * t * 1.9, neck[1] + u * t * 1.9), (neck[0] - o * t * 1.9, neck[1] - u * t * 1.9)]
    for grow, c in ((max(2, t // 3), (0, 0, 0, 150)), (0, (*rgb, 255))):
        d.line([tail, neck], fill=c, width=t + grow * 2); d.polygon(head, fill=c, outline=c, width=max(1, grow * 2))
    if big:
        cx, cy = (tip[0] - u * (L + bw / 2 - t), ch / 2) if across else (cw / 2, tip[1] - o * (L + bh / 2 - t)); d.rounded_rectangle((cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2), bh * 0.3, fill=(*rgb, 235)); d.text((cx, cy), big, font=f, anchor="mm", fill=ink)
    return im, round(W * x - tip[0]), round(H * y - tip[1]), "nudge-x" if across else "nudge-y"


def charts_on() -> bool:
    from .db import SessionLocal
    from .realtime import feature
    with SessionLocal() as db: return feature(db, None, "studioCharts") is True


def chart_pic(la: dict, W: int, H: int):
    """A bar chart card (owner 21 Dec, "charts in videos"; features.studioCharts OFF): a title and up to 8 bars from the person's own numbers.
    Drawn here with the same fonts as name bars; nothing is fetched. (picture, left, top, how it comes) or None when a font isn't here or no numbers."""
    from PIL import Image, ImageDraw
    from .layer_export import _hex
    from .timeline_render import _num as n
    rows = [(" ".join(str(b.get("label") or "").split())[:24], float(b["value"])) for b in (la.get("bars") or [])[:8]
            if isinstance(b, dict) and isinstance(b.get("value"), (int, float)) and b["value"] >= 0]
    if not rows: return None
    col = la.get("color") if re.fullmatch(r"#[0-9A-Fa-f]{6}", str(la.get("color") or "")) else "#1F3FBF"; rgb = _hex(col)[:3]
    k = n(la.get("scale"), 0.3, 3, 1); px = max(10, round(min(W, H) * 0.034 * k)); title = " ".join(str(la.get("value") or "").split())[:50]
    f, g = _font_of(title or "0", round(px * 1.25)), _font_of(" ".join(r[0] for r in rows) + "0123456789", px)
    if f is None or g is None: return None
    w = round(W * 0.84); pad = round(px * 0.9); lab = max(g.getlength(r[0]) for r in rows) + pad; bh = round(px * 1.5); top = pad + (round(px * 1.9) if title else 0)
    h = top + len(rows) * (bh + round(px * 0.5)) + pad; im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), round(px * 0.6), fill=(255, 255, 255, 236))
    if title: d.text((pad, pad + px * 1.1), title, font=f, anchor="ls", fill=(12, 18, 36, 255))
    most = max(r[1] for r in rows) or 1; room = w - pad * 2 - lab - g.getlength("0000000")
    for i, (name, v) in enumerate(rows):
        y = top + i * (bh + round(px * 0.5)); d.text((pad, y + bh / 2), name, font=g, anchor="lm", fill=(40, 46, 60, 255))
        x0 = pad + lab; x1 = x0 + max(4, room * v / most); d.rounded_rectangle((x0, y, x1, y + bh), round(bh * 0.25), fill=(*rgb, 255))
        d.text((x1 + px * 0.4, y + bh / 2), f"{v:,.0f}" if v == int(v) else f"{v:,.1f}", font=g, anchor="lm", fill=(12, 18, 36, 255))
    return im, round((W - w) / 2), min(H - h, max(0, round(H * n(la.get("y"), 0, 1, 0.3) - h / 2))), "left"


def clear_of_words(p: Project, W: int, H: int, total: float, at: float, until: float, top: int, h: int, up: bool) -> int:
    """Where a name bar stands when captions come while it is there: above them, never under them. up: the mark is at the bottom, so the captions stand a little higher."""
    y0 = round(H * (CAP_AT[p.captions.place] - (0.1 if up and p.captions.place == "bottom" else 0))); lo, hi = H, 0
    for a, z, ws, now, two in caption_steps(p, total, False):
        if a >= until or z <= at: continue
        im = draw_caption(ws, W, H, p.captions, None, two); b = im.getbbox() if im else None
        if b: lo, hi = min(lo, y0 + b[1]), max(hi, y0 + b[3])
    gap = round(H * 0.012)
    if top >= hi or top + h <= lo: return top
    return lo - gap - h if lo - gap - h >= 0 else min(H - h, hi + gap)


def comes(o: dict, q: str, W: int, H: int) -> str:
    """Where a name bar or an arrow is at every moment: a bar slides in from its side and out again, an arrow nudges gently at what it shows."""
    if o.get("how") in ("left", "right") and q == "x":
        d = max(0.2, o["until"] - o["at"]); away = f"(0-w-{o['x']})" if o["how"] == "left" else f"(W-{o['x']})"
        return f"{o['x']}+{away}*min(1,pow(max(0,1-(t-{o['at']:.4f})/{min(0.45, d / 3):.3f}),3)+pow(max(0,1-({o['until']:.4f}-t)/{min(0.3, d / 3):.3f}),2))"
    if o.get("how") == "wave" and q == "y": return f"{o['y']}+{H * 0.004:.2f}*sin(2*PI*(t-{o['at']:.4f})/4)"      # a person breathes a little
    if o.get("how") == "fall":      # the picture is the same again after one film height, so it falls without a jump
        return f"mod((t-{o['at']:.4f})*{H / 8:.2f},{H})-{H}" if q == "y" else f"{W * 0.012:.2f}*sin(2*PI*(t-{o['at']:.4f})/5)"
    if o.get("how") == "nudge-" + q: return f"{o[q]}+{min(W, H) * 0.008:.2f}*sin(2*PI*(t-{o['at']:.4f})*1.4)"
    return glide(o[q], o.get(q + "To", o[q]), o["at"], o["until"])


def shape_of(kind: str, w: int, to: str) -> str:
    """A see-through picture of the shape an extra clip is shown in: a square with round corners, or a circle."""
    from PIL import Image, ImageDraw
    im = Image.new("L", (w * 2, w * 2), 0); d = ImageDraw.Draw(im); box = (0, 0, w * 2 - 1, w * 2 - 1); d.ellipse(box, fill=255) if kind == "circle" else d.rounded_rectangle(box, w // 4, fill=255)
    m = im.resize((w, w), Image.Resampling.LANCZOS); _pam(Image.merge("RGBA", (m, m, m, m)), to); return to


# ---- the last pass ------------------------------------------------------------------------------------------------------------------------

def last_args(base: str, out: str, p: Project, W: int, H: int, total: float, extra: list[dict], layers: list[dict], words: str | None, sounds: list[dict], mark: tuple[str, str] | None, enc: list[str], fps: int = FPS, sound: list[str] | None = None, label: dict | None = None) -> list[str]:
    inp, g, n, v = ["-protocol_whitelist", "file", "-f", "concat", "-safe", "1", "-i", base], [], 1, "[0:v]"
    for k, e in enumerate(extra):
        d = e["until"] - e["at"]; w = max(2, round(W * e["w"] / 2) * 2)
        inp += (["-loop", "1", "-framerate", str(FPS), "-t", f"{d:.3f}", "-protocol_whitelist", "file", "-i", e["path"]] if e["photo"] else ["-ss", f"{e['from']:.3f}", "-t", f"{d:.3f}", *SF.ONLY, "-i", e["path"]])
        size = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}" if e["w"] >= 1 else f"scale={w}:{w}:force_original_aspect_ratio=increase,crop={w}:{w}" if e.get("mask") else f"scale={w}:-2"
        key = f",chromakey=0x{e['key'][1:]}:0.16:0.06" if e.get("key") else ""; see = f",colorchannelmixer=aa={e['see']:.2f}" if e["see"] < 1 else ""; here = f",setpts=PTS-STARTPTS+{e['at']:.4f}/TB"
        x, y = (glide(e[q], e.get(q + "To", e[q]), e["at"], e["until"]) for q in ("x", "y"))
        if e.get("mask"):
            inp += ["-protocol_whitelist", "file", "-i", e["mask"]]
            g += [f"[{n}:v:0]fps={FPS},{size},setsar=1,format=yuva420p{key}{see}[em{k}]", f"[{n + 1}:v]format=gray,loop=-1:1,fps={FPS}[ek{k}]", f"[em{k}]split[ea{k}][eb{k}]", f"[eb{k}]alphaextract[ec{k}]", f"[ec{k}][ek{k}]blend=all_mode=multiply:shortest=1[ed{k}]", f"[ea{k}][ed{k}]alphamerge{here}[e{k}]"]; n += 1
        else: g.append(f"[{n}:v:0]fps={FPS},{size},setsar=1,format=yuva420p{key}{see}{here}[e{k}]")
        g += [f"{v}[e{k}]overlay=x='(W-w)*{x}':y='(H-h)*{y}':eof_action=pass:enable='between(t,{e['at']:.4f},{e['until'] - 0.001:.4f})'[ve{k}]"]; v = f"[ve{k}]"; n += 1
    for k, o in enumerate(layers):
        row = o.get("row"); pic = f"[{n}:v]"      # row: many pictures with their times (a person who speaks), one picture otherwise
        inp += ["-protocol_whitelist", "file", *(["-f", "concat", "-safe", "1"] if row else []), "-i", o["path"]]
        if row: g.append(f"[{n}:v]fps={FPS},format=rgba,setpts=PTS-STARTPTS+{o['at']:.4f}/TB[lp{k}]"); pic = f"[lp{k}]"
        g.append(f"{v}{pic}overlay=x='{comes(o, 'x', W, H)}':y='{comes(o, 'y', W, H)}':eval=frame:{'eof_action=pass:' if row else ''}enable='between(t,{o['at']:.4f},{o['until'] - 0.001:.4f})'[vl{k}]"); v = f"[vl{k}]"; n += 1
    if words:
        inp += ["-protocol_whitelist", "file", "-f", "concat", "-safe", "1", "-i", words]; g += [f"[{n}:v]fps={FPS},format=rgba[w]", f"{v}[w]overlay=x=0:y={round(H * (CAP_AT[p.captions.place] - (0.1 if p.captions.place == "bottom" and mark and "bottom" in mark[1] else 0)))}:eof_action=pass[vw]"]; v = "[vw]"; n += 1
    if p.progress:      # how far the film is, filling from left to right
        tall = max(4, round(H * 0.008 / 2) * 2); g += [f"color=c=0x{p.progress.colour[1:]}:s={W}x{tall}:r={FPS}:d={total:.4f}[pb]", f"{v}[pb]overlay=x='-w+w*t/{total:.4f}':y={0 if p.progress.place == 'top' else H - tall}:eval=frame:eof_action=repeat[vb]"]; v = "[vb]"
    if mark:
        from .wm_copy import AT
        inp += ["-protocol_whitelist", "file", "-i", mark[0]]; g.append(f"{v}[{n}:v]overlay={AT[mark[1]]}[vm]"); v = "[vm]"; n += 1
    if label: inp += ["-protocol_whitelist", "file", "-i", label["path"]]; g.append(f"{v}[{n}:v]overlay={label['x']}:{label['y']}[vs]"); v = "[vs]"; n += 1      # the small word lies over everything, the whole film
    from .cutroom import LOUDNORM
    a, low, plain = "[0:a]", [], []
    for k, s in enumerate(sounds):
        d = s["until"] - s["at"]; inp += [*(["-stream_loop", "-1"] if s["again"] else []), "-ss", f"{s['from']:.3f}", "-t", f"{d:.3f}", *SF.ONLY, "-i", s["path"]]
        f = [f"aresample={ARATE}", "aformat=channel_layouts=stereo", f"volume={s['gain']:.1f}dB"]
        if s["in"]: f.append(f"afade=t=in:d={min(d, s['in']):.2f}")
        if s["out"]: o = min(d, s["out"]); f.append(f"afade=t=out:st={d - o:.3f}:d={o:.2f}")
        ms = round(s["at"] * 1000); g.append(f"[{n}:a:0]" + ",".join(f) + f",adelay={ms}|{ms}[s{k}]"); (low if s["duck"] else plain).append(f"[s{k}]"); n += 1
    if low:      # the music steps back while somebody speaks
        from .timeline_render import duck_filter
        g += [f"{a}asplit=2[said][key]", "".join(low) + f"amix=inputs={len(low)}:normalize=0[bed]", duck_filter("normal")]; a = "[said]"; plain = ["[ducked]", *plain]
    if plain: g.append(a + "".join(plain) + f"amix=inputs={1 + len(plain)}:duration=first:dropout_transition=0:normalize=0[mix]"); a = "[mix]"
    g.append(f"{a}{LOUDNORM + ',' if p.even else 'alimiter=limit=0.95,'}aresample={ARATE},apad,atrim=duration={total:.4f}[ao]")
    g.append(f"{v}{f'fps={fps},' if fps != FPS else ''}format=yuv420p[vo]")
    return [*inp, "-filter_complex", ";".join(g), "-map", "[vo]", "-map", "[ao]", "-map_metadata", "-1", "-t", f"{total:.4f}", *enc, *(sound or ["-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"]), out]


def sound_as(fmt: str, rate: int) -> list[str]:
    return ["-c:a", "libopus", "-b:a", f"{rate}k"] if fmt == "webm" else ["-c:a", "aac", "-b:a", f"{rate}k", "-movflags", "+faststart"]


def encoder(b: str, test: bool, fmt: str = "mp4") -> list[str]:
    """H.264 where this server's engine has it (every phone and browser plays it), else what the engine makes."""
    threads = ["-threads", os.environ.get("STUDIO_THREADS", "2")]
    if fmt == "webm": return [*threads, "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "40" if test else "32", "-deadline", "realtime" if test else "good", "-cpu-used", "8" if test else "4", "-row-mt", "1"]      # free codecs
    if "libx264" in SF.encoders(b): return [*threads, "-c:v", "libx264", "-preset", "veryfast", "-crf", "28" if test else "20"]
    return [*threads, "-c:v", "mpeg4", "-q:v", "8" if test else "3"]


def look_over(text: str, made: float | None, want: float, size: tuple[int, int], wanted: tuple[int, int], missed: int, says_sound: bool, person: bool = False) -> list[dict]:
    """What was really found in the finished file, in plain words. `ok` false means the person should look; a broken file never gets this far."""
    black = [(float(a), float(b)) for a, b in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", text)]; peak = re.search(r"max_volume: (-?[\d.]+) dB", text); mean = re.search(r"mean_volume: (-?[\d.]+|-inf) dB", text)
    quiet = not mean or mean.group(1) == "-inf" or float(mean.group(1)) < -60; off = abs((made or 0) - want)
    return [{"key": "length", "ok": off <= 0.3, "says": "As long as planned" if off <= 0.3 else f"{off:.1f} seconds off the plan"},
            {"key": "size", "ok": size == wanted, "says": f"{size[0]} × {size[1]}"},
            {"key": "black", "ok": not black, "says": "No black parts" if not black else "Black at " + ", ".join(f"{int(a // 60)}:{int(a % 60):02d}" for a, _ in black[:5])},
            {"key": "sound", "ok": not quiet or not says_sound, "says": ("It has no sound" if quiet else "The sound is clear") if not peak or float(peak.group(1)) < -0.1 or quiet else "The sound is very loud in places"},
            {"key": "words", "ok": not missed, "says": "All captions are on it" if not missed else f"{missed} captions could not be drawn"},
            *([{"key": "person", "ok": True, "says": "A drawn person is in it. The mouth follows how loud the voice is"}] if person else [])]


def _num(x: dict, k: str, lo: float, hi: float, d: float) -> float:
    from .timeline_render import _num as n
    return n(x.get(k), lo, hi, d)


def heard_by(p: Project, total: float) -> dict[str, list]:
    """{id of a person in the film: the voices that move that mouth}: the one a voice names, else the first person who talks. The phone shows the same (lib/people.ts talks)."""
    who = [i for i in items(p, "overlay") if isinstance(la := (i.model_extra or {}).get("layer"), dict) and la.get("kind") == "person" and i.at < total]; out: dict[str, list] = {i.id: [] for i in who}
    first = next((i.id for i in who if i.model_extra["layer"].get("act") != "still"), None)
    for i in items(p, "voice") if first else []: out[b if (b := str((i.model_extra or {}).get("by") or "")) in out else first].append(i)
    return {i.id: [] if i.model_extra["layer"].get("act") == "still" else out[i.id] for i in who}


def run(job: dict) -> dict:
    from sqlalchemy import select
    from .db import SessionLocal
    from .layer_export import tile_placed
    from .render import FFPROBE, media_dir, path_of, release
    from .routes_uploads import probe_duration
    from .studio_jobs import CantMake, EngineWaiting
    from .studio_project import check_files
    from fastapi import HTTPException
    from PIL import Image
    from . import image_limits  # noqa: F401
    b = SF.binary()
    if not b: raise EngineWaiting()
    with SessionLocal() as db:
        r = db.get(M.KV, (DOC, job["id"]))
        if not r: raise CantMake("The project is gone.")
        p = Project.model_validate(r.value["doc"])
        try: check_files(db, job["owner"], p, set(r.value.get("lib") or []))      # asked again: a file may have been deleted or refused since
        except HTTPException as e: raise CantMake(f"{e.detail}.")
        from . import avatar_use as U
        if not (owner := db.get(M.User, job["owner"])): raise CantMake("The account is gone.")
        try: U.check(db, owner, p)      # asked again: an avatar may be deleted, or people switched off
        except HTTPException as e: raise CantMake(f"{str(e.detail).rstrip('.')}.")
        people = {i.id: U.pictures(db, job["owner"], la["who"], la.get("wear") or "") for i in items(p, "overlay") if isinstance(la := (i.model_extra or {}).get("layer"), dict) and la.get("kind") == "person"}
        said, by_ai = U.labels(db, job["owner"], p)
        kinds = {m.id: m.kind for m in db.scalars(select(M.MediaFile).where(M.MediaFile.id.in_({x[7:].split(".")[0] for x in files(p)})))}
        from . import studio_finish as SFN
        card = SFN.card_for(job["params"], owner)      # studioEndCard: the closing card is one more photo clip, drawn below once the size is known
        if card: p.clips.append(SFN.card_clip())
        voice = SFN.voice_ok(db, owner) if job["params"].get("lang") else (False, 0.0)      # studioAllLangs: may the copy be read aloud for this person
    voiced = heard_by(p, total := seconds(p)); from . import studio_person as SP
    prm = job["params"]; held: dict[str, str] = {}; over = meets(p)
    def path(url: str) -> str:
        if url not in held:
            x = path_of(url)
            if not x: raise CantMake("One of the files is gone.")
            held[url] = x
        return held[url]
    def picture(url: str, to: str) -> str:
        with Image.open(path(url)) as i:
            from PIL import ImageOps
            i = ImageOps.exif_transpose(i).convert("RGBA"); i.thumbnail((3840, 3840)); _pam(i, to)
        return to
    probe: dict[str, tuple[tuple[int, int], bool]] = {}
    def seen(url: str) -> tuple[tuple[int, int], bool]:
        if url not in probe:
            f = path(url); heard = subprocess.run([os.path.join(os.path.dirname(b), "ffprobe"), "-v", "error", *SF.ONLY, "-select_streams", "a:0", "-show_entries", "stream=index", "-of", "csv=p=0", f], capture_output=True, text=True, timeout=60).stdout.strip() != ""
            probe[url] = (SF._size(b, f), heard)
        return probe[url]
    with tempfile.TemporaryDirectory(prefix="studio-") as tmp:
        try:
            if shutil.disk_usage(tmp).free < DISK_LEFT: raise RuntimeError("not enough room on the disk")
            best = 0
            for c in p.clips:
                if c.url == SFN.CARD_URL: continue
                if c.kind == "photo":
                    with Image.open(path(c.url)) as i: best = max(best, min(i.size))
                else: best = max(best, min(seen(c.url)[0]))
            short = min(SF.HEIGHT[prm["quality"]], max(480, best)) if not prm.get("test") else 360      # never blown up beyond what was filmed and called more
            W, H = canvas(p.shape, short); groups: list[list[int]] = [[0]]
            if card: held[SFN.CARD_URL] = SFN.draw_card(card, W, H, os.path.join(tmp, "card.png"))
            for i in range(1, len(p.clips)): groups[-1].append(i) if over[i - 1] else groups.append([i])
            go = Run(job["id"], b, len(p.clips) + sum(len(g) > 1 for g in groups) + sum(c.follow is not None for c in p.clips) + sum(map(len, voiced.values())) + 3); parts = []
            spoke = None
            if lg := prm.get("lang"): p, spoke = SFN.in_language(p, lg, voice, tmp, held, go.ask)      # studioAllLangs: the copy in another language, captions translated and read aloud when a voice is here
            for i, c in enumerate(p.clips):
                out = os.path.join(tmp, f"c{i}.mkv"); src = picture(c.url, os.path.join(tmp, f"p{i}.pam")) if c.kind == "photo" else path(c.url)
                go.go(clip_args(c, src, out, W, H, p.fit, c.kind == "video" and seen(c.url)[1], follow(go, c, src, seen(c.url)[0], W, H, p.fit == "fill", tmp) if c.follow else None)); parts.append(out)
                if shutil.disk_usage(tmp).free < DISK_LEFT // 2: raise RuntimeError("not enough room on the disk")
            pieces = []
            for g in groups:
                if len(g) == 1: pieces.append(parts[g[0]]); continue
                out = os.path.join(tmp, f"g{g[0]}.mkv"); go.go(join_args([(parts[i], p.clips[i].length, p.clips[i].join) for i in g], [over[i] for i in g[:-1]], out)); pieces.append(out)
                for i in g: os.remove(parts[i])
            base = os.path.join(tmp, "all.ffconcat")
            with open(base, "w") as f: f.write("ffconcat version 1.0\n" + "".join(f"file '{os.path.basename(x)}'\n" for x in pieces))
            extra, layers, sounds, missed = [], [], [], 0
            for k, i in enumerate(items(p, "broll")):
                x = i.model_extra; photo = kinds.get(x["src"][7:].split(".")[0]) == "image"; until = min(i.until, total)
                if until - i.at < 1 / FPS: continue
                extra.append({"path": picture(x["src"], os.path.join(tmp, f"b{k}.pam")) if photo else path(x["src"]), "photo": photo, "at": i.at, "until": until, "from": _num(x, "from", 0, 7200, 0), "w": _num(x, "w", 0.1, 1, 1), "x": _num(x, "x", 0, 1, 0.5), "y": _num(x, "y", 0, 1, 0.5), "see": _num(x, "see", 0, 1, 1),
                              **{q: _num(x, q, 0, 1, 0.5) for q in ("xTo", "yTo") if x.get(q) is not None}, "key": x["key"] if re.fullmatch(r"#[0-9A-Fa-f]{6}", str(x.get("key") or "")) else None})
                if x.get("mask") in ("round", "circle") and extra[-1]["w"] < 1: extra[-1]["mask"] = shape_of(x["mask"], max(2, round(W * extra[-1]["w"] / 2) * 2), os.path.join(tmp, f"m{k}.pam"))
            png = _reads_png(b); order = {"fall": 0, "person": 1}      # falling shapes lie lowest, then people, then words and stickers
            for k, i in sorted(enumerate(items(p, "overlay")), key=lambda x: order.get(((x[1].model_extra or {}).get("layer") or {}).get("kind") if isinstance((x[1].model_extra or {}).get("layer"), dict) else "", 2)):
                la = (i.model_extra or {}).get("layer"); until = min(i.until, total)
                if not isinstance(la, dict) or until <= i.at: continue
                if la.get("kind") == "fall":
                    if (im := SP.fall_tile(la["what"], la["colours"], int(la.get("many") or 12), W, H)) is None: continue
                    f = os.path.join(tmp, f"l{k}.pam"); _pam(im, f); layers.append({"path": f, "x": 0, "y": 0, "how": "fall", "at": i.at, "until": until}); continue
                if la.get("kind") == "person":
                    heard = [0.0] * (int((until - i.at) / SP.STEP) + 1)
                    for v in voiced.get(i.id, []):
                        x = v.model_extra or {}; a, z = v.at, min(v.until, total)
                        if z <= a or not seen_sound(b, path(x["src"])): go.n += 1; continue
                        raw = os.path.join(tmp, "voice.raw"); go.go(["-ss", f"{_num(x, 'from', 0, 7200, 0):.3f}", "-t", f"{z - a:.3f}", *SF.ONLY, "-i", path(x["src"]), "-vn", "-ac", "1", "-ar", str(SP.RATE), "-f", "s16le", raw])
                        with open(raw, "rb") as q: got = SP.loud(q.read())
                        for n, y in enumerate(got):
                            if 0 <= (j := round((a - i.at) / SP.STEP) + n) < len(heard): heard[j] = max(heard[j], y)
                    layers.append(SP.track(people[i.id], la, W, H, i.at, until, heard, tmp, k, png)); continue
                if la.get("kind") == "chart":      # owner 21 Dec: charts in videos, only while features.studioCharts is on
                    if not charts_on() or (t := chart_pic(la, W, H)) is None: missed += 1; continue
                    f = os.path.join(tmp, f"l{k}.pam"); _pam(t[0], f); layers.append({"path": f, "x": t[1], "y": t[2], "how": t[3], "at": i.at, "until": until}); continue
                if la.get("kind") in ("name", "point"):
                    if (t := bar_or_arrow(la, W, H)) is None: missed += 1; continue
                    y = clear_of_words(p, W, H, total, i.at, until, t[2], t[0].height, "bottom" in str((job.get("watermark") or {}).get("position") or "bottom_right") and bool(job.get("watermark"))) if la["kind"] == "name" else t[2]
                    f = os.path.join(tmp, f"l{k}.pam"); _pam(t[0], f); layers.append({"path": f, "x": t[1], "y": y, "how": t[3], "at": i.at, "until": until}); continue
                t = tile_placed(la, W, H, lambda v: Image.open(path(v)) if isinstance(v, str) and v in files(p) else None)
                if t is None: missed += 1; continue
                f = os.path.join(tmp, f"l{k}.pam"); _pam(t[0].convert("RGBA"), f); layers.append({"path": f, "x": int(t[1]), "y": int(t[2]), "at": i.at, "until": until,
                               **{q + "To": int(t[j]) + round((_num(la, q + "To", -1, 2, 0.5) - _num(la, q, -1, 2, 0.5)) * big) for j, q, big in ((1, "x", W), (2, "y", H)) if la.get(q + "To") is not None}})
            for t in p.tracks:
                if t.hidden or t.kind not in ("music", "sfx", "voice"): continue
                for i in t.items:
                    x = i.model_extra or {}; until = min(i.until, total)
                    if x.get("hidden") or until <= i.at or not seen_sound(b, path(x["src"])): continue
                    sounds.append({"path": path(x["src"]), "at": i.at, "until": until, "from": _num(x, "from", 0, 7200, 0), "gain": _num(x, "gain", -40, 6, {"music": -12, "sfx": -6}.get(t.kind, 0)), "duck": t.kind == "music" and x.get("duck", True) is not False,
                                   "again": t.kind == "music" and x.get("again") is True, "in": _num(x, "fadeIn", 0, 10, 0), "out": _num(x, "fadeOut", 0, 10, 0)})
            if (cs := prm.get("cutSound")) in SFN.SOUNDS:      # studioCutSounds: one own sound at every cut
                cut = os.path.join(tmp, "cut.wav"); go.go(SFN.cut_sound_args(cs, cut)); sounds.extend(SFN.cut_sounds(p, cut))
            words, lost = caption_track(p, W, H, total, tmp, png=png); fmt = prm.get("format") or "mp4"; mid = secrets.token_hex(12); made = os.path.join(tmp, f"{mid}.{fmt}")
            pam = SF._mark(b, pieces[0], job, tmp); small = None
            if said: im, x, y = SP.label_tile(said, W, H); small = {"path": os.path.join(tmp, "said.pam"), "x": x, "y": y}; _pam(im, small["path"])
            go.ask()
            go.go(last_args(base, made, p, W, H, total, extra, layers, words, sounds, (pam, job["watermark"].get("position") or "bottom_right") if pam else None, encoder(b, bool(prm.get("test")), fmt), prm.get("fps") or FPS, sound_as(fmt, prm.get("sound") or 192), small))
            text = go.go([*SF.ONLY, "-i", made, "-vf", "blackdetect=d=0.5:pix_th=0.08", "-af", "volumedetect", "-f", "null", "-"])      # reads every picture and every sound: a broken file fails here
            checks = look_over(text, probe_duration(made) if FFPROBE else None, total, SF._size(b, made), (W, H), lost, says_sound=any(c.kind == "video" and c.sound > 0 and seen(c.url)[1] for c in p.clips) or bool(sounds), person=bool(people))
            if not checks[0]["ok"] and FFPROBE: raise RuntimeError(f"the length is wrong: {checks[0]['says']}")
            if spoke: checks.append({"key": "language", "ok": True, "says": spoke})
            face = None
            if p.cover and not prm.get("test"):
                face = os.path.join(tmp, "cover.jpg")
                if p.cover.url: cover_photo(path(p.cover.url), W, H, face)
                else: go.go(["-ss", f"{min(p.cover.at or 0, max(0, total - 0.1)):.3f}", *SF.ONLY, "-i", made, "-frames:v", "1", "-q:v", "3", face])
            go.ask(); final = os.path.join(media_dir(), f"{mid}.{fmt}"); shutil.move(made, final); shown, shown_id = None, secrets.token_hex(12)
            if face and os.path.isfile(face): shown = os.path.join(media_dir(), f"{shown_id}.jpg"); shutil.move(face, shown)
        finally:
            for x in held.values(): release(x)
    note = "Made in the best quality your videos have" if not prm.get("test") and short < SF.HEIGHT[prm["quality"]] else None
    if missed: note = (note + ". " if note else "") + f"{missed} stickers could not be drawn"
    got = SF._keep(job, final, mid, fmt, "video/webm" if fmt == "webm" else SF.VIDEO[fmt][2], "video", (says := {*said, *([U.MADE] if by_ai and not said else [])}))
    if shown: got["cover"] = SF._keep(job, shown, shown_id, "jpg", "image/jpeg", "image", says)["out"]
    return {**got, "checks": checks, "madeAt": f"{W}x{H}", **({"note": note} if note else {})}


def cover_photo(src: str, W: int, H: int, to: str) -> None:
    from PIL import Image, ImageOps
    with Image.open(src) as i: ImageOps.fit(ImageOps.exif_transpose(i).convert("RGB"), (W, H), Image.Resampling.LANCZOS).save(to, quality=90)


def follow(go: Run, c: Clip, src: str, size: tuple[int, int], W: int, H: int, fill: bool, tmp: str) -> str | None:
    """What was tapped, followed through the clip on small grey pictures; they are gone as soon as the way is known."""
    import numpy as np
    from . import studio_follow as F
    w, h = F.small(*size); lo, hi = min(c.start, c.follow.at), max(c.end, c.follow.at + 0.1); raw = os.path.join(tmp, "way.grey"); turn = ["hflip,vflip"] if c.turn == 180 else []
    go.go(["-ss", f"{lo:.3f}", "-t", f"{hi - lo:.3f}", *SF.ONLY, "-i", src, "-an", "-vf", ",".join([*turn, *(["hflip"] if c.flip else []), f"fps={F.RATE},scale={w}:{h},format=gray"]), "-c:v", "rawvideo", "-f", "rawvideo", raw])
    n = os.path.getsize(raw) // (w * h)
    if not n: return None
    pics = np.memmap(raw, dtype=np.uint8, mode="r", shape=(n, h, w)); x, y = F.on_picture(c.follow.x, c.follow.y, c.follow.ar, size[0] / size[1], c.follow.all)
    way = F.track(pics, round((c.follow.at - lo) * F.RATE), x, y); del pics; os.remove(raw); k = min(n - 1, round((c.start - lo) * F.RATE)); way = way[k:k + max(1, round((c.end - c.start) * F.RATE) + 1)]      # the tap may lie on a part that was cut off
    t = [i / F.RATE / c.speed for i in range(len(way))]; go.ask()
    if c.reverse: end = c.length; way, t = way[::-1], [max(0.0, end - x) for x in reversed(t)]
    return F.crop(F.thin([(a, *b) for a, b in zip(t, way)]), size[0] / size[1], W / H, c.zoom, fill)


def seen_sound(b: str, f: str) -> bool:
    return subprocess.run([os.path.join(os.path.dirname(b), "ffprobe"), "-v", "error", *SF.ONLY, "-select_streams", "a:0", "-show_entries", "stream=index", "-of", "csv=p=0", f], capture_output=True, text=True, timeout=60).stdout.strip() != ""


def _reads_png(b: str) -> bool:
    return re.search(r"^\s*V\S*\s+png\s", subprocess.run([b, "-hide_banner", "-decoders"], capture_output=True, text=True, timeout=20).stdout, re.M) is not None
