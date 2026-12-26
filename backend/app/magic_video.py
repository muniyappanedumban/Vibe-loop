"""Magic Edit on videos (magic_edit.py), worked by the Studio queue with the server's own FFmpeg: a mark that stays in one place is filled from its
surroundings in every frame, or the video is fitted into another shape. The original is never changed; the result is a new private file of the person."""
import json, os, secrets, shutil, subprocess, tempfile
from . import models as M, render

OUT = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
IN = ["-protocol_whitelist", "file", "-format_whitelist", "mov,matroska,webm"]
LIMIT = 900


def probe(src: str) -> tuple[int, int, str]:
    s = json.loads(subprocess.run([render.FFPROBE, "-v", "error", *IN, "-select_streams", "v:0", "-show_entries", "stream=width,height,avg_frame_rate:stream_side_data=rotation", "-of", "json", src],
                                  capture_output=True, text=True, timeout=60, check=True).stdout)["streams"][0]
    w, h = int(s["width"]), int(s["height"])
    if any(abs(int(float(d.get("rotation") or 0))) % 180 == 90 for d in s.get("side_data_list") or []): w, h = h, w
    n, d = (int(x) for x in (s.get("avg_frame_rate") or "30/1").split("/")); fps = n / d if d and n else 30
    k = min(1.0, 1920 / max(w, h)); return max(2, int(w * k) // 2 * 2), max(2, int(h * k) // 2 * 2), f"{min(fps, 60):.3f}"


def clean(src: str, out: str, boxes: list[dict], tmp: str):
    import numpy as np, threading
    from .magic_edit import fill, mask_of
    w, h, fps = probe(src); mask = mask_of(h, w, boxes, []); size = w * h * 3
    if (mask > 0).mean() > 0.3: from .studio_jobs import CantMake; raise CantMake("The marked place is too large for a video.")
    with open(os.path.join(tmp, "e1"), "wb") as e1, open(os.path.join(tmp, "e2"), "wb") as e2:
        rd = subprocess.Popen([render.FFMPEG, "-v", "error", "-nostdin", "-threads", render.THREADS, *IN, "-i", src, "-map", "0:v:0", "-vf", f"scale={w}:{h},fps={fps}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE, stderr=e1)
        wr = subprocess.Popen([render.FFMPEG, "-v", "error", "-y", "-threads", render.THREADS, "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", fps, "-i", "-", *IN, "-i", src, "-map", "0:v:0", "-map", "1:a:0?",
                               "-map_metadata", "-1", *OUT, "-c:a", "aac", "-shortest", out], stdin=subprocess.PIPE, stderr=e2)
        stop = threading.Timer(LIMIT, lambda: (rd.kill(), wr.kill())); stop.start(); n = 0
        try:
            while len(buf := rd.stdout.read(size)) == size:
                wr.stdin.write(fill(np.frombuffer(buf, np.uint8).reshape(h, w, 3), mask).tobytes()); n += 1
            wr.stdin.close()
            if rd.wait(60) or wr.wait(LIMIT) or not n: raise RuntimeError("video clean failed")
        finally:
            stop.cancel()
            for p in (rd, wr):
                if p.poll() is None: p.kill()
                p.wait()
            rd.stdout.close()


def size(src: str, out: str, p: dict):
    from .magic_edit import SIZES
    W, H = SIZES[p["size"]]; inside = f"scale={W}:{H}:force_original_aspect_ratio=decrease:force_divisible_by=2"; cover = f"crop='max(2,min(iw,ih*{W}/{H}))':'max(2,min(ih,iw*{H}/{W}))',scale={W}:{H}"      # cut first: a thin strip enlarged whole would need gigabytes
    fc = {"crop": f"[0:v:0]{cover},setsar=1[v]", "colour": f"[0:v:0]{inside},pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=0x{p['colour'][1:]},setsar=1[v]"}.get(
        p["fill"], f"[0:v:0]split[a][b];[a]{cover},gblur=sigma=28[bg];[b]{inside}[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1[v]")
    r = subprocess.run(render.safe_cmd([render.FFMPEG, "-v", "error", "-nostdin", "-y", "-threads", render.THREADS, *IN, "-i", src, "-filter_complex", fc, "-map", "[v]", "-map", "0:a:0?", "-map_metadata", "-1", "-fpsmax", "60", *OUT, "-c:a", "aac", out]), capture_output=True, timeout=LIMIT)
    if r.returncode: raise RuntimeError("video size failed")


def run(job: dict) -> dict:
    """The Studio queue's contract: (job) -> {"out", "size"}, or raises."""
    from . import storage
    from .db import SessionLocal
    from .routes_uploads import probe_duration
    src = render.path_of(job["src"])
    if not src or not render.FFMPEG: raise FileNotFoundError("source")
    mid = secrets.token_hex(12); final = os.path.join(render.media_dir(), f"{mid}.mp4")
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "o.mp4")
        try: clean(src, out, job["params"]["boxes"], tmp) if job["type"] == "magic_clean" else size(src, out, job["params"])
        finally: render.release(src)
        shutil.move(out, final)
    n = os.path.getsize(final)
    with SessionLocal() as db:
        mf = M.MediaFile(id=mid, owner_id=job["owner"], mime="video/mp4", size=n, kind="video", name=None, duration_sec=probe_duration(final), public=False); db.add(mf)
        from .routes_trust import on_new_media
        on_new_media(db, mf, final, db.get(M.User, job["owner"]))
        from .avatar_use import mark, marks, mid_of
        mark(db, job["owner"], mid, *marks(db, [mid_of(job["src"])])); db.commit()      # a film with one's own avatar or a made voice goes on saying so, also when the word in the picture was painted over
    storage.commit(final, f"{mid}.mp4", "video/mp4")
    return {"out": f"/media/{mid}.mp4", "size": n}
