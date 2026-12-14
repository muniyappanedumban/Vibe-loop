"""The emojis our server can put into a picture (Magic Edit: Hush photos and ads): about 100, cut from Noto Color Emoji (SIL OFL) into
assets/fonts/emoji-subset.ttf. Posts and Blinks keep the phone's own full set, drawn live."""
import functools, os

PATH = os.path.join(os.path.dirname(__file__), "assets", "fonts", "emoji-subset.ttf")


@functools.lru_cache(maxsize=1)
def known() -> tuple[str, ...]:
    from fontTools.ttLib import TTFont
    with TTFont(PATH, lazy=True) as f: return tuple(chr(c) for c in sorted(f.getBestCmap()) if c > 0x2000 and c not in (0x200D, 0xFE0F))


def draw(v: str):
    from PIL import Image, ImageDraw, ImageFont
    c = v.replace("️", "")
    if c not in known(): return None
    im = Image.new("RGBA", (160, 160), (0, 0, 0, 0)); ImageDraw.Draw(im).text((10, 10), c, font=ImageFont.truetype(PATH, 109), embedded_color=True)
    box = im.getbbox(); return im.crop(box) if box else None
