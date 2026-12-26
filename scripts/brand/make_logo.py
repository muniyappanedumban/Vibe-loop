#!/usr/bin/env python3
"""LoopVib logo ("Loop with echo", picked by the owner on 13 Dec 2026): every icon file in the repo is made here from one drawing.

Run from the repo root:  python3 scripts/brand/make_logo.py        (needs rsvg-convert and ImageMagick's `magick`, nothing else)
The drawing: a tilted loop with two short echo lines. At 32 px and below the loop is thicker and one echo line is dropped, so it stays readable.
Change the drawing only here, then run this again; never edit the PNG files by hand."""
import os, subprocess, tempfile

A, B = "#2F6BFF", "#7C5CFF"          # Skyline accent → accent2 (mobile/src/theme/skyline.ts)

def mark(ink="#fff", small=False):
    """The mark alone in a 64 box (its centre is about 35,30)."""
    if small:
        return (f'<g transform="rotate(-24 30 36)"><rect x="10" y="24" width="40" height="24" rx="12" fill="none" stroke="{ink}" stroke-width="8.5"/></g>'
                f'<path d="M48 9q9 3 11 12" fill="none" stroke="{ink}" stroke-width="6.5" stroke-linecap="round"/>')
    return (f'<g transform="rotate(-24 30 36)"><rect x="10" y="24" width="40" height="24" rx="12" fill="none" stroke="{ink}" stroke-width="6.5"/></g>'
            f'<path d="M46 12q6 2 8 8M49 4q10 3 13 13" fill="none" stroke="{ink}" stroke-opacity=".72" stroke-width="4.5" stroke-linecap="round"/>')

def grad(a=A, b=B, gid="g"):
    return f'<defs><linearGradient id="{gid}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{a}"/><stop offset="1" stop-color="{b}"/></linearGradient></defs>'

def placed(scale, ink="#fff", small=False):
    """The mark centred in the 64 box at the given share of it."""
    return f'<g transform="translate(32 32) scale({scale}) translate(-35 -30)">{mark(ink, small)}</g>'

def svg(body, w=64, h=64): return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}">{body}</svg>'
def tile(a=A, b=B, rx=14.4, scale=0.72, small=False): return svg(grad(a, b) + f'<rect width="64" height="64" rx="{rx}" fill="url(#g)"/>' + placed(scale, small=small))
def square(a=A, b=B, scale=0.62): return tile(a, b, rx=0, scale=scale)                 # full-bleed: the phone rounds the corners
def bare(scale, ink="#fff", small=False): return svg(placed(scale, ink, small))       # see-through background
def gradient_mark(): return svg(grad() + placed(0.95, "url(#g)"))                      # the mark in the brand colours, for light and dark pages

def png(src, out, px):
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".svg", delete=False) as f: f.write(src)
    subprocess.run(["rsvg-convert", "-w", str(px), "-h", str(px), f.name, "-o", out], check=True); os.unlink(f.name)
    subprocess.run(["magick", out, "-strip", out], check=True)

def text(out, s): 
    with open(out, "w") as f: f.write(s + "\n")

