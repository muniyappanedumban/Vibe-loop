"""R49 render ops part 3 (vibeloop2): from the edit document (video_edit) to one FFmpeg command — music/SFX mixed under the voice with
ducking, and captions burned in (one or two lines: e.g. Tamil above, Tanglish below) with the Noto font for the script. Pure functions:
the render worker runs the command; tests check the command and, where FFmpeg is installed, render a short clip.
Only files of the person's own uploads are mixed (paths come from render.path_of on /media/ URLs; anything else is skipped).
Caption text goes to FFmpeg through a text FILE per line (textfile=), never inside the filter string, so nobody's words can change it."""
import os, re

FONT_DIR = os.path.join(os.path.dirname(__file__), "assets", "fonts")
SCRIPTS = [(re.compile(r"[஀-௿]"), "NotoSansTamil-Regular.ttf"), (re.compile(r"[ऀ-ॿ]"), "NotoSansDevanagari-Regular.ttf"),
           (re.compile(r"[ఀ-౿]"), "NotoSansTelugu-Regular.ttf")]
DEFAULT_FONT = "NotoSans-Regular.ttf"
MAX_AUDIO, MAX_CAPS = 8, 300
_SAFE = re.compile(r"[A-Za-z0-9_./-]+")   # no quote, colon, comma or backslash can reach the filter string


def can_burn(ff: str) -> bool:
    """drawtext needs FFmpeg built with libfreetype (Debian's is; Homebrew's default is not). Without it the worker renders without
    burn-in and keeps the captions as the SRT/VTT side file (video_edit)."""
    import subprocess
    try: return " drawtext " in subprocess.run([ff, "-hide_banner", "-filters"], capture_output=True, text=True, timeout=10).stdout
    except Exception: return False


def font_for(text: str) -> str:
    for rx, f in SCRIPTS:
        if rx.search(text or ""): return os.path.join(FONT_DIR, f)
    return os.path.join(FONT_DIR, DEFAULT_FONT)


def _num(v, lo, hi, d):
    try: v = float(v)
    except (TypeError, ValueError): return d
    return max(lo, min(hi, v))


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


def caption_lines(caps: list, write_text) -> list[dict]:
    """Each caption → up to two drawtext lines; write_text(str) -> path of a file holding that text."""
    out = []
    for c in (caps or [])[:MAX_CAPS]:
        at = _num(c.get("at"), 0, 3600, 0); until = _num(c.get("until"), at + 0.5, 3600, at + 3)
        for i, line in enumerate([x for x in (c.get("text"), c.get("alt")) if x and str(x).strip()][:2]):
            out.append({"file": write_text(" ".join(str(line).split())[:200]), "font": font_for(str(line)), "at": at, "until": until, "row": i})
    return out


def build(ff: str, src: str, out: str, audio: list[dict], lines: list[dict], has_voice: bool, height: int = 1080) -> list[str]:
    cmd = [ff, "-y", "-v", "error", "-i", src]
    for a in audio: cmd += ["-i", a["path"]]
    v = f"[0:v]scale=-2:'min({height},ih)':flags=bicubic"
    for ln in lines:
        assert _SAFE.fullmatch(ln["font"]) and _SAFE.fullmatch(ln["file"]), "font/text paths must be plain paths"
        y = "h-(text_h*2.6)-40" if ln["row"] == 0 else "h-(text_h*1.3)-30"
        v += (f",drawtext=fontfile='{ln['font']}':textfile='{ln['file']}':expansion=none:fontcolor=white:fontsize=h/22:borderw=3:bordercolor=black@0.8"
              f":x=(w-text_w)/2:y={y}:enable='between(t,{ln['at']:.2f},{ln['until']:.2f})'")
    fc = [v + "[v]"]
    mix = []
    for i, a in enumerate(audio, start=1):
        dur = max(0.1, a["until"] - a["at"]) if a["until"] > a["at"] else None
        chain = f"[{i}:a]" + (f"atrim=0:{dur:.2f}," if dur else "") + f"volume={a['gain']}dB,adelay={int(a['at'] * 1000)}|{int(a['at'] * 1000)}"
        fc.append(chain + f"[m{i}]"); mix.append((i, a["duck"]))
    if has_voice and mix:
        fc.append("[0:a]asplit=2[voice][key]")
        ducked = [f"[m{i}]" for i, d in mix if d]; plain = [f"[m{i}]" for i, d in mix if not d]
        if ducked:
            fc.append("".join(ducked) + f"amix=inputs={len(ducked)}:normalize=0[bed]")
            fc.append("[bed][key]sidechaincompress=threshold=0.05:ratio=8:attack=20:release=300[ducked]")
            plain = ["[ducked]", *plain]
        else: fc.append("[key]anullsink")
        fc.append("[voice]" + "".join(plain) + f"amix=inputs={1 + len(plain)}:duration=first:normalize=0[a]")
        amap = ["-map", "[a]"]
    elif mix:   # no voice: the music bed is padded/cut to the video, never the other way round
        fc.append("".join(f"[m{i}]" for i, _ in mix) + f"amix=inputs={len(mix)}:normalize=0,apad[a]"); amap = ["-map", "[a]"]
    elif has_voice: amap = ["-map", "0:a"]
    else: amap = []
    cmd += ["-filter_complex", ";".join(fc), "-map", "[v]", *amap]
    cmd += (["-c:a", "aac", "-b:a", "128k"] if amap else ["-an"])
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart", *(["-shortest"] if not has_voice and mix else []), out]   # with apad, -shortest = the video length
    return cmd
