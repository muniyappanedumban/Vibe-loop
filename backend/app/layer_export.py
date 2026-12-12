"""R187 layers burned into an exported photo (features.exportLayers, OFF): text and image overlays (logos, stickers saved as pictures)
drawn onto the picture at the pixels placement.place() gives, the same rule the app's preview uses. Before this nothing was baked
(layers.py): a saved or shared photo came without its text. Pillow only (already installed); fonts are app/assets/fonts (Noto, OFL).

Sizing is one rule for every kind: the layer's box is `size` × width × `scale` wide; an image keeps its own height/width, a text line
is drawn large and fitted to that width, so a word never overflows its box. Then the box turns about its centre by `rot`."""
import os, tempfile
from fastapi import APIRouter, Depends, HTTPException, Query
from PIL import Image, ImageOps, ImageDraw, ImageFont
from . import image_limits  # noqa: F401  (sets the pixel limit for every picture opened)
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from . import models as M
from .placement import place
from .security import current_user

router = APIRouter(tags=["layer-export"])
BASE["features"].setdefault("exportLayers", False)
META.setdefault("exportLayers", ("glow", "vibeloop7", "normal", []))   # R187: anchors/sizes/image layers, and layers burned into exports, OFF
BASE["features"].setdefault("drawLayers", False)
META.setdefault("drawLayers", ("glow", "vibeloop7", "normal", ["exportLayers"]))   # R187 DRAW: strokes and shapes on a picture (layers.py, _draw_tile), OFF
MAX_SIDE = 4096       # a bigger photo is drawn at this size: memory stays bounded on a small server

FONT_DIR = os.path.join(os.path.dirname(__file__), "assets", "fonts")
DRAW_PX = 160          # text is drawn this tall, then scaled into its box: sharp at every export size


def _font(text: str) -> ImageFont.FreeTypeFont:
    from .timeline_render import SCRIPTS
    name = next((f for rx, f in SCRIPTS if rx.search(text)), "NotoSans-Regular.ttf")
    path = os.path.join(FONT_DIR, name)
    return ImageFont.truetype(path if os.path.exists(path) else os.path.join(FONT_DIR, "NotoSans-Regular.ttf"), DRAW_PX)


def _hex(c: str, alpha: int = 255) -> tuple[int, int, int, int]:
    c = (c or "#FFFFFF").lstrip("#"); return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), alpha) if len(c) == 6 else (255, 255, 255, alpha)


def _text_tile(layer: dict) -> Image.Image:
    text = str(layer.get("value", ""))[:40]; f = _font(text)
    l, t, r, b = f.getbbox(text); pad = DRAW_PX // 10
    tile = Image.new("RGBA", (max(1, r - l + 2 * pad), max(1, b - t + 2 * pad)), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)
    if layer.get("outline"): d.text((pad - l, pad - t), text, font=f, fill=_hex(layer.get("color")), stroke_width=DRAW_PX // 16, stroke_fill=(0, 0, 0, 220))
    else: d.text((pad - l, pad - t), text, font=f, fill=_hex(layer.get("color")))
    return tile


DRAW_W = 1200      # a drawing is drawn at this width, then scaled into its box like text: sharp at every export size


def _stroke(tile: Image.Image, st: dict) -> None:
    """One stroke onto the tile. Drawn alone and composited over the part of the tile it touches, so its opacity is its own."""
    import math
    W, H = tile.size; tool = st.get("tool")
    if tool not in ("pen", "marker", "highlighter", "line", "arrow", "circle", "rect"): return
    pts = [(float(x) * W, float(y) * H) for x, y in st.get("points") or []]
    if len(pts) < 2: return
    c = _hex(st.get("color")); op = max(0.0, min(1.0, float(st.get("opacity", 1))))
    alpha = round(255 * op * (0.4 if tool == "highlighter" else 1.0))         # a highlighter lays a 40% veil over what is under it
    width = max(1, round(float(st.get("width", 0.01)) * DRAW_W)); r = width / 2
    fill = (c[0], c[1], c[2], alpha)
    pad = 4 * width + 0.06 * W                                                 # covers an arrow head and the widest line
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    x0, y0 = max(0, int(min(xs) - pad)), max(0, int(min(ys) - pad))
    x1, y1 = min(W, int(max(xs) + pad) + 1), min(H, int(max(ys) + pad) + 1)
    if x1 <= x0 or y1 <= y0: return
    q = [(x - x0, y - y0) for x, y in pts]
    sub = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0)); d = ImageDraw.Draw(sub)
    (ax, ay), (bx, by) = q[0], q[-1]
    if tool in ("pen", "marker", "highlighter"):
        d.line(q, fill=fill, width=width, joint="curve")
        for x, y in (q[0], q[-1]): d.ellipse([x - r, y - r, x + r, y + r], fill=fill)       # round ends
    elif tool == "line":
        d.line([(ax, ay), (bx, by)], fill=fill, width=width)
        for x, y in ((ax, ay), (bx, by)): d.ellipse([x - r, y - r, x + r, y + r], fill=fill)
    elif tool == "arrow":
        d.line([(ax, ay), (bx, by)], fill=fill, width=width)
        ang = math.atan2(by - ay, bx - ax); head = max(4 * width, 0.05 * W)              # two wings, 150 degrees back from the shaft
        for turn in (2.618, -2.618):
            d.line([(bx, by), (bx + head * math.cos(ang + turn), by + head * math.sin(ang + turn))], fill=fill, width=width)
    elif tool == "circle":
        d.ellipse([min(ax, bx), min(ay, by), max(ax, bx), max(ay, by)], outline=fill, width=width)
    elif tool == "rect":
        d.rectangle([min(ax, bx), min(ay, by), max(ax, bx), max(ay, by)], outline=fill, width=width)
    base = tile.crop((x0, y0, x1, y1))
    tile.paste(Image.alpha_composite(base, sub), (x0, y0))


