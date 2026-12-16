"""Creator Studio 1.0, part 1: makes a project (studio_project.py) into one video, on the Studio queue's FFmpeg (studio_ffmpeg.py).

Clip by clip, then together: every clip becomes a piece of exactly as many pictures as planned, clips that flow into each other are joined, and
one last pass lays the extra clips, the texts, the captions, the sounds and the mark on it. So memory stays small however long the project
is, the person sees how far it is, and it can be stopped between and during steps. Words are drawn by us as pictures (every Indian script, the
word being said in its own colour); no word of a person ever reaches a command. Commands are lists, never a shell line; inputs are only
files on this disk, only real media containers. The finished file is looked over before it is given: length, sound and picture, black parts, loudness."""
import os, re, secrets, shutil, subprocess, tempfile, time
from . import models as M
from . import studio_ffmpeg as SF
from .studio_project import DOC, FPS, SHAPES, Clip, Project, files, items, joins, seconds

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


def clip_vf(c: Clip, W: int, H: int, fit: str) -> str:
    """[0:v] → [v]: turned, sped, zoomed, coloured, and laid on the film's shape. Exactly the planned number of pictures."""
    n = round(c.length * FPS); f = []
    if c.turn: f.append({90: "transpose=clock", 180: "hflip,vflip", 270: "transpose=cclock"}[c.turn])
    if c.flip: f.append("hflip")
    if c.steady and c.kind == "video": f.append("deshake=rx=32:ry=32:edge=mirror")
    f.append("setpts=PTS-STARTPTS")
    if c.reverse and c.kind == "video": f.append("reverse,setpts=PTS-STARTPTS")
    if c.kind == "video" and c.speed != 1: f.append(f"setpts=PTS/{c.speed:g}")
    f.append(f"fps={FPS}" if c.kind != "still" else f"trim=end_frame=1,fps={FPS}")
    moving = c.zoomTo is not None and abs(c.zoomTo - c.zoom) > 0.01
    if c.zoom > 1 and not moving: f.append(f"crop=trunc(iw/{c.zoom:g}/2)*2:trunc(ih/{c.zoom:g}/2)*2:(iw-ow)*{c.x:.3f}:(ih-oh)*{c.y:.3f}")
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


def clip_args(c: Clip, src: str, out: str, W: int, H: int, fit: str, heard: bool) -> list[str]:
    if c.kind == "photo": inp = ["-loop", "1", "-framerate", str(FPS), "-t", f"{c.length + 0.1:.3f}", "-protocol_whitelist", "file", "-i", src]
    else: inp = ["-ss", f"{c.start:.3f}", "-t", f"{1 if c.kind == 'still' else c.end - c.start:.3f}", *SF.ONLY, "-i", src]
    return [*inp, "-filter_complex", clip_vf(c, W, H, fit) + ";" + clip_af(c, heard), "-map", "[v]", "-map", "[a]", "-map_metadata", "-1", *mid_codec(), out]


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


def draw_caption(words: list[str], W: int, H: int, look, now: int | None = None, second: int | None = None):
    """The strip with this caption on it, or None when a letter's font isn't here. Always whole: more words mean smaller letters, never cut ones. second: where the second language begins, on a line of its own."""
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
        if look.box: d.rounded_rectangle((x - px * 0.35, top + lh * k, x + tot + px * 0.35, top + lh * (k + 1)), px * 0.25, fill=(0, 0, 0, 165))
        for i in in_order(row, rtl):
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


def _pam(im, path: str) -> None:
    with open(path, "wb") as f: f.write(f"P7\nWIDTH {im.width}\nHEIGHT {im.height}\nDEPTH 4\nMAXVAL 255\nTUPLTYPE RGB_ALPHA\nENDHDR\n".encode() + im.tobytes())


def caption_track(p: Project, W: int, H: int, total: float, tmp: str, png: bool) -> tuple[str | None, int]:
    """The captions as a row of pictures with their times (one input however many there are), and how many couldn't be drawn."""
    from PIL import Image
    steps = caption_steps(p, total, words_too=png)
    if len(steps) > WORDS_MOST: steps = caption_steps(p, total, words_too=False)
    if not steps: return None, 0
    ext = "png" if png else "pam"; save = (lambda im, x: im.save(x, compress_level=1)) if png else _pam
    none = os.path.join(tmp, f"w-none.{ext}"); save(Image.new("RGBA", (W, round(H * CAP_H / 2) * 2), (0, 0, 0, 0)), none)
    rows, at, missed = ["ffconcat version 1.0"], 0, 0
    def add(path: str, n: int): rows.extend([f"file '{os.path.basename(path)}'", f"duration {n / FPS:.6f}"])
    for k, (a, z, ws, now, two) in enumerate(steps):
        s, e = max(at, round(a * FPS)), round(z * FPS)
        if e <= s: continue
        im = draw_caption(ws, W, H, p.captions, now, two)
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


