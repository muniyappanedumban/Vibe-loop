"""A picture or a short film for "Make and send" (owner 16 Dec; switch makeSend, OFF): staff write the words, choose a photo if they like, and get the finished file. No paid service.
  POST /admin/make/draw {title, text, price, photo, size, colour, moving, sec}  ->  {png} or {mp4, seconds} as base64; the admin page adds it to the form like any other file, so the checks stay the same
Drawn with the same fonts as the guides (Indian letters join), moved by the ad pictures' own steps (ad_pictures.build). Nothing is kept here. Only the words that were written are on it: no price, offer or claim is added.
The photo: the person's own upload, or one a promotion already uses. Never somebody else's file."""
import base64, io, os, subprocess, tempfile
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .perms import perm

router = APIRouter(tags=["promotions"]); MKT = perm("marketing")
# ground, ink, accent, ink on the accent: lib/designKinds.ts LOOKS (no green anywhere)
LOOKS = {"sky": ("#FFFFFF", "#0E1838", "#2563EB", "#FFFFFF"), "indigo": ("#FFFFFF", "#1E1B4B", "#4F46E5", "#FFFFFF"), "rose": ("#FFF8FA", "#3B0A1E", "#BE123C", "#FFFFFF"), "saffron": ("#FFFBF2", "#3A2200", "#C2410C", "#FFFFFF"), "night": ("#0E1838", "#FFFFFF", "#60A5FA", "#0E1838")}
MOVES = {"drop": "Fall in", "zoom": "Slow zoom", "rise": "Rise", "pop": "Pop", "open": "Open up"}


class DrawIn(BaseModel):
    title: str = Field(min_length=2, max_length=120); text: str = Field("", max_length=160); price: str = Field("", max_length=24); photo: str | None = Field(None, max_length=200, pattern=r"^/media/[\w.-]+$")
    size: Literal["story", "post", "square", "wide"] = "wide"; colour: Literal["sky", "indigo", "rose", "saffron", "night"] = "sky"; moving: Literal["drop", "zoom", "rise", "pop", "open"] | None = None; sec: int = Field(6, ge=5, le=15)

def _photo(db: Session, a: M.User, url: str):
    from PIL import Image, ImageOps
    from . import image_limits, promotions as P, render  # noqa: F401  image_limits: a picture that is too big is refused
    mf = db.get(M.MediaFile, url.split("/")[-1].split(".")[0]); used = db.scalar(select(P.Promotion.id).where(P.Promotion.media["url"].as_string() == url).limit(1))
    if not mf or (mf.owner_id != a.id and not used) or mf.kind != "image" or mf.view_once: raise HTTPException(404, "Choose a photo of yours, or one from the library")
    if mf.scan_status != "clean": raise HTTPException(409, "This file is still being checked")
    path = render.path_of(url)
    if not path: raise HTTPException(404, "That photo isn't here any more")
    try: return ImageOps.exif_transpose(Image.open(path)).convert("RGBA")
    except (OSError, ValueError, Image.DecompressionBombError): raise HTTPException(422, "That photo can't be used")
    finally: render.release(path)

