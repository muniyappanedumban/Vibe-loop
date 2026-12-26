"""Doodle stickers (features.doodleSnap, OFF; owner yes 26 Dec 2026): what a person draws with a finger becomes a sticker of their own, drawn here on a clear ground with a white edge. No model, nothing leaves this server.
Extends the photo stickers of social_more.py (same list, same limit; features.photoSticker must be on too). Clean shapes themselves are worked out on the phone (mobile/src/engines/shapes.ts).
  POST /media/doodle-sticker {ratio, strokes: [{color, width, tool, opacity, points}]} → the new sticker
  App settings: how strongly shapes are cleaned, whether stickers may be made, the most lines."""
import os
import secrets
from typing import Annotated, Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M, near_base as N
from .db import get_db
from .ratelimit import write_limit

KEY = "doodleSnap"
router = APIRouter(tags=["doodle"])
Unit = Annotated[float, Field(ge=0, le=1)]


class Line(BaseModel):
    color: str = Field(pattern=r"^#[0-9A-Fa-f]{6}$"); width: float = Field(gt=0, le=0.12); tool: Literal["pen", "marker", "highlighter", "line", "arrow", "circle", "rect"] = "pen"; opacity: float = Field(1, ge=0.1, le=1)
    points: list[Annotated[list[Unit], Field(min_length=2, max_length=2)]] = Field(min_length=2, max_length=1500)
class DrawIn(BaseModel): ratio: float = Field(1.25, ge=0.5, le=2); strokes: list[Line] = Field(min_length=1, max_length=200)

def draw(strokes: list[dict], ratio: float, side: int = 512):
    """The lines on a clear ground, cut to what was drawn, with a white edge around them."""
    from PIL import Image, ImageFilter
    from .layer_export import DRAW_W, _stroke
    tile = Image.new("RGBA", (DRAW_W, round(DRAW_W * ratio)), (0, 0, 0, 0))
    for s in strokes: _stroke(tile, s)
    box = tile.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox()
    if not box or max(box[2] - box[0], box[3] - box[1]) < 24: return None
    tile = tile.crop(box); k = (side - 40) / max(tile.size); tile = tile.resize((max(1, round(tile.width * k)), max(1, round(tile.height * k))), Image.LANCZOS)
    out = Image.new("RGBA", (tile.width + 40, tile.height + 40), (0, 0, 0, 0)); at = Image.new("L", out.size, 0); at.paste(tile.getchannel("A").point(lambda a: min(255, a * 3)), (20, 20))
    for _ in range(2): at = at.filter(ImageFilter.MaxFilter(9))
    white = Image.new("RGBA", out.size, (255, 255, 255, 255)); white.putalpha(at.filter(ImageFilter.GaussianBlur(1.1))); out.alpha_composite(white); out.alpha_composite(tile, (20, 20)); return out


@router.post("/media/doodle-sticker")
def make(b: DrawIn, u: M.User = Depends(write_limit("photo_sticker")), db: Session = Depends(get_db)):
    from . import render, storage
    from .kvutil import kv_lock
    from .social_more import MOST_STICKERS, STICK, _stickers, need
    from .user_app import setting
    N.need(db, u, KEY); need(db, u, "photoSticker")
    if setting(db, "defaults.engines.doodleStickers") is False: raise HTTPException(404, "Not available")
    most = N.count(db, u, "limits.doodleStrokes", 40, 5, 200)
    if len(b.strokes) > most: raise HTTPException(400, f"At most {most} lines")
    if len(N.get(db, STICK, u.id).get("ids") or []) >= MOST_STICKERS: raise HTTPException(409, f"Up to {MOST_STICKERS} stickers of your own. Remove one first")
    im = draw([s.model_dump() for s in b.strokes], b.ratio)
    if im is None: raise HTTPException(422, "Draw something a little bigger first")
    tmp = os.path.join(render.media_dir(), f"doodle-{secrets.token_hex(6)}.png"); im.save(tmp, "PNG", optimize=True)
    try: new, url = render._new_media(db, u.id, tmp, "image", "image/png", "png", None)
    finally:
        if os.path.isfile(tmp): os.unlink(tmp)
    new.public = False; new.name = "sticker.png"; db.flush(); row = kv_lock(db, STICK, u.id); ids = [new.id, *((row.value or {}).get("ids") or [])]; row.value = {"ids": ids[:MOST_STICKERS]}; db.commit()
    name = url.split("/")[-1]; storage.commit(os.path.join(render.media_dir(), name), name, "image/png"); return _stickers(db, u)[0]
