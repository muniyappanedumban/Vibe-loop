"""Video render worker (FFmpeg).

Every new video Drop gets a render job. The worker:
  1. applies the creator's non-destructive edit for real — trim window + speed (0.5×–2×) — instead of at playback,
  2. re-encodes to H.264/AAC MP4 with `+faststart` (starts playing before the whole file downloads), max 1280 px tall,
  3. grabs a poster frame (JPEG) for grids, previews and the player's first frame.
The original upload is never modified; the Drop is switched to the rendered file only when the render succeeds.
Timed captions stay as overlay metadata, with their timings shifted to match the rendered clip.

Jobs live in the `kv` table (ns="render", key=post id) — no extra table. Workers in several processes/pods are safe:
each job is taken with SELECT … FOR UPDATE SKIP LOCKED. Admin switch: features.videoRender. Without ffmpeg installed
the job is marked "skipped" and the Drop keeps playback-time edits (nothing breaks).
"""
import json, logging, os, secrets, shutil, subprocess, threading
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import SessionLocal

log = logging.getLogger("vibeloop.render")
NS = "render"
FFMPEG, FFPROBE = shutil.which("ffmpeg"), shutil.which("ffprobe")
MAX_ATTEMPTS = 3
TIMEOUT_SEC = int(os.environ.get("RENDER_TIMEOUT_SEC", "300"))
MAX_HEIGHT = 1280

def media_dir() -> str:
    from .routes_media import MEDIA_DIR
    return MEDIA_DIR

def path_of(url: str) -> str | None:
    name = (url or "").split("/")[-1]
    from .storage import inside
    if "/" in name or not name: return None
    p = inside(media_dir(), name)
    if p is None: return None
    if os.path.isfile(p): return p
    from . import storage
    return storage.fetch_temp(name)   # s3 mode: a private temp copy for this job — pair every path_of() with release()

def release(path: str | None):
    """Drop a path_of() temp copy (s3 mode). Never removes a real MEDIA_DIR file."""
    from . import storage
    storage.release_temp(path)

def enabled(db: Session, u: M.User | None) -> bool:
    from .realtime import feature
    return feature(db, u, "videoRender")

def enqueue(db: Session, p: M.Post, u: M.User | None = None, src: str | None = None, timeline: dict | None = None) -> bool:
    """Queue a render for a video Drop (call before commit). Returns True if queued.
    timeline: the saved edit document to put on src (the video as it was before any timeline edit)."""
    if p.media_kind != "video" or not p.media_url or not enabled(db, u): return False
    job = {"postId": p.id, "src": src or p.media_url, "status": "queued", "attempts": 0, "at": M.now_ms(), "error": None}
    if timeline is not None: job |= {"timeline": timeline, "was": p.media_url}
    row = db.get(M.KV, (NS, p.id))
    if row: row.value = job
    else: db.add(M.KV(ns=NS, key=p.id, value=job))
    p.edit = {**(p.edit or {}), "render": "queued"}
    return True

