"""R187 layers burned into an exported photo (features.exportLayers, OFF): text and image overlays (logos, stickers saved as pictures)
drawn onto the picture at the pixels placement.place() gives, the same rule the app's preview uses. Before this nothing was baked
(layers.py): a saved or shared photo came without its text. Pillow only (already installed); fonts are app/assets/fonts (Noto, OFL).

Sizing is one rule for every kind: the layer's box is `size` × width × `scale` wide; an image keeps its own height/width, a text line
is drawn large and fitted to that width, so a word never overflows its box. Then the box turns about its centre by `rot`."""
import hashlib, json, os, tempfile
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
# R187 §20: saving is three permissions. What exists today stays ON; the edited copy is new, OFF.
for _k, _on, _needs in (("downloadOwnEdited", False, ["mediaDownloads", "exportLayers"]), ("downloadOwnOriginal", True, ["mediaDownloads"]), ("downloadOthers", True, ["mediaDownloads"])):
    BASE["features"].setdefault(_k, _on); META.setdefault(_k, ("glow", "vibeloop7", "normal", _needs))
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


def _styled_font(layer: dict, text: str) -> ImageFont.FreeTypeFont:
    """The chosen font (text_styles.FONTS, or the person's own file handed over as bytes in `_font`), unless it can't write these letters."""
    import io
    from .text_styles import font_path
    src = io.BytesIO(layer["_font"]) if layer.get("_font") else font_path(str(layer.get("font") or ""))
    if src is None: return _font(text)
    try:
        f = ImageFont.truetype(src, DRAW_PX); sizes = [f.getbbox(c) for c in {"\uffff", *text}]      # measured, not drawn
        if any(r - l > 4 * DRAW_PX or b - t > 4 * DRAW_PX for l, t, r, b in sizes): return _font(text)
        box = f.getmask("\uffff").getbbox(); blank = bytes(f.getmask("\uffff")) if box else b""
        return _font(text) if any(not c.isspace() and c.isalnum() and box and bytes(f.getmask(c)) == blank for c in text) else f
    except (OSError, ValueError): return _font(text)


def _blend(size: tuple[int, int], a: str, b: str) -> Image.Image:
    """From colour a to colour b, left to right."""
    w, h = size; x, y = _hex(a), _hex(b); row = Image.new("RGBA", (w, 1))
    row.putdata([tuple(round(x[i] + (y[i] - x[i]) * n / max(1, w - 1)) for i in range(3)) + (255,) for n in range(w)]); return row.resize((w, h))


TILE_MAX = 8_000_000      # pixels: 40 ordinary letters need under 4 million


