"""A guide of the shop as a video file, for sharing or for a store's own people (owner 16 Dec; part of shopGuides, OFF). The same drawings as in the app (assets/guides, made by
mobile/scripts/guide-art.mjs from guideArt.ts), the words of the person's language under them, put together by plain ffmpeg. Nothing is kept; no paid service, no sound.

    POST /shop/guides/{id}/film  ->  {"mp4": base64, "seconds", "lang"}      only a guide that is on for this person"""
import base64, json, os, subprocess, tempfile, threading
from functools import lru_cache
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from . import models as M, shop_admin as SA, shop_guides as G
from .db import get_db
from .ratelimit import write_limit

router = APIRouter(tags=["shop"])
ART = os.path.join(os.path.dirname(__file__), "assets", "guides"); W, H, FPS, IN = 720, 1080, 20, 2.2      # IN: seconds until everything in a scene stands still
NAVY, BLUE, RED = (14, 28, 68), (47, 107, 255), (200, 0, 19)
TAG = {"do": ("Do this", BLUE), "not": ("Not this", RED)}
_one = threading.BoundedSemaphore(1)      # the server is small: one film at a time

@lru_cache(maxsize=1)
def _films() -> dict:
    with open(os.path.join(ART, "films.json"), encoding="utf-8") as f: return json.load(f)
@lru_cache(maxsize=80)
def _thing(name: str, px: int):
    from PIL import Image
    return Image.open(os.path.join(ART, f"{name}.png")).convert("RGBA").resize((px, px), Image.LANCZOS)

def _lines(text: str, font, most: int) -> list[str]:
    out = [""]
    for w in text.split():
        t = f"{out[-1]} {w}".strip()
        if out[-1] and font.getlength(t) > most: out.append(w)
        else: out[-1] = t
    return out

def _words(d, text: str, x: int, y: int, px: int, colour, most: int, rows: int) -> int:
    """Writes the text in lines, smaller when it is long; where the next line would start."""
    from .layer_export import _font
    f = _font(text)
    while True:
        f = f.font_variant(size=px); ls = _lines(text, f, most)
        if len(ls) <= rows or px <= 24: break
        px -= 2
    for line in ls[:rows]: d.text((x, y), line, font=f, fill=colour); y += round(px * 1.45)
    return y

def draws(text: str) -> bool:
    """Indian letters join: they come out right only with the letter-joining part of the drawing library."""
    from PIL import features
    from .timeline_render import shaped
    return not shaped(text) or features.check("raqm")

def frames(g: dict, tags: dict):
    """The pictures, one after the other: (picture, how many times). g: a guide as the app gets it."""
    from PIL import Image, ImageDraw
    F = _films(); film = F["films"].get(g["scene"]) or F["films"][""]; k = W / 250; n = len(g["scenes"])
    for i, s in enumerate(g["scenes"]):
        f = film[i % len(film)]; layers = [*f["layers"], *([F["do"]] if s["kind"] == "do" else [F["no"]] if s["kind"] == "not" else [])]
        page = Image.new("RGB", (W, H), "white"); d = ImageDraw.Draw(page); d.rectangle((0, 0, W, W), fill=f["not"] if s["kind"] == "not" else f["bg"])
        for x in range(n): d.rounded_rectangle((24 + x * (W - 48) / n + 3, 18, 24 + (x + 1) * (W - 48) / n - 3, 26), 4, fill=BLUE if x <= i else "white")
        y = W + 26; tag = tags.get(s["kind"])
        if tag: y = _words(d, tag[0], 36, y, 34, tag[1], W - 72, 1) + 4
        _words(d, s["words"], 36, y, 42, NAVY, W - 72, 5 if not tag else 4)
        total = max(round(FPS * max(g["seconds"] / n, 2 + len(s["words"]) * 0.045)), round(FPS * IN) + 1)
        for t in range(round(FPS * IN)):
            im = page.copy()
            for j, l in enumerate(layers):
                q = min(1, max(0, (t / FPS - 0.12 - j * 0.38) / 0.42))
                if not q: continue
                e = 1 + 2.6 * (q - 1) ** 3 + 1.6 * (q - 1) ** 2; px = 100 * l["size"] * k; x, yy = l["x"] * k, l["y"] * k; m = l["move"]      # a little too far, then back: as in the app
                if m == "drop": yy -= 70 * k * (1 - e)
                elif m == "rise": yy += 60 * k * (1 - e)
                elif m in ("slide", "ride"): x -= 80 * k * (1 - e)
                else: x += px * (1 - e) / 2; yy += px * (1 - e) / 2; px *= max(e, 0.02)
                pic = _thing(l["name"], max(2, round(px))) if q == 1 else _thing(l["name"], round(100 * l["size"] * k)).resize((max(2, round(px)),) * 2); box = (round(x), round(yy))
                if box[1] + pic.height > W: pic = pic.crop((0, 0, pic.width, max(1, W - box[1])))      # the words below stay free
                im.paste(pic, box, pic)
            yield im, 1
        yield im, total - round(FPS * IN)

def make(g: dict, tags: dict, path: str) -> int:
    from .render import FFMPEG
    cmd = [FFMPEG, "-y", "-nostdin", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264", "-preset", "veryfast", "-threads", "2", "-crf", "24", "-pix_fmt", "yuv420p", "-movflags", "+faststart", path]
    with tempfile.TemporaryFile() as err:
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=err); n = 0; late = threading.Timer(120, p.kill); late.start()
        try:
            for im, times in frames(g, tags):
                raw = im.tobytes(); n += times
                for _ in range(times): p.stdin.write(raw)
            p.stdin.close()
            if p.wait(60): raise subprocess.CalledProcessError(p.returncode, "ffmpeg")
        finally: late.cancel(); p.poll() is None and p.kill(); p.wait()
    return round(n / FPS)

@router.post("/shop/guides/{gid}/film")
def film(gid: str, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    from . import render
    SA.need(db, u, "shopGuides"); x = G._box(db)["items"].get(gid)
    if not x or not x.get("on"): raise HTTPException(404, "Not found")
    g = {**G._said(db, u, x), "scene": x["scene"], "seconds": x["seconds"]}
    if not g["scenes"]: raise HTTPException(409, "This guide has no words yet")
    if not render.FFMPEG or not draws(" ".join(s["words"] for s in g["scenes"])): raise HTTPException(503, "Videos aren't ready on this server yet. You can see the guide in the app")
    tags = TAG if g["lang"] == "en" else {}      # in another language the tick and the cross say it
    db.commit()      # nothing is held while the film is made
    if not _one.acquire(timeout=20): raise HTTPException(503, "Another film is being made. Please try again in a moment")
    try:
        with tempfile.TemporaryDirectory(prefix="lvguide") as d:
            p = os.path.join(d, "out.mp4")
            try: sec = make(g, tags, p)
            except (subprocess.SubprocessError, OSError, ValueError): raise HTTPException(503, "The film couldn't be made just now. Please try again")
            with open(p, "rb") as f: return {"mp4": base64.b64encode(f.read()).decode(), "seconds": sec, "lang": g["lang"]}
    finally: _one.release()
