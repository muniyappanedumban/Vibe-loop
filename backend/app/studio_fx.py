"""Studio effects on the server (Creator PRD video tools; same worker pattern and switch as Cutroom: features.videoRender).
Your own uploads in, a new private upload out. FFmpeg only — no AI, no outside service.

  POST /studio/fx {op, …}        → {id, status: queued}     GET /studio/fx/{id} → {status, mediaUrl?, error?}
    op=audiogram  {audioUrl, imageUrl?, color?}                 PRD-091 waveform video from any of your audio (≤ 180 s)
    op=motion     {imageUrl, effect: zoom|pan|parallax, Choose 3 to 15 seconds}   PRD-097 image-to-motion
    op=freeze     {videoUrl, at, hold 1–5, zoom: false|true}    PRD-101 freeze-frame (+ reaction zoom on the held frame)
    op=lowerthird {videoUrl, title, subtitle?, from?, seconds?} PRD-096 lower-third title card (needs a font on the server)
    op=counter    {videoUrl, from, to, label?, seconds?}        PRD-096 animated counter overlay
    op=boomerang  {videoUrl, start?, seconds 1–6, times 1–4}     SOC Loop Magic: forward-then-backward seamless loop
    op=preset     {preset, videoUrl | imageUrl, seconds 3–15}    R132 a movement of the motion library (features.motionLibrary, OFF); GET /studio/motions
    op=frame      {imageUrl, style: polaroid|film|border|split2, color?, imageUrl2? (split2)}  SOC Frame Magic → a framed PNG
  Every op takes height: 720|1080|1440 (default 720). PRD-105: a height above the source's own height is refused, so an
  export is never upscaled and labelled "HD".
  GET /studio/fx/heights?mediaUrl=   which heights your file supports
  GET /cutroom/jobs/{id}/edl         PRD-099 a finished Cutroom join as a CMX3600 EDL + JSON, to rebuild it in an outside editor
Jobs live in KV ns "studiofx"; at most 2 run at once; output 9:16 H.264/AAC +faststart."""
import json, os, re, subprocess, tempfile, threading
from fastapi import APIRouter, Depends, HTTPException, Body, Query
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session
from .db import get_db, SessionLocal
from . import models as M
from .ratelimit import write_limit
from .security import current_user

router = APIRouter()
NS = "studiofx"
_slots = threading.BoundedSemaphore(2)
HEIGHTS = (720, 1080, 1440)
FONTS = [os.environ.get("STUDIO_FONT", ""), "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
         "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf"]
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


_DRAWTEXT: list[bool] = []


def font() -> str | None:
    """A usable font file, or None when there's no font or this ffmpeg was built without the drawtext filter."""
    if not _DRAWTEXT:
        from .render import FFMPEG
        try: _DRAWTEXT.append(bool(FFMPEG) and " drawtext " in subprocess.run([FFMPEG, "-hide_banner", "-filters"], capture_output=True, text=True, timeout=20).stdout)
        except Exception: _DRAWTEXT.append(False)
    return next((f for f in FONTS if f and os.path.isfile(f)), None) if _DRAWTEXT[0] else None


def _mf(db, url: str, u: M.User, kinds: tuple[str, ...]) -> M.MediaFile:
    if not re.fullmatch(r"/media/[\w.-]+", url or ""): raise HTTPException(400, "Use one of your uploads")
    mf = db.get(M.MediaFile, url.split("/")[-1].split(".")[0])
    ok = mf and mf.owner_id == u.id and not getattr(mf, "view_once", False) and (mf.kind in kinds or any((mf.mime or "").startswith(k + "/") for k in kinds))
    if not ok: raise HTTPException(400, f"Use your own uploaded {' or '.join(kinds)}")
    return mf


