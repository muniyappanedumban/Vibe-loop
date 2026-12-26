"""Studio ideas (owner 21 Dec "all ok", preview DKUGhKpF), each behind its own switch, all OFF, admin main + per-person.
Already in the app, so not repeated: beat cut (video_ops snaps cuts to beats), face/text follow (vl2), voice captions (autoCaptions),
export sizes (magic-edit /sizes), Talk Card (voice_bits). New here, on the person's OWN photos only, classical OpenCV/Pillow, nothing leaves the server:
  oldPhotoFix   POST /studio/old-photo {url}       less noise and dust, faded colour and contrast brought back
  photoBlur     POST /studio/blur-back {url, box?} the subject (the box, or the middle of the picture) kept sharp, the rest softly blurred
  colourCollage POST /studio/colour-collage {urls} 2-9 photos in one picture, ordered by colour (warm to cool)
  brandKit      GET/PUT /me/brand-kit {colours, font, logo}  my colours, font and logo kept for the Studio
  postTemplate  GET /posts/{pid}/layout            the layout of a post I may see (format, caption place and colour, look), never its words or pictures
Each new picture is private until posted (magic_edit.shown)."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import current_user
from .config_resolver import BASE as _BASE
from .feature_registry import META as _META

router = APIRouter(tags=["studio-more"])
from .studio_looks import SWITCH, NS, colour_vf, look_file, change_photo, photos_pdf, router as _looks      # noqa: F401  the earlier studio_more (looks, colour); kept, not duplicated
router.include_router(_looks)
__all__ = ["router", "SWITCH", "NS", "colour_vf", "look_file", "change_photo", "photos_pdf"]
for _k in ("studioExtras", "oldPhotoFix", "photoBlur", "colourCollage", "brandKit", "postTemplate"):
    _BASE["features"].setdefault(_k, False); _META[_k] = ("glow", "vibeloop3", "normal", [])


def _on(db, u, k):
    from .realtime import feature
    if feature(db, u, k) is not True: raise HTTPException(404, "Not available")


def _photo(db, u, url):
    from . import magic_edit as ME
    mf = ME._own(db, u, url)
    if mf.kind != "image": raise HTTPException(400, "Choose a photo")
    return mf, ME.load(ME._file(url))


def _out(db, u, img, src):
    from . import magic_edit as ME
    url = ME._save(db, u, img, src); return {"url": url, "view": ME.shown(db, url, u.id)}


def restore(img):
    import cv2
    img = cv2.fastNlMeansDenoisingColored(img, None, 6, 6, 7, 21)
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB); l, a, b = cv2.split(lab)
    l = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(l)
    img = cv2.cvtColor(cv2.merge((l, a, b)), cv2.COLOR_LAB2BGR)
    soft = cv2.GaussianBlur(img, (0, 0), 2); return cv2.addWeighted(img, 1.4, soft, -0.4, 0)


def blur_back(img, box=None):
    import cv2, numpy as np
    h, w = img.shape[:2]
    x0, y0, x1, y1 = box or (0.2, 0.1, 0.8, 0.95)
    rect = (int(x0 * w), int(y0 * h), max(2, int((x1 - x0) * w)), max(2, int((y1 - y0) * h)))
    mask = np.zeros((h, w), np.uint8); bg, fg = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    try: cv2.grabCut(img, mask, rect, bg, fg, 3, cv2.GC_INIT_WITH_RECT); keep = np.where((mask == 1) | (mask == 3), 1.0, 0.0)
    except cv2.error: keep = np.zeros((h, w)); keep[rect[1]:rect[1] + rect[3], rect[0]:rect[0] + rect[2]] = 1.0
    keep = cv2.GaussianBlur(keep, (0, 0), 6)[..., None]
    k = max(15, (min(h, w) // 25) | 1)
    return (img * keep + cv2.GaussianBlur(img, (k, k), 0) * (1 - keep)).astype("uint8")


def collage(imgs):
    import cv2, numpy as np, math
    def hue(i): return float(cv2.cvtColor(cv2.resize(i, (1, 1), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2HSV)[0, 0, 0])
    imgs = sorted(imgs, key=lambda i: (hue(i) + 20) % 180)          # reds and oranges first, blues last
    n = len(imgs); cols = math.ceil(math.sqrt(n)); rows = math.ceil(n / cols); s = 400
    out = np.full((rows * s, cols * s, 3), 255, np.uint8)
    for j, i in enumerate(imgs):
        h, w = i.shape[:2]; c = min(h, w); sq = i[(h - c) // 2:(h - c) // 2 + c, (w - c) // 2:(w - c) // 2 + c]
        r, q = divmod(j, cols); out[r * s:(r + 1) * s, q * s:(q + 1) * s] = cv2.resize(sq, (s, s))
    return out


class PicIn(BaseModel):
    url: str = Field(min_length=3, max_length=300); box: tuple[float, float, float, float] | None = None


@router.post("/studio/old-photo")
def old_photo(b: PicIn, db: Session = Depends(get_db), u=Depends(current_user)):
    _on(db, u, "oldPhotoFix"); mf, img = _photo(db, u, b.url); return _out(db, u, restore(img), mf)


@router.post("/studio/blur-back")
def blur_back_ep(b: PicIn, db: Session = Depends(get_db), u=Depends(current_user)):
    _on(db, u, "photoBlur")
    if b.box and not (0 <= b.box[0] < b.box[2] <= 1 and 0 <= b.box[1] < b.box[3] <= 1): raise HTTPException(400, "Bad box")
    mf, img = _photo(db, u, b.url); return _out(db, u, blur_back(img, b.box), mf)


class UrlsIn(BaseModel):
    urls: list[str] = Field(min_length=2, max_length=9)


@router.post("/studio/colour-collage")
def colour_collage(b: UrlsIn, db: Session = Depends(get_db), u=Depends(current_user)):
    _on(db, u, "colourCollage"); got = [_photo(db, u, x) for x in dict.fromkeys(b.urls)]
    if len(got) < 2: raise HTTPException(400, "Choose at least two photos")
    return _out(db, u, collage([i for _, i in got]), got[0][0])


class KitIn(BaseModel):
    colours: list[str] = Field(default_factory=list, max_length=6); font: str = Field(default="", max_length=40); logo: str = Field(default="", max_length=300)


@router.get("/me/brand-kit")
def get_kit(db: Session = Depends(get_db), u=Depends(current_user)):
    _on(db, u, "brandKit"); r = db.get(M.KV, ("brand_kit", u.id)); return r.value if r else {"colours": [], "font": "", "logo": ""}


@router.put("/me/brand-kit")
def put_kit(b: KitIn, db: Session = Depends(get_db), u=Depends(current_user)):
    _on(db, u, "brandKit"); import re
    if any(not re.fullmatch(r"#[0-9a-fA-F]{6}", c) for c in b.colours): raise HTTPException(400, "Colours look like #RRGGBB")
    if b.logo:
        from . import magic_edit as ME; ME._own(db, u, b.logo)
    r = db.get(M.KV, ("brand_kit", u.id)); v = b.model_dump()
    if r: r.value = v
    else: db.add(M.KV(ns="brand_kit", key=u.id, value=v))
    db.commit(); return v




@router.get("/posts/{pid}/layout")      # not /template: that address is the cut of a video (flick_template.py)
def layout(pid: str, db: Session = Depends(get_db), u=Depends(current_user)):
    _on(db, u, "postTemplate")
    from .routes_feed import viewable_post
    p = viewable_post(db, pid, u); cv = p.canvas or {}
    cap = cv.get("caption") if isinstance(cv.get("caption"), dict) else {}
    return {"kind": p.kind, "lens": p.lens, "bg": p.bg, "hue": p.hue, "slides": p.slides,
            "caption": {k: cap[k] for k in ("color", "y", "font", "size") if k in cap}}