# ---------- ffmpeg ----------
def has_audio(path: str) -> bool:
    if not FFPROBE: return True
    try:
        out = subprocess.run([FFPROBE, "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "json", path], capture_output=True, text=True, timeout=20)
        return bool(json.loads(out.stdout or "{}").get("streams"))
    except Exception: return False

def atempo(speed: float) -> str:
    """ffmpeg's atempo takes 0.5–2.0 per filter; chain for anything outside (not needed for 0.5/1/1.5/2, kept for safety)."""
    parts, s = [], speed
    while s > 2.0: parts.append("atempo=2.0"); s /= 2.0
    while s < 0.5: parts.append("atempo=0.5"); s /= 0.5
    parts.append(f"atempo={s:g}"); return ",".join(parts)

def build_cmd(src: str, out: str, edit: dict | None, audio: bool) -> list[str]:
    e = edit or {}
    start = float(e.get("trimStart") or 0); end = float(e.get("trimEnd") or 0); speed = float(e.get("speed") or 1)
    cmd = [FFMPEG, "-y", "-v", "error"]
    if start > 0: cmd += ["-ss", f"{start:.3f}"]
    if end > start: cmd += ["-t", f"{end - start:.3f}"]
    cmd += ["-i", src]
    v = f"scale=-2:'min({MAX_HEIGHT},ih)':flags=bicubic,setpts=PTS/{speed:g}" if speed != 1 else f"scale=-2:'min({MAX_HEIGHT},ih)':flags=bicubic"
    from .clear_sound import picture_filter
    v = rotate_filter(e) + v + picture_filter(e) + video_tools_filter(e)      # rotate first, so the height cap applies to the final frame
    cmd += ["-vf", v]
    vol = e.get("volume", 100)      # features.postVolume: 0 leaves the sound out of the file
    if audio and vol != 0:
        from .media_helpers import audio_filters   # R71 #21: noise clean-up / loudness (keys present only while mediaHelpers is ON)
        af = ([atempo(speed)] if speed != 1 else []) + audio_filters(e) + ([f"volume={vol / 100:g}"] + (["alimiter=limit=0.95"] if vol > 100 else []) if vol in (50, 150, 200) else [])      # louder never crackles
        if af: cmd += ["-af", ",".join(af)]
        cmd += ["-c:a", "aac", "-b:a", "128k"]
    else: cmd += ["-an"]
    crf = {"hd": "20", "sd": "28"}.get(str(e.get("quality") or "auto"), "23")      # R171 export quality (auto = as before)
    # owner bug 12 Dec (videos play at about half speed): phone slow-motion files can be 120/240 fps, which many Android decoders
    # cannot keep up with, so the clock runs slow. The rendered file is capped at 60 fps (needs ffmpeg 4.4+).
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", crf, "-pix_fmt", "yuv420p", "-fpsmax", "60", "-movflags", "+faststart", out]
    return cmd

ROTATE = {90: "transpose=1", 180: "transpose=1,transpose=1", 270: "transpose=2"}

def video_tools_filter(e: dict) -> str:
    """R171 colour sliders (features.videoTools; the keys are passed only while it is ON). '' = as filmed."""
    def n(k):
        try: return max(-1.0, min(1.0, float(e.get(k) or 0)))
        except (TypeError, ValueError): return 0.0
    b, c, s = n("bright"), n("contrast"), n("saturation")
    return f",eq=brightness={b * 0.25:.3f}:contrast={1 + c * 0.5:.3f}:saturation={1 + s:.3f}" if b or c or s else ""

def rotate_filter(e: dict) -> str:
    """R171 rotate, put BEFORE the size cap ('' = as filmed)."""
    try: r = int(e.get("rotate") or 0)
    except (TypeError, ValueError): r = 0
    return ROTATE[r] + "," if r in ROTATE else ""

def build_duet_cmd(left: str, right: str, out: str, layout: str, audio_l: bool, audio_r: bool, late: int = 0) -> list[str]:
    """Duet (EM-13-052): original + new clip side by side (or stacked), each scaled to the same height/width, length of
    the new clip; both audio tracks mixed when present. "stage" (features.duetPlus, OFF): both in one tall picture, theirs on the left, yours on the right, with a soft
    seam. late: this many thousandths of a second are cut from the start of the one that begins too late (above 0: yours, below 0: theirs)."""
    h = 640 if layout == "side" else 360
    if layout == "side":
        v = f"[0:v]scale=-2:{h},setsar=1[a];[1:v]scale=-2:{h},setsar=1[b];[a][b]hstack=inputs=2,scale='trunc(iw/2)*2':'trunc(ih/2)*2'[v]"
    elif layout == "stage":      # 60% of the width each; the 20% they share fades from one into the other
        half = "scale=432:1280:force_original_aspect_ratio=increase,crop=432:1280,setsar=1,fps=30"
        v = (f"[0:v]{half},pad=720:1280:0:0[a];[1:v]{half}[b0];color=black:s=432x1280:r=30,format=gray,geq=lum='255*clip(X/144,0,1)',trim=end_frame=1,loop=-1:1:0,setpts=N/30/TB[m];"
             "[b0][m]alphamerge=shortest=1[b];[a][b]overlay=288:0:shortest=1,format=yuv420p[v]")
    else:
        v = f"[0:v]scale={h}:-2,setsar=1[a];[1:v]scale={h}:-2,setsar=1[b];[a][b]vstack=inputs=2,scale='trunc(iw/2)*2':'trunc(ih/2)*2'[v]"
    tracks = [f"[{i}:a]" for i, ok in ((0, audio_l), (1, audio_r)) if ok]
    fc = v + (f";{''.join(tracks)}amix=inputs={len(tracks)}:duration=shortest[aout]" if len(tracks) > 1 else "")
    cut = lambda ms: ["-ss", f"{ms / 1000:.3f}"] if ms > 0 else []
    cmd = [FFMPEG, "-y", "-v", "error", *cut(-late), "-i", left, *cut(late), "-i", right, "-filter_complex", fc, "-map", "[v]"]
    if len(tracks) > 1: cmd += ["-map", "[aout]", "-c:a", "aac", "-b:a", "128k"]
    elif tracks: cmd += ["-map", tracks[0][1:-1], "-c:a", "aac", "-b:a", "128k"]
    else: cmd += ["-an"]
    cmd += ["-shortest", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out]
    return cmd

def build_stitch_cmd(orig: str, mine: str, out: str, secs: int, audio_o: bool, audio_m: bool) -> list[str]:
    """R164 stitch: the first `secs` seconds of the original, then the new clip, one after the other, both fitted into 720x1280.
    Sound only when both have it (a silent half can't be joined to one with sound without guessing its length)."""
    fit = "scale=720:1280:force_original_aspect_ratio=decrease,pad=720:1280:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30"
    snd = audio_o and audio_m
    fc = f"[0:v]{fit}[v0];[1:v]{fit}[v1];" + ("[0:a]aresample=44100[a0];[1:a]aresample=44100[a1];[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]" if snd else "[v0][v1]concat=n=2:v=1:a=0[v]")
    cmd = [FFMPEG, "-y", "-v", "error", "-t", str(max(1, min(5, int(secs)))), "-i", orig, "-i", mine, "-filter_complex", fc, "-map", "[v]"]
    cmd += ["-map", "[a]", "-c:a", "aac", "-b:a", "128k"] if snd else ["-an"]
    return cmd + ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out]

GREEN_KEYS = {"green": "0x00FF00", "blue": "0x0000FF"}

def build_greenscreen_cmd(video: str, bg: str, out: str, key: str, strength: int, audio: bool) -> list[str]:
    """Green screen (features.greenScreen, OFF): the green or blue behind the person becomes the author's own picture.
    strength 1..10 = how wide a band of that colour is taken out (chromakey similarity 0.08..0.35). The picture fills 720x1280."""
    sim = 0.08 + (max(1, min(10, int(strength))) - 1) * 0.03
    fc = (f"[1:v]scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,setsar=1[bg];"
          f"[0:v]scale=720:1280:force_original_aspect_ratio=decrease,setsar=1,chromakey={GREEN_KEYS.get(key, GREEN_KEYS['green'])}:{sim:.2f}:0.08[fg];"
          "[bg][fg]overlay=(W-w)/2:(H-h)/2:shortest=1,format=yuv420p[v]")
    cmd = [FFMPEG, "-y", "-v", "error", "-i", video, "-loop", "1", "-i", bg, "-filter_complex", fc, "-map", "[v]"]
    cmd += ["-map", "0:a", "-c:a", "copy"] if audio else ["-an"]
    return cmd + ["-shortest", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out]

def build_speed_cmd(src: str, out: str, parts: list[tuple[float, float, float]], audio: bool) -> list[str]:
    """Speed per part: parts = [(start, end, speed), ...] in order, each end > start; the clip before the first and after the last
    part plays as filmed. speed < 1 is slower, > 1 faster (0.25..2). Sound follows (atempo keeps the pitch)."""
    segs, t0 = [], 0.0
    for s, e, k in parts:
        if s > t0: segs.append((t0, s, 1.0))
        segs.append((s, e, k)); t0 = e
    segs.append((t0, None, 1.0))
    fc, labels = "", ""
    for i, (s, e, k) in enumerate(segs):
        rng = f"start={s:.3f}" + (f":end={e:.3f}" if e is not None else "")
        fc += f"[0:v]trim={rng},setpts={1 / k:g}*(PTS-STARTPTS)[v{i}];"
        if audio: fc += f"[0:a]atrim={rng},asetpts=PTS-STARTPTS" + ("" if k == 1 else "," + atempo(k)) + f"[a{i}];"
        labels += f"[v{i}]" + (f"[a{i}]" if audio else "")
    n = len(segs)
    fc += labels + (f"concat=n={n}:v=1:a=1[v][a]" if audio else f"concat=n={n}:v=1:a=0[v]")
    maps = ["-map", "[v]", "-map", "[a]", "-c:a", "aac", "-b:a", "128k"] if audio else ["-map", "[v]", "-an"]
    return [FFMPEG, "-y", "-v", "error", "-i", src, "-filter_complex", fc, *maps, "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out]

CURVE_STEPS = 24

def curve_speed(c: dict, u: float) -> float:
    """The speed at place u (0 to 1) of a clip with a drawn curve (features.speedCurve, OFF): fast outside, slow round `at`, as wide as `w`. Same as lib/speedCurve.ts."""
    d = abs(u * 100 - c["at"]) / c["w"]; k = max(0.0, min(1.0, (d - 1.6) / (0.55 - 1.6))); k = k * k * (3 - 2 * k)
    return max(0.05, min(4.0, (c["fast"] + (c["slow"] - c["fast"]) * k) / 100))

def curve_parts(length: float, c: dict) -> list[tuple[float, float, float]]:
    """The whole clip in steps of one speed each; steps of nearly the same speed become one."""
    n = max(4, min(CURVE_STEPS, int(length / 0.12))); out: list[tuple[float, float, float]] = []
    for i in range(n):
        s, e, k = length * i / n, length * (i + 1) / n, curve_speed(c, (i + 0.5) / n)
        if out and abs(out[-1][2] - k) < 0.03: out[-1] = (out[-1][0], e, out[-1][2])
        else: out.append((s, e, k))
    return out

RAMP_STEPS = 4

def ramp_parts(start: float, end: float, speed: float, ramp: bool) -> list[tuple[float, float, float]]:
    """L1108 speed ramp: instead of jumping to `speed`, ease in and out over the first and last quarter of the span in RAMP_STEPS steps each."""
    if not ramp or end - start < 1.0: return [(start, end, speed)]
    q = (end - start) / 4; out = []
    for i in range(RAMP_STEPS):       # ease in
        out.append((start + q * i / RAMP_STEPS, start + q * (i + 1) / RAMP_STEPS, 1 + (speed - 1) * (i + 1) / (RAMP_STEPS + 1)))
    out.append((start + q, end - q, speed))
    for i in range(RAMP_STEPS):       # ease out
        out.append((end - q + q * i / RAMP_STEPS, end - q + q * (i + 1) / RAMP_STEPS, speed + (1 - speed) * (i + 1) / (RAMP_STEPS + 1)))
    return out

def build_slowmo_cmd(src: str, out: str, start: float, end: float, factor: float, audio: bool, ramp: bool = False) -> list[str]:
    """Slow Magic (L1107) and speed ramps (L1108): [start, end) at `factor` (0.25/0.5 slower, 1.5/2 faster), optionally eased in and out."""
    return build_speed_cmd(src, out, ramp_parts(max(0.0, start), max(start + 0.1, end), factor, ramp), audio)

def build_loop_cmd(src: str, out: str, duration: float, fade: float, audio: bool) -> list[str]:
    """Loop Magic (L948): the clip from `fade` s to its end, with its first `fade` s cross-faded onto the end, so the last frame
    leads into the first and it loops without a jump. The result is `fade` s shorter."""
    f = max(0.2, min(float(fade), 1.0, duration / 3)); d = f"{duration:.3f}"; fs = f"{f:.3f}"; off = f"{duration - 2 * f:.3f}"
    fc = (f"[0:v]split[va][vb];[va]trim={fs}:{d},setpts=PTS-STARTPTS[body];[vb]trim=0:{fs},setpts=PTS-STARTPTS[head];"
          f"[body][head]xfade=transition=fade:duration={fs}:offset={off}[v]")
    maps = ["-map", "[v]"]
    if audio:
        fc += f";[0:a]asplit[xa][xb];[xa]atrim={fs}:{d},asetpts=PTS-STARTPTS[ab];[xb]atrim=0:{fs},asetpts=PTS-STARTPTS[ah];[ab][ah]acrossfade=d={fs}[a]"
        maps += ["-map", "[a]", "-c:a", "aac", "-b:a", "128k"]
    else: maps += ["-an"]
    return [FFMPEG, "-y", "-v", "error", "-i", src, "-filter_complex", fc, *maps, "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out]

def poster_cmd(src: str, out: str, at: float = 0.3) -> list[str]:
    return [FFMPEG, "-y", "-v", "error", "-ss", f"{max(0.0, at):.3f}", "-i", src, "-frames:v", "1", "-vf", "scale=720:-2", "-q:v", "4", out]

def cover_at(edit: dict) -> float:
    """#366: the chosen cover frame (source seconds) mapped onto the rendered clip (after trim + speed); default 0.3 s."""
    c = edit.get("coverAt")
    if c is None: return 0.3
    return max(0.0, (float(c) - float(edit.get("trimStart") or 0)) / float(edit.get("speed") or 1))

JOB_SEC = int(os.environ.get("RENDER_JOB_SEC", "600"))        # one job, every ffmpeg call together (sweep: was only per call)
THREADS = os.environ.get("RENDER_THREADS", "2")                # per ffmpeg: one job never takes every core
_job = __import__("threading").local()

class FFmpegError(RuntimeError): pass
class RenderCancelled(Exception):
    """R187 G7: the author pressed Cancel; the running FFmpeg is stopped and the job ends as cancelled, never retried."""


def say(e: Exception) -> str:
    """What a person reads when their video couldn't be made. FFmpeg's own words, and a timeout's, name the server's files: they go to the log only."""
    if type(e) is RuntimeError: return str(e)[:200]      # our own sentence
    log.warning("a video couldn't be made: %s", str(e)[:400])
    return "This took too long. Try a shorter video." if isinstance(e, subprocess.TimeoutExpired) else "It couldn't be made. Please try again."


def progress_seconds(line: str) -> float | None:
    """R187 G7: one line of FFmpeg's `-progress` output → how far the output is, in seconds (out_time_us/out_time_ms are both microseconds)."""
    k, _, v = (line or "").strip().partition("=")
    if k in ("out_time_us", "out_time_ms") and v.strip().lstrip("-").isdigit(): return max(0.0, int(v) / 1_000_000)
    return None


def safe_cmd(cmd) -> list[str]:
    """CodeQL command-line injection: only an argument list (never a shell string), starting with our own ffmpeg/ffprobe, every part a plain string with no NUL."""
    if not isinstance(cmd, (list, tuple)) or not cmd or cmd[0] not in {b for b in (FFMPEG, FFPROBE) if b}: raise FFmpegError("not an ffmpeg command")
    if any(not isinstance(a, str) or "\x00" in a for a in cmd): raise FFmpegError("bad ffmpeg argument")
    exe = FFMPEG if cmd[0] == FFMPEG else FFPROBE        # a fixed program from our own lookup, never the caller's string
    return [exe, *[str(a) for a in cmd[1:]]]


def run(cmd: list[str]):
    import time
    cmd = safe_cmd(cmd)
    left = TIMEOUT_SEC
    if getattr(_job, "deadline", None): left = min(left, max(1.0, _job.deadline - time.monotonic()))
    if cmd and cmd[0] == FFMPEG and "-threads" not in cmd: cmd = [cmd[0], "-threads", THREADS, *cmd[1:]]
    from .db_held import slow; slow("FFmpeg")
    tell = getattr(_job, "progress", None)
    if not (tell and cmd and cmd[0] == FFMPEG):
        r = subprocess.run([FFMPEG if cmd[0] == FFMPEG else FFPROBE, *cmd[1:]], capture_output=True, text=True, timeout=left)
        if r.returncode != 0: raise FFmpegError((r.stderr or "ffmpeg failed").strip()[-400:])
        return
    # R187 G7: the same call, reporting how far it is (seconds of output) while it works; errors go to a file, so no pipe can fill up
    import tempfile, threading
    with tempfile.TemporaryFile("w+") as err:
        pr = subprocess.Popen([FFMPEG, "-progress", "pipe:1", "-nostats", *cmd[1:]], stdout=subprocess.PIPE, stderr=err, text=True,  # nosemgrep: dangerous-subprocess-use-tainted-env-args -- list args, no shell, no user text (titles via textfile)
                              start_new_session=True)      # its own process group: a kill reaches every child that holds the pipe
        late = threading.Event()
        def kill_all():
            import os, signal
            try: os.killpg(pr.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError): pass
        def stop(): late.set(); kill_all()
        clock = threading.Timer(left, stop); clock.daemon = True; clock.start()     # the wall-clock limit, even when FFmpeg goes quiet (bg vibeloop8)
        try:
            for line in pr.stdout:                     # ends when FFmpeg exits or is killed: the read never outlives the limit
                if (t := progress_seconds(line)) is not None:
                    try: tell(t)
                    except RenderCancelled: raise              # the author's Cancel: stop FFmpeg now (the except below kills the group)
                    except Exception: pass                     # a report that can't be saved never stops the render
            pr.wait()
        except BaseException:
            kill_all(); pr.wait(); raise
        finally: clock.cancel()
        if late.is_set(): raise subprocess.TimeoutExpired(cmd, left)  # nosemgrep: dangerous-subprocess-use-tainted-env-args -- the same list args, no shell, no user text
        if pr.returncode != 0:
            err.seek(0); raise FFmpegError((err.read() or "ffmpeg failed").strip()[-400:])

def shift_captions(edit: dict | None) -> list:
    from .caption_range import keep
    e = edit or {}; return keep(e.get("captions"), e.get("trimStart"), e.get("trimEnd"), e.get("speed"), shift=True)

# ---------- worker ----------
def _new_media(db: Session, owner: str, path: str, kind: str, mime: str, ext: str, src: M.MediaFile | None) -> tuple[M.MediaFile, str]:
    mid = secrets.token_hex(12); dest = os.path.join(media_dir(), f"{mid}.{ext}"); os.replace(path, dest)
    dur = None
    if kind == "video":
        from .routes_uploads import probe_duration
        dur = probe_duration(dest)
    mf = M.MediaFile(id=mid, owner_id=owner, mime=mime, size=os.path.getsize(dest), kind=kind, public=True, duration_sec=dur,
                     scan_status=(src.scan_status if src else "clean"), name=None)
    db.add(mf)
    if src:      # one's own avatar, a made voice or something of RAJI in the source: the new file says so too (avatar_use.py)
        from .avatar_use import pass_on
        pass_on(db, owner, mid, src.id)
    return mf, f"/media/{mid}.{ext}"

def process(db: Session, job_row: M.KV) -> str:
    import time
    _job.deadline = time.monotonic() + JOB_SEC
    try: return _process(db, job_row)
    finally: _job.deadline = None


def _remove(*files: str) -> None:
    for f in files:
        try: os.remove(f)
        except FileNotFoundError: pass


def _inputs_allowed(db: Session, job: dict, duet: dict | None, author_id: str) -> bool:
    """What comes out is public, so what goes in (the clip, and a duet's other video) must be allowed to be."""
    from .media_publish import may_publish
    for url in [job["src"]] + ([duet["other"]] if duet and duet.get("other") else []):
        mf = db.get(M.MediaFile, url.split("/")[-1].split(".")[0])
        if not mf or may_publish(db, mf, author_id): return False
    return True


def _edit_of(db: Session, p: M.Post) -> dict:
    """The parts of the post's edit that are rendered into the file, each only while its own switch allows it."""
    edit = {k: v for k, v in (p.edit or {}).items() if k in ("trimStart", "trimEnd", "speed", "captions")}
    from . import media_helpers
    if media_helpers.on(db, db.get(M.User, p.author_id)): edit |= {k: v for k, v in (p.edit or {}).items() if k in ("denoise", "loudness")}
    from .realtime import feature as _feature
    if _feature(db, db.get(M.User, p.author_id), "videoTools"): edit |= {k: v for k, v in (p.edit or {}).items() if k in ("bright", "contrast", "saturation", "rotate", "quality")}   # R171
    if _feature(db, db.get(M.User, p.author_id), "postVolume") and (p.edit or {}).get("volume", 100) != 100: edit["volume"] = p.edit["volume"]
    from . import clear_sound
    edit |= clear_sound.allowed(db, db.get(M.User, p.author_id), p.edit or {})
    return edit


def _render_edits(db: Session, p: M.Post, src_path: str, tmp_vid: str, edit: dict, tl, tl_report: dict, go) -> None:
    """A clip that isn't a duet: the edit, then the effects, in this order."""
    go(build_cmd(src_path, tmp_vid, edit, has_audio(src_path)))
    from . import green_screen   # features.greenScreen, OFF: the background swap runs on the edited clip
    green_screen.apply(db, p, tmp_vid, go, path_of, release)
    from . import slow_magic     # features.slowMagic, OFF: one part of the clip in slow motion
    slow_magic.apply(db, p, tmp_vid, go)
    from . import loop_magic     # features.loopMagic, OFF: a seamless loop, last of the effects
    loop_magic.apply(db, p, tmp_vid, go)
    from . import timeline_render   # R49: music/SFX mix with ducking + caption burn-in (features.videoTimeline, OFF)
    if tl is not None: timeline_render.apply(db, p, tmp_vid, has_audio(src_path), go, path_of, FFMPEG, media_dir(), tl, report=tl_report)


def _gone_meanwhile(q: M.Post | None, srcs: list, job: dict, tl) -> bool:
    """While ffmpeg worked: the post or a source went away or was blocked (size 0: its account was erased), or the post now shows another video."""
    return (not q or q.hidden or any(x is None or x.scan_status == "blocked" or not x.size for x in srcs) or job["src"] not in (q.media_url, (q.edit or {}).get("source"))
            or (tl is not None and q.media_url != job["was"]))


def _too_long(db: Session, p: M.Post, vid_mf: M.MediaFile, vid_url: str):
    """vlq #378: the measured output must respect the admin limit for its format (Short vs Full), not just the client's trim.
    Too long: the new file is removed and the limit returned; otherwise None."""
    from .user_app import setting as _ua
    _fmt = (p.canvas or {}).get("videoFormat"); _au = db.get(M.User, p.author_id)
    _lim = _ua(db, "limits.shortVideoMaxSec" if _fmt == "short" else "limits.postVideoMaxSec", _au)
    if vid_mf.duration_sec and vid_mf.duration_sec > _lim + 1:
        db.delete(vid_mf); db.flush()
        try: os.remove(path_of(vid_url) or "")
        except Exception: pass
        return _lim
    return None


def _timeline_kept(db: Session, p: M.Post, q: M.Post, job: dict, edit: dict, tl: dict, tl_report: dict, vid_url: str) -> dict:
    """A timeline render: captions move with the cuts (edit["captions"] is updated), and what the post keeps about this render."""
    from . import timeline_render
    new = timeline_render.cuts_of(tl); was = (q.edit or {}).get("tl") or {}; same = was.get("out") == job["was"]
    edit["captions"], gone = timeline_render.move_captions(edit["captions"] or [], was.get("cuts") or [] if same else [], new, timeline_render.cuts_of(tl, hard=True), was.get("dropped") if same else [])
    cj = db.get(M.KV, ("captions", p.id))
    if cj and (cj.value or {}).get("src") == job["was"]: cj.value = {**cj.value, "kept": True}   # they moved with the video
    return {"tl": {"version": tl.get("version"), "out": vid_url, "cuts": new, "dropped": gone, "captionsNotBurned": int(tl_report.get("captionsNotBurned") or 0)}}


def _after_done(db: Session, p: M.Post, vid_url: str, poster_url: str) -> None:
    """After the commit: the files go to the bucket (s3 mode), and the adaptive ladder is queued (features.hlsRenditions)."""
    from . import storage
    for url_, mime in ((vid_url, "video/mp4"), (poster_url, "image/jpeg")):
        name = url_.split("/")[-1]; storage.commit(os.path.join(media_dir(), name), name, mime)
    try:
        from . import hls
        hls.queue_after_render(db, db.get(M.User, p.author_id), vid_url)
    except Exception as e: log.warning("hls queue failed for %s: %s", p.id, e)


def _reporter(pid: str, total: float, every: float = 1.0):
    """R187 G7: saves the render's progress (0..0.99, rising only) on its job row, at most once a second and in its own short
    session, so nothing is held while FFmpeg works. Several FFmpeg passes count against the same length: a later pass never goes back."""
    import time
    seen = {"at": 0.0, "p": 0.0}
    def tell(sec: float):
        if time.monotonic() - seen["at"] < every: return            # at most once a second: the cancel check and the progress write
        seen["at"] = time.monotonic()
        p = min(0.99, round(sec / total, 2)) if total > 0 else 0.0
        s = SessionLocal()
        try:
            r = s.get(M.KV, (NS, pid)); v = (r.value or {}) if r else {}
            if v.get("cancel"): raise RenderCancelled()              # R187 G7: POST …/timeline/render/cancel while it runs
            if v.get("status") == "running" and p > seen["p"]: seen["p"] = p; r.value = {**v, "progress": p}; s.commit()
        finally: s.close()
    return tell


def _process(db: Session, job_row: M.KV) -> str:
    """Render one job. Returns the final status."""
    from . import voice_effects
    job = dict(job_row.value); p = db.get(M.Post, job["postId"])
    def now() -> M.Post | None:
        """The post as it is by now, held until the commit: its author may have changed it while ffmpeg was working."""
        db.flush(); return db.get(M.Post, job["postId"], populate_existing=True, with_for_update=True)
    def finish(status: str, error: str | None = None, **extra):
        job.update(status=status, error=error, at=M.now_ms(), **extra); job_row.value = job
        if status != "dropped" and (q := now()): q.edit = {**(q.edit or {}), "render": status}
        if p and status in ("failed", "skipped") and voice_effects.waiting(p): voice_effects.tell(db, p)      # it stays with its author
        db.commit(); return status
    if not p or p.hidden: return finish("dropped", "Post removed")
    if not FFMPEG: return finish("skipped", "ffmpeg isn't installed on this server — edits apply at playback")
    duet = job.get("duet")
    if not _inputs_allowed(db, job, duet, p.author_id): return finish("failed", "This video can't be used. Upload it again")
    db.commit(); src_path = path_of(job["src"])      # with S3 the file is fetched first
    if not src_path: return finish("failed", "Source video file is missing")
    src_mf = db.get(M.MediaFile, job["src"].split("/")[-1].split(".")[0])
    tmp_vid = os.path.join(media_dir(), f"render-{secrets.token_hex(6)}.mp4"); tmp_jpg = tmp_vid[:-4] + ".jpg"
    edit = _edit_of(db, p)
    held, wish = voice_effects.waiting(p), (p.edit or {}).get("goLive")
    if held:
        if not voice_effects.on(db, db.get(M.User, p.author_id)): return finish("failed", "Voice effects are switched off")
        edit["voice"] = p.edit["voice"]
    other_path = None; tl = job.get("timeline"); tl_report: dict = {}   # only an edit its author asked to have rendered; a new Drop has none yet
    pid = p.id
    def again():      # the post as it is now: somebody may have changed or deleted it while ffmpeg worked
        nonlocal p
        p = db.get(M.Post, pid, populate_existing=True)
    def go(cmd): db.commit(); return run(cmd)      # nothing is held while ffmpeg works: the database ends a transaction that idles for a minute
    from .routes_uploads import probe_duration
    total = float(probe_duration(src_path) or 0)
    _job.progress = _reporter(pid, total) if total > 0 else None     # R187 G7: how far the render is, for the app's bar
    try:
        if duet:
            db.commit(); other_path = path_of(duet.get("other") or "")
            if not other_path: raise RuntimeError("The original video of this duet is missing")
            if duet.get("layout") == "stitch": go(build_stitch_cmd(other_path, src_path, tmp_vid, int(duet.get("secs") or 5), has_audio(other_path), has_audio(src_path)))
            else:
                late = 0
                if duet.get("score"):      # features.duetPlus (OFF): how well the two move together, and the start put right when the author asked for it
                    from .duet_sync import of
                    sync = of(other_path, src_path)
                    if sync:
                        late = sync["late"] if duet.get("fix") and abs(sync["late"]) >= 100 else 0; again()
                        if p is None: raise RuntimeError("The post was deleted")
                        p.edit = {**(p.edit or {}), "duetSync": {"score": sync["fixed"] if late else sync["score"], "late": 0 if late else sync["late"]}}; db.commit()
                go(build_duet_cmd(other_path, src_path, tmp_vid, duet.get("layout", "side"), has_audio(other_path), has_audio(src_path), late))
        else: _render_edits(db, p, src_path, tmp_vid, edit, tl, tl_report, go)
        go(poster_cmd(tmp_vid, tmp_jpg, 0.3 if duet else cover_at(p.edit or {})))
    except RenderCancelled:
        _remove(tmp_vid, tmp_jpg); db.rollback(); again()
        return finish("cancelled", "Stopped. The video people see is unchanged.")
    except Exception as e:
        _remove(tmp_vid, tmp_jpg)
        job["attempts"] = int(job.get("attempts", 0)) + 1
        log.warning("render failed for %s (attempt %s): %s", pid, job["attempts"], e); db.rollback(); again()
        return finish("failed" if job["attempts"] >= MAX_ATTEMPTS else "queued", say(e))
    finally:
        _job.progress = None
        release(src_path)   # s3 mode: drop the temp copy of the source
        if other_path: release(other_path)
    p = q = now()
    srcs = [db.get(M.MediaFile, x.split("/")[-1].split(".")[0], populate_existing=True) for x in [job["src"]] + ([duet["other"]] if duet and duet.get("other") else [])]
    if _gone_meanwhile(q, srcs, job, tl):
        _remove(tmp_vid, tmp_jpg)
        return finish("dropped", "The video was removed or replaced meanwhile")
    src_mf, wish = srcs[0], (p.edit or {}).get("goLive")
    edit["captions"] = (q.edit or {}).get("captions")      # saved meanwhile too; the trim and speed are the ones the file was made with
    vid_mf, vid_url = _new_media(db, p.author_id, tmp_vid, "video", "video/mp4", "mp4", src_mf)
    from .avatar_use import pass_on; pass_on(db, p.author_id, vid_mf.id, *(x.id for x in srcs if x))      # also the other half of a duet
    if (_lim := _too_long(db, p, vid_mf, vid_url)) is not None:
        return finish("failed", f"Rendered video is {round(vid_mf.duration_sec)} s — longer than the {_lim} s allowed")
    _, poster_url = _new_media(db, p.author_id, tmp_jpg, "image", "image/jpeg", "jpg", src_mf)
    from . import ad_seen; approved = ad_seen.of_post(db, p.id)      # an approved ad with this post: a prepared video isn't a change by its author
    kept = _timeline_kept(db, p, q, job, edit, tl, tl_report, vid_url) if tl is not None else {}
    p.media_url, p.media_kind = vid_url, "video"
    media = list(p.media or [{"url": job["src"], "kind": "video"}])
    if media: media[0] = {**media[0], "url": vid_url, "kind": "video", "poster": poster_url}
    p.media = media
    # The edit is now baked into the file: playback must not trim or speed it up again; captions keep their (shifted) timings.
    p.edit = {"trimStart": 0, "trimEnd": 0, "speed": 1, "captions": shift_captions(edit if not duet else {"captions": edit.get("captions")}), "rendered": True, "source": job["src"], "poster": poster_url,
              **{k: v for k, v in (p.edit or {}).items() if k.startswith("duet") or k in ("recipe", "next", "greenScreen", "slowMagic", "loopMagic", "fxBase")}, **kept}
    for c in approved: ad_seen.keep(db, c)
    if held: voice_effects.release(p, wish)
    status = finish("done", None, out=vid_url, poster=poster_url, durationSec=vid_mf.duration_sec)
    _after_done(db, p, vid_url, poster_url)
    return status

def take_job(db: Session) -> M.KV | None:
    q = select(M.KV).where(M.KV.ns == NS, M.KV.value["status"].as_string() == "queued").order_by(M.KV.key).limit(1).with_for_update(skip_locked=True)
    row = db.scalars(q).first()
    if row: row.value = {**row.value, "status": "running", "at": M.now_ms()}; db.commit()      # one whose worker dies: requeue_stale
    return row

def run_pending(limit: int = 5) -> int:
    """Process up to `limit` queued jobs. Each job runs in its own transaction."""
    n = 0
    for _ in range(limit):
        db = SessionLocal()
        try:
            from .ai_stop import stopped
            if stopped(db): db.rollback(); break     # waiting jobs keep their place
            row = take_job(db)
            if not row: db.rollback(); break
            process(db, row); n += 1
        except Exception:
            log.exception("render worker error"); db.rollback()
        finally: db.close()
    return n

def requeue_stale(db: Session, older_ms: int = 15 * 60_000) -> int:
    """Jobs stuck in "running" (worker died mid-render) go back to the queue."""
    n = 0
    for row in db.scalars(select(M.KV).where(M.KV.ns.in_((NS, "captions")), M.KV.value["status"].as_string() == "running")):
        if M.now_ms() - int(row.value.get("at", 0)) > older_ms: row.value = {**row.value, "status": "queued"}; n += 1
    db.commit(); return n

def render_loop(stop: threading.Event, every_sec: float = 3.0):
    ticks = 0
    while not stop.wait(every_sec):
        try:
            run_pending()
            from . import captions; captions.run_pending()  # #98 auto captions share the render worker
            from . import wm_copy; wm_copy.run_pending()  # watermarked copies for free downloads
            from . import video_ops; video_ops.run_pending()  # R49 automatic edit suggestions share it too
            from . import dubbing; dubbing.run_pending()  # R49/R125 dubbing (one at a time; OFF unless autoDub)
            from . import share_page; share_page.run_posters()  # a picture for a shared video that has none (publicSite.sharePage)
            ticks += 1
            if ticks % 10 == 0: from .ai_stop import resume_all; resume_all()
            if ticks % 1000 == 0: wm_copy.sweep(); from . import layer_export; layer_export.sweep()
            if ticks % 100 == 0:
                db = SessionLocal()
                try: requeue_stale(db); share_page.sweep(db)
                finally: db.close()
        except Exception: log.exception("render loop failed")