def probe_height(path: str) -> int | None:
    from .render import FFPROBE
    if not FFPROBE: return None
    r = subprocess.run([FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=height", "-of", "csv=p=0", path], capture_output=True, text=True, timeout=30)
    try: return int(r.stdout.strip().split("\n")[0])
    except ValueError: return None


def _check_height(path: str | None, h: int):
    if h not in HEIGHTS: raise HTTPException(400, "height: 720, 1080 or 1440")
    if path and h > 720:
        sh = probe_height(path)
        if sh and h > sh: raise HTTPException(400, f"Your file is {sh}p — exporting at {h}p would only upscale it")


@router.get("/studio/fx/heights")
def heights(mediaUrl: str = Query(..., max_length=200), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _mf(db, mediaUrl, u, ("video", "image")); from .render import path_of, release
    p = path_of(mediaUrl); sh = probe_height(p) if p else None; release(p)
    return {"sourceHeight": sh, "allowed": [h for h in HEIGHTS if h == 720 or (sh and h <= sh)]}


def _w(h: int) -> int: return (h * 9 // 16) // 2 * 2   # even width (H.264 4:2:0)


def _scale(h: int) -> str: w = _w(h); return f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1"


def build_cmd(op: str, v: dict, inp: dict, out: str) -> list[str]:
    from .render import FFMPEG
    h = int(v.get("height") or 720); w = _w(h); c = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error"]
    enc = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart"]
    if op == "audiogram":
        col = v.get("color") if HEX.match(str(v.get("color", ""))) else "#C8F45A"
        if inp.get("image"):
            c += ["-loop", "1", "-i", inp["image"], "-i", inp["audio"]]
            fg = f"[0:v]{_scale(h)}[bg];[1:a]showwaves=s={w}x{h // 4}:mode=cline:colors={col}[wv];[bg][wv]overlay=0:{h - h // 3}:shortest=1,format=yuv420p[v]"
            return c + ["-filter_complex", fg, "-map", "[v]", "-map", "1:a", *enc, "-shortest", "-t", "180", out]
        c += ["-i", inp["audio"]]
        fg = f"color=c=#120F24:s={w}x{h}[bg];[0:a]showwaves=s={w}x{h // 3}:mode=cline:colors={col}[wv];[bg][wv]overlay=0:(H-h)/2:shortest=1,format=yuv420p[v]"
        return c + ["-filter_complex", fg, "-map", "[v]", "-map", "0:a", *enc, "-shortest", "-t", "180", out]
    if op == "motion":
        s = int(v["seconds"]); n = s * 30; e = v["effect"]
        z = {"zoom": "zoompan=z='min(zoom+0.0015,1.3)':d={n}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'",
             "pan": "zoompan=z=1.2:d={n}:x='(iw-iw/zoom)*on/{n}':y='ih/2-(ih/zoom/2)'",
             "parallax": "zoompan=z='1.1+0.1*on/{n}':d={n}:x='(iw-iw/zoom)*(0.5+0.3*sin(on/{n}*3.14))':y='(ih-ih/zoom)*0.5'"}[e].format(n=n)
        fg = f"[0:v]scale={w * 2}:-2,{z}:s={w}x{h}:fps=30,format=yuv420p[v];anullsrc=r=44100:cl=stereo,atrim=duration={s}[a]"
        return c + ["-loop", "1", "-i", inp["image"], "-filter_complex", fg, "-map", "[v]", "-map", "[a]", *enc, "-t", str(s), out]
    if op == "preset":
        from .motion_presets import graph
        s = float(v["seconds"])
        src, aud = (["-loop", "1", "-i", inp["image"], "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"], "1:a") if inp.get("image") else (["-i", inp["video"]], "0:a?")
        return c + [*src, "-filter_complex", f"[0:v]{_scale(h)},fps=30,{graph(v['preset'], w, h, s)}", "-map", "[v]", "-map", aud, *enc, "-t", str(s), out]
    if op == "freeze":
        at, hold = float(v["at"]), float(v["hold"])
        zoom = ",zoompan=z='min(1+0.02*on,1.35)':d=1:s={w}x{h}:fps=30".format(w=w, h=h) if v.get("zoom") else ""
        fg = (f"[0:v]{_scale(h)},fps=30,split=3[a0][b0][c0];[a0]trim=end={at},setpts=PTS-STARTPTS[pre];"
              f"[b0]trim=start={at}:duration=0.04,setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop_duration={hold}{zoom},setpts=PTS-STARTPTS[hold];"
              f"[c0]trim=start={at},setpts=PTS-STARTPTS[post];[pre][hold][post]concat=n=3:v=1:a=0,format=yuv420p[v]")
        aud = (["-map", "0:a?", "-af", f"adelay={int(hold * 1000)}|{int(hold * 1000)}:all=1"] if inp.get("hasAudio") else [])
        return c + ["-i", inp["video"], "-filter_complex", fg, "-map", "[v]", *aud, *enc, out]
    if op == "frame":
        col = (v.get("color") or "#FFFFFF").lstrip("#"); st = v["style"]; W, H = 1080, 1350
        if st == "split2":
            fg = (f"[0:v]scale={W // 2 - 30}:{H - 60}:force_original_aspect_ratio=increase,crop={W // 2 - 30}:{H - 60}[l];"
                  f"[1:v]scale={W // 2 - 30}:{H - 60}:force_original_aspect_ratio=increase,crop={W // 2 - 30}:{H - 60}[r];"
                  f"color=c=0x{col}:s={W}x{H}[bg];[bg][l]overlay=20:30[t];[t][r]overlay={W // 2 + 10}:30,format=rgb24[v]")
            return c + ["-i", inp["image"], "-i", inp["image2"], "-filter_complex", fg, "-map", "[v]", "-frames:v", "1", out]
        pads = {"polaroid": (40, 40, 40, 220), "film": (90, 30, 90, 30), "border": (36, 36, 36, 36)}[st]
        l, t, r, b = pads; iw, ih = W - l - r, H - t - b
        fg = f"[0:v]scale={iw}:{ih}:force_original_aspect_ratio=increase,crop={iw}:{ih},pad={W}:{H}:{l}:{t}:color=0x{col}"
        if st == "film": fg += "".join(f",drawbox=x={x}:y={y}:w=36:h=22:color=0x{col}@1:t=fill,drawbox=x={x}:y={y}:w=36:h=22:color=black@0.85:t=fill" for x in (27, W - 63) for y in range(60, H - 60, 70))
        return c + ["-i", inp["image"], "-vf", fg + ",format=rgb24", "-frames:v", "1", out]
    if op == "boomerang":
        st, se, n = float(v.get("start") or 0), float(v["seconds"]), int(v["times"])
        g = int(v.get("ghost") or 0); one = v.get("way") == "forward"; part = 1 if one else 2      # the trail is made after the turn, so it follows the movement both ways
        turn = "" if one else ",split[f][r0];[r0]reverse[r];[f][r]concat=n=2:v=1:a=0"; trail = f",tmix=frames={g + 1}:weights='{' '.join(f'{0.15 + 0.35 * i / (g + 1):.2f}' for i in range(g))} 1'" if g else ""
        fg = (f"[0:v]trim=start={st}:duration={se},setpts=PTS-STARTPTS,{_scale(h)},fps=30{turn},"
              f"loop=loop={n - 1}:size={int(se * 30 * part)}:start=0,setpts=N/30/TB{trail},format=yuv420p[v];anullsrc=r=44100:cl=stereo,atrim=duration={se * part * n}[a]")
        return c + ["-i", inp["video"], "-filter_complex", fg, "-map", "[v]", "-map", "[a]", *enc, "-t", str(se * part * n), out]
    if op in ("lowerthird", "counter"):
        f = font(); st = float(v.get("from") or 0); du = float(v.get("seconds") or 4)
        en = f"enable='between(t,{st},{st + du})'"
        def tfile(t: str) -> str:
            """User text goes to a file, never into the filter string: its own text file, read as text (expansion off), removed after the render."""
            return inp["write_text"](str(t))
        if op == "lowerthird":
            dt = (f"drawbox=x=0:y=ih*0.72:w=iw*0.82:h=ih*0.11:color=black@0.55:t=fill:{en},"
                  f"drawtext=fontfile='{f}':textfile='{tfile(v['title'])}':expansion=none:x=w*0.05:y=h*0.735:fontsize=h/26:fontcolor=white:{en}")
            if v.get("subtitle"): dt += f",drawtext=fontfile='{f}':textfile='{tfile(v['subtitle'])}':expansion=none:x=w*0.05:y=h*0.785:fontsize=h/40:fontcolor=#C8F45A:{en}"
        else:
            a, b = int(v["from_n"]), int(v["to_n"])                       # whole numbers, checked when the job was made
            dt = (f"drawtext=fontfile='{f}':text='%{{eif\\:{a}+({b}-{a})*min(1\\,max(0\\,(t-{st})/{du}))\\:d}}'"
                  f":x=(w-tw)/2:y=h*0.42:fontsize=h/12:fontcolor=white:borderw=4:bordercolor=black@0.6:{en}")
            if v.get("label"): dt += f",drawtext=fontfile='{f}':textfile='{tfile(v['label'])}':expansion=none:x=(w-tw)/2:y=h*0.42+h/10:fontsize=h/30:fontcolor=white:borderw=3:bordercolor=black@0.6:{en}"
        return c + ["-i", inp["video"], "-vf", f"{_scale(h)},{dt},format=yuv420p", "-map", "0:v", "-map", "0:a?", *enc, out]
    raise ValueError(op)


def _audiogram(db, u, b, v):
    _mf(db, b.get("audioUrl"), u, ("audio",)); v["audioUrl"] = b["audioUrl"]
    if b.get("imageUrl"): _mf(db, b["imageUrl"], u, ("image",)); v["imageUrl"] = b["imageUrl"]
    v["color"] = b.get("color") if HEX.match(str(b.get("color", ""))) else None


def _motion(db, u, b, v):
    _mf(db, b.get("imageUrl"), u, ("image",)); v["imageUrl"] = b["imageUrl"]
    if b.get("effect") not in ("zoom", "pan", "parallax"): raise HTTPException(400, "effect: zoom, pan or parallax")
    s = b.get("seconds", 6)
    if not isinstance(s, int) or not 3 <= s <= 15: raise HTTPException(400, "Choose 3 to 15 seconds")
    v.update(effect=b["effect"], seconds=s)


def _preset(db, u, b, v):
    from .motion_presets import PRESETS
    from .realtime import feature
    if not feature(db, u, "motionLibrary"): raise HTTPException(404, "Not available")
    if b.get("preset") not in PRESETS: raise HTTPException(400, "Choose a movement from the list")
    if b["preset"] in _ready_off(db, u): raise HTTPException(400, "Choose a movement from the list")      # the Effects desk switched this one off
    s = b.get("seconds", 6); v["preset"] = b["preset"]
    if b.get("videoUrl"):
        mf = _mf(db, b["videoUrl"], u, ("video",)); v["videoUrl"] = b["videoUrl"]; s = mf.duration_sec
        if not s: raise HTTPException(400, "The length of this video isn't known, so it can't be used here")
        if s > 60: raise HTTPException(400, "Videos up to 60 seconds")
        if s > 30 and v["height"] > 720: raise HTTPException(400, "Above 720p: videos up to 30 seconds")      # a render stops after 5 minutes
    else:
        _mf(db, b.get("imageUrl"), u, ("image",)); v["imageUrl"] = b["imageUrl"]
        if not isinstance(s, int) or not 3 <= s <= 15: raise HTTPException(400, "seconds 3–15")
    v["seconds"] = float(s)


def _frame(db, u, b, v):
    _mf(db, b.get("imageUrl"), u, ("image",)); v["imageUrl"] = b["imageUrl"]
    if b.get("style") not in ("polaroid", "film", "border", "split2"): raise HTTPException(400, "style: polaroid, film, border or split2")
    if b["style"] == "split2": _mf(db, b.get("imageUrl2"), u, ("image",)); v["imageUrl2"] = b["imageUrl2"]
    v.update(style=b["style"], color=b.get("color") if HEX.match(str(b.get("color", ""))) else None)


def _clip(db, u, b, v) -> float:
    """The video the op works on (own, a video); its length, or 600 s when unknown."""
    mf = _mf(db, b.get("videoUrl"), u, ("video",)); v["videoUrl"] = b["videoUrl"]; return mf.duration_sec or 600


def _boomerang(db, u, b, v):
    dur = _clip(db, u, b, v)
    st, se, n = b.get("start", 0), b.get("seconds", 2), b.get("times", 3)
    from .realtime import feature
    low = 1
    if feature(db, u, "bounceClip"):      # the social engines, 26 Dec (OFF): shorter clips, a trail of the last pictures, and forward only
        ghost, way = b.get("ghost", 0), b.get("way", "both"); low = 0.4
        if type(ghost) is not int or not 0 <= ghost <= 8 or way not in ("both", "forward"): raise HTTPException(400, "ghost 0-8, way: both or forward")
        v.update(ghost=ghost, way=way)
    if not isinstance(st, (int, float)) or not 0 <= st < dur or not isinstance(se, (int, float)) or not low <= se <= 6 or not isinstance(n, int) or not 1 <= n <= 4:
        raise HTTPException(400, "start inside the clip, seconds 1–6, times 1–4")
    v.update(start=float(st), seconds=float(se), times=n)


def _freeze(db, u, b, v):
    dur = _clip(db, u, b, v)
    at, hold = b.get("at"), b.get("hold", 2)
    if not isinstance(at, (int, float)) or not 0 <= at < dur or not isinstance(hold, (int, float)) or not 1 <= hold <= 5: raise HTTPException(400, "at inside the clip, hold 1–5 s")
    v.update(at=float(at), hold=float(hold), zoom=bool(b.get("zoom")))


def _text_span(db, u, b, v):
    """lowerthird and counter: text on the video from `from` for `seconds`."""
    dur = _clip(db, u, b, v)
    if not font(): raise HTTPException(503, "Text on videos isn't available right now")
    st = float(b.get("from") or 0); se = float(b.get("seconds") or 4)
    if not 0 <= st < dur or not 1 <= se <= 30: raise HTTPException(400, "from inside the clip, seconds 1–30")
    v.update(**{"from": st, "seconds": se})


def _lowerthird(db, u, b, v):
    _text_span(db, u, b, v)
    t = str(b.get("title", "")).strip()
    if not 1 <= len(t) <= 40: raise HTTPException(400, "A title has 1 to 40 characters")
    v.update(title=t, subtitle=str(b.get("subtitle", "")).strip()[:50])


def _counter(db, u, b, v):
    _text_span(db, u, b, v)
    a, z = b.get("from_n"), b.get("to_n")
    if not all(isinstance(x, int) and 0 <= x <= 10_000_000 for x in (a, z)): raise HTTPException(400, "from_n and to_n: whole numbers 0–10,000,000")
    v.update(from_n=a, to_n=z, label=str(b.get("label", "")).strip()[:20])


# op → its checks; each fills the job value v in place (backlog: create was F 52, one branch per op now)
OPS = {"audiogram": _audiogram, "motion": _motion, "preset": _preset, "frame": _frame, "boomerang": _boomerang,
       "freeze": _freeze, "lowerthird": _lowerthird, "counter": _counter}


@router.post("/studio/fx")
def create(b: dict = Body(...), u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "videoRender"): raise HTTPException(403, "Video editing is switched off right now")
    from .ai_stop import refuse
    refuse(db)
    op = b.get("op")
    try: v = {"op": op, "height": int(b.get("height") or 720)}
    except (TypeError, ValueError): raise HTTPException(400, "height: a number")
    check = OPS.get(op) if isinstance(op, str) else None
    if not check: raise HTTPException(400, "op: audiogram, motion, freeze, lowerthird, counter, boomerang, frame or preset")
    check(db, u, b, v)
    from .render import path_of, release
    src = v.get("videoUrl") or v.get("imageUrl")
    p = path_of(src) if src and v["height"] > 720 else None
    try: _check_height(p, v["height"])
    finally: release(p)
    jid = M.nid("fx"); db.add(M.KV(ns=NS, key=jid, value={**v, "owner": u.id, "status": "queued", "at": M.now_ms()})); db.commit()
    threading.Thread(target=_run, args=(jid,), daemon=True).start()
    return {"id": jid, "status": "queued"}


@router.get("/studio/motions")
def motions(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The motion library (R132 screen 23): groups, names and the few numbers that move each small preview."""
    from .realtime import feature
    from .motion_presets import library
    if not feature(db, u, "motionLibrary"): raise HTTPException(404, "Not available")
    global _LIB
    if _LIB is None: _LIB = library()
    off = _ready_off(db, u)
    return {"groups": [{**g, "items": [x for x in g["items"] if x["id"] not in off]} for g in _LIB] if off else _LIB}


_LIB: list | None = None


def _ready_off(db, u) -> set:
    """Ready movements the admin switched off by name in the Effects desk (effects_engine.ready_off); none set = all, as before."""
    from .config_resolver import resolve
    from .effects_engine import ready_off
    return ready_off((resolve(db, u).get("motion") or {}).get("effects"))


@router.get("/studio/fx/{jid}")
def status(jid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(M.KV, (NS, jid))
    if not r or (r.value or {}).get("owner") != u.id: raise HTTPException(404, "Job not found")
    v = r.value; return {"id": jid, "status": v["status"], **({"mediaUrl": v["mediaUrl"], "view": __import__("app.media_links", fromlist=["view"]).view(db, v["mediaUrl"], v.get("owner"))} if v.get("mediaUrl") else {}), **({"error": v["error"]} if v.get("error") else {})}


def _set(jid, **kv):
    db = SessionLocal()
    try:
        r = db.get(M.KV, (NS, jid))
        if r: r.value = {**(r.value or {}), **kv}; db.commit()
    finally: db.close()


def _run(jid: str):
    from . import render
    with _slots:
        db = SessionLocal()
        try: r = db.get(M.KV, (NS, jid)); v = dict(r.value) if r else {}
        finally: db.close()
        if not v: return
        from .ai_stop import hold, now_stopped
        if now_stopped(): hold(NS, jid); return
        if not render.FFMPEG: _set(jid, status="skipped", error="Video editing isn't installed on this server"); return
        _set(jid, status="running"); paths, tmp, texts = [], None, []
        def write_text(t: str) -> str:
            fd, f = tempfile.mkstemp(suffix=".txt"); os.close(fd); texts.append(f)
            with open(f, "w", encoding="utf-8") as h: h.write(t)
            return f
        try:
            inp = {"write_text": write_text}
            for k, key in (("audio", "audioUrl"), ("image", "imageUrl"), ("image2", "imageUrl2"), ("video", "videoUrl")):
                if v.get(key):
                    p = render.path_of(v[key])
                    if not p: raise RuntimeError("A source file is missing")
                    paths.append(p); inp[k] = p
            if inp.get("video"): inp["hasAudio"] = render.has_audio(inp["video"])
            png = v["op"] == "frame"
            fd, tmp = tempfile.mkstemp(suffix=".png" if png else ".mp4"); os.close(fd)
            render.run(build_cmd(v["op"], v, inp, tmp))
            db = SessionLocal()
            try:
                mf, url = (render._new_media(db, v["owner"], tmp, "image", "image/png", "png", None) if png else render._new_media(db, v["owner"], tmp, "video", "video/mp4", "mp4", None))
                tmp = None; mf.public = False
                from .avatar_use import pass_on
                pass_on(db, v["owner"], mf.id, *(v.get(k) for k in ("audioUrl", "imageUrl", "imageUrl2", "videoUrl")))
                db.commit(); _set(jid, status="done", mediaUrl=url)
            finally: db.close()
        except Exception as e: _set(jid, status="failed", error=render.say(e))
        finally:
            for p in paths: render.release(p)
            for f in texts + ([tmp] if tmp else []):
                if os.path.exists(f): os.remove(f)


# ---- PRD-099: hand a Cutroom join to an outside editor ----
def _tc(sec: float) -> str:
    f = int(round(sec * 30)); return f"{f // 108000:02d}:{f // 1800 % 60:02d}:{f // 30 % 60:02d}:{f % 30:02d}"


@router.get("/cutroom/jobs/{jid}/edl")
def edl(jid: str, format: str = Query("edl", pattern="^(edl|json)$"), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(M.KV, ("cutroom", jid))
    if not r or (r.value or {}).get("owner") != u.id: raise HTTPException(404, "Job not found")
    v = r.value; rec, events = 0.0, []
    for i, c in enumerate(v.get("clips", []), 1):
        mf = db.get(M.MediaFile, c["mediaUrl"].split("/")[-1].split(".")[0]); s = float(c.get("start") or 0)
        e = float(c["end"]) if c.get("end") is not None else float((mf.duration_sec if mf else None) or s + 1)
        d = (e - s) / float(v.get("speed") or 1)
        events.append({"n": i, "reel": f"CLIP{i:03d}", "file": c["mediaUrl"].split("/")[-1], "srcIn": s, "srcOut": e, "recIn": rec, "recOut": rec + d}); rec += d
    if format == "json": return {"fps": 30, "speed": v.get("speed", 1), "events": events, "audio": v.get("audio")}
    lines = [f"TITLE: LoopVib Cutroom {jid}", "FCM: NON-DROP FRAME", ""]
    for ev in events:
        lines += [f"{ev['n']:03d}  {ev['reel']:<8} AV    C        {_tc(ev['srcIn'])} {_tc(ev['srcOut'])} {_tc(ev['recIn'])} {_tc(ev['recOut'])}", f"* FROM CLIP NAME: {ev['file']}"]
    return PlainTextResponse("\n".join(lines) + "\n", media_type="text/plain", headers={"Content-Disposition": f'attachment; filename="{jid}.edl"'})


# ---- SOC Beat Sync: find the beats in your music so cuts can land on them (signal processing, no AI) ----
#   GET /studio/beats?audioUrl= (your own upload) or ?soundId= (music Join clips may use: cutroom.music_url)   → {bpm, beats: [seconds…], method}   first 180 s; Cutroom/JoinClips can snap cut points
def beats_of(path: str, rate: int = 8000, win: float = 0.05) -> dict:
    import array
    from .render import FFMPEG
    r = subprocess.run([FFMPEG, "-nostdin", "-v", "error", "-protocol_whitelist", "file", "-i", path, "-t", "180", "-ac", "1", "-ar", str(rate), "-f", "s16le", "-"], capture_output=True, timeout=120)
    if r.returncode != 0: raise RuntimeError("Couldn't read that audio")
    a = array.array("h"); a.frombytes(r.stdout[: len(r.stdout) // 2 * 2]); n = int(rate * win)
    en = [sum(x * x for x in a[i:i + n]) / n for i in range(0, len(a) - n, n)]
    if len(en) < 20: return {"bpm": None, "beats": []}
    beats, last = [], -1.0; k = 20                                # ~1 s moving average; peaks 1.4× above it, ≥ 0.25 s apart
    for i in range(1, len(en) - 1):
        lo = max(0, i - k); avg = sum(en[lo:i + k]) / len(en[lo:i + k])
        if en[i] > 1.4 * avg and en[i] >= en[i - 1] and en[i] >= en[i + 1]:
            t = round(i * win, 2)
            if t - last >= 0.25: beats.append(t); last = t
    gaps = sorted(b - a for a, b in zip(beats, beats[1:]) if 0.25 <= b - a <= 1.5)
    bpm = round(60 / gaps[len(gaps) // 2]) if gaps else None
    return {"bpm": bpm, "beats": beats[:600]}


@router.get("/studio/beats")
def beats(audioUrl: str | None = Query(default=None, max_length=200), soundId: str | None = Query(default=None, max_length=40), u: M.User = Depends(write_limit("sound_try")), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "videoRender"): raise HTTPException(403, "Video editing is switched off right now")
    from .ai_stop import refuse
    refuse(db)
    if bool(audioUrl) == bool(soundId): raise HTTPException(400, "Pick a sound or your own audio")
    if soundId:
        from .cutroom import MusicIn, music_url
        if not feature(db, u, "cutroomMix"): raise HTTPException(403, "Music and voice-over mixing is switched off")
        audioUrl = music_url(db, u, MusicIn(soundId=soundId))
    else: _mf(db, audioUrl, u, ("audio", "video"))
    from .render import path_of, release, FFMPEG
    if not FFMPEG: raise HTTPException(503, "Finding the beat isn't available right now")
    p = path_of(audioUrl)
    if not p: raise HTTPException(404, "File missing")
    try: out = beats_of(p)
    except RuntimeError as e: raise HTTPException(400, str(e))
    finally: release(p)
    return {**out, "method": "energy peaks in 50 ms windows (first 180 s); bpm from the median gap"}
