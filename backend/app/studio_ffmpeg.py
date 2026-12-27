"""R132/R133/R142: the Studio queue's FFmpeg engine (studio_jobs.ENGINE). Used only when STUDIO_FFMPEG points at an FFmpeg binary (the owner's
LGPL self-build lives outside the repo; never committed) (the queue itself is behind features.studioJobs, OFF); otherwise the stub stays and jobs wait.
What it can make comes from the binary itself (`ffmpeg -encoders`): with the LGPL build that is MPEG-4 video + AAC (mp4/mov), AAC, WAV, Opus/
Vorbis audio; no H.264 or MP3 on a Linux server without a separate owner decision. A format the binary can't make is refused when the job is
asked for, never failed later. Every run has a time limit, works on a private temp copy, and the result is a new private file of the owner,
scanned like any upload."""
import os, re, secrets, shutil, subprocess, tempfile, functools
from . import models as M

HEIGHT = {"480p": 480, "720p": 720, "1080p": 1080, "2k": 1440, "4k": 2160}
VIDEO = {"mp4": ("mpeg4", "aac", "video/mp4"), "mov": ("mpeg4", "aac", "video/quicktime")}
AUDIO = {"aac": ("aac", "audio/mp4", "m4a"), "wav": ("pcm_s16le", "audio/wav", "wav"), "ogg": ("vorbis", "audio/ogg", "ogg"), "mp3": ("libmp3lame", "audio/mpeg", "mp3")}
TIMEOUT = int(os.environ.get("STUDIO_TIMEOUT_SEC", "1800"))


SET: dict = {"path": None}      # the path staff set on the admin Studio page (studio_engine.py; KV studio_engine/path); None: the server's STUDIO_FFMPEG
DEFAULT_PATH = "/usr/bin/ffmpeg"      # what production's compose points at


def binary() -> str | None:
    """The engine in use: the path staff set, else the server's STUDIO_FFMPEG; only when the file is there and may run."""
    for p in (SET.get("path") or "", os.environ.get("STUDIO_FFMPEG") or ""):
        if p and os.path.isfile(p) and os.access(p, os.X_OK): return p
    return None