# Alternate app icons keep their own colours (sampled from the earlier files); only the mark changes.
ALT = {"night": ("#0E1838", "#0E1838"), "sunrise": ("#FF8B3D", "#FFC83D"), "pongal": ("#327E32", "#F5A725"), "holi": ("#D71B61", "#8F24A9"), "eid": ("#016A5D", "#25A599"),
       "onam": ("#AF6A01", "#317D31"), "diwali": ("#6D1D97", "#FC8D03"), "christmas": ("#C52828", "#8F1B1B"), "monsoon": ("#0F5A5A", "#3AF3F3"),
       # festivals of the states (26 Dec): the first two colours of each in backend/app/data/festivals.json
       "baisakhi": ("#A14F00", "#5E6B12"), "bathukamma": ("#A3195B", "#A65A00"), "bihu": ("#A3271E", "#5E6B12"), "chapcharkut": ("#A3271E", "#1F6B3A"), "chhath": ("#A84500",
       "#1E5AA8"), "durgapuja": ("#8E1B4B", "#C62828"), "easter": ("#7A4FB0", "#986800"), "ganeshchaturthi": ("#AD3E09", "#A3271E"), "gangaur": ("#B0243C", "#8F6500"),
       "gudipadwa": ("#A14F00", "#A3195B"), "gurpurab": ("#975200", "#1E4E8C"), "harela": ("#1F6B3A", "#8F6500"), "hornbill": ("#8E1B1B", "#3F3A34"), "karthigai": ("#9C4A00",
       "#6B2FB3"), "lohri": ("#A33B00", "#8F6500"), "losar": ("#A3271E", "#1E5AA8"), "lotus": ("#8A5A00", "#4F6D8F"), "navratri": ("#A3195B", "#B34A00"), "newyear": ("#5B3FD6",
       "#986800"), "nuakhai": ("#7A5200", "#1F6B3A"), "poilaboishakh": ("#B3202C", "#D65A1E"), "puthandu": ("#8A5A00", "#A3271E"), "raja": ("#A3195B", "#1F6B3A"), "rajyotsava":
       ("#A3271E", "#8F6500"), "rakhi": ("#B0243C", "#926D00"), "rathyatra": ("#A3271C", "#8A5A00"), "sankranti": ("#8F4A00", "#7A3E12"), "sarhul": ("#1F6B3A", "#A3271E"),
       "teej": ("#1F6B3A", "#A3195B"), "tricolour": ("#A74900", "#138808"), "ugadi": ("#A3271E", "#557F26"), "vishu": ("#806000", "#A3271E"), "wangala": ("#A33B00", "#1F6B3A")}

def main():
    text("brand/loopvib-mark.svg", gradient_mark()); text("brand/loopvib-icon.svg", tile()); text("brand/loopvib-mark-one-colour.svg", bare(0.95, "#0E1C44"))
    m = "mobile/assets/"
    png(square(), m + "icon.png", 1024); png(svg(grad() + '<rect width="64" height="64" fill="url(#g)"/>'), m + "android-icon-background.png", 1024)
    png(bare(0.5), m + "android-icon-foreground.png", 1024); png(bare(0.5), m + "android-icon-monochrome.png", 1024)      # inside Android's safe circle
    png(tile(scale=0.66), m + "splash-icon.png", 1024); png(tile(small=True), m + "favicon.png", 48); png(bare(0.76, small=True), m + "notification-icon.png", 96)
    for name, (a, b) in ALT.items(): png(square(a, b), f"{m}icon-{name}.png", 1024)
    png(bare(0.5), m + "icon-night-foreground.png", 1024); png(bare(0.5), m + "icon-sunrise-foreground.png", 1024)
    l = "landing/public/"
    text(l + "loopvib-mark.svg", tile()); text(l + "favicon.svg", tile(small=True)); png(tile(small=True), l + "favicon.png", 64)
    png(square(scale=0.6), l + "apple-touch-icon.png", 180); png(tile(), l + "loopvib-icon.png", 512)
    png(tile(small=True), "admin/public/favicon.png", 48)
    # The share picture of the public pages (backend/app/static/og.png, 1200×630).
    og = (grad() + '<rect width="1200" height="630" fill="url(#g)"/>' + f'<g transform="translate(80 90) scale(2.4)">{mark()}</g>'
          + '<g fill="#fff" font-family="Helvetica Neue, Helvetica, Arial, sans-serif"><text x="80" y="400" font-size="112" font-weight="700">LoopVib</text>'
          + '<text x="80" y="470" font-size="44">Share your world with Glow.</text><text x="80" y="526" font-size="44">Talk in private with Hush.</text></g>')
    with tempfile.NamedTemporaryFile("w", suffix=".svg", delete=False) as f: f.write(svg(og, 1200, 630))
    subprocess.run(["rsvg-convert", "-w", "1200", "-h", "630", f.name, "-o", "backend/app/static/og.png"], check=True); os.unlink(f.name)
    subprocess.run(["magick", "backend/app/static/og.png", "-strip", "backend/app/static/og.png"], check=True)

if __name__ == "__main__": main()
