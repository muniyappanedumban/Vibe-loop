"""L1706 media sharing: draw on a photo before sending it in a chat (features.chatMarkup, OFF by default).

The app uploads the photo as it does for any chat photo, then asks for a copy with the drawing burned in. The drawing uses the
R187 photo editor's strokes and the same renderer as photo exports (layer_export._draw_tile), so a pen, highlighter, arrow or
shape looks the same in a chat as on a post. Only the sender's own clean picture is drawn on; the copy is a new private file."""
import os, tempfile
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from PIL import Image
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from . import models as M
from .ratelimit import write_limit
from .layer_export import MAX_SIDE, _draw_tile, own_picture

router = APIRouter(tags=["chat-markup"])
BASE["features"].setdefault("chatMarkup", False)
META.setdefault("chatMarkup", ("hush", "vibeloop3", "normal", []))   # L1706: draw on a photo before sending it
BASE["features"].setdefault("chatPhotoLayers", False)
META.setdefault("chatPhotoLayers", ("hush", "vibeloop3", "normal", ["chatMarkup"]))   # CALLS_15DEC #12: text, stickers and emoji on a chat photo

Tool = Literal["pen", "marker", "highlighter", "line", "arrow", "circle", "rect"]

class StrokeIn(BaseModel):
    tool: Tool = "pen"
    color: str = Field(pattern=r"^#[0-9A-Fa-f]{6}$")
    width: float = Field(gt=0, le=0.2)              # a share of the picture's width
    opacity: float = Field(default=1, ge=0.05, le=1)
    points: list[tuple[float, float]] = Field(min_length=2, max_length=500)

class LayerIn(BaseModel):
    """CALLS_15DEC #12: a word, emoji or sticker put on by hand (the Studio's TouchLayers). x, y are 0..1 of the picture."""
    kind: Literal["text", "emoji", "art", "icon"]
    value: str = Field(min_length=1, max_length=200)
    x: float = Field(ge=0, le=1); y: float = Field(ge=0, le=1)
    scale: float = Field(default=1, ge=0.2, le=6); rot: float = Field(default=0, ge=-360, le=360)
    size: float | None = Field(default=None, gt=0, le=2)
    color: str | None = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")
    outline: bool | None = None; align: Literal["left", "right"] | None = None
    opacity: float | None = Field(default=None, ge=0.05, le=1)
    flipX: bool | None = None; flipY: bool | None = None

class MarkupIn(BaseModel):
    url: str = Field(max_length=300)
    strokes: list[StrokeIn] = Field(default_factory=list, max_length=40)
    layers: list[LayerIn] = Field(default_factory=list, max_length=30)


def burn_strokes(im: Image.Image, strokes: list[dict]) -> Image.Image:
    """The picture with the strokes on it. Points are 0..1 of the picture, so the drawing covers the whole photo."""
    out = im.convert("RGBA"); W, H = out.size
    pts_ok = [{**s, "points": [(min(1.0, max(0.0, x)), min(1.0, max(0.0, y))) for x, y in s["points"]]} for s in strokes]
    tile = _draw_tile({"aspect": H / W, "strokes": pts_ok}).resize((W, H), Image.LANCZOS)
    out.alpha_composite(tile)
    return out


@router.post("/media/markup")
def markup(b: MarkupIn, u: M.User = Depends(write_limit("trust_write")), db: Session = Depends(get_db)):
    """→ {url}: a new private copy of the sender's own photo with the drawing on it."""
    from .realtime import feature
    if feature(db, u, "chatMarkup") is not True: raise HTTPException(404, "Not available")
    if b.layers and feature(db, u, "chatPhotoLayers") is not True: raise HTTPException(404, "Words and stickers on a photo aren't available")
    if not b.strokes and not b.layers: raise HTTPException(422, "Draw or add something first")
    mf = own_picture(db, u.id, b.url)
    if not mf: raise HTTPException(400, "Only your own photo can be drawn on")
    from .render import path_of, release, _new_media
    src = path_of(b.url)
    if not src: raise HTTPException(404, "The photo file isn't here")
    fd, tmp = tempfile.mkstemp(suffix=".jpg"); os.close(fd)
    try:
        with Image.open(src) as im:
            im.thumbnail((MAX_SIDE, MAX_SIDE))
            out = burn_strokes(im, [s.model_dump() for s in b.strokes]) if b.strokes else im.convert("RGBA")
            if b.layers:
                from .layer_export import burn
                out, skipped = burn(out, [l.model_dump(exclude_none=True) for l in b.layers])   # no image layers: nothing else's file can be opened
                if skipped: raise HTTPException(422, "One of the stickers can't be added. Remove it and try again.")   # never a photo missing what the person saw
        out.convert("RGB").save(tmp, "JPEG", quality=92)
        new, new_url = _new_media(db, u.id, tmp, "image", "image/jpeg", "jpg", mf)
        new.public = False
        db.commit()
    finally:
        release(src)
        if os.path.exists(tmp): os.remove(tmp)
    return {"url": new_url}


