"""Frame raw phone screenshots for the stores: LoopVib purple ground with light effects, headline, one line, a tilted
glass phone frame, feature chips and a tagline pill.

  python frame_shots.py                 reads raw/*.png with the lines in shots.json, writes
                                        en-IN/images/phone/NN-name.png (1080x1920, Google Play) and
                                        ../../ios/screenshots/6.7/NN-name.png (1290x2796, App Store) and ../../ios/screenshots/ipad-13/ (2048x2732)
  python frame_shots.py --only 04       one picture

shots.json: [{"file": "04-hush-chat.png", "title": "…", "line": "…", "pill": "…", "chips": ["Voice notes", "Video calls"]}, …]
The raw picture's status bar and navigation bar are cropped (top 3.5 %, bottom 4.8 %) so no OS chrome shows.
Needs Pillow (the vl1-tools venv has it). Brand ground, logo and text only; no real people, no other brands.
"""
from __future__ import annotations

import argparse
import json
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
RAW = HERE / "raw"
PLAY_OUT = HERE / "en-IN" / "images" / "phone"
IOS_OUT = HERE.parent.parent / "ios" / "screenshots" / "6.7"
IPAD_OUT = HERE.parent.parent / "ios" / "screenshots" / "ipad-13"
LOGO = HERE.parents[2] / "mobile" / "assets" / "icon.png"
SIZES = {"play": (1080, 1920), "ios": (1290, 2796), "ipad": (2048, 2732)}   # Play phone, iPhone 6.7", iPad 13"
FONT_BOLD = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
FONT_REG = "/System/Library/Fonts/Supplemental/Arial.ttf"
TOP, BOTTOM = 0.035, 0.048          # share of the raw picture cropped away (status bar, navigation bar)
ACCENTS = [(124, 92, 255), (255, 94, 180), (56, 189, 248), (255, 176, 64)]      # violet, pink, sky, amber


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default(size)


def ground(w: int, h: int, seed: int) -> Image.Image:
    """Deep navy to violet gradient, soft colour blooms, bokeh dots and thin rings: the LoopVib night look."""
    base = Image.new("RGB", (w, h))
    px = base.load()
    for y in range(h):
        t = y / h
        for x in range(w):
            s = x / w
            px[x, y] = (int(14 + 70 * t + 18 * s), int(10 + 16 * (1 - t) + 6 * s), int(58 + 120 * t - 14 * s))
    rnd = random.Random(seed)
    blooms = Image.new("RGBA", (w, h), (0, 0, 0, 0)); bd = ImageDraw.Draw(blooms)
    for i, (cx, cy, rad) in enumerate(((w * 0.9, h * 0.08, w * 0.45), (w * 0.05, h * 0.55, w * 0.42), (w * 0.85, h * 0.95, w * 0.5), (w * 0.5, h * 0.4, w * 0.3))):
        col = ACCENTS[(i + seed) % 3]
        bd.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=(*col, 90))
    blooms = blooms.filter(ImageFilter.GaussianBlur(w * 0.16))
    out = Image.alpha_composite(base.convert("RGBA"), blooms)
    deco = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(deco)
    for cx, cy, rad in ((w * 0.93, h * 0.13, w * 0.3), (w * 0.08, h * 0.72, w * 0.34), (w * 0.88, h * 0.86, w * 0.26)):
        d.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], outline=(190, 170, 255, 60), width=max(2, w // 420))
    for _ in range(26):     # bokeh
        r = rnd.uniform(w * 0.004, w * 0.016); cx, cy = rnd.uniform(0, w), rnd.uniform(h * 0.05, h)
        col = ACCENTS[rnd.randrange(len(ACCENTS))]
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(*col, rnd.randint(50, 130)))
    deco = deco.filter(ImageFilter.GaussianBlur(w * 0.003))
    return Image.alpha_composite(out, deco)