def answers(path: str | None) -> tuple[bool, str]:
    """Does the engine truly answer? (True, its first version line) or (False, why not)."""
    if not path: return False, "no engine path"
    if not os.path.isfile(path): return False, "there is no file at that path"
    if not os.access(path, os.X_OK): return False, "the file may not be run"
    try: r = subprocess.run([path, "-hide_banner", "-version"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired) as e: return False, f"it did not answer: {type(e).__name__}"
    line = (r.stdout or r.stderr or "").strip().splitlines()[:1]
    return (True, line[0][:120]) if r.returncode == 0 and line and "ffmpeg" in line[0].lower() else (False, "it answered, but not as FFmpeg")


def sync(db) -> None:
    """Called by the queue each tick (any worker): takes the path staff set, so every server uses the same engine."""
    r = db.get(M.KV, ("studio_engine", "path")); p = (r.value or {}).get("path") if r else None
    if p != SET.get("path"): SET["path"] = p; install(again=True)


@functools.lru_cache(maxsize=4)
def encoders(path: str) -> frozenset:
    out = subprocess.run([path, "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=20).stdout
    return frozenset(m.group(1) for m in re.finditer(r"^\s*[VAS][.A-Z]{5}\s+(\S+)", out, re.M))


def can_make(fmt: str | None, kind: str) -> bool:
    b = binary()
    if not b: return True      # no engine yet: the job waits (stub); the format list is checked again when an engine exists
    enc = encoders(b)
    if kind == "photo": return "ppm" in enc
    if kind == "video": return fmt in VIDEO and VIDEO[fmt][0] in enc and VIDEO[fmt][1] in enc
    return fmt in AUDIO and AUDIO[fmt][0] in enc


ONLY = ["-protocol_whitelist", "file", "-format_whitelist", "mov,matroska,webm,mp3,aac,wav,ogg,flac"]


def _size(b: str, src: str) -> tuple[int, int]:
    """Width and height as it is shown (a phone's upright video is stored lying down)."""
    import json
    s = json.loads(subprocess.run([os.path.join(os.path.dirname(b), "ffprobe"), "-v", "error", *ONLY, "-select_streams", "v:0", "-show_entries", "stream=width,height:stream_side_data=rotation", "-of", "json", src],
                                  capture_output=True, text=True, timeout=60, check=True).stdout)["streams"][0]
    w, h = int(s["width"]), int(s["height"])
    return (h, w) if any(abs(int(float(d.get("rotation") or 0))) % 180 == 90 for d in s.get("side_data_list") or []) else (w, h)


def _mark(b: str, src: str, job: dict, tmp: str) -> str | None:
    """The watermark the person was told about, as a picture the engine reads (it has no PNG); None: this file carries none."""
    w = job.get("watermark") or {}
    if job["type"] not in ("export", "cut_video", "colour", "shrink", "gif", "project") or w.get("mark", "none") == "none": return None
    from PIL import Image
    from . import image_limits  # noqa: F401
    from .db import SessionLocal
    from .watermark import draw, look_of, share
    with SessionLocal() as db: look = look_of(db, db.get(M.User, job["owner"]), at=job.get("at"))
    if look is None: return None      # switched off since the person asked
    wd, ht = _size(b, src); q = HEIGHT.get((job.get("params") or {}).get("quality") or "720p", 720)
    png, pam = os.path.join(tmp, "mark.png"), os.path.join(tmp, "mark.pam")
    draw({**look, "opacity": w["opacity"]}, max(60, int(wd * min(1, q / min(wd, ht)) * share({**look, "size": w["size"]}))), png)
    with Image.open(png) as i, open(pam, "wb") as f:
        i = i.convert("RGBA"); f.write(f"P7\nWIDTH {i.width}\nHEIGHT {i.height}\nDEPTH 4\nMAXVAL 255\nTUPLTYPE RGB_ALPHA\nENDHDR\n".encode() + i.tobytes())
    return pam


def _silence(b: str, src: str) -> list[tuple[float, float]]:
    """The silent parts, a little of the quiet left on both sides; said plainly when there is nothing to cut or nothing would stay."""
    from .routes_uploads import probe_duration
    from .studio_jobs import CantMake
    r = subprocess.run([b, "-hide_banner", "-nostdin", *ONLY, "-i", src, "-vn", "-af", "silencedetect=noise=-35dB:d=0.7", "-f", "null", "-"], capture_output=True, text=True, errors="replace", timeout=TIMEOUT)
    if "does not contain any stream" in r.stderr: raise CantMake("This video has no sound, so no silence could be cut.")
    r.check_returncode()
    dur = probe_duration(src) or MAX_END
    a = [max(0.0, float(x)) for x in re.findall(r"silence_start: (-?[\d.]+)", r.stderr)]; z = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    parts = list(zip(a, z + [dur] * (len(a) - len(z))))
    if not parts: raise CantMake("No silent parts were found.")
    if parts[0][0] < 0.1 and parts[0][1] >= dur - 0.1: raise CantMake("All of it is silent, so nothing would be left.")
    return sorted(sorted(((s + 0.15 if s > 0 else 0.0, e - 0.15) for s, e in parts), key=lambda p: p[0] - p[1])[:1000])      # the longest 1000: one command can't hold more


MAX_END = 10 ** 6


def _photo(b: str, src: str, out: str, job: dict, tmp: str):
    """One moment as a picture. The engine has no PNG, so it hands over the plain picture."""
    from PIL import Image
    from . import image_limits  # noqa: F401
    from .studio_jobs import CantMake
    p = job["params"]; raw = os.path.join(tmp, "f.ppm")
    subprocess.run([b, "-hide_banner", "-nostdin", "-y", "-ss", str(float(p["start"])), *ONLY, "-i", src, "-map", "0:v:0", "-frames:v", "1", "-c:v", "ppm", "-f", "image2", "-update", "1", raw], capture_output=True, timeout=TIMEOUT, check=True)
    if not os.path.exists(raw): raise CantMake("There is no picture at that moment.")
    with Image.open(raw) as i: i.convert("RGB").save(out, **({"quality": 92} if out.endswith("jpg") else {}))


def _sum(x: list[str]) -> str:
    """Added up in halves: the engine refuses a formula of hundreds of terms in one row."""
    return x[0] if len(x) == 1 else f"({_sum(x[:len(x) // 2])}+{_sum(x[len(x) // 2:])})"


def _small(src: str, h: int) -> list[str]:
    """For "make it smaller": a picture rate that fits the height, and never more than a quarter of what the file uses now."""
    from .routes_uploads import probe_duration
    most = 450 if h <= 480 else 900; sec = probe_duration(src); now = os.path.getsize(src) * 8 / 1000 / sec if sec and os.path.isfile(src) else 0
    k = max(80, min(most, int(now / 4))) if now else most; return ["-b:v", f"{k}k", "-maxrate", f"{k * 2}k", "-bufsize", f"{k * 3}k"]

def _cmd(b: str, src: str, out: str, job: dict, mark: str | None = None, drops: list[tuple[float, float]] | None = None, cube: str | None = None) -> list[str]:
    p, t = job.get("params") or {}, job["type"]
    cmd = [b, "-hide_banner", "-nostdin", "-y"]
    cut = t in ("cut_video", "cut_audio", "gif")
    if cut and p.get("cut") == "remove": drops = [(float(p["start"]), float(p["end"]))]
    gone, up = (_sum([f"between(t,{s:.3f},{e:.3f})" for s, e in drops]), _sum([f"gte(T,{e:.3f})*{e - s:.3f}" for s, e in drops])) if drops else ("", "")
    if cut and not drops: cmd += ["-ss", str(float(p["start"])), "-to", str(float(p["end"]))]
    # an upload is never trusted to name its own type: only real media containers, only this one file (a playlist could point at other files or the network)
    cmd += [*ONLY, "-i", src, *(["-i", mark] if mark else []), "-map_metadata", "-1"]      # nothing of the source's metadata (place, device) is carried over
    if t == "gif":      # its own small set of colours, so it stays clean; ten pictures a second, 480 wide at most
        from .wm_copy import AT
        vf = "[0:v:0]fps=10,scale='min(480,iw)':-2:flags=lanczos" + (f"[v];[v][1:v]overlay={AT[job['watermark'].get('position') or 'bottom_right']}" if mark else "") + ",split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4[o]"
        return cmd + ["-filter_complex", vf, "-map", "[o]", "-an", "-loop", "0", out]
    if t in ("export", "cut_video", "import", "colour", "shrink"):
        v, a, _ = VIDEO.get(p.get("format") or "mp4", VIDEO["mp4"])
        h = HEIGHT.get(p.get("quality") or "720p", 720)
        # the short side decides, so an upright 1080p video is 1080 wide; without the part that is cut out, what follows moves up by its own length
        vf = (f"select='not({gone})',setpts='PTS-({up})/TB'," if drops else "") + f"scale='if(gte(iw,ih),-2,trunc(min({h},iw)/2)*2)':'if(gte(iw,ih),trunc(min({h},ih)/2)*2,-2)'"
        if t == "colour":
            from .studio_more import colour_vf
            if col := colour_vf(p, cube): vf += "," + col
        if mark:
            from .wm_copy import AT
            cmd += ["-filter_complex", f"[0:v:0]{vf}[v];[v][1:v]overlay={AT[job['watermark'].get('position') or 'bottom_right']}[o]", "-map", "[o]", "-map", "0:a:0?"]
        else: cmd += ["-vf", vf]
        cmd += ["-c:v", v, *(_small(src, h) if t == "shrink" else ["-q:v", "3"]), "-c:a", a] + (["-b:a", "64k"] if t == "shrink" else [])
        if p.get("fps"): cmd += ["-r", str(int(p["fps"]))]
    else:
        enc = AUDIO.get(p.get("format") or "aac", AUDIO["aac"])[0]
        cmd += ["-vn", "-c:a", enc] + (["-b:a", f"{int(p['bitrate'])}k"] if p.get("bitrate") and enc not in ("pcm_s16le",) else []) + (["-strict", "-2", "-ac", "2"] if enc == "vorbis" else [])      # this encoder makes stereo only
    if drops: cmd += ["-af", f"aselect='not({gone})',asetpts='PTS-({up})/TB',aresample=async=1000"]      # sound and picture stay together over many cuts
    return cmd + [out]


def run(job: dict) -> dict:
    """studio_jobs engine contract: (job) -> {"out": "/media/..", "size": n}, or raises."""
    from .render import path_of, release, media_dir
    b = binary()
    if not b: from .studio_jobs import EngineWaiting; raise EngineWaiting()
    p = job.get("params") or {}
    if job["type"] in ("photo_change", "photos_pdf"): return _photo_job(job, p)
    src = path_of(job["src"])
    if not src: raise FileNotFoundError("source")
    video = job["type"] in ("export", "cut_video", "import", "colour", "shrink"); moving = job["type"] == "gif"
    photo = job["type"] == "photos"; fmt = "gif" if moving else p.get("format") or ("mp4" if video else "aac")
    ext, mime = ("gif", "image/gif") if moving else (fmt, "image/png" if fmt == "png" else "image/jpeg") if photo else (fmt, VIDEO[fmt][2]) if video else (AUDIO[fmt][2], AUDIO[fmt][1])
    mid = secrets.token_hex(12)
    from .studio_more import look_file
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, f"{mid}.{ext}")
        try:
            if photo: _photo(b, src, out, job, tmp)
            else: subprocess.run(_cmd(b, src, out, job, _mark(b, src, job, tmp), _silence(b, src) if p.get("cut") == "silence" else None, look_file(job["owner"], p.get("look"), tmp) if job["type"] == "colour" else None), capture_output=True, timeout=TIMEOUT, check=True)
        finally: release(src)
        final = os.path.join(media_dir(), f"{mid}.{ext}"); shutil.move(out, final)
    return _keep(job, final, mid, ext, mime, "image" if photo or moving else "video" if video else "audio", _said(job["src"]))


def _photo_job(job: dict, p: dict) -> dict:
    """Photos as another type, smaller, or as one PDF: no video engine is needed for these."""
    from .render import path_of, release, media_dir
    from .studio_more import change_photo, photos_pdf
    pdf = job["type"] == "photos_pdf"; ext = "pdf" if pdf else p["format"]; got = []; mid = secrets.token_hex(12)
    try:
        for x in (p.get("srcs") or []) if pdf else [job["src"]]:
            src = path_of(x)
            if not src: from .studio_jobs import CantMake; raise CantMake("One of the photos is gone.")
            got.append(src)
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, f"{mid}.{ext}"); photos_pdf(got, out) if pdf else change_photo(got[0], out, ext, p.get("size") or "big")
            final = os.path.join(media_dir(), f"{mid}.{ext}"); shutil.move(out, final)
    finally:
        for x in got: release(x)
    return _keep(job, final, mid, ext, "application/pdf" if pdf else {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}[ext], "file" if pdf else "image", _said(*((p.get("srcs") or []) if pdf else [job["src"]])))


def _said(*urls: str) -> set[str]:
    """What a file is made from it goes on saying: a cut of a film with one's own avatar or a made voice carries the same mark (avatar_use.py)."""
    from .avatar_use import marks, mid_of
    from .db import SessionLocal
    with SessionLocal() as db: return marks(db, [mid_of(x) for x in urls if x])


def _keep(job: dict, final: str, mid: str, ext: str, mime: str, kind: str, what=()) -> dict:
    """The new file becomes the person's own media, checked like every upload. what: it has their own avatar or a made voice in it."""
    from .db import SessionLocal
    size = os.path.getsize(final)
    from .routes_uploads import probe_duration
    with SessionLocal() as db:
        u = db.get(M.User, job["owner"])
        mf = M.MediaFile(id=mid, owner_id=job["owner"], mime=mime, size=size, kind=kind, name=None, duration_sec=None if kind in ("image", "file") else probe_duration(final)); db.add(mf)
        from .routes_trust import on_new_media
        on_new_media(db, mf, final, u)
        if what: from .avatar_use import mark; mark(db, job["owner"], mid, *what)
        db.commit()
    from . import storage
    storage.commit(final, f"{mid}.{ext}", mime)
    return {"out": f"/media/{mid}.{ext}", "size": size}


def install(again: bool = False):
    """Called at start: the engine is switched in only when the binary exists (the feature switch is asked by the queue per job).
    again: the path changed while running (staff set it): switched in or back to the stub, and the encoder list is read afresh."""
    from . import studio_jobs as SJ
    if binary(): SJ.ENGINE.update({"fn": run, "name": "ffmpeg"})
    elif again: SJ.ENGINE.update({"fn": SJ._stub, "name": "stub"})
    if again: encoders.cache_clear()