def shape_of(kind: str, w: int, to: str) -> str:
    """A see-through picture of the shape an extra clip is shown in: a square with round corners, or a circle."""
    from PIL import Image, ImageDraw
    im = Image.new("L", (w * 2, w * 2), 0); d = ImageDraw.Draw(im); box = (0, 0, w * 2 - 1, w * 2 - 1); d.ellipse(box, fill=255) if kind == "circle" else d.rounded_rectangle(box, w // 4, fill=255)
    m = im.resize((w, w), Image.Resampling.LANCZOS); _pam(Image.merge("RGBA", (m, m, m, m)), to); return to


# ---- the last pass ------------------------------------------------------------------------------------------------------------------------

def last_args(base: str, out: str, p: Project, W: int, H: int, total: float, extra: list[dict], layers: list[dict], words: str | None, sounds: list[dict], mark: tuple[str, str] | None, enc: list[str]) -> list[str]:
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
        inp += ["-protocol_whitelist", "file", "-i", o["path"]]; g.append(f"{v}[{n}:v]overlay=x='{glide(o['x'], o.get('xTo', o['x']), o['at'], o['until'])}':y='{glide(o['y'], o.get('yTo', o['y']), o['at'], o['until'])}':eval=frame:enable='between(t,{o['at']:.4f},{o['until'] - 0.001:.4f})'[vl{k}]"); v = f"[vl{k}]"; n += 1
    if words:
        inp += ["-protocol_whitelist", "file", "-f", "concat", "-safe", "1", "-i", words]; g += [f"[{n}:v]fps={FPS},format=rgba[w]", f"{v}[w]overlay=x=0:y={round(H * (CAP_AT[p.captions.place] - (0.1 if p.captions.place == "bottom" and mark and "bottom" in mark[1] else 0)))}:eof_action=pass[vw]"]; v = "[vw]"; n += 1
    if mark:
        from .wm_copy import AT
        inp += ["-protocol_whitelist", "file", "-i", mark[0]]; g.append(f"{v}[{n}:v]overlay={AT[mark[1]]}[vm]"); v = "[vm]"; n += 1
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
    g.append(f"{a}{'loudnorm=I=-14:TP=-1.5:LRA=11,' if p.even else 'alimiter=limit=0.95,'}aresample={ARATE},apad,atrim=duration={total:.4f}[ao]")
    g.append(f"{v}format=yuv420p[vo]")
    return [*inp, "-filter_complex", ";".join(g), "-map", "[vo]", "-map", "[ao]", "-map_metadata", "-1", "-t", f"{total:.4f}", *enc, "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out]


def encoder(b: str, test: bool) -> list[str]:
    """H.264 where this server's engine has it (every phone and browser plays it), else what the engine makes."""
    threads = ["-threads", os.environ.get("STUDIO_THREADS", "2")]
    if "libx264" in SF.encoders(b): return [*threads, "-c:v", "libx264", "-preset", "veryfast", "-crf", "28" if test else "20"]
    return [*threads, "-c:v", "mpeg4", "-q:v", "8" if test else "3"]


def look_over(text: str, made: float | None, want: float, size: tuple[int, int], wanted: tuple[int, int], missed: int, says_sound: bool) -> list[dict]:
    """What was really found in the finished file, in plain words. `ok` false means the person should look; a broken file never gets this far."""
    black = [(float(a), float(b)) for a, b in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", text)]; peak = re.search(r"max_volume: (-?[\d.]+) dB", text); mean = re.search(r"mean_volume: (-?[\d.]+|-inf) dB", text)
    quiet = not mean or mean.group(1) == "-inf" or float(mean.group(1)) < -60; off = abs((made or 0) - want)
    return [{"key": "length", "ok": off <= 0.3, "says": "As long as planned" if off <= 0.3 else f"{off:.1f} seconds off the plan"},
            {"key": "size", "ok": size == wanted, "says": f"{size[0]} × {size[1]}"},
            {"key": "black", "ok": not black, "says": "No black parts" if not black else "Black at " + ", ".join(f"{int(a // 60)}:{int(a % 60):02d}" for a, _ in black[:5])},
            {"key": "sound", "ok": not quiet or not says_sound, "says": ("It has no sound" if quiet else "The sound is clear") if not peak or float(peak.group(1)) < -0.1 or quiet else "The sound is very loud in places"},
            {"key": "words", "ok": not missed, "says": "All captions are on it" if not missed else f"{missed} captions could not be drawn"}]


def _num(x: dict, k: str, lo: float, hi: float, d: float) -> float:
    from .timeline_render import _num as n
    return n(x.get(k), lo, hi, d)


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
        kinds = {m.id: m.kind for m in db.scalars(select(M.MediaFile).where(M.MediaFile.id.in_({x[7:].split(".")[0] for x in files(p)})))}
    prm = job["params"]; held: dict[str, str] = {}; total = seconds(p); over = joins(p)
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
                if c.kind == "photo":
                    with Image.open(path(c.url)) as i: best = max(best, min(i.size))
                else: best = max(best, min(seen(c.url)[0]))
            short = min(SF.HEIGHT[prm["quality"]], max(480, best)) if not prm.get("test") else 360      # never blown up beyond what was filmed and called more
            W, H = canvas(p.shape, short); groups: list[list[int]] = [[0]]
            for i in range(1, len(p.clips)): groups[-1].append(i) if over[i - 1] else groups.append([i])
            go = Run(job["id"], b, len(p.clips) + sum(len(g) > 1 for g in groups) + 3); parts = []
            for i, c in enumerate(p.clips):
                out = os.path.join(tmp, f"c{i}.mkv"); src = picture(c.url, os.path.join(tmp, f"p{i}.pam")) if c.kind == "photo" else path(c.url)
                go.go(clip_args(c, src, out, W, H, p.fit, c.kind == "video" and seen(c.url)[1])); parts.append(out)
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
            for k, i in enumerate(items(p, "overlay")):
                la = (i.model_extra or {}).get("layer"); until = min(i.until, total)
                if not isinstance(la, dict) or until <= i.at: continue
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
            words, lost = caption_track(p, W, H, total, tmp, png=_reads_png(b)); fmt = prm.get("format") or "mp4"; mid = secrets.token_hex(12); made = os.path.join(tmp, f"{mid}.{fmt}")
            pam = SF._mark(b, pieces[0], job, tmp); go.ask()
            go.go(last_args(base, made, p, W, H, total, extra, layers, words, sounds, (pam, job["watermark"].get("position") or "bottom_right") if pam else None, encoder(b, bool(prm.get("test")))))
            text = go.go([*SF.ONLY, "-i", made, "-vf", "blackdetect=d=0.5:pix_th=0.08", "-af", "volumedetect", "-f", "null", "-"])      # reads every picture and every sound: a broken file fails here
            checks = look_over(text, probe_duration(made) if FFPROBE else None, total, SF._size(b, made), (W, H), lost, says_sound=any(c.kind == "video" and c.sound > 0 and seen(c.url)[1] for c in p.clips) or bool(sounds))
            if not checks[0]["ok"] and FFPROBE: raise RuntimeError(f"the length is wrong: {checks[0]['says']}")
            go.ask(); final = os.path.join(media_dir(), f"{mid}.{fmt}"); shutil.move(made, final)
        finally:
            for x in held.values(): release(x)
    note = "Made in the best quality your videos have" if not prm.get("test") and short < SF.HEIGHT[prm["quality"]] else None
    if missed: note = (note + ". " if note else "") + f"{missed} stickers could not be drawn"
    return {**SF._keep(job, final, mid, fmt, SF.VIDEO[fmt][2], "video"), "checks": checks, "madeAt": f"{W}x{H}", **({"note": note} if note else {})}


def seen_sound(b: str, f: str) -> bool:
    return subprocess.run([os.path.join(os.path.dirname(b), "ffprobe"), "-v", "error", *SF.ONLY, "-select_streams", "a:0", "-show_entries", "stream=index", "-of", "csv=p=0", f], capture_output=True, text=True, timeout=60).stdout.strip() != ""


def _reads_png(b: str) -> bool:
    return re.search(r"^\s*V\S*\s+png\s", subprocess.run([b, "-hide_banner", "-decoders"], capture_output=True, text=True, timeout=20).stdout, re.M) is not None