def _draw_tile(layer: dict) -> Image.Image:
    """A drawing layer: its strokes on a transparent tile of its own shape (aspect = height / width), in list order."""
    a = max(0.2, min(5.0, float(layer.get("aspect") or 1)))
    tile = Image.new("RGBA", (DRAW_W, max(1, round(DRAW_W * a))), (0, 0, 0, 0))
    for st in layer.get("strokes") or []:
        if isinstance(st, dict): _stroke(tile, st)
    return tile


def tile_for(layer: dict, open_image) -> Image.Image | None:
    """The layer drawn at its own size, before placing. open_image(src) -> a PIL image for an image layer (the caller checks ownership)."""
    k = layer.get("kind")
    if k == "text": return _text_tile(layer)
    if k == "draw": return _draw_tile(layer)
    if k == "image":
        im = open_image(layer.get("src"))
        if im is None: return None
        try: return im.convert("RGBA")          # a copy
        finally:
            if getattr(im, "filename", ""): im.close()     # a picture opened from a file: its handle is closed at once
    return None          # emoji, VibeMoji, art and moving themes stay drawn by the app; they are named in the export's `skipped`


def own_picture(db, owner_id: str, src) -> "M.MediaFile | None":
    """The ONE rule for a picture drawn as a layer, in photo and video exports alike: the author's own upload, a picture, scanned
    clean. Never another person's file, public or not (bg vibeloop8's read of ff96732a7)."""
    f = db.get(M.MediaFile, str(src or "").split("/")[-1].split(".")[0])
    return f if f and f.owner_id == owner_id and f.kind == "image" and f.scan_status == "clean" else None


# The app's simple lenses (mobile/src/components/Lens.tsx LENSES): `t` a flat tint, `g` a top-to-bottom wash, drawn the same way here.
# tests/test_layer_export.py checks every entry against Lens.tsx, so the saved photo can't drift from the preview. The special lenses
# (Golden Hour, Noir, frames, blur, zoom…) have their own renderers in the app and stay named in `notApplied`.
LENS_TINT = {"chai": "rgba(176,112,60,0.28)", "mint": "rgba(80,220,180,0.22)", "blush": "rgba(255,150,180,0.24)",
             "arctic": "rgba(170,220,255,0.30)", "matcha": "rgba(150,190,90,0.26)", "citrus": "rgba(255,200,40,0.24)",
             "lilac": "rgba(190,160,255,0.28)", "slate": "rgba(60,70,90,0.35)", "peach": "rgba(255,180,140,0.28)",
             "volt": "rgba(212,255,63,0.18)", "cocoa": "rgba(90,50,30,0.32)", "portrait": "rgba(255,200,180,0.16)",
             "natural": "rgba(255,245,230,0.10)", "softblur": "rgba(255,255,255,0.10)"}
