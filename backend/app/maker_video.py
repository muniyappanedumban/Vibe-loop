"""Story maker: the person's own slides as one short video (owner 14 Dec: "template pictures and a 60-second slideshow video").
features.storyVideo, OFF; it also needs the Story maker itself (storyMaker).

Zero cost and honest: plain ffmpeg on our own server, no model, no outside service. The phone draws the slides (as it does for the PDF);
this only shows them one after another, each for the same number of seconds, 60 seconds at most. Silent, unless the person picks a sound
from our own library (staff-added, rights approved; features.sounds): then that sound is put under it and credited. Each picture is read as
a picture and written out again, so nothing but pixels goes in. Nothing is kept: the files live in a temporary folder for the length of
the request. Counting and paying stay with POST /maker/use, as for the PDF. Without ffmpeg the answer is "not ready", never a fake file.
  POST /maker/story/video {slides: [png base64], secEach, sound?} -> {mp4, seconds, slides, sound, soundCredit}

Photo Maker (features.photoVideo, OFF; needs photoMaker): the finished picture as a short silent video. It starts a little closer and draws back
slowly until the whole picture is seen. Nothing in the photo moves by itself: that would need a paid model, and the page says so.
  POST /maker/photo/video {png, sec, move?, sound?} -> {mp4, seconds, move, sound, soundCredit}   moves: back, in, left, right, up, down, orbit, fade

RAJI inside the makers (features.makerRaji, OFF; needs the maker's own switch and RAJI itself): the person gives an idea in their own words and
RAJI drafts the story text, or the "About you" lines of a resume, through the one draft function (rji_content.draft: free model layer, else
the person's own words back). It never invents a price, offer, date or name, nothing is saved, and the person edits it before anything is made.
  POST /maker/raji/draft {tool: story|design, idea} -> {text, source, aiMade, note}"""
import base64, binascii, io, os, subprocess, tempfile
from fastapi import APIRouter, Depends, HTTPException
from typing import Literal
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_center import META
from .ratelimit import write_limit

router = APIRouter(tags=["maker"])
BASE["features"].setdefault("storyVideo", False); META.setdefault("storyVideo", ("glow", "vibeloop10", "normal", ["storyMaker"]))
BASE["features"].setdefault("photoVideo", False); META.setdefault("photoVideo", ("glow", "vibeloop7", "normal", ["photoMaker"]))
BASE["features"].setdefault("makerRaji", False); META.setdefault("makerRaji", ("rji", "vibeloop10", "normal", ["rji"]))
MAX_SEC, MAX_SLIDES, W, H = 60, 10, 720, 1280

class VideoIn(BaseModel):
    slides: list[str] = Field(min_length=1, max_length=MAX_SLIDES); secEach: int = Field(default=6, ge=2, le=30)
    sound: str | None = Field(default=None, max_length=40)      # a sound from our own library (staff-added, rights approved); none = a silent video

def library_sound(db: Session, u: M.User, sid: str) -> tuple[str, dict]:
    """Only a LIBRARY sound that is active and whose rights are in order may go under a saved video: never another person's recording."""
    from .models_sounds import Sound
    from .realtime import feature
    from .routes_sounds import rights_ok
    from sqlalchemy import select
    if not feature(db, u, "sounds"): raise HTTPException(404, "Sounds aren't available right now")
    s = db.scalar(select(Sound).where(Sound.id == sid, Sound.status == "active", Sound.source == "library", rights_ok(db, u)))
    if not s: raise HTTPException(404, "That sound can't be used here")
    from .render import path_of
    path = path_of(s.url)
    if not path or not os.path.exists(path): raise HTTPException(404, "That sound can't be used here")
    return path, {"id": s.id, "title": s.title, "artist": s.artist}