def wrap(draw: ImageDraw.ImageDraw, text: str, f: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for w_ in words:
        test = (cur + " " + w_).strip()
        if draw.textlength(test, font=f) <= max_w or not cur:
            cur = test
        else:
            lines.append(cur); cur = w_
    if cur:
        lines.append(cur)
    return lines


def phone(shot: Image.Image, width: int, radius: int, border: int) -> Image.Image:
    """The cropped screenshot inside a dark glass frame with a thin violet edge, as one RGBA layer."""
    sw, sh = shot.size
    scale = width / sw; tw, th = int(sw * scale), int(sh * scale)
    shot = shot.resize((tw, th), Image.LANCZOS)
    pad = border
    layer = Image.new("RGBA", (tw + 2 * pad, th + 2 * pad), (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
    d.rounded_rectangle([0, 0, tw + 2 * pad - 1, th + 2 * pad - 1], radius=radius + pad, fill=(14, 12, 34, 255), outline=(176, 156, 255, 255), width=max(2, pad // 4))
    mask = Image.new("L", (tw, th), 0); ImageDraw.Draw(mask).rounded_rectangle([0, 0, tw - 1, th - 1], radius=radius, fill=255)
    layer.paste(shot, (pad, pad), mask)
    # glass highlight across the top left
    gloss = Image.new("RGBA", layer.size, (0, 0, 0, 0)); gd = ImageDraw.Draw(gloss)
    gd.polygon([(0, 0), (layer.width * 0.55, 0), (0, layer.height * 0.32)], fill=(255, 255, 255, 26))
    return Image.alpha_composite(layer, gloss)


def _solve(m: list[list[float]], b: list[float]) -> list[float]:
    """Gaussian elimination for the 8x8 perspective system (no numpy needed)."""
    n = len(b); a = [row[:] + [b[i]] for i, row in enumerate(m)]
    for c in range(n):
        piv = max(range(c, n), key=lambda r: abs(a[r][c])); a[c], a[piv] = a[piv], a[c]
        for r in range(n):
            if r != c and a[c][c]:
                f = a[r][c] / a[c][c]; a[r] = [x - f * y for x, y in zip(a[r], a[c])]
    return [a[i][n] / a[i][i] for i in range(n)]


def tilt(layer: Image.Image, deg: float) -> Image.Image:
    """A small perspective tilt (right edge a little further away) so the phone stands in the picture."""
    w, h = layer.size
    k = math.sin(math.radians(deg)) * 0.5
    shrink = int(h * k * 0.5); ow = int(w * (1 - k * 0.25))
    target = [(0, 0), (ow - 1, shrink), (ow - 1, h - 1 - shrink), (0, h - 1)]       # where the corners land
    source = [(0, 0), (w - 1, 0), (w - 1, h - 1), (0, h - 1)]
    rows, rhs = [], []
    for (tx, ty), (sx, sy) in zip(target, source):
        rows.append([tx, ty, 1, 0, 0, 0, -sx * tx, -sx * ty]); rhs.append(sx)
        rows.append([0, 0, 0, tx, ty, 1, -sy * tx, -sy * ty]); rhs.append(sy)
    coeffs = _solve(rows, rhs)
    return layer.transform((ow, h), Image.PERSPECTIVE, coeffs, resample=Image.BICUBIC)


def frame(raw: Path, s: dict, size: tuple[int, int], seed: int) -> Image.Image:
    w, h = size
    img = ground(w, h, seed); d = ImageDraw.Draw(img)
    # logo + name
    y = int(h * 0.03); lx = int(w * 0.065); logo_px = int(w * 0.075)
    if LOGO.exists():
        logo = Image.open(LOGO).convert("RGBA").resize((logo_px, logo_px), Image.LANCZOS)
        mask = Image.new("L", (logo_px, logo_px), 0); ImageDraw.Draw(mask).rounded_rectangle([0, 0, logo_px, logo_px], radius=logo_px // 4, fill=255)
        img.paste(logo, (lx, y), mask)
    d.text((lx + logo_px + int(w * 0.02), y + logo_px * 0.12), "LoopVib", font=font(FONT_BOLD, int(w * 0.05)), fill=(255, 255, 255, 255))
    # headline + line, with a soft shadow
    f_head = font(FONT_BOLD, int(w * 0.07)); f_line = font(FONT_REG, int(w * 0.031))
    y = int(h * 0.095)
    for ln in wrap(d, s["title"], f_head, int(w * 0.88))[:2]:
        tw = d.textlength(ln, font=f_head); x = (w - tw) / 2
        d.text((x + 3, y + 4), ln, font=f_head, fill=(0, 0, 0, 110)); d.text((x, y), ln, font=f_head, fill=(255, 255, 255, 255))
        y += int(f_head.size * 1.14)
    y += int(h * 0.008)
    for ln in wrap(d, s["line"], f_line, int(w * 0.84))[:2]:
        tw = d.textlength(ln, font=f_line); d.text(((w - tw) / 2, y), ln, font=f_line, fill=(222, 214, 255, 255)); y += int(f_line.size * 1.3)
    # phone
    shot = Image.open(raw).convert("RGB"); sw, sh = shot.size
    shot = shot.crop((0, int(sh * TOP), sw, int(sh * (1 - BOTTOM))))
    pill_top = int(h * 0.93); chips = s.get("chips") or []
    chip_h = int(h * 0.05) if chips else 0
    top = y + int(h * 0.02); avail_h = pill_top - chip_h - int(h * 0.025) - top
    width = int(w * 0.58)
    layer = phone(shot, width, radius=int(w * 0.05), border=int(w * 0.016))
    if layer.height > avail_h:
        width = int(width * avail_h / layer.height); layer = phone(shot, width, radius=int(w * 0.05), border=int(w * 0.016))
    layer = tilt(layer, 6)
    x0 = (w - layer.width) // 2; y0 = top + (avail_h - layer.height) // 2
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0)); gd = ImageDraw.Draw(glow)
    gd.rounded_rectangle([x0 - w * 0.03, y0 - h * 0.01, x0 + layer.width + w * 0.03, y0 + layer.height + h * 0.02], radius=int(w * 0.09), fill=(140, 100, 255, 150))
    img = Image.alpha_composite(img, glow.filter(ImageFilter.GaussianBlur(w * 0.03)))
    shadow = Image.new("RGBA", (w, h), (0, 0, 0, 0)); sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle([x0 + w * 0.02, y0 + h * 0.02, x0 + layer.width + w * 0.02, y0 + layer.height + h * 0.03], radius=int(w * 0.07), fill=(0, 0, 0, 120))
    img = Image.alpha_composite(img, shadow.filter(ImageFilter.GaussianBlur(w * 0.02)))
    img.alpha_composite(layer, (x0, y0)); d = ImageDraw.Draw(img)
    # feature chips under the phone
    if chips:
        f_chip = font(FONT_BOLD, int(w * 0.024)); gap = int(w * 0.018)
        widths = [d.textlength(c, font=f_chip) + int(w * 0.07) for c in chips]
        x = (w - (sum(widths) + gap * (len(chips) - 1))) / 2; cy = pill_top - chip_h + int(h * 0.004); ch = int(f_chip.size * 2.1)
        for i, (c, cw) in enumerate(zip(chips, widths)):
            col = ACCENTS[(i + seed) % len(ACCENTS)]
            d.rounded_rectangle([x, cy, x + cw, cy + ch], radius=ch // 2, fill=(*col, 60), outline=(*col, 220), width=max(2, w // 480))
            d.ellipse([x + int(w * 0.02), cy + ch * 0.32, x + int(w * 0.02) + ch * 0.36, cy + ch * 0.68], fill=(*col, 255))
            d.text((x + int(w * 0.045), cy + ch * 0.3), c, font=f_chip, fill=(255, 255, 255, 255)); x += cw + gap
    # tagline pill
    f_pill = font(FONT_BOLD, int(w * 0.027)); pw = d.textlength(s["pill"], font=f_pill) + int(w * 0.12); ph = int(f_pill.size * 2.3)
    x1 = (w - pw) / 2; y1 = pill_top + int(h * 0.006)
    d.rounded_rectangle([x1, y1, x1 + pw, y1 + ph], radius=ph // 2, fill=(46, 32, 120, 235), outline=(186, 166, 255, 255), width=max(2, w // 400))
    d.text((x1 + int(w * 0.06), y1 + ph * 0.28), s["pill"], font=f_pill, fill=(255, 255, 255, 255))
    return img.convert("RGB")


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("--only", help="number prefix, e.g. 04"); a = ap.parse_args()
    shots = json.loads((HERE / "shots.json").read_text(encoding="utf-8"))
    made = 0
    for n, s in enumerate(shots):
        raw = RAW / s["file"]
        if not raw.exists() or (a.only and not s["file"].startswith(a.only)):
            continue
        for kind, size in SIZES.items():
            out_dir = {"play": PLAY_OUT, "ios": IOS_OUT, "ipad": IPAD_OUT}[kind]
            out_dir.mkdir(parents=True, exist_ok=True)
            out = out_dir / s["file"]
            frame(raw, s, size, n).save(out, "PNG", optimize=True)
            print(out, f"{out.stat().st_size // 1024} KB"); made += 1
    print(f"made {made} pictures")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
