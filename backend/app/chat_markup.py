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