LENS_GRAD = {"dusk": ("rgba(255,120,80,0.30)", "rgba(80,60,160,0.35)"), "velvet": ("rgba(40,20,80,0.15)", "rgba(20,10,40,0.55)"),
             "sunburst": ("rgba(255,210,80,0.40)", "rgba(255,120,60,0.05)"), "ocean": ("rgba(10,80,160,0.10)", "rgba(10,40,90,0.50)"),
             "ember": ("rgba(255,60,30,0.05)", "rgba(255,90,20,0.40)"), "aurora": ("rgba(80,255,200,0.25)", "rgba(120,80,255,0.25)"),
             "rosegold": ("rgba(255,190,170,0.30)", "rgba(200,140,120,0.20)"), "midnight": ("rgba(0,0,0,0)", "rgba(5,5,25,0.65)"),
             "cinematic": ("rgba(0,120,140,0.28)", "rgba(255,140,60,0.22)"), "hushglow": ("rgba(20,184,166,0.26)", "rgba(236,72,153,0.26)"),
             "lightleak": ("rgba(255,120,40,0.45)", "rgba(255,200,80,0.10)", "rgba(0,0,0,0)"), "diwali": ("rgba(255,170,0,0.32)", "rgba(180,40,20,0.30)"),
             "holi": ("rgba(255,60,160,0.26)", "rgba(60,200,255,0.22)", "rgba(255,220,0,0.22)"), "pongal": ("rgba(255,200,40,0.28)", "rgba(120,180,40,0.22)"),
             "onam": ("rgba(255,215,120,0.26)", "rgba(60,140,60,0.20)"), "ugadi": ("rgba(160,220,80,0.24)", "rgba(255,180,60,0.22)"),
             "eid": ("rgba(20,90,80,0.30)", "rgba(230,200,120,0.24)")}


def _rgba(c: str) -> tuple[float, float, float, float]:
    r, g, b, a = (float(x) for x in c[c.index("(") + 1:c.index(")")].split(","))
    return r, g, b, a


def lens_overlay(size: tuple[int, int], lens: str | None) -> Image.Image | None:
    """The app's overlay for a simple lens, at its strength ("key@0.6" as lib/recipe.parseLens). None = not a simple lens."""
    key, strength = (lens or ""), 1.0
    if "@" in key:
        k, _, v = key.rpartition("@")
        try: key, strength = k, min(1.0, max(0.0, float(v)))
        except ValueError: key = k
    W, H = size
    if key in LENS_TINT:
        r, g, b, a = _rgba(LENS_TINT[key]); return Image.new("RGBA", size, (round(r), round(g), round(b), round(255 * a * strength)))
    if key in LENS_GRAD:
        top, bottom = (_rgba(c) for c in LENS_GRAD[key])
        col = Image.new("RGBA", (1, H)); px = col.load()
        for y in range(H):
            t = y / max(1, H - 1); px[0, y] = tuple(round(top[i] + (bottom[i] - top[i]) * t) for i in range(3)) + (round(255 * strength * (top[3] + (bottom[3] - top[3]) * t)),)
        return col.resize(size)
    return None


def apply_edit(img: Image.Image, edit: dict | None) -> tuple[Image.Image, list[str]]:
    """R187 G6: a photo's Darkroom edit (routes_signature.PhotoEdit) applied to the pixels, in the order the app's preview shows it
    (components/EditedMedia.tsx): turn clockwise by `rotate`, mirror when `flip`, cut out `crop` (parts of that turned and mirrored
    picture), then a simple lens, then `light` as the same overlay (white at light*0.8, black at -light*0.9). → (image, what was not applied: a lens
    `filter` is the app's colour overlay and is named, not guessed)."""
    from PIL import ImageOps
    e = edit or {}; out = img.convert("RGBA"); left: list[str] = []
    rot = int(e.get("rotate", 0) or 0) % 360
    if rot: out = out.rotate(-rot, expand=True)
    if e.get("flip"): out = ImageOps.mirror(out)
    c = e.get("crop")
    if isinstance(c, dict):
        W, H = out.size
        x0, y0 = round(float(c.get("x", 0)) * W), round(float(c.get("y", 0)) * H)
        x1, y1 = round((float(c.get("x", 0)) + float(c.get("w", 1))) * W), round((float(c.get("y", 0)) + float(c.get("h", 1))) * H)
        out = out.crop((max(0, x0), max(0, y0), min(W, x1), min(H, y1)))
    if e.get("filter"):          # the lens first, then the light veil above it: the preview's stacking (EditedMedia.tsx)
        veil = lens_overlay(out.size, e["filter"])
        if veil is None: left.append("filter")          # a special lens: the app draws it; named, not guessed
        else: out = Image.alpha_composite(out, veil)
    light = float(e.get("light", 0) or 0)
    if light:
        veil = Image.new("RGBA", out.size, (255, 255, 255, round(255 * light * 0.8)) if light > 0 else (0, 0, 0, round(255 * -light * 0.9)))
        out = Image.alpha_composite(out, veil)
    return out, left