def _styled_tile(layer: dict) -> Image.Image | None:
    """Text with a font, a style or a blend, drawn as the phone draws it (mobile/src/components/StyledText.tsx)."""
    import math
    from PIL import ImageChops, ImageFilter
    text = str(layer.get("value", ""))[:40]; f = _styled_font(layer, text); style = layer.get("style"); u = DRAW_PX; pad = u // 2
    l, t, r, b = f.getbbox(text); w, h = r - l + 2 * pad, b - t + 2 * pad; stroke = u // 16 if layer.get("outline") else 0
    if w * h * (1.12 if style == "curve" else 1) > TILE_MAX: return None      # checked before anything is drawn
    def mask(sw=0):
        m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).text((pad - l, pad - t), text, font=f, fill=255, stroke_width=sw); return m
    def paint(m, c, dx=0, dy=0): s = Image.new("RGBA", (w, h), (*_hex(c)[:3], 0)); s.putalpha(ImageChops.offset(m, dx, dy)); tile.alpha_composite(s)
    ink = layer.get("color") or "#FFFFFF"; light = sum(_hex(ink)[:3]) > 380; under = "#0E1838" if light else "#FFFFFF"
    tile = Image.new("RGBA", (w, h), (0, 0, 0, 0)); body = mask()
    if style == "label": ImageDraw.Draw(tile).rounded_rectangle([pad // 3, pad // 3, w - pad // 3, h - pad // 3], radius=u // 4, fill=_hex(under))
    if style == "shadow": paint(body, "#000000", u // 14, u // 14)
    if style == "stacked": paint(body, layer.get("color2") or "#FFD24A", 0, u // 7); paint(body, "#E4572E", 0, u // 14)
    if style == "glow":
        soft = body.filter(ImageFilter.GaussianBlur(u / 8)).point(lambda v: min(255, v * 2)); paint(soft, layer.get("color2") or "#7C5CFF")
    if stroke: paint(mask(stroke), "#000000")
    if layer.get("color2") and style not in ("stacked", "glow"): g = _blend((w, h), ink, layer["color2"]); g.putalpha(body); tile.alpha_composite(g)
    else: paint(body, ink)
    if style == "curve":      # the line is bent along an arc: each column of pixels moves down by how far it is from the middle
        deep = round(w * 0.12); out = Image.new("RGBA", (w, h + deep), (0, 0, 0, 0))
        for x in range(w): k = 2 * x / max(1, w - 1) - 1; out.paste(tile.crop((x, 0, x + 1, h)), (x, round(deep * (1 - math.sqrt(max(0.0, 1 - k * k * 0.96))))))
        tile = out
    box = tile.getchannel("A").getbbox(); return tile.crop(box) if box else tile


STICKER_DIR = os.path.join(os.path.dirname(__file__), "assets", "stickers")      # the app's own drawings and icons as pictures, made from CanvasArt.tsx and Icon.tsx


def _sticker_tile(layer: dict) -> Image.Image | None:
    k, v = layer.get("kind"), str(layer.get("value", ""))
    if k == "emoji":
        from .magic_emoji import draw
        return draw(v)
    p = os.path.join(STICKER_DIR, f"{k}-{v}.png")
    if not v.isalnum() or not os.path.exists(p): return None
    with Image.open(p) as im: t = im.convert("RGBA")
    if k == "icon": c = Image.new("RGBA", t.size, (*_hex(layer.get("color"))[:3], 0)); c.putalpha(t.getchannel("A")); return c
    return t


def natural(layer: dict) -> dict:
    """The size the phone shows this layer at (CanvasText: letters of 26 on a picture 360 wide, drawings 2.4 times that), never wider than the picture."""
    if layer.get("size") is not None: return layer
    k, scale = 26 / 360, float(layer.get("scale") or 1)
    if layer.get("kind") == "text": t = _text_tile(layer); size = t.width / DRAW_PX * k if t else 0.94 / scale
    else: size = k * (1.2 if layer.get("kind") == "emoji" else 2.4)
    return {**layer, "size": min(size, 0.94 / scale)}


def _text_tile(layer: dict) -> Image.Image | None:
    if any(layer.get(k) for k in ("font", "style", "color2")): return _styled_tile(layer)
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
    if k in ("emoji", "art", "icon"): return _sticker_tile(layer)
    return None          # VibeMoji, emojis outside our small set and moving themes stay drawn by the app; they are named in the export's `skipped`


def own_picture(db, owner_id: str, src) -> "M.MediaFile | None":
    """The ONE rule for a picture drawn as a layer, in photo and video exports alike: the author's own upload, a picture, scanned
    clean. Never another person's file, public or not (bg vibeloop8's read of ff96732a7)."""
    f = db.get(M.MediaFile, str(src or "").split("/")[-1].split(".")[0])
    return f if f and f.owner_id == owner_id and f.kind == "image" and f.scan_status == "clean" else None


# The app's simple lenses (mobile/src/components/Lens.tsx LENSES): `t` a flat tint, `g` a top-to-bottom wash, drawn the same way here.
# tests/test_layer_export.py checks every entry against Lens.tsx, so the saved photo can't drift from the preview. The special lenses
# (Neon Edge, Old Film, frames, blur, zoom…) have their own renderers in the app and stay named in `notApplied`.
LENS_TINT = {"chai": "rgba(176,112,60,0.28)", "mint": "rgba(80,220,180,0.22)", "blush": "rgba(255,150,180,0.24)",
             "arctic": "rgba(170,220,255,0.30)", "matcha": "rgba(150,190,90,0.26)", "citrus": "rgba(255,200,40,0.24)",
             "lilac": "rgba(190,160,255,0.28)", "slate": "rgba(60,70,90,0.35)", "peach": "rgba(255,180,140,0.28)",
             "volt": "rgba(212,255,63,0.18)", "cocoa": "rgba(90,50,30,0.32)", "portrait": "rgba(255,200,180,0.16)",
             "natural": "rgba(255,245,230,0.10)", "softblur": "rgba(255,255,255,0.10)", "noir": "rgba(20,20,24,0.48)"}
LENS_GRAD = {"warm": ("rgba(255,170,60,0.35)", "rgba(255,90,60,0.12)"), "cool": ("rgba(40,120,255,0.30)", "rgba(20,200,220,0.12)"), "dusk": ("rgba(255,120,80,0.30)", "rgba(80,60,160,0.35)"), "velvet": ("rgba(40,20,80,0.15)", "rgba(20,10,40,0.55)"),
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


def apply_edit(img: Image.Image, edit: dict | None, new_looks: bool = False) -> tuple[Image.Image, list[str]]:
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
        from . import look_pixels      # the filters of 26 Dec: real colour. new_looks: an old key is drawn with the look that took its place
        if (hit := look_pixels.apply(out, e["filter"], old=new_looks)):
            out, whole = hit
            if not whole: left.append("filter")
        elif (veil := lens_overlay(out.size, e["filter"])) is None: left.append("filter")          # a special lens: the app draws it; named, not guessed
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


def _parts(p: M.Post, item: int) -> tuple[list[dict], dict | None]:
    """The layers and the Darkroom edit that belong to one photo of a Drop."""
    canvas = p.canvas or {}; eds = canvas.get("photos") or []
    layers = [s for s in (canvas.get("stickers") or []) if isinstance(s, dict) and int(s.get("photo", 0) or 0) == item]
    return layers, eds[item] if item < len(eds) and isinstance(eds[item], dict) else None


def has_edit(p: M.Post, item: int, m: dict) -> bool:
    """Is there anything the original file doesn't show? Photos only: a video is rendered with its edits already."""
    if (m.get("kind") or "image") != "image": return False
    layers, edit = _parts(p, item)
    return bool(layers) or any(bool(v) for v in (edit or {}).values())


def edited_on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return feature(db, u, "exportLayers") is True and feature(db, u, "downloadOwnEdited") is True


def _render(db: Session, u: M.User, p: M.Post, item: int) -> tuple[M.MediaFile, str, list[int], list[str]]:
    """One of the author's own photos, with its edit and layers on it, as a new private file (not committed yet)."""
    from .media_rights import _items
    from .realtime import feature
    its = _items(p)
    if item >= len(its): raise HTTPException(404, "No such photo")
    url = its[item].get("url") if isinstance(its[item], dict) else None
    mf = db.get(M.MediaFile, (url or "").split("/")[-1].split(".")[0])
    if not mf or mf.kind != "image" or mf.owner_id != u.id: raise HTTPException(400, "Only your own photos can be exported here")
    layers, edit = _parts(p, item)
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
            im = ImageOps.exif_transpose(im); im.thumbnail((MAX_SIDE, MAX_SIDE))      # a phone's photo stands as the app shows it
            edited, not_applied = apply_edit(im, edit, feature(db, u, "trueFilters") is True)      # crop/turn/mirror/light first: the layers sit on the picture as shown
            out, skipped = burn(edited, layers, own_image)
        out.convert("RGB").save(tmp, "JPEG", quality=92)
        new, new_url = _new_media(db, u.id, tmp, "image", "image/jpeg", "jpg", mf)     # moves tmp into the media folder
        new.public = False      # private until the author posts or shares it, like every upload
        from .avatar_use import pass_on
        pass_on(db, u.id, new.id, *(x.get("value") for x in layers if str(x.get("value") or "").startswith("/media/")))      # pictures laid on it too
    finally:
        release(src); [release(q) for q in held]
        if os.path.exists(tmp): os.remove(tmp)                  # only left when something failed before the move
    return new, new_url, skipped, not_applied


def _stored(url: str) -> None:
    """With S3 storage the new file has to reach the bucket, or its link opens nothing."""
    from . import storage
    from .render import media_dir
    name = url.split("/")[-1]; storage.commit(os.path.join(media_dir(), name), name, "image/jpeg")


@router.post("/posts/{pid}/export-photo")
def export_photo(pid: str, item: int = Query(0, ge=0, lt=20), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The author's own photo with its layers on it, as a new private file (to post as a new Drop). → {url, skipped}"""
    from .realtime import feature
    if feature(db, u, "exportLayers") is not True: raise HTTPException(404, "Not available")
    p = db.get(M.Post, pid[:40])
    if not p or p.author_id != u.id or p.hidden: raise HTTPException(404, "Post not found")
    _, url, skipped, not_applied = _render(db, u, p, item); db.commit(); _stored(url)
    return {"url": url, "skipped": skipped, "notApplied": not_applied}


# A saved edited photo is one copy per photo, used again until the Drop changes, and gone a day after it was last asked for.
# KV editcopy/<post>:<item> = {owner, of, url, skipped, notApplied, at}. It doesn't count as the person's storage (wm_copy.own_files).
NS, KEEP = "editcopy", 86_400_000


def edited_copy(db: Session, u: M.User, p: M.Post, item: int) -> dict:
    from . import wm_copy
    from .kvutil import kv_lock
    from .media_rights import _items
    m = _items(p)[item]; mid = str(m.get("url") or "").split("/")[-1].split(".")[0]
    if not wm_copy.clean(db, mid): raise HTTPException(409, "This media can't be downloaded")
    of = hashlib.sha256(json.dumps([mid, *_parts(p, item)], sort_keys=True, default=str).encode()).hexdigest()
    r = kv_lock(db, NS, f"{p.id}:{item}"); v = r.value or {}
    if v.get("of") == of and v.get("url") and db.get(M.MediaFile, v["url"].split("/")[-1].split(".")[0]):
        r.value = {**v, "at": M.now_ms()}; db.commit(); return r.value
    new, url, skipped, not_applied = _render(db, u, p, item); new.scan_note = wm_copy.NOTE
    wm_copy._drop(db, v)
    r.value = {"owner": u.id, "of": of, "url": url, "skipped": skipped, "notApplied": not_applied, "at": M.now_ms()}; out = dict(r.value)
    db.commit(); _stored(url); return out


def sweep() -> int:
    from sqlalchemy import select
    from . import wm_copy
    from .db import SessionLocal
    from .kvutil import kv_ms
    with SessionLocal() as db:
        rows = db.scalars(select(M.KV).where(M.KV.ns == NS, kv_ms("at") < M.now_ms() - KEEP).limit(200).with_for_update(skip_locked=True)).all()
        for r in rows: wm_copy._drop(db, r.value); db.delete(r)
        db.commit(); return len(rows)