# ---------- CALLS_15DEC #13: trim a video before sending it in a chat (features.chatVideoTrim, OFF) ----------
BASE["features"].setdefault("chatVideoTrim", False)
BASE["features"].setdefault("trayDrag", False)          # CALLS_15DEC #24: hold and drag a photo to a new place before sending or posting
META.setdefault("trayDrag", ("hush", "vibeloop3", "normal", []))
META.setdefault("chatVideoTrim", ("hush", "vibeloop3", "normal", []))

class ClipIn(BaseModel):
    url: str = Field(max_length=300)
    start: float = Field(ge=0, le=3600); end: float = Field(gt=0, le=3600)
    mute: bool = False
    coverAt: float | None = Field(default=None, ge=0, le=3600)     # a second of the kept part, for the cover picture
    layers: list[LayerIn] = Field(default_factory=list, max_length=30)   # words and stickers over the whole clip (also needs chatPhotoLayers)


def _words_on(vid: str, layers: list, out: list) -> str:
    """The clip with the words and stickers drawn over every frame: the layers are burned onto a see-through picture of the frame's size
    (the same burn as photos, so they sit where the person put them), then laid over the video. → the new file's path."""
    import json as _json, subprocess
    from .render import FFMPEG, FFPROBE, run
    from .layer_export import burn
    info = _json.loads(subprocess.run([FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "json", vid],
                                      capture_output=True, text=True, timeout=20).stdout or "{}")
    st = (info.get("streams") or [{}])[0]; W, H = int(st.get("width") or 0), int(st.get("height") or 0)
    if not W or not H: raise HTTPException(422, "This video couldn't be read")
    pic, skipped = burn(Image.new("RGBA", (W, H), (0, 0, 0, 0)), [l.model_dump(exclude_none=True) for l in layers])
    if skipped: raise HTTPException(422, "One of the stickers can't be added. Remove it and try again.")
    fd, png = tempfile.mkstemp(suffix=".png"); os.close(fd); out.append(png); pic.save(png)
    fd, done = tempfile.mkstemp(suffix=".mp4"); os.close(fd); out.append(done)
    run([FFMPEG, "-y", "-v", "error", "-i", vid, "-i", png, "-filter_complex", "[0:v][1:v]overlay=0:0:format=auto,format=yuv420p", "-c:v", "libx264",
         "-preset", "veryfast", "-crf", "23", "-c:a", "copy", "-movflags", "+faststart", done])
    return done


@router.post("/media/chat-clip")
def chat_clip(b: ClipIn, u: M.User = Depends(write_limit("trust_write")), db: Session = Depends(get_db)):
    """→ {url, cover?}: a new private copy of the sender's own clean video, cut to start..end, without sound when mute.
    The original stays as it was. The cover is a still from the kept part, also new and private."""
    from .realtime import feature
    if feature(db, u, "chatVideoTrim") is not True: raise HTTPException(404, "Not available")
    if b.end - b.start < 1: raise HTTPException(422, "Keep at least one second")
    if b.layers and feature(db, u, "chatPhotoLayers") is not True: raise HTTPException(404, "Words and stickers on a video aren't available")
    f = db.get(M.MediaFile, b.url.split("/")[-1].split(".")[0])
    if not f or f.owner_id != u.id or f.kind != "video" or f.scan_status != "clean": raise HTTPException(400, "Only your own video can be trimmed")
    if f.duration_sec and b.start >= f.duration_sec: raise HTTPException(422, "The start is after the end of the video")
    from .render import FFMPEG, FFmpegError, build_cmd, has_audio, path_of, poster_cmd, release, run, _new_media
    if not FFMPEG: raise HTTPException(503, "Trimming isn't available right now. Send the video as it is.")
    db.commit()      # cutting is slow: no connection is kept meanwhile
    src = path_of(b.url)
    if not src: raise HTTPException(404, "The video file isn't here")
    out = []
    try:
        fd, vid = tempfile.mkstemp(suffix=".mp4"); os.close(fd); out.append(vid)
        run(build_cmd(src, vid, {"trimStart": b.start, "trimEnd": b.end}, has_audio(src) and not b.mute))
        if b.layers: vid = _words_on(vid, b.layers, out)
        cover_url = None
        if b.coverAt is not None:
            fd, jpg = tempfile.mkstemp(suffix=".jpg"); os.close(fd); out.append(jpg)
            run(poster_cmd(vid, jpg, max(0.0, min(b.coverAt, b.end) - b.start)))
            c, cover_url = _new_media(db, u.id, jpg, "image", "image/jpeg", "jpg", f); c.public = False
        new, new_url = _new_media(db, u.id, vid, "video", "video/mp4", "mp4", f); new.public = False
        db.commit()
    except FFmpegError: raise HTTPException(422, "This video couldn't be trimmed. Send it as it is or try another.")
    finally:
        release(src)
        for p in out:
            if os.path.exists(p): os.remove(p)
    return {"url": new_url, **({"cover": cover_url} if cover_url else {})}
