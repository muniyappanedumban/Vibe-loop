"""Text, emoji and art placed over a photo: one validator for Drops (Post.canvas["stickers"]) and Blinks (KV "blink_look"/<id>, look_recipe).
Part 2 of filters adds how a text looks (anim, align, outline), our own drawings (kind "art") and a place tag. Those need features.lookRecipes;
the plain stickers of features.darkroom are exactly as before. Nothing is baked; older apps skip what they don't know.

A place tag is words the person typed or picked (a district or town): letters only, never coordinates, and never on a public post of an under-18."""
import re
from typing import Annotated, Literal
from fastapi import HTTPException
from pydantic import BaseModel, Field

HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
ART = ("marigold", "diya", "kolam", "lotus", "kite", "chai", "rain", "star",
       "sun", "hills", "palm", "tent", "train", "boat", "auto", "elephant", "parrot", "cat",
       "pongal", "holi", "rakhi", "crescent", "gopuram", "lighthouse", "arch", "fort", "houseboat", "bridge")   # L1009 festival stickies (tab vibeloop6), drawn the same way   # drawn in mobile/src/components/CanvasArt.tsx
THEME = ("petals", "rain", "diyas", "confetti", "stars", "grain")   # moving backgrounds over the picture, drawn live: mobile/src/components/Theme.tsx
EXTRA = ("anim", "align", "outline", "tag")
STYLED = ("font", "style", "color2")      # features.magicFonts: refused unless text_styles.allowed() says so
PLACED = ("anchor", "size", "src", "opacity", "flipX", "flipY")      # R187 (features.exportLayers, OFF): one placement rule (placement.py) for preview and export
MEDIA = re.compile(r"^/media/[\w.-]{1,60}$")
BLINK_MAX = 10


# R187 DRAW (features.drawLayers, OFF, needs exportLayers): vector strokes and shapes in the layer's own box, 0..1 of its width and height.
TOOLS = ("pen", "marker", "highlighter", "line", "arrow", "circle", "rect")
SHAPE_TOOLS = ("line", "arrow", "circle", "rect")      # exactly two points: the start and the end (or two corners)
UNIT = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
DRAW_POINTS = 4000      # all points of one drawing together: keeps the saved JSON small
MAX_POINTS_PER_STROKE = 400
MAX_STROKES_PER_LAYER = 200
DRAW_LAYERS_MAX = 10    # drawings on one photo; the total layers are capped by routes_signature.STICKERS_MAX


class Stroke(BaseModel):
    tool: Literal["pen", "marker", "highlighter", "line", "arrow", "circle", "rect"]
    color: str = "#000000"
    width: float = Field(default=0.01, ge=0.002, le=0.2, allow_inf_nan=False)      # a part of the layer's width
    opacity: float = Field(default=1, ge=0.05, le=1, allow_inf_nan=False)
    points: list[tuple[UNIT, UNIT]] = Field(min_length=2, max_length=MAX_POINTS_PER_STROKE)


class Sticker(BaseModel):
    kind: str = Field(pattern=r"^(emoji|moji|text|art|theme|image|draw|icon)$"); value: str = Field(min_length=1, max_length=40)   # image (R187): its short description, read aloud
    x: float = Field(ge=0, le=1, allow_inf_nan=False); y: float = Field(ge=0, le=1, allow_inf_nan=False)
    scale: float = Field(default=1, ge=0.3, le=4, allow_inf_nan=False); rot: float = Field(default=0, ge=-180, le=180, allow_inf_nan=False)
    color: str = "#FFFFFF"; photo: int = Field(default=0, ge=0, lt=20)
    anim: Literal["fade", "rise", "type", "pop", "wave"] | None = None
    align: Literal["left", "right"] | None = None      # none = centred, as before
    outline: Literal[True] | None = None
    tag: Literal["place"] | None = None
    font: str | None = Field(default=None, pattern=r"^([a-z]{2,20}|own:[0-9a-f]{24})$")      # text_styles.FONTS, or a font file of the person
    style: Literal["shadow", "glow", "label", "stacked", "curve"] | None = None
    color2: str | None = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")                    # a blend: from color to color2, left to right
    anchor: Literal["tl", "tc", "tr", "ml", "mc", "mr", "bl", "bc", "br"] | None = None     # R187: none = x/y is the centre, as before
    size: float | None = Field(default=None, ge=0.02, le=1, allow_inf_nan=False)              # R187: a part of the picture's width
    src: str | None = Field(default=None, max_length=80)                                       # R187: an image layer's own /media/ file
    opacity: float | None = Field(default=None, ge=0.05, le=1, allow_inf_nan=False)              # R187: none = fully visible
    flipX: Literal[True] | None = None; flipY: Literal[True] | None = None                         # R187: mirrored in the layer's own frame, before its turn
    strokes: list[Stroke] | None = Field(default=None, max_length=MAX_STROKES_PER_LAYER)                              # R187 DRAW: the drawing's strokes
    aspect: float | None = Field(default=None, ge=0.2, le=5, allow_inf_nan=False)                 # R187 DRAW: the box's height / width


def one_emoji(v: str) -> bool:
    from .routes_signature import one_emoji as f
    return f(v)

def place_ok(v: str) -> bool:
    """Words only: letters of any script, spaces, dots, hyphens, commas. No digits (a PIN code, a house number, coordinates)."""
    import unicodedata
    return bool(v.strip(" .,-'’")) and all(c in " .,-'’‌‍" or unicodedata.category(c)[0] in "LM" for c in v)

