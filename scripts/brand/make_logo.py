#!/usr/bin/env python3
"""LoopVib logo (the owner's redesign of 19 Dec 2026): the open white ring with the yellow dot, as in mobile/assets/icon.png.

Run from the repo root:  python3 scripts/brand/make_logo.py        (needs rsvg-convert and ImageMagick's `magick`, nothing else)
It draws brand/*.svg and the festival icons. The other icon files (icon.png, the splash, the notification mark, the websites) hold this same logo already and are not touched here.
The ring is never bent, covered or turned: on a festival icon only the ground behind it changes."""
import base64, os, subprocess, tempfile

BLUE, DOT = "#2F6BFF", "#FFB21E"
ARC = "M431.17 235.58A288 288 0 1 0 782.52 413.17"      # a circle of 288 round 512,512 in a box of 1024; it is open at the top right

def ring(ink="#fff", dot=DOT, edge=False):
    """The logo in the 1024 box, in the place and size it has in icon.png. edge: a soft dark line round it, for a ground with a drawing."""
    line = lambda w, c: f'<path d="{ARC}" fill="none" stroke="{c}" stroke-width="{w}" stroke-linecap="round"/>'
    soft = line(136, "#000") + '<circle cx="512" cy="512" r="136" fill="#000"/>'
    return (f'<g opacity=".34">{soft}</g>' if edge else "") + line(104, ink) + f'<circle cx="512" cy="512" r="120" fill="{dot}"/>'

def svg(body): return f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 1024 1024">{body}</svg>'

def png(src, out, px, colours):
    with tempfile.NamedTemporaryFile("w", suffix=".svg", delete=False) as f: f.write(src)
    subprocess.run(["rsvg-convert", "-w", str(px), "-h", str(px), f.name, "-o", out], check=True); os.unlink(f.name)
    subprocess.run(["magick", out, "-colors", str(colours), "-strip", "PNG8:" + out], check=True)      # few colours: a small file

def text(out, s):
    with open(out, "w") as f: f.write(s + "\n")

# Festival icons (26 Dec): the ground is this festival's own scene (mobile/assets/festival/<name>.jpg, drawn by backend/app/assets/live/g_fest.js; the light cloth of bihu.jpg is made darker by hand, or the white ring is lost on it).
FESTIVALS = "mobile/assets/festival/"
def on_ground(jpg):
    with open(jpg, "rb") as f: b = base64.b64encode(f.read()).decode()
    return svg(f'<image width="1024" height="1024" xlink:href="data:image/jpeg;base64,{b}"/>' + ring(edge=True))
def festivals():
    for n in sorted(os.listdir(FESTIVALS)):
        if not n.endswith(".jpg"): continue
        s = on_ground(FESTIVALS + n); png(s, f"mobile/assets/icon-{n[:-4]}.png", 1024, 128); png(s, f"{FESTIVALS}{n[:-4]}-small.png", 168, 96)

def main():
    text("brand/loopvib-mark.svg", svg(ring(BLUE))); text("brand/loopvib-icon.svg", svg(f'<rect width="1024" height="1024" rx="230" fill="{BLUE}"/>' + ring())); text("brand/loopvib-mark-one-colour.svg", svg(ring("#0E1C44", "#0E1C44")))
    festivals()

if __name__ == "__main__": main()