def layers(b: DrawIn, photo) -> dict:
    """base, photo, words and price as pictures of the same size, so that they can move one by one."""
    from PIL import Image, ImageDraw, ImageOps
    from .ad_pictures import SIZES
    from .shop_guide_film import _lines
    from .layer_export import _font
    W, H = SIZES[b.size]; bg, ink, acc, on = LOOKS[b.colour]; m = round(min(W, H) * .07); wide = b.size == "wide"; new = lambda: Image.new("RGBA", (W, H), (0, 0, 0, 0))      # noqa: E731
    base = Image.new("RGBA", (W, H), bg); d = ImageDraw.Draw(base); d.rectangle((0, 0, W, round(H * .018)), fill=acc); out = {"base": base}
    half = wide and photo; tx, tw = m, (round(W * .5) - m if half else W - 2 * m); u = min(W, H) / 720
    def fit(text: str, px: float, rows: int, least: float):
        f = _font(text)
        while True:
            f = f.font_variant(size=round(px)); ls = _lines(text, f, tw)
            if (len(ls) <= rows and all(f.getlength(x) <= tw for x in ls)) or px <= least: return f, ls[:rows], round(px * 1.35)
            px -= 2
    head = fit(b.title, 76 * u, 3, 34 * u); line = fit(b.text, 36 * u, 3, 24 * u) if b.text.strip() else None; cost = fit(b.price, 46 * u, 1, 26 * u) if b.price.strip() else None
    high = len(head[1]) * head[2] + (len(line[1]) * line[2] + round(14 * u) if line else 0) + (cost[2] + round(52 * u) if cost else 0)
    top = round((H - high) / 2) if half or not photo else H - m - high
    if photo:
        box = (round(W * .53), m, W - m, H - m) if half else (m, round(H * .018) + m // 2, W - m, top - m // 2); size = (box[2] - box[0], max(60, box[3] - box[1])); p = new(); pic = ImageOps.fit(photo, size); mask = Image.new("L", size, 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), round(32 * u), fill=255); p.paste(pic, box[:2], Image.composite(pic.split()[3], Image.new("L", size, 0), mask)); out["photo"] = p
    w = new(); d = ImageDraw.Draw(w); y = top
    for x in head[1]: d.text((tx, y), x, font=head[0], fill=ink, stroke_width=max(1, round(1.4 * u)), stroke_fill=ink); y += head[2]
    if line:
        y += round(14 * u)
        for x in line[1]: d.text((tx, y), x, font=line[0], fill=ink); y += line[2]
    out["words"] = w
    if cost:
        y += round(22 * u); c = new(); d = ImageDraw.Draw(c); d.rounded_rectangle((tx, y, tx + cost[0].getlength(cost[1][0]) + 56 * u, y + cost[2] + 18 * u), round(40 * u), fill=acc); d.text((tx + 28 * u, y + 7 * u), cost[1][0], font=cost[0], fill=on, stroke_width=1, stroke_fill=on); out["price"] = c
    return out

def _b64(im) -> str: f = io.BytesIO(); im.save(f, "PNG"); return base64.b64encode(f.getvalue()).decode()


@router.post("/admin/make/draw")
def draw(b: DrawIn, a: M.User = Depends(MKT), db: Session = Depends(get_db)):
    from PIL import Image
    from . import ad_pictures as AP, render
    from .realtime import feature
    from .shop_guide_film import draws
    if not feature(db, a, "makeSend"): raise HTTPException(403, "Make and send is switched off")
    if not draws(b.title + b.text + b.price): raise HTTPException(503, "These letters can't be drawn on this server yet. Add a finished picture instead")
    photo = _photo(db, a, b.photo) if b.photo else None; db.commit(); ls = layers(b, photo)      # nothing is held while it is drawn
    if not b.moving:
        im = ls["base"]
        for k in ("photo", "words", "price"): im = Image.alpha_composite(im, ls[k]) if k in ls else im
        return {"png": _b64(im.convert("RGB"))}
    if not render.FFMPEG: raise HTTPException(503, "Films aren't ready on this server yet. Make a picture instead")
    v = AP.VideoIn(layers=AP.Layers(**{k: _b64(x) for k, x in ls.items()}), size=b.size, effect=b.moving, sec=b.sec)
    if not AP._one.acquire(timeout=20): raise HTTPException(503, "Another video is being made. Please try again in a moment")
    try:
        with tempfile.TemporaryDirectory(prefix="lvmake") as d:
            try: subprocess.run(AP.build(v, d, None, None), check=True, timeout=150, capture_output=True)
            except (subprocess.SubprocessError, OSError): raise HTTPException(503, "The film couldn't be made just now. Try again, or make a picture")
            with open(os.path.join(d, "out.mp4"), "rb") as f: return {"mp4": base64.b64encode(f.read()).decode(), "seconds": v.sec}
    finally: AP._one.release()