def check(items: list[Sticker], extras: bool, teen_public: bool = False, placed: bool = False, draw: bool = False, styled: dict | None = None) -> list[dict]:
    """What is stored. extras: features.lookRecipes for the author. teen_public: an under-18's post that anyone can see.
    placed: features.exportLayers (R187): anchors, sizes and image layers; off = refused, as before.
    draw: features.drawLayers (R187): a drawing layer (strokes and shapes); off = refused.
    styled: text_styles.allowed(): the fonts, styles and icons this person may use; None = refused, as before."""
    out = []
    for s in items:
        v = s.value.strip(); new = {k: getattr(s, k) for k in EXTRA if getattr(s, k) is not None}
        pl = {k: getattr(s, k) for k in PLACED if getattr(s, k) is not None}
        sy = {k: getattr(s, k) for k in STYLED if getattr(s, k) is not None}
        if sy or s.kind == "icon":
            from .text_styles import ICONS, OWN
            own = OWN.match(s.font or ""); ok = styled or {"fonts": (), "styles": (), "own": (), "blend": False, "icons": False}
            if sy and s.kind != "text": raise HTTPException(400, "Fonts and styles are for text")
            if s.kind == "icon" and (not ok["icons"] or v not in ICONS): raise HTTPException(400, "That icon isn't available")
            if s.font and not (own[1] in ok["own"] if own else s.font in ok["fonts"]): raise HTTPException(400, "That font isn't available")
            if (s.style and s.style not in ok["styles"]) or (s.color2 and not ok["blend"]): raise HTTPException(400, "That text style isn't available")
        if (pl or s.kind in ("image", "draw")) and not placed: raise HTTPException(400, "That layer isn't available")
        if (s.kind == "image") != bool(s.src) or (s.src and not MEDIA.match(s.src)): raise HTTPException(400, "An image layer is one of your own files")
        if not HEX.match(s.color): raise HTTPException(400, "Sticker colour must be #RRGGBB")
        if s.kind == "draw":
            if not draw: raise HTTPException(400, "That layer isn't available")
            if new or s.aspect is None or not s.strokes: raise HTTPException(400, "A drawing needs its strokes and its shape, and no text style")
            for st in s.strokes:
                if not HEX.match(st.color): raise HTTPException(400, "Stroke colour must be #RRGGBB")
                if st.tool in SHAPE_TOOLS and len(st.points) != 2: raise HTTPException(400, "A line, arrow or shape is two points")
            if sum(len(st.points) for st in s.strokes) > DRAW_POINTS: raise HTTPException(400, "This drawing has too many points")
            out.append({"kind": "draw", "value": v or "draw", "x": round(s.x, 4), "y": round(s.y, 4), "scale": s.scale, "rot": s.rot, "color": s.color, "photo": s.photo,
                        "aspect": s.aspect, **pl,
                        "strokes": [{"tool": st.tool, "color": st.color, "width": st.width, "opacity": st.opacity, "points": [[x, y] for x, y in st.points]} for st in s.strokes]})
            continue
        if not extras and (new or s.kind in ("art", "theme")): raise HTTPException(400, "That text style isn't available")
        if not v and extras: raise HTTPException(400, "A sticker needs a text")
        if s.kind == "moji" and not (v.isdigit() and 1 <= int(v) <= 1000): raise HTTPException(400, "Unknown VibeMoji")
        if s.kind == "emoji" and not one_emoji(v): raise HTTPException(400, "One emoji per sticker")
        if s.kind == "art" and v not in ART: raise HTTPException(400, "Unknown sticker")
        if s.kind == "theme" and (v not in THEME or new): raise HTTPException(400, "Unknown theme")
        if s.tag:
            if s.kind != "text" or not place_ok(v): raise HTTPException(400, "A place is the name of a town or district, letters only")
            if teen_public: raise HTTPException(400, "Place tags aren't available on public posts for under-18s")
        out.append({"kind": s.kind, "value": v, "x": round(s.x, 4), "y": round(s.y, 4), "scale": s.scale, "rot": s.rot, "color": s.color, "photo": s.photo, **new, **sy, **pl})
    if sum(x["kind"] == "theme" for x in out) > 1: raise HTTPException(400, "One theme per picture")
    for ph in {x.get("photo", 0) for x in out if x["kind"] == "draw"}:    # per photo: each picture keeps up to DRAW_LAYERS_MAX drawings
        if sum(x["kind"] == "draw" and x.get("photo", 0) == ph for x in out) > DRAW_LAYERS_MAX: raise HTTPException(400, f"At most {DRAW_LAYERS_MAX} drawings on one photo")
    return out

def words(stickers) -> str:
    """The text a person reads on the picture, for hidden words, reports and the data export."""
    return " ".join(str(s.get("value", "")) for s in stickers or [] if isinstance(s, dict) and s.get("kind") == "text") if isinstance(stickers, list) else ""

def post_words(canvas) -> str:
    c = canvas if isinstance(canvas, dict) else {}; cap = c.get("caption") if isinstance(c.get("caption"), dict) else {}
    return " ".join(x for x in (str(cap.get("text") or ""), words(c.get("stickers"))) if x)

def without_places(canvas: dict | None) -> dict | None:
    """For an under-18's post that becomes public."""
    st = (canvas or {}).get("stickers")
    if not isinstance(st, list) or not any(isinstance(s, dict) and s.get("tag") == "place" for s in st): return canvas
    return {**canvas, "stickers": [s for s in st if not (isinstance(s, dict) and s.get("tag") == "place")]}
