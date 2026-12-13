"""R49 render ops part 3 (vibeloop2): from the edit document (video_edit) to one FFmpeg command — music/SFX mixed under the voice with
ducking, and captions burned in (one or two lines: e.g. Tamil above, Tanglish below) with the Noto font for the script. Pure functions:
the render worker runs the command; tests check the command and, where FFmpeg is installed, render a short clip.
Only files of the person's own uploads are mixed (paths come from render.path_of on /media/ URLs; anything else is skipped).
Caption text goes to FFmpeg through a text FILE per line (textfile=), never inside the filter string, so nobody's words can change it."""
import os, re

FONT_DIR = os.path.join(os.path.dirname(__file__), "assets", "fonts")
# L1373: every Indian script the app writes in, each with its Noto font (OFL, assets/fonts/OFL.txt). A script whose font file isn't
# there yet is not burned in (the subtitle side file stays); the owner approves the font downloads (BLOCKERS 5 Dec).
SCRIPTS = [(re.compile(r"[\u0B80-\u0BFF]"), "NotoSansTamil-Regular.ttf"), (re.compile(r"[\u0900-\u097F]"), "NotoSansDevanagari-Regular.ttf"),
           (re.compile(r"[\u0C00-\u0C7F]"), "NotoSansTelugu-Regular.ttf"), (re.compile(r"[\u0980-\u09FF]"), "NotoSansBengali-Regular.ttf"),
           (re.compile(r"[\u0A80-\u0AFF]"), "NotoSansGujarati-Regular.ttf"), (re.compile(r"[\u0A00-\u0A7F]"), "NotoSansGurmukhi-Regular.ttf"),
           (re.compile(r"[\u0C80-\u0CFF]"), "NotoSansKannada-Regular.ttf"), (re.compile(r"[\u0D00-\u0D7F]"), "NotoSansMalayalam-Regular.ttf"),
           (re.compile(r"[\u0B00-\u0B7F]"), "NotoSansOriya-Regular.ttf"), (re.compile(r"[\u1C50-\u1C7F]"), "NotoSansOlChiki-Regular.ttf"),
           (re.compile(r"[\uABC0-\uABFF\uAAE0-\uAAFF]"), "NotoSansMeeteiMayek-Regular.ttf"),
           (re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]"), "NotoNastaliqUrdu-Regular.ttf")]
DEFAULT_FONT = "NotoSans-Regular.ttf"
MAX_AUDIO, MAX_CAPS = 8, 300
_SAFE = re.compile(r"[A-Za-z0-9_./-]+")   # no quote, colon, comma or backslash can reach the filter string


def can_burn(ff: str) -> bool:
    """drawtext needs FFmpeg built with libfreetype (Debian's is; Homebrew's default is not). Without it the worker renders without
    burn-in and keeps the captions as the SRT/VTT side file (video_edit)."""
    import subprocess
    try: return " drawtext " in subprocess.run([ff, "-hide_banner", "-filters"], capture_output=True, text=True, timeout=10).stdout
    except Exception: return False


def font_for(text: str) -> str | None:
    """The font for the line's script; None when the line is in a script whose font isn't installed yet (it is then not burned in)."""
    for rx, f in SCRIPTS:
        if rx.search(text or ""):
            path = os.path.join(FONT_DIR, f)
            return path if os.path.exists(path) else None
    return os.path.join(FONT_DIR, DEFAULT_FONT)


def shaped(text: str) -> bool:
    """Indian scripts and Urdu need text shaping (joined letters, conjuncts; Urdu right to left); Latin text doesn't."""
    return any(rx.search(text or "") for rx, _ in SCRIPTS)


def can_shape(ff: str) -> bool:
    """drawtext shapes text only when FFmpeg is built with libharfbuzz (its text_shaping option, FFmpeg 6.1+); right-to-left Urdu also
    needs libfribidi. Without them conjuncts and Urdu come out broken, so those lines aren't burned in (the side file stays)."""
    import subprocess
    try: h = subprocess.run([ff, "-hide_banner", "-h", "filter=drawtext"], capture_output=True, text=True, timeout=10).stdout
    except Exception: return False
    return "text_shaping" in h


def can_bidi(ff: str) -> bool:
    """Right-to-left Urdu/Arabic-script lines also need FFmpeg built with libfribidi (shown in its configuration)."""
    import subprocess
    try: return "--enable-libfribidi" in subprocess.run([ff, "-version"], capture_output=True, text=True, timeout=10).stdout
    except Exception: return False


RTL = SCRIPTS[-1][0]   # Arabic script (Urdu)


def scripts_in(text: str) -> int:
    return sum(1 for rx, _ in SCRIPTS if rx.search(text or ""))


def _num(v, lo, hi, d):
    try: v = float(v)
    except (TypeError, ValueError): return d
    return max(lo, min(hi, v))


FPS = 30
MAX_CUTS = 200


def kept(cuts) -> list[tuple[float, float | None]]:
    """The parts that stay, between the cuts (the last one runs to the end: None). Pure."""
    out, at = [], 0.0
    for a, b in sorted(cuts):
        if a > at: out.append((at, a))
        at = max(at, b)
    out.append((at, None))
    return out


def sound_cut_chain(cuts, label_in: str = "[0:a]", label_out: str = "[said]") -> str:
    """The sound with the cuts taken out: each part that stays is trimmed by its own times and the parts are joined (concat).
    The same on every FFmpeg: the per-frame aselect='not(…)' kept the whole sound on Ubuntu's FFmpeg in CI (6 s of sound under 3.5 s
    of picture, 771506094 shard 9), where its timestamps didn't survive asetnsamples. Cuts are on the 1/30 s grid, as the picture's."""
    parts = kept(cuts)
    seg = lambda a, b: f"atrim=start={a:.4f}" + (f":end={b:.4f}" if b is not None else "") + ",asetpts=PTS-STARTPTS"   # noqa: E731
    if len(parts) == 1: return f"{label_in}aresample=48000,{seg(*parts[0])}{label_out}"
    names = [f"[sp{i}]" for i in range(len(parts))]
    out = [f"{label_in}aresample=48000,asplit={len(parts)}{''.join(names)}"]
    out += [f"{n}{seg(a, b)}[sk{i}]" for i, (n, (a, b)) in enumerate(zip(names, parts))]
    out.append("".join(f"[sk{i}]" for i in range(len(parts))) + f"concat=n={len(parts)}:v=0:a=1{label_out}")
    return ";".join(out)


def cuts_of(doc: dict, hard: bool = False) -> list[tuple[float, float]]:
    """The parts taken out of the video: items {cut: true} on a visible video track, joined where they touch, on the 1/30 s grid so picture
    and sound lose exactly the same time. hard: only the ones that aren't a pause (words may have gone with them)."""
    raw = sorted((round(_num(i.get("at"), 0, 3600, 0) * FPS), round(_num(i.get("until"), 0, 3600, 0) * FPS))
                 for t in doc.get("tracks") or [] if t.get("kind") == "video" and not t.get("hidden")
                 for i in t.get("items") or [] if i.get("cut") is True and not i.get("hidden") and not (hard and i.get("pause") is True))
    out: list[list[int]] = []
    for a, b in raw:
        if b <= a: continue
        if out and a <= out[-1][1]: out[-1][1] = max(out[-1][1], b)
        else: out.append([a, b])
    return [(a / FPS, b / FPS) for a, b in out]


def after(t: float, cuts) -> float:
    """A time of the uncut video, in the cut one."""
    return t - sum(max(0.0, min(t, b) - a) for a, b in cuts if t > a)


def before(t: float, cuts, end: bool = False) -> float:
    """A time of the cut video, in the uncut one. On a join, a start lies after the cut and an end before it."""
    for a, b in cuts:
        if t > a + 1e-6 or (not end and t > a - 1e-6): t += b - a
        else: break
    return t


def move_captions(caps: list, old, new, hard=(), dropped=()) -> tuple[list, list]:
    """The post's own captions follow the cuts: (shown, taken out). Those taken out are kept in uncut time, so removing the cut brings them back.
    An automatic caption is a transcript: it isn't shown when part of what it says was cut."""
    base = [dict(c) for c in dropped or []]
    for c in caps or []:
        if not isinstance(c, dict): continue
        n = {**c, "at": before(_num(c.get("at"), 0, 3600, 0), old)}
        if c.get("until") is not None: n["until"] = before(_num(c["until"], 0, 3600, 0), old, end=True)
        base.append(n)
    base.sort(key=lambda c: c["at"]); shown, out = [], []
    for i, c in enumerate(base):
        end = c["until"] if c.get("until") is not None else next((x["at"] for x in base[i + 1:] if x["at"] > c["at"]), 3600.0)
        lost = end - c["at"] - (after(end, hard) - after(c["at"], hard))
        if after(end, new) - after(c["at"], new) < 0.05 < end - c["at"] or (c.get("auto") and lost > 0.3): out.append(c); continue
        n = {**c, "at": round(after(c["at"], new), 2)}
        if c.get("until") is not None: n["until"] = round(after(c["until"], new), 2)
        shown.append(n)
    return shown, out


def audio_items(doc: dict, path_of) -> list[dict]:
    """Music and SFX items with a playable own file: {path, at, until, gain(dB), duck(bool)}. Hidden tracks are left out."""
    out = []
    for t in doc.get("tracks") or []:
        if t.get("hidden") or t.get("kind") not in ("music", "sfx"): continue
        for it in t.get("items") or []:
            p = path_of(str(it.get("src") or ""))
            if not p: continue
            out.append({"path": p, "at": _num(it.get("at"), 0, 3600, 0), "until": _num(it.get("until"), 0, 3600, 0),
                        "gain": _num(it.get("gain"), -40, 6, -12 if t["kind"] == "music" else -6), "duck": t["kind"] == "music" and it.get("duck", True) is not False})
            if len(out) >= MAX_AUDIO: return out
    return out


def all_lines(caps) -> list:
    """Every caption line (up to two per caption); none for no captions (None or [])."""
    return [x for c in (caps or [])[:MAX_CAPS] for x in [c.get("text"), c.get("alt")][:2] if x and str(x).strip()]


def caption_lines(caps: list, write_text, shape: bool = True, bidi: bool = True, skipped: list | None = None) -> list[dict]:
    """Each caption → up to two drawtext lines; write_text(str) -> path of a file holding that text. A line whose script has no font
    yet, or that needs shaping when this FFmpeg can't shape (shape=False), is left out: the subtitle side file still has it.
    So is a line mixing two Indian scripts (one font can't draw both) and an Urdu line unless FFmpeg can shape AND do bidi (bidi=False).
    Each left-out line is appended to `skipped` when a list is given, so the render can tell the creator."""
    out = []
    for c in (caps or [])[:MAX_CAPS]:
        at = _num(c.get("at"), 0, 3600, 0); until = _num(c.get("until"), at + 0.5, 3600, at + 3)
        for i, line in enumerate([x for x in (c.get("text"), c.get("alt")) if x and str(x).strip()][:2]):
            font = font_for(str(line))
            t = str(line)
            if not font or (not shape and shaped(t)) or scripts_in(t) > 1 or (not bidi and RTL.search(t)):
                if skipped is not None: skipped.append(t)
                continue
            out.append({"file": write_text(" ".join(str(line).split())[:200]), "font": font, "at": at, "until": until, "row": i, "size": _num(c.get("size"), 12, 96, 28)})
    return out


# R72 (features.duckCurve, OFF): how far and how fast the music goes down under the voice. OFF = "normal", the curve used before.
DUCK = {"light": (0.1, 4, 40, 500), "normal": (0.05, 8, 20, 300), "strong": (0.02, 20, 10, 200)}

def duck_filter(level: str = "normal") -> str:
    th, ratio, attack, release = DUCK.get(level, DUCK["normal"])
    return f"[bed][key]sidechaincompress=threshold={th}:ratio={ratio}:attack={attack}:release={release}[ducked]"

def duck_level(doc: dict, on: bool) -> str:
    """doc["duckLevel"] comes from KV ns "duckcurve" (key = the post id, set by PUT /posts/{pid}/timeline/duck), not from the timeline itself."""
    v = doc.get("duckLevel") if on else None
    return v if v in DUCK else "normal"


def build(ff: str, src: str, out: str, audio: list[dict], lines: list[dict], has_voice: bool, height: int = 1080, cuts=(), duck: str = "normal",
          overlays: list[dict] | None = None) -> list[str]:
    """overlays (R187, features.exportLayers): [{path, x, y, at, until}]: a picture of a text/sticker/logo layer already drawn at its pixel
    size and turn (layer_export.tile_placed) and its top-left corner on the scaled frame; shown between at and until (uncut time)."""
    cmd = [ff, "-y", "-v", "error", "-i", src]
    for a in audio: cmd += ["-i", a["path"]]
    for o in overlays or []: assert _SAFE.fullmatch(o["path"]), "overlay paths must be plain paths"; cmd += ["-i", o["path"]]
    v = f"[0:v]scale=-2:'min({height},ih)':flags=bicubic"
    for j, o in enumerate(overlays or []):      # before the captions and before any cut: on the same uncut time as the captions
        v += f"[ov{j}];[ov{j}][{1 + len(audio) + j}:v]overlay=x={int(o['x'])}:y={int(o['y'])}:enable='between(t,{float(o['at']):.2f},{float(o['until']):.2f})'"
    for ln in lines:
        assert _SAFE.fullmatch(ln["font"]) and _SAFE.fullmatch(ln["file"]), "font/text paths must be plain paths"
        y = "h-(text_h*2.6)-40" if ln["row"] == 0 else "h-(text_h*1.3)-30"
        v += (f",drawtext=fontfile='{ln['font']}':textfile='{ln['file']}':expansion=none:fontcolor=white:fontsize=h*{ln.get("size", 28) / 616:.4f}:borderw=3:bordercolor=black@0.8"
              f":x=(w-text_w)/2:y={y}:enable='between(t,{ln['at']:.2f},{ln['until']:.2f})'")
    voice = "[0:a]"
    if cuts:   # captions above are on uncut time; music below is already on cut time, so it plays on through a cut
        gone = "+".join(f"gte(t,{a - 0.001:.4f})*lt(t,{b - 0.001:.4f})" for a, b in cuts)
        v = v.replace("[0:v]", f"[0:v]fps={FPS},", 1) + f",select='not({gone})',setpts=N/{FPS}/TB"
    fc = [v + "[v]"]
    if cuts and has_voice: fc.append(sound_cut_chain(cuts)); voice = "[said]"
    mix = []
    for i, a in enumerate(audio, start=1):
        dur = max(0.1, a["until"] - a["at"]) if a["until"] > a["at"] else None
        chain = f"[{i}:a]" + (f"atrim=0:{dur:.2f}," if dur else "") + f"volume={a['gain']}dB,adelay={int(a['at'] * 1000)}|{int(a['at'] * 1000)}"
        fc.append(chain + f"[m{i}]"); mix.append((i, a["duck"]))
    if has_voice and mix:
        fc.append(voice + "asplit=2[voice][key]")
        ducked = [f"[m{i}]" for i, d in mix if d]; plain = [f"[m{i}]" for i, d in mix if not d]
        if ducked:
            fc.append("".join(ducked) + f"amix=inputs={len(ducked)}:normalize=0[bed]")
            fc.append(duck_filter(duck))
            plain = ["[ducked]", *plain]
        else: fc.append("[key]anullsink")
        fc.append("[voice]" + "".join(plain) + f"amix=inputs={1 + len(plain)}:duration=first:normalize=0[a]")
        amap = ["-map", "[a]"]
    elif mix:   # no voice: the music bed is padded/cut to the video, never the other way round
        fc.append("".join(f"[m{i}]" for i, _ in mix) + f"amix=inputs={len(mix)}:normalize=0,apad[a]"); amap = ["-map", "[a]"]
    elif has_voice: amap = ["-map", voice if cuts else "0:a"]
    else: amap = []
    cmd += ["-filter_complex", ";".join(fc), "-map", "[v]", *amap]
    cmd += (["-c:a", "aac", "-b:a", "128k"] if amap else ["-an"])
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart", *(["-shortest"] if not has_voice and mix else []), out]   # with apad, -shortest = the video length
    return cmd


def _shift(doc: dict, trim: float, speed: float) -> dict:
    """Timeline times are on the source; the first pass trimmed and sped it up. Items wholly cut away are dropped."""
    out = []
    for t in doc.get("tracks") or []:
        items = []
        for it in t.get("items") or []:
            a = (_num(it.get("at"), 0, 3600, 0) - trim) / speed; b = (_num(it.get("until"), 0, 3600, 0) - trim) / speed
            if b <= 0: continue
            items.append({**it, "at": max(0.0, a), "until": b})
        out.append({**t, "items": items})
    return {**doc, "tracks": out}


def frame_size(video: str, height: int = 1080) -> tuple[int, int] | None:
    """The size build() scales the video to (scale=-2:'min(height,ih)'): even width, the same shape."""
    import subprocess
    from .render import FFPROBE
    if not FFPROBE: return None
    try:
        r = subprocess.run([FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0:s=x", video], capture_output=True, text=True, timeout=20)
        w, h = (int(x) for x in r.stdout.strip().split("x")[:2])
    except Exception: return None
    H = min(height, h); W = round(w * H / h / 2) * 2
    return W, H


def overlay_items(doc: dict) -> list[dict]:
    """R187: the overlay track's items that carry a layer: {at, until, layer}. Hidden ones are already gone."""
    return [{"at": _num(it.get("at"), 0, 3600, 0), "until": _num(it.get("until"), 0, 3600, 0), "layer": it["layer"]}
            for t in doc.get("tracks") or [] if t.get("kind") == "overlay" and not t.get("hidden")
            for it in (t.get("items") or []) if isinstance(it.get("layer"), dict)][:40]


def apply(db, p, video: str, has_voice: bool, run, path_of, ff: str, scratch: str, doc: dict | None = None, report: dict | None = None) -> bool:
    """Second pass on the render worker, after render.build_cmd: mixes the timeline's music/SFX and burns its captions into `video`
    (replaced in place). Nothing happens when features.videoTimeline is OFF for the author, or the timeline has nothing to add.
    `run` carries the worker's timeout; every temp file is removed in finally. Returns True when the video changed.
    report (a dict) gets captionsNotBurned: caption lines left only in the subtitle side file."""
    import secrets
    from . import models as M
    from .realtime import feature
    author = db.get(M.User, p.author_id)
    if not author or not feature(db, author, "videoTimeline"): return False
    if doc is None: r = db.get(M.KV, ("timeline", p.id)); doc = dict(r.value) if r and r.value else {}
    if not doc.get("tracks"): return False
    dk = db.get(M.KV, ("duckcurve", p.id)); doc = {**doc, "duckLevel": (dk.value or {}).get("level") if dk else None}
    doc = {**doc, "tracks": [{**t, "items": [i for i in t.get("items") or [] if not i.get("hidden")]} for t in doc["tracks"]]}
    e = p.edit or {}
    doc = _shift(doc, _num(e.get("trimStart"), 0, 3600, 0), _num(e.get("speed"), 0.25, 4, 1))
    from .media_publish import may_publish
    from .render import release
    held: list[str] = []
    def own_path(url: str) -> str | None:
        """Only a file this author may publish goes into a public video (never another person's chat or Hush media); its temp copy is released."""
        mf = db.get(M.MediaFile, (url or "").split("/")[-1].split(".")[0])
        if not mf or may_publish(db, mf, p.author_id): return None
        db.commit(); x = path_of(url)      # with S3 the file is fetched first: nothing is held meanwhile
        if x: held.append(x)
        return x
    cuts = cuts_of(doc)
    audio = audio_items(doc, own_path)
    if cuts: audio = [{**a, "at": after(a["at"], cuts), "until": after(a["until"], cuts)} for a in audio if after(a["until"], cuts) > after(a["at"], cuts) or a["until"] <= a["at"]]
    caps = [it for t in doc["tracks"] if t.get("kind") == "captions" and not t.get("hidden") for it in (t.get("items") or [])]
    temps: list[str] = []
    def write_text(s: str) -> str:
        f = os.path.join(scratch, f"cap-{secrets.token_hex(8)}.txt"); temps.append(f)
        with open(f, "w", encoding="utf-8") as h: h.write(s)
        return f
    out = os.path.join(scratch, f"tl-{secrets.token_hex(8)}.mp4"); temps.append(out)
    try:
        skipped: list = []
        if caps and can_burn(ff): lines = caption_lines(caps, write_text, shape=can_shape(ff), bidi=can_bidi(ff), skipped=skipped)
        else: lines = []; skipped = all_lines(caps)
        if report is not None: report["captionsNotBurned"] = len(skipped)
        overlays: list[dict] = []
        items = overlay_items(doc) if feature(db, author, "exportLayers") is True else []      # R187: text, stickers and logos at their places
        size = frame_size(video) if items else None
        if items and size:
            from PIL import Image
            from . import image_limits  # noqa: F401
            from .layer_export import tile_placed
            from .layer_export import own_picture
            def own_image(v):          # the same rule as the photo export: the author's own clean pictures only, never a public file of someone else
                if not own_picture(db, p.author_id, v): return None
                db.commit(); x = path_of(v)
                if x: held.append(x)
                return Image.open(x) if x else None
            for it in items:
                if it["until"] <= it["at"]: continue
                t = tile_placed(it["layer"], size[0], size[1], own_image)
                if t is None:
                    if report is not None: report["layersNotBurned"] = report.get("layersNotBurned", 0) + 1
                    continue
                f = os.path.join(scratch, f"ov-{secrets.token_hex(8)}.png"); temps.append(f); t[0].save(f)
                overlays.append({"path": f, "x": t[1], "y": t[2], "at": it["at"], "until": it["until"]})
        if not audio and not lines and not cuts and not overlays: return False
        run(build(ff, video, out, audio, lines, has_voice, cuts=cuts, duck=duck_level(doc, feature(db, author, "duckCurve")), overlays=overlays))
        os.replace(out, video); temps.remove(out); return True
    finally:
        for f in temps:
            try: os.remove(f)
            except FileNotFoundError: pass
        for x in held: release(x)          # s3 mode: the audio files' temp copies go too (MEDIA_DIR files are never removed)
