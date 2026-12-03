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
AUDIO = {"aac": ("aac", "audio/aac", "m4a"), "wav": ("pcm_s16le", "audio/wav", "wav"), "ogg": ("vorbis", "audio/ogg", "ogg"), "mp3": ("libmp3lame", "audio/mpeg", "mp3")}
TIMEOUT = int(os.environ.get("STUDIO_TIMEOUT_SEC", "1800"))


def binary() -> str | None:
    p = os.environ.get("STUDIO_FFMPEG") or ""
    return p if p and os.path.isfile(p) and os.access(p, os.X_OK) else None


@functools.lru_cache(maxsize=4)
def encoders(path: str) -> frozenset:
    out = subprocess.run([path, "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=20).stdout
    return frozenset(m.group(1) for m in re.finditer(r"^\s*[VAS][.A-Z]{5}\s+(\S+)", out, re.M))


def can_make(fmt: str | None, kind: str) -> bool:
    b = binary()
    if not b: return True      # no engine yet: the job waits (stub); the format list is checked again when an engine exists
    enc = encoders(b)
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
    if job["type"] not in ("export", "cut_video") or w.get("mark", "none") == "none": return None
    from PIL import Image
    from .db import SessionLocal
    from .wm_copy import label_png
    with SessionLocal() as db: handle = db.get(M.User, job["owner"]).handle
    wd, ht = _size(b, src); q = HEIGHT.get((job.get("params") or {}).get("quality") or "720p", 720)
    png, pam = os.path.join(tmp, "mark.png"), os.path.join(tmp, "mark.pam")
    label_png(f"{handle} · VibeLoop"[:60], max(60, int(wd * min(1, q / min(wd, ht)) * max(0.25, w["size"]))), max(0.2, w["opacity"]), png)
    with Image.open(png) as i, open(pam, "wb") as f:
        i = i.convert("RGBA"); f.write(f"P7\nWIDTH {i.width}\nHEIGHT {i.height}\nDEPTH 4\nMAXVAL 255\nTUPLTYPE RGB_ALPHA\nENDHDR\n".encode() + i.tobytes())
    return pam


def _cmd(b: str, src: str, out: str, job: dict, mark: str | None = None) -> list[str]:
    p, t = job.get("params") or {}, job["type"]
    cmd = [b, "-hide_banner", "-nostdin", "-y"]
    drop = t in ("cut_video", "cut_audio") and p.get("cut") == "remove"; s, e = float(p.get("start") or 0), float(p.get("end") or 0)
    if t in ("cut_video", "cut_audio") and not drop: cmd += ["-ss", str(float(p["start"])), "-to", str(float(p["end"]))]
    # an upload is never trusted to name its own type: only real media containers, only this one file (a playlist could point at other files or the network)
    cmd += [*ONLY, "-i", src, *(["-i", mark] if mark else []), "-map_metadata", "-1"]      # nothing of the source's metadata (place, device) is carried over
    if t in ("export", "cut_video", "import"):
        v, a, _ = VIDEO.get(p.get("format") or "mp4", VIDEO["mp4"])
        h = HEIGHT.get(p.get("quality") or "720p", 720)
        # the short side decides, so an upright 1080p video is 1080 wide; without the part that is cut out, what follows moves up by its own length
        vf = (f"select='not(between(t,{s},{e}))',setpts='PTS-gte(T,{e})*{e - s}/TB'," if drop else "") + f"scale='if(gte(iw,ih),-2,trunc(min({h},iw)/2)*2)':'if(gte(iw,ih),trunc(min({h},ih)/2)*2,-2)'"
        if mark:
            from .wm_copy import AT
            cmd += ["-filter_complex", f"[0:v:0]{vf}[v];[v][1:v]overlay={AT[job['watermark'].get('position') or 'bottom_right']}[o]", "-map", "[o]", "-map", "0:a:0?"]
        else: cmd += ["-vf", vf]
        cmd += ["-c:v", v, "-q:v", "3", "-c:a", a]
        if p.get("fps"): cmd += ["-r", str(int(p["fps"]))]
    else:
        enc = AUDIO.get(p.get("format") or "aac", AUDIO["aac"])[0]
        cmd += ["-vn", "-c:a", enc] + (["-b:a", f"{int(p['bitrate'])}k"] if p.get("bitrate") and enc not in ("pcm_s16le",) else []) + (["-strict", "-2", "-ac", "2"] if enc == "vorbis" else [])      # this encoder makes stereo only
    if drop: cmd += ["-af", f"aselect='not(between(t,{s},{e}))',asetpts='PTS-gte(T,{e})*{e - s}/TB'"]
    return cmd + [out]


def run(job: dict) -> dict:
    """studio_jobs engine contract: (job) -> {"out": "/media/..", "size": n}, or raises."""
    from .render import path_of, release, media_dir
    from .db import SessionLocal
    b = binary()
    if not b: from .studio_jobs import EngineWaiting; raise EngineWaiting()
    if job["type"] == "tts": from .studio_jobs import EngineWaiting; raise EngineWaiting()      # text to audio needs a TTS model (Indic Parler: gated)
    src = path_of(job["src"])
    if not src: raise FileNotFoundError("source")
    p = job.get("params") or {}
    video = job["type"] in ("export", "cut_video", "import")
    fmt = p.get("format") or ("mp4" if video else "aac")
    ext, mime = (fmt, VIDEO[fmt][2]) if video else (AUDIO[fmt][2], AUDIO[fmt][1])
    mid = secrets.token_hex(12)
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, f"{mid}.{ext}")
        try: subprocess.run(_cmd(b, src, out, job, _mark(b, src, job, tmp)), capture_output=True, timeout=TIMEOUT, check=True)
        finally: release(src)
        final = os.path.join(media_dir(), f"{mid}.{ext}"); shutil.move(out, final)
    size = os.path.getsize(final)
    from .routes_uploads import probe_duration
    with SessionLocal() as db:
        u = db.get(M.User, job["owner"])
        mf = M.MediaFile(id=mid, owner_id=job["owner"], mime=mime, size=size, kind="video" if video else "audio", name=None, duration_sec=probe_duration(final)); db.add(mf)
        from .routes_trust import on_new_media
        on_new_media(db, mf, final, u); db.commit()
    from . import storage
    storage.commit(final, f"{mid}.{ext}", mime)
    return {"out": f"/media/{mid}.{ext}", "size": size}


def install():
    """Called at start: the engine is switched in only when the binary exists (the feature switch is asked by the queue per job)."""
    from . import studio_jobs as SJ
    if binary(): SJ.ENGINE.update({"fn": run, "name": "ffmpeg"})
