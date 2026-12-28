"""Studio ideas (owner 21 Dec "all ok", preview DKUGhKpF), each behind its own switch, all OFF, admin main + per-person.
Already in the app, so not repeated: beat cut (video_ops snaps cuts to beats), face/text follow (vl2), voice captions (autoCaptions),
export sizes (magic-edit /sizes), Talk Card (voice_bits). New here, on the person's OWN photos only, classical OpenCV/Pillow, nothing leaves the server:
  oldPhotoFix   POST /studio/old-photo {url}       less noise and dust, faded colour and contrast brought back
  photoBlur     POST /studio/blur-back {url, box?} the subject (the box, or the middle of the picture) kept sharp, the rest softly blurred
  colourCollage POST /studio/colour-collage {urls} 2-9 photos in one picture, ordered by colour (warm to cool)
  farBlur       ... and with the pack "far" (engine_packs.py) the blur grows with the distance; without it as before
  brandKit      GET/PUT /me/brand-kit {colours, font, logo, words}  my colours, font, logo and words kept for the Studio (media_checks.py compares with them)
  photo_tools.py  new background, enlarge, things in a photo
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
from .photo_tools import router as _tools
router.include_router(_tools)
_BASE["features"].setdefault("farBlur", False); _META["farBlur"] = ("glow", "LoopVib15", "normal", ["photoBlur"])
__all__ = ["router", "SWITCH", "NS", "colour_vf", "look_file", "change_photo", "photos_pdf"]
for _k in ("studioExtras", "oldPhotoFix", "photoBlur", "colourCollage", "brandKit", "postTemplate"):
    _BASE["features"].setdefault(_k, False); _META[_k] = ("glow", "vibeloop3", "normal", [])
_BASE["features"].setdefault("brandVoice", False); _META["brandVoice"] = ("glow", "vibeloop4b", "normal", ["brandKit"])      # 27 Dec: the brand's tone and never-words, read by the writing helper; OFF


def _on(db, u, k):
    from .realtime import feature
    if feature(db, u, k) is not True: raise HTTPException(404, "Not available")


def _photo(db, u, url, side=4096):
    from . import magic_edit as ME
    mf = ME._own(db, u, url)
    if mf.kind != "image": raise HTTPException(400, "Choose a photo")
    return mf, ME.load(ME._file(url), side)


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


def _copy(img, side):
    import cv2
    k = side / max(img.shape[:2]); return cv2.resize(img, (max(1, round(img.shape[1] * k)), max(1, round(img.shape[0] * k))), interpolation=cv2.INTER_AREA) if k < 1 else img


def blur_back(img, box=None):
    """The subject is looked for, and the blur made, on a small copy: at full size both take gigabytes."""
    import cv2, numpy as np
    from .magic_edit import over
    s = _copy(img, 640); h, w = s.shape[:2]; x0, y0, x1, y1 = box or (0.2, 0.1, 0.8, 0.95)
    rect = (int(x0 * w), int(y0 * h), max(2, int((x1 - x0) * w)), max(2, int((y1 - y0) * h)))
    mask = np.zeros((h, w), np.uint8); bg, fg = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    try: cv2.grabCut(s, mask, rect, bg, fg, 3, cv2.GC_INIT_WITH_RECT); keep = np.where((mask == 1) | (mask == 3), 1.0, 0.0)
    except cv2.error: keep = np.zeros((h, w)); keep[rect[1]:rect[1] + rect[3], rect[0]:rect[0] + rect[2]] = 1.0
    keep = cv2.GaussianBlur(keep, (0, 0), max(1.5, 6 * w / img.shape[1])); k = max(3 if s is not img else 15, (min(h, w) // 25) | 1)
    out = img.copy(); over(out, cv2.GaussianBlur(s, (k, k), 0), (1 - keep).astype(np.float32)); return out


def blur_far(img, far, box=None):
    """far: see_files' grey picture, lighter = nearer. As near as the subject (the box, or the middle) stays sharp, and the blur grows behind it. None: hardly
    anything lies behind the subject, so this way would change nothing."""
    import cv2, numpy as np
    from .magic_edit import over
    s = _copy(img, 1000); h, w = s.shape[:2]; d = cv2.resize(far, (w, h), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255; x0, y0, x1, y1 = box or (0.3, 0.25, 0.7, 0.85)
    here = float(np.percentile(d[int(y0 * h):max(int(y0 * h) + 1, int(y1 * h)), int(x0 * w):max(int(x0 * w) + 1, int(x1 * w))], 60)); off = np.clip((here - 0.12 - d) / max(0.15, here - 0.12), 0, 1)
    if float((off > 0.1).mean()) < 0.03: return None
    r = max(2.0 * w / img.shape[1], min(h, w) / 90); out = img.copy(); over(out, cv2.GaussianBlur(s, (0, 0), r), np.clip(off * 4, 0, 1)); over(out, cv2.GaussianBlur(s, (0, 0), r * 2.5), np.clip(off * 2 - 0.5, 0, 1)); return out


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
    from . import engine_packs as EP, see_files, social_more as SM
    from .realtime import feature
    file = EP.file_of(db, "far") if feature(db, u, "farBlur") is True else None; db.commit()
    with SM.a_place():
        far = see_files.ask("far", file, _photo(db, u, b.url, 832)[1], 8) if file else None      # on a copy, before the big one is open
        mf, img = _photo(db, u, b.url); db.commit(); out = None if far is None else blur_far(img, far, b.box)
        return _out(db, u, blur_back(img, b.box) if out is None else out, mf)


class UrlsIn(BaseModel):
    urls: list[str] = Field(min_length=2, max_length=9)


@router.post("/studio/colour-collage")
def colour_collage(b: UrlsIn, db: Session = Depends(get_db), u=Depends(current_user)):
    _on(db, u, "colourCollage"); got = [_photo(db, u, x) for x in dict.fromkeys(b.urls)]
    if len(got) < 2: raise HTTPException(400, "Choose at least two photos")
    return _out(db, u, collage([i for _, i in got]), got[0][0])


EMPTY_KIT = {"colours": [], "font": "", "logo": "", "words": [], "tone": "", "avoid": []}
class KitIn(BaseModel):
    colours: list[str] = Field(default_factory=list, max_length=6); font: str = Field(default="", max_length=40); logo: str = Field(default="", max_length=300)
    words: list[str] = Field(default_factory=list, max_length=8)      # the brand's name and words that belong on what it posts
    tone: str = Field(default="", max_length=60)                        # brandVoice (27 Dec, vibeloop4b): how the brand speaks, in the person's words ("warm and short")
    avoid: list[str] = Field(default_factory=list, max_length=12)      # brandVoice: words the brand never uses; the writing helper is told, and says when one slipped in


@router.get("/me/brand-kit")
def get_kit(db: Session = Depends(get_db), u=Depends(current_user)):
    _on(db, u, "brandKit"); r = db.get(M.KV, ("brand_kit", u.id)); return {**EMPTY_KIT, **r.value} if r else dict(EMPTY_KIT)


@router.put("/me/brand-kit")
def put_kit(b: KitIn, db: Session = Depends(get_db), u=Depends(current_user)):
    _on(db, u, "brandKit"); import re
    if any(not re.fullmatch(r"#[0-9a-fA-F]{6}", c) for c in b.colours): raise HTTPException(400, "Colours look like #RRGGBB")
    if b.logo:
        from . import magic_edit as ME; ME._own(db, u, b.logo)
    sent = set(b.model_fields_set); old_app = "words" not in sent; b.words = list(dict.fromkeys(w for x in b.words if (w := " ".join(x.split())[:30])))
    b.tone = " ".join(b.tone.split()); b.avoid = list(dict.fromkeys(w for x in b.avoid if (w := " ".join(x.split())[:30])))
    r = db.get(M.KV, ("brand_kit", u.id)); v = b.model_dump()
    if r and old_app: v["words"] = r.value.get("words") or []      # an app from before the words doesn't take them away
    for k in ("tone", "avoid"):
        if r and k not in sent: v[k] = r.value.get(k) or EMPTY_KIT[k]      # the same for the voice (brandVoice)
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