def tile_placed(layer: dict, W: int, H: int, open_image=lambda v: None) -> tuple[Image.Image, int, int] | None:
    """The layer drawn at its final pixel size and turn, and the top-left corner where it goes on a W×H picture or video frame.
    Photo export (burn) and video export (timeline_render overlays) both use this, so the two can never disagree."""
    tile = tile_for(layer, open_image)
    if tile is None or not tile.width or not tile.height: return None
    p = place(layer, W, H, tile.height / tile.width)
    tile = tile.resize((max(1, round(p["w"])), max(1, round(p["h"]))), Image.Resampling.LANCZOS)
    if layer.get("flipX"): tile = ImageOps.mirror(tile)                 # R187: in the layer's own frame, so a flip turns with it
    if layer.get("flipY"): tile = ImageOps.flip(tile)
    if (o := layer.get("opacity")) is not None and float(o) < 1:
        tile = tile.convert("RGBA"); a = tile.getchannel("A").point(lambda v: round(v * max(0.0, float(o)))); tile.putalpha(a)
    if p["rot"]: tile = tile.rotate(-p["rot"], resample=Image.Resampling.BICUBIC, expand=True)     # clockwise, as on screen
    return tile, round(p["cx"] - tile.width / 2), round(p["cy"] - tile.height / 2)


def burn(base: Image.Image, layers: list[dict], open_image=lambda v: None) -> tuple[Image.Image, list[int]]:
    """The picture with its layers on it, in list order (later on top). → (image, indexes of layers that could not be drawn)."""
    out = base.convert("RGBA"); W, H = out.size; skipped = []
    for i, layer in enumerate(layers or []):
        t = tile_placed(layer, W, H, open_image)
        if t is None: skipped.append(i); continue
        out.alpha_composite(t[0], (t[1], t[2]))
    return out, skipped


@router.post("/posts/{pid}/export-photo")
def export_photo(pid: str, item: int = Query(0, ge=0, lt=20), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The author's own photo with its layers on it, as a new private file (download it, or post it as a new Drop). → {url, skipped}"""
    from .realtime import feature
    if feature(db, u, "exportLayers") is not True: raise HTTPException(404, "Not available")
    p = db.get(M.Post, pid[:40])
    if not p or p.author_id != u.id or p.hidden: raise HTTPException(404, "Post not found")
    from .media_rights import _items
    its = _items(p)
    if item >= len(its): raise HTTPException(404, "No such photo")
    url = its[item].get("url") if isinstance(its[item], dict) else None
    mf = db.get(M.MediaFile, (url or "").split("/")[-1].split(".")[0])
    if not mf or mf.kind != "image" or mf.owner_id != u.id: raise HTTPException(400, "Only your own photos can be exported here")
    layers = [s for s in ((p.canvas or {}).get("stickers") or []) if isinstance(s, dict) and int(s.get("photo", 0) or 0) == item]
    eds = (p.canvas or {}).get("photos") or []; edit = eds[item] if item < len(eds) and isinstance(eds[item], dict) else None
    from .render import path_of, release, _new_media
    held: list = []
    def own_image(v):
        if not own_picture(db, u.id, v): return None          # only the author's own clean pictures
        q = path_of(v); held.append(q)
        return Image.open(q) if q else None
    src = path_of(url)
    if not src: raise HTTPException(404, "The photo file isn't here")
    fd, tmp = tempfile.mkstemp(suffix=".jpg"); os.close(fd)
    try:
        with Image.open(src) as im:
            im.thumbnail((MAX_SIDE, MAX_SIDE))
            edited, not_applied = apply_edit(im, edit)      # crop/turn/mirror/light first: the layers sit on the picture as shown
            out, skipped = burn(edited, layers, own_image)
        out.convert("RGB").save(tmp, "JPEG", quality=92)
        new, new_url = _new_media(db, u.id, tmp, "image", "image/jpeg", "jpg", mf)     # moves tmp into the media folder
        new.public = False      # private until the author posts or shares it, like every upload
        db.commit()
    finally:
        release(src); [release(q) for q in held]
        if os.path.exists(tmp): os.remove(tmp)                  # only left when something failed before the move
    return {"url": new_url, "skipped": skipped, "notApplied": not_applied}