def seconds(n: int, each: int) -> int:
    """Each slide gets the same time; the whole never runs past 60 seconds."""
    return max(1, min(each, MAX_SEC // n))

def _frames(raw: list[bytes], folder: str) -> None:
    from PIL import Image
    from .maker import SIDE_MAX
    for i, png in enumerate(raw):
        try:
            im = Image.open(io.BytesIO(png))
            if im.format != "PNG" or max(im.size) > SIDE_MAX or min(im.size) < 50: raise ValueError
            im.load()
        except Exception: raise HTTPException(422, "That slide can't be made into a video")
        rgba = im.convert("RGBA"); flat = Image.new("RGB", im.size, "white"); flat.paste(rgba, mask=rgba.split()[3])
        k = min(W / flat.width, H / flat.height); small = flat.resize((max(2, int(flat.width * k)), max(2, int(flat.height * k))))
        page = Image.new("RGB", (W, H), "white"); page.paste(small, ((W - small.width) // 2, (H - small.height) // 2)); page.save(os.path.join(folder, f"s{i:02d}.png"), "PNG")

def slideshow(raw: list[bytes], each: int, audio: str | None = None) -> bytes:
    from .render import FFMPEG
    if not FFMPEG: raise HTTPException(503, "Video isn't ready on this server yet. Save the slides as pictures or a PDF.")
    with tempfile.TemporaryDirectory(prefix="lvslides") as d:
        _frames(raw, d); out = os.path.join(d, "out.mp4"); total = each * len(raw)
        fade = f"afade=t=out:st={max(0, total - 2)}:d=2"      # the sound is repeated if it is shorter, cut at the end of the slides, and faded out
        cmd = ([FFMPEG, "-y", "-nostdin", "-framerate", f"1/{each}", "-i", os.path.join(d, "s%02d.png")] + (["-stream_loop", "-1", "-i", audio] if audio else [])
               + ["-vf", "fps=25,format=yuv420p", "-t", str(total), "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-movflags", "+faststart"]
               + (["-map", "0:v:0", "-map", "1:a:0", "-af", fade, "-c:a", "aac", "-b:a", "128k"] if audio else ["-an"]) + ["-metadata", "title=Made with LoopVib", out])
        try: subprocess.run(cmd, check=True, timeout=120, capture_output=True)
        except (subprocess.SubprocessError, OSError): raise HTTPException(503, "The video couldn't be made just now. Try again, or save the slides as pictures.")
        with open(out, "rb") as f: return f.read()

@router.post("/maker/story/video")
def story_video(b: VideoIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    from .maker import PNG_MAX_B64, tool_on
    from .realtime import feature
    if not feature(db, u, "storyVideo") or not tool_on(db, u, "story"): raise HTTPException(404, "Not available")
    if sum(len(x) for x in b.slides) > PNG_MAX_B64: raise HTTPException(413, "Too large. Use fewer slides.")
    try: raw = [base64.b64decode(x, validate=True) for x in b.slides]
    except (binascii.Error, ValueError): raise HTTPException(422, "That slide can't be made into a video")
    audio, credit = library_sound(db, u, b.sound) if b.sound else (None, None)
    each = seconds(len(raw), b.secEach); mp4 = slideshow(raw, each, audio)
    return {"mp4": base64.b64encode(mp4).decode(), "seconds": each * len(raw), "slides": len(raw), "sound": bool(audio), "soundCredit": credit}


class PhotoVideoIn(BaseModel):
    png: str = Field(min_length=100); sec: int = Field(default=6, ge=3, le=10)
    move: Literal["back", "in", "left", "right", "up", "down", "orbit", "fade"] = "back"      # Creative Studio (owner 19 Dec): more moves, all plain ffmpeg
    sound: str | None = Field(default=None, max_length=40)      # a library sound, as for the story video; none = silent

def _move(kind: str, n: int, w: int, h: int) -> str:
    """The camera move over n frames. Only our own numbers and these fixed words reach ffmpeg."""
    t = f"(on/{n - 1})"; e = f"({t}*{t}*(3-2*{t}))"      # eased 0..1
    z, x, y = "1.12", "(iw-iw/zoom)/2", "(ih-ih/zoom)/2"
    if kind == "back": z = f"1+0.14*(1-{t})*(1-{t})"
    elif kind == "in": z = f"1+0.14*{e}"
    elif kind in ("left", "right"): x = f"(iw-iw/zoom)*{e if kind == 'left' else f'(1-{e})'}"
    elif kind in ("up", "down"): y = f"(ih-ih/zoom)*{e if kind == 'up' else f'(1-{e})'}"
    elif kind == "orbit": z = f"1.1+0.04*sin(2*PI*{t})"; x = f"(iw-iw/zoom)*(0.5+0.45*cos(2*PI*{t}))"; y = f"(ih-ih/zoom)*(0.5+0.45*sin(2*PI*{t}))"
    elif kind == "fade": z = "1.04"
    v = f"zoompan=z='{z}':x='{x}':y='{y}':d={n}:s={w}x{h}:fps=25"
    if kind == "fade": v += f",fade=t=in:st=0:d=1,fade=t=out:st={n / 25 - 1:.2f}:d=1"
    return v + ",format=yuv420p"

def _one_of(allowed: range, want: int) -> int:
    """The whole number of `allowed` nearest to what was asked: only our own numbers reach the video program's command line."""
    return next((v for v in allowed if v >= want), allowed[-1])

def moving(raw: bytes, sec: int, kind: str = "back", audio: str | None = None) -> bytes:
    from PIL import Image
    from .maker import SIDE_MAX
    from .render import FFMPEG
    if not FFMPEG: raise HTTPException(503, "Video isn't ready on this server yet. Save the picture instead.")
    try:
        im = Image.open(io.BytesIO(raw))
        if im.format != "PNG" or max(im.size) > SIDE_MAX or min(im.size) < 50: raise ValueError
        rgba = im.convert("RGBA")
    except Exception: raise HTTPException(422, "That picture can't be made into a video")
    flat = Image.new("RGB", rgba.size, "white"); flat.paste(rgba, mask=rgba.split()[3])
    k = min(W / flat.width, H / flat.height); w, h = _one_of(range(2, W + 1, 2), int(flat.width * k) // 2 * 2), _one_of(range(2, H + 1, 2), int(flat.height * k) // 2 * 2); n = _one_of(range(3, 11), sec) * 25
    with tempfile.TemporaryDirectory(prefix="lvphoto") as d:
        src, out = os.path.join(d, "p.png"), os.path.join(d, "out.mp4"); flat.resize((w * 3, h * 3)).save(src, "PNG")      # three times the size: the slow movement then has no small jumps
        move = _move(kind, n, w, h); fade = f"afade=t=out:st={max(0, n / 25 - 2):.2f}:d=2"
        cmd = ([FFMPEG, "-y", "-nostdin", "-i", src] + (["-stream_loop", "-1", "-i", audio] if audio else []) + ["-vf", move, "-frames:v", str(n), "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-movflags", "+faststart"]
               + (["-map", "0:v:0", "-map", "1:a:0", "-af", fade, "-t", f"{n / 25:.2f}", "-c:a", "aac", "-b:a", "128k"] if audio else ["-an"]) + ["-metadata", "title=Made with LoopVib", out])
        try: subprocess.run(cmd, check=True, timeout=90, capture_output=True)
        except (subprocess.SubprocessError, OSError): raise HTTPException(503, "The video couldn't be made just now. Try again, or save the picture.")
        with open(out, "rb") as f: return f.read()

@router.post("/maker/photo/video")
def photo_video(b: PhotoVideoIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    from .maker import PNG_MAX_B64, tool_on
    from .realtime import feature
    if not feature(db, u, "photoVideo") or not tool_on(db, u, "photo"): raise HTTPException(404, "Not available")
    if len(b.png) > PNG_MAX_B64: raise HTTPException(413, "Too large. Use a smaller picture.")
    try: raw = base64.b64decode(b.png, validate=True)
    except (binascii.Error, ValueError): raise HTTPException(422, "That picture can't be made into a video")
    audio, credit = library_sound(db, u, b.sound) if b.sound else (None, None)
    return {"mp4": base64.b64encode(moving(raw, b.sec, b.move, audio)).decode(), "seconds": b.sec, "move": b.move, "sound": bool(audio), "soundCredit": credit}


class DraftIn(BaseModel): tool: Literal["story", "design"]; idea: str = Field(min_length=8, max_length=600); lang: str | None = Field(default=None, max_length=10)
WHAT = {"story": ("script", 1200), "design": ("description", 300)}      # design: the "About you" lines of a resume, the one long field a draft can help with

def raji_may(db: Session, u: M.User, tool: str) -> bool:
    from .maker import tool_on
    from .realtime import feature
    from .rji_ai import on_for
    return bool(feature(db, u, "makerRaji") and tool_on(db, u, tool) and on_for(db, u))

@router.post("/maker/raji/draft")
def raji_draft(b: DraftIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    if not raji_may(db, u, b.tool): raise HTTPException(404, "Not available")
    from .assistant import mask
    from .rji_ai import gate
    from .rji_content import _lang_for, draft
    g = gate(db, u, "chat"); idea, _ = mask(b.idea.strip()); kind, most = WHAT[b.tool]
    d = draft(db, u, g["tier"], kind, idea, _lang_for(db, u, idea, b.lang)); made = d["source"] != "rules"
    return {"text": d["text"][:most], "source": d["source"], "aiMade": made, "label": "RAJI",
            "note": "RAJI's draft. Read it and change it: nothing is made until you save." if made else "These are your own words, put in order. Change them as you like."}
