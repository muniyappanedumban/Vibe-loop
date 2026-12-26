"""Ad pictures (owner's yes 16 Dec 2026, page "LoopVib ad pictures with RAJI"), release 23. features.adPictures and adPictureVideo, both OFF.

One sentence and, if the person likes, a photo become ad pictures. No picture-making model and no paid service: the app draws our own layouts with the
person's own words; this file only reads the sentence, cuts the subject out of the photo, finds older ads and designs, and puts the finished layers into
a short video with plain ffmpeg. A price, offer, place or name that the person did not write never appears.
  POST /ads/pictures/read  {text}                          -> {title, facts, price, unit, shop}   everything in it is a piece of the sentence
  POST /ads/pictures/cut   {url, keep, drop, look, whole}  -> {url, show, width, height}    own photo; keep and drop are the person's touch-up marks; whole: no cutting, only the look
  GET  /ads/pictures/drafts, PUT /ads/pictures/drafts/{id}, DELETE ...   the person's own unfinished ad pictures, so one begun on the phone opens on the website
  GET  /ads/pictures/find?q=                               -> {designs, ads}   ready-made designs and the person's own ads
  GET  /ads/pictures/mark?own=                             -> {mark, clean}   the mark to draw at the bottom, or null; own: the shop's own words, if the admin allows them
  POST /ads/pictures/unmark {idem, payPaise?}              counts or pays one save without the mark (clean_saves.py's rules); idem is the ad's own id
  POST /ads/pictures/video {layers|pages, size, effect, sec, sound?, voice?} -> {mp4, seconds, sound, soundCredit}
Counting, limits for the day and month, plans and prices are the Design maker's (maker.py: tools adpic and advid, POST /maker/use)."""
import base64, binascii, io, os, re, secrets, subprocess, tempfile, threading
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .feature_center import META
from .ratelimit import write_limit
from .security import current_user

router = APIRouter(tags=["ad-pictures"])
META.setdefault("adPictureMark", ("glow", "vibeloop3", "normal", ["adPictures"]))      # OFF: ad pictures carry no mark
META.setdefault("adPictures", ("glow", "vibeloop3", "normal", [])); META.setdefault("adPictureVideo", ("glow", "vibeloop3", "normal", ["adPictures"]))      # OFF: maker.KEYS


def need(db: Session, u: M.User, tool: str = "adpic") -> None:
    from .maker import tool_on
    if not tool_on(db, u, tool): raise HTTPException(404, "Not available")


# ---------------------------------------------------------------- the sentence
MONEY = re.compile(r"(?:₹|\brs\.?|\binr)\s?(\d[\d,]{0,9}(?:\.\d{1,2})?)|\b(\d[\d,]{0,9}(?:\.\d{1,2})?)\s?(?:rupees?|/-)", re.I)
UNIT = re.compile(r"^\s*((?:a|an|per|each|for)\b\s*[^,.;!]{0,24}|/\s*\w{1,12})", re.I)
# Read after the spaces are made single, so no pattern here repeats a space (a long run of them must not slow the server).
ASK = re.compile(r"^(?:(?:please|hey raji|raji)[ ,]{1,3}){0,4}(?:(?:can you )?(?:make|create|design|draw|prepare|write) (?:me |us )?(?:an? |some |the )?(?:\w{1,24} )?(?:ads?|advert\w{0,10}|posters?|pictures?|videos?|posts?) ?(?:for|about|of)? ?)", re.I)
SHOP = re.compile(r"^(?:from|at|by|visit) (.+)$", re.I)

def tidy(x: str) -> str: return " ".join((x or "").split()).strip(" ,.;:-–|\"“”")
def big(x: str) -> str: return x[:1].upper() + x[1:]

def read(text: str) -> dict:
    """Pieces of the person's own sentence, in their own order. Nothing is added, and the price is copied, never worked out."""
    s = " ".join(text.split()).strip(" \"“”"); t = ASK.sub("", s, count=1); t = re.sub(r"^(?:my|our|the) ", "", t, flags=re.I) or s
    price = unit = ""
    if m := MONEY.search(t):
        price = "₹" + (m[1] or m[2]); rest = t[m.end():]
        if n := UNIT.match(rest): unit = tidy(n[1]); rest = rest[n.end():]
        t = re.sub(r" (?:for|at|only|just)$", "", t[:m.start()].rstrip(), flags=re.I) + ", " + rest
    parts = [p for p in (tidy(x) for x in re.split(r"[,;!\n]|\.(?:\s|$)", t)) if p]; shop = ""
    for i in range(len(parts) - 1, 0, -1):
        if m := SHOP.match(parts[i]): shop = tidy(m[1]); parts.pop(i); break
    if not shop and len(parts) > 1 and re.fullmatch(r"(?:[A-Z][\w'&.-]*\s?){2,5}", parts[-1]): shop = parts.pop()      # "..., Selvi Foods": the last part, written as a name
    title = big(parts[0]) if parts else ""
    return {"title": title[:60], "facts": [big(p)[:60] for p in parts[1:4]], "price": price, "unit": unit[:24], "shop": shop[:40]}

class ReadIn(BaseModel): text: str = Field(min_length=4, max_length=300)

@router.post("/ads/pictures/read")
def read_it(b: ReadIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u)
    from .assistant import mask
    from .rji_extra import allowed, config
    if not allowed(b.text, config(db)["notAllowed"]): raise HTTPException(422, "These words are not allowed in an ad. Say it another way.")
    return {**read(mask(b.text)[0]), "note": "These are your own words. Change anything before you save."}


# ---------------------------------------------------------------- the photo
class Mark(BaseModel): x: float = Field(ge=0, le=1); y: float = Field(ge=0, le=1); r: float = Field(gt=0, le=0.3)      # parts of the width and height; r of the longer side
class CutIn(BaseModel):
    url: str = Field(max_length=200, pattern=r"^/media/[A-Za-z0-9]+\.[a-z0-9]+$"); keep: list[Mark] = Field(default_factory=list, max_length=300); drop: list[Mark] = Field(default_factory=list, max_length=300)
    look: Literal["plain", "warm", "bright", "evening", "mono", "dots"] = "plain"; whole: bool = False

BIG = 1400

def looked(img, look: str):
    """One of six looks on the colours only; the see-through part stays as it is. Sums on the photo's own pixels, no model."""
    import cv2, numpy as np
    if look == "plain": return img
    c = img[:, :, :3].astype(np.float32) / 255; g = (c @ np.array([0.114, 0.587, 0.299], np.float32))[:, :, None]
    if look == "warm": c = c * np.array([0.86, 1.0, 1.1], np.float32) + 0.015
    elif look == "bright": c = g + (np.power(c, 0.8) - g) * 1.15
    elif look == "evening": c = (c - 0.5) * 1.08 + 0.46; c = c * np.array([0.78, 0.94, 1.14], np.float32)
    elif look == "mono": c = np.repeat((g - 0.5) * 1.15 + 0.5, 3, axis=2)
    else:      # dots: fewer colours, and a pattern of small dots in the darker parts
        c = cv2.bilateralFilter(c, 7, 0.15, 5); c = np.floor(np.clip(g + (c - g) * 1.5, 0, 1) * 4 + 0.5) / 4; n = max(5, max(c.shape[:2]) // 130)
        yy, xx = np.mgrid[:c.shape[0], :c.shape[1]]; r = ((yy % n) - n / 2) ** 2 + ((xx % n) - n / 2) ** 2; c = np.where((r[:, :, None] < (1 - g) * (n * n) * 0.16) & (g < 0.6), c * 0.62, c)
    out = img.copy(); out[:, :, :3] = np.clip(c * 255, 0, 255).astype(np.uint8); return out

def touched(img, cut, keep: list, drop: list):
    """The whole photo with the cut as its see-through part, then the person's marks: keep brings the photo back there, drop takes it away. Cropped to what is left."""
    import cv2, numpy as np
    h, w = img.shape[:2]; a = cut.copy()
    for marks, v in ((keep, 255), (drop, 0)):
        for k in marks: cv2.circle(a, (round(k.x * w), round(k.y * h)), max(2, round(k.r * max(w, h))), v, -1, cv2.LINE_AA)
    ys, xs = np.where(a > 8)
    if len(xs) < 50: return None
    return np.dstack([img[:, :, :3], a])[ys.min():ys.max() + 1, xs.min():xs.max() + 1]

@router.post("/ads/pictures/cut")
def cut(b: CutIn, u: M.User = Depends(write_limit("photo_sticker")), db: Session = Depends(get_db)):
    """The subject on a see-through background, larger than a sticker. The photo itself is never changed, and the new picture is private to its owner."""
    need(db, u)
    import cv2, numpy as np
    from . import magic_edit as ME, render, social_more as SM, storage
    from .routes_media import signed_attachment
    mf = ME._own(db, u, b.url)
    if mf.kind != "image": raise HTTPException(400, "Choose a photo")
    if not SM._cutting.acquire(timeout=10): raise HTTPException(503, "Busy just now. Please try again in a moment")
    path, tmp = None, os.path.join(render.media_dir(), f"adcut-{secrets.token_hex(6)}.png"); whole = tmp + ".a.png"
    try:
        path = render.path_of(b.url)
        if not path: raise HTTPException(404, "This photo isn't here any more")
        img = ME.load(path)[:, :, :3]; k = BIG / max(img.shape[:2]); img = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1 else img; alpha = np.zeros(img.shape[:2], np.uint8)
        if b.whole: alpha[:] = 255
        elif SM.cut_out(img, whole, BIG):      # the cut comes back cropped: find where it was
            c = cv2.imread(whole, cv2.IMREAD_UNCHANGED); ch, cw = c.shape[:2]
            if (ch, cw) == img.shape[:2]: y = x = 0
            else:
                seen = (c[:, :, 3] > 200).astype(np.uint8)
                y, x = cv2.minMaxLoc(cv2.matchTemplate(img, c[:, :, :3], cv2.TM_SQDIFF, mask=cv2.merge([seen] * 3)))[2][::-1]
            alpha[y:y + ch, x:x + cw] = c[:, :, 3]
        elif not b.keep: raise HTTPException(422, "Nothing stands out in this photo. Paint over what to keep, or use the whole photo")
        out = touched(img, alpha, b.keep, b.drop)
        if out is None: raise HTTPException(422, "Nothing is left of the picture. Undo the last touch-up")
        out = looked(out, b.look)
        if not cv2.imwrite(tmp, out): raise HTTPException(503, "The picture couldn't be saved just now")
    finally:
        SM._cutting.release(); render.release(path)
        if os.path.isfile(whole): os.unlink(whole)
    new, url = render._new_media(db, u.id, tmp, "image", "image/png", "png", mf); new.public = False; new.name = "cutout.png"; db.commit()
    name = url.split("/")[-1]; storage.commit(os.path.join(render.media_dir(), name), name, "image/png")
    return {"url": url, "show": signed_attachment({"url": url})["url"], "width": int(out.shape[1]), "height": int(out.shape[0])}


# ---------------------------------------------------------------- unfinished ones
DRAFTS = 20
class DraftIn(BaseModel):
    """Only the person's own words and choices; the photos are named by their own media addresses."""
    text: str = Field("", max_length=300); title: str = Field("", max_length=60); facts: list[str] = Field(default_factory=list, max_length=4); price: str = Field("", max_length=24); unit: str = Field("", max_length=24); shop: str = Field("", max_length=40)
    design: str = Field("", max_length=24); colour: str = Field("", max_length=24); look: str = Field("", max_length=12); whole: bool = False; sizes: list[Literal["story", "post", "square", "wide"]] = Field(default_factory=list, max_length=4)
    effect: str = Field("", max_length=12); sec: int = Field(6, ge=5, le=30); sound: str | None = Field(None, max_length=40); photos: list[str] = Field(default_factory=list, max_length=6)

@router.get("/ads/pictures/drafts")
def drafts(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The photos come with a fresh short-lived address to show them; a photo that is gone is left out."""
    need(db, u)
    from .routes_media import signed_attachment
    r = db.scalars(select(M.KV).where(M.KV.ns == "ad_picture_drafts", M.KV.key == u.id)).first(); items = list((r.value or {}).get("items", [])) if r else []
    ids = {p: p.split("/")[-1].split(".")[0] for d in items for p in d.get("photos", [])}; mine = set(db.scalars(select(M.MediaFile.id).where(M.MediaFile.id.in_(ids.values()), M.MediaFile.owner_id == u.id))) if ids else set()
    from .avatar_keys import NS_PICTURE
    drawn = {k for k, v in db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == NS_PICTURE, M.KV.key.in_(mine))) if "Avatar" in ((v or {}).get("what") or ["Avatar"])} if mine else set()      # opened again, the phone has to know which one has the own avatar in it
    return {"items": [{**d, "photos": [{"url": p, "show": signed_attachment({"url": p})["url"], **({"avatar": True} if ids[p] in drawn else {})} for p in d.get("photos", []) if ids[p] in mine]} for d in items], "most": DRAFTS}

@router.put("/ads/pictures/drafts/{did}")
def keep_draft(b: DraftIn, did: str = Path(pattern=r"^[A-Za-z0-9-]{8,40}$"), u: M.User = Depends(write_limit("photo_sticker")), db: Session = Depends(get_db)):
    need(db, u)
    from . import magic_edit as ME
    from .kvutil import kv_lock
    for p in b.photos:
        if not re.fullmatch(r"/media/[A-Za-z0-9]+\.[a-z0-9]+", p): raise HTTPException(422, "Choose a photo")
        ME._own(db, u, p)
    r = kv_lock(db, "ad_picture_drafts", u.id, {"items": []}); rest = [d for d in (r.value or {}).get("items", []) if d["id"] != did]
    r.value = {"items": [{"id": did, "at": M.now_ms(), **b.model_dump()}, *rest][:DRAFTS]}; db.commit(); return {"id": did}

@router.delete("/ads/pictures/drafts/{did}")
def drop_draft(did: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u)
    from .kvutil import kv_lock
    r = kv_lock(db, "ad_picture_drafts", u.id, {"items": []}); r.value = {"items": [d for d in (r.value or {}).get("items", []) if d["id"] != did]}; db.commit(); return {"ok": True}


# ---------------------------------------------------------------- search
@router.get("/ads/pictures/find")
def find(q: str = Query("", max_length=60), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Ready-made designs (while the design library is on) and the person's own ads. Nobody else's."""
    need(db, u)
    from . import design_library as D, maker as K
    from .models_ads import Advertiser
    from .realtime import feature
    from .routes_ad_creatives import AdCreative
    rows = []
    if K.tool_on(db, u, "design") and feature(db, u, "designLibrary"):
        off = D.hidden(db); rows = D.mixed(D.find([t for t in D.ALL if t["id"] not in off], "", q))[:12]
    s = select(AdCreative).join(Advertiser, Advertiser.id == AdCreative.advertiser_id).where(Advertiser.owner_id == u.id)
    for w in q.split()[:6]: s = s.where(AdCreative.title.icontains(w, autoescape=True))
    return {"designs": [{k: t[k] for k in ("id", "set", "name", "look", "ops")} for t in rows], "sets": {t["set"]: D.SETS[t["set"]] for t in rows},
            "ads": [{"id": c.id, "campaignId": c.campaign_id, "title": c.title, "format": c.format} for c in db.scalars(s.order_by(AdCreative.at.desc(), AdCreative.id).limit(12))]}


# ---------------------------------------------------------------- the mark (watermark.py says what it is and draws it; the admin's one watermark setting)
MARK_PAD = 16      # from the edge; always at the bottom, on the admin's side, where the layouts leave room for it (lib/adPicture.ts)

def mark_of(db: Session, u: M.User, own: str = "") -> dict | None:
    """The mark on this person's ads; None: none (adPictureMark OFF, the watermark off, or its days over)."""
    from . import watermark as WM
    from .realtime import feature
    if not feature(db, u, "adPictureMark") or not (look := WM.look_of(db, u)): return None
    if own and (t := own.strip()[:30]) and WM.settings_for(db, u)["custom"] and WM._WORDS.fullmatch(t): look = {**look, "parts": [t]}      # the shop's own words in place of ours
    side = "left" if "left" in look["position"] else "center" if look["position"] == "center" else "right"
    return {**look, "side": side, "share": min(0.6, WM.share(look))}

def unmarked(db: Session, u: M.User, idem: str) -> bool:
    r = db.get(M.KV, ("ad_unmarked", u.id)) if idem else None; return r is not None and idem in (r.value or {}).get("ids", [])

@router.get("/ads/pictures/mark")
def mark(own: str = Query("", max_length=40), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u)
    from . import maker as K, watermark as WM
    look = mark_of(db, u, own)
    if not look: return {"mark": None, "clean": None, "ownAllowed": False}
    from PIL import Image
    with tempfile.TemporaryDirectory(prefix="lvmark") as d:
        p = os.path.join(d, "m.png"); WM.draw(look, 800, p); w, h = Image.open(p).size
        with open(p, "rb") as f: b64 = base64.b64encode(f.read()).decode()
    return {"mark": {"png": b64, "ratio": round(h / w, 4), "share": look["share"], "side": look["side"]}, "ownAllowed": WM.settings_for(db, u)["custom"] is True,
            "clean": K.status(db, u, "clean", M.now_ms()) if K.tool_on(db, u, "clean") else None}

class UnmarkIn(BaseModel): idem: str = Field(min_length=8, max_length=60); payPaise: int | None = Field(None, ge=1, le=200_000)

@router.post("/ads/pictures/unmark")
def unmark(b: UnmarkIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    """One ad without the mark: every size and the video of that same ad, counted or paid once."""
    need(db, u)
    from . import maker as K
    from .kvutil import kv_lock
    if not K.tool_on(db, u, "clean"): raise HTTPException(403, "This isn't available right now")
    if unmarked(db, u, b.idem) or not mark_of(db, u): return {"ok": True, "clean": None}
    r = kv_lock(db, "ad_unmarked", u.id, {"ids": []}); ids = (r.value or {}).get("ids", [])
    if b.idem in ids: return {"ok": True, "clean": None}
    r.value = {"ids": [b.idem, *ids][:200]}; db.flush()      # saved together with the count below, or not at all
    return {"ok": True, "clean": K.use(K.UseIn(tool="clean", payPaise=b.payPaise, idem="ad:" + b.idem[:56]), u, db)}


# ---------------------------------------------------------------- the video
SIZES = {"story": (720, 1280), "post": (720, 900), "square": (720, 720), "wide": (1280, 720)}
EFFECTS = ("drop", "turn", "zoom", "open", "rise", "roll", "pop", "page")
FPS = 25; MAX_B64 = 12_000_000
_one = threading.BoundedSemaphore(1)      # the server is small: one video at a time

class Layers(BaseModel):
    """What the app drew, each the full size of the picture: the background, then see-through pictures of the photo, the words and the price."""
    base: str = Field(min_length=100); photo: str | None = None; words: str | None = None; price: str | None = None
class VideoIn(BaseModel):
    layers: Layers | None = None; pages: list[str] = Field(default_factory=list, max_length=6)      # pages: finished pictures, shown one after another
    size: Literal["story", "post", "square", "wide"] = "story"; effect: Literal["drop", "turn", "zoom", "open", "rise", "roll", "pop", "page"] = "drop"; sec: int = Field(default=6, ge=5, le=30)
    sound: str | None = Field(default=None, max_length=40); voice: str | None = Field(default=None, max_length=200, pattern=r"^/media/[A-Za-z0-9]+\.[a-z0-9]+$")
    ad: str = Field("", max_length=60); own: str = Field("", max_length=40)      # ad: the id an unmark was made for; own: the shop's own words as the mark

def _png(b64: str, size: tuple[int, int]):
    from PIL import Image
    try:
        im = Image.open(io.BytesIO(base64.b64decode(re.sub(r"\s", "", b64), validate=True)))
        if im.format != "PNG" or max(im.size) > 2600 or min(im.size) < 50: raise ValueError
        return im.convert("RGBA").resize(size)
    except (binascii.Error, ValueError, OSError, Image.DecompressionBombError): raise HTTPException(422, "That picture can't be made into a video")

def moves(effect: str, W: int, H: int, x: int, y: int, w: int, h: int, sec: int) -> tuple[str, str, str]:
    """How the photo comes in: (filters on the photo, its x, its y). Only our own numbers are in these lines."""
    cx, cy = x + w / 2, y + h / 2; e = "(1-pow(1-clip((t-0.5)/0.9,0,1),3))"; mid = (f"{cx}-overlay_w/2", f"{cy}-overlay_h/2")
    size = lambda a, b: f"scale=w='max(2,iw*{a})':h='max(2,ih*{b})':eval=frame"      # noqa: E731
    if effect == "drop": return "null", str(x), f"{y}-({y + h})*(1-{e})-between(t,1.4,1.75)*{H // 40}*sin(PI*(t-1.4)/0.35)"
    if effect == "turn": return size(f"abs(cos((1-{e})*PI*1.5))", "1"), *mid
    if effect == "zoom": return size(z := f"(0.84+0.16*min(1,t/{sec}))", z), *mid
    if effect == "open": return size("1", e), *mid
    if effect == "rise": return "null", str(x), f"{y}+({H - y})*(1-{e})"
    if effect == "roll":
        d = int((w * w + h * h) ** 0.5) + 2
        return f"rotate=a='-(1-{e})*2*PI':c=none:ow={d}:oh={d}", f"{cx}-overlay_w/2-({int(cx) + d})*(1-{e})", f"{cy}-overlay_h/2"
    return size(p := "(if(lt(t,0.9),1.12*clip((t-0.5)/0.4,0.001,1),1.12-0.12*clip((t-0.9)/0.2,0,1)))", p), *mid      # pop

def build(b: VideoIn, d: str, audio: str | None, voice: str | None, mark: dict | None = None) -> list[str]:
    from PIL import Image
    from .render import FFMPEG
    W, H = SIZES[b.size]; sec = next(n for n in range(5, 31) if n >= b.sec); inputs: list[str] = []; graph: list[str] = []; n = 0      # sec: our own number
    def add(im, name: str, secs: float = sec) -> int:
        nonlocal n
        p = os.path.join(d, name); im.save(p, "PNG"); inputs.extend(["-loop", "1", "-framerate", str(FPS), "-t", f"{secs:.2f}", "-i", p]); n += 1; return n - 1
    def flat(im): f = Image.new("RGB", im.size, "white"); f.paste(im, mask=im.split()[3]); return f
    if b.pages:
        pics = [flat(_png(x, (W, H))) for x in b.pages]; turn = 0.6 if len(pics) > 1 else 0; each = (sec + turn * (len(pics) - 1)) / len(pics); last = "[0:v]"
        for i, im in enumerate(pics):
            add(im, f"p{i}.png", each)
            if i: graph.append(f"{last}[{i}:v]xfade=transition={'smoothleft' if b.effect == 'page' else 'fade'}:duration={turn}:offset={i * (each - turn):.2f}[v{i}]"); last = f"[v{i}]"
    else:
        L = b.layers; add(flat(_png(L.base, (W, H))), "base.png"); last = "[0:v]"
        for name, raw in (("photo", L.photo), ("words", L.words), ("price", L.price)):
            if not raw: continue
            im = _png(raw, (W, H)); box = im.split()[3].getbbox()
            if not box: continue
            x, y = box[0], box[1]; w, h = box[2] - x, box[3] - y; i = add(im.crop(box), f"{name}.png")
            if name == "photo": f, ox, oy = moves("rise" if b.effect == "page" else b.effect, W, H, x, y, w, h, sec)
            elif name == "words": f, ox, oy = "format=rgba,fade=t=in:st=1.3:d=0.5:alpha=1", str(x), f"{y}+{H // 24}*pow(1-clip((t-1.3)/0.7,0,1),3)"
            else: f, ox, oy = moves("pop", W, H, x, y, w, h, sec); f = f.replace("t-0.5", "t-2.1").replace("t-0.9", "t-2.5").replace("lt(t,0.9)", "lt(t,2.5)")
            graph.append(f"[{i}:v]{f}[l{i}]"); graph.append(f"{last}[l{i}]overlay=x='{ox}':y='{oy}':eval=frame{':enable=' + chr(39) + 'gte(t,2.1)' + chr(39) if name == 'price' else ''}[o{i}]"); last = f"[o{i}]"
    if mark:
        from . import watermark as WM
        p = os.path.join(d, "mark.png"); WM.draw(mark, round(W * mark["share"]), p); i = add(Image.open(p).convert("RGBA"), "mark2.png")
        graph.append(f"{last}[{i}:v]overlay=x={ {'left': str(MARK_PAD), 'center': '(W-w)/2'}.get(mark['side'], f'W-w-{MARK_PAD}') }:y=H-h-{MARK_PAD}[om]"); last = "[om]"
    graph.append(f"{last}format=yuv420p[v]"); sounds = []
    for path, vol in ((audio, 0.35 if voice else 1), (voice, 1)):
        if path: inputs.extend([*(["-stream_loop", "-1"] if path == audio else []), "-i", path]); graph.append(f"[{n}:a]volume={vol},apad,atrim=0:{sec},asetpts=N/SR/TB[a{n}]"); sounds.append(f"[a{n}]"); n += 1
    if sounds: graph.append(f"{''.join(sounds)}amix=inputs={len(sounds)}:duration=longest:normalize=0,afade=t=out:st={sec - 1}:d=1[a]")
    return [FFMPEG, "-y", "-nostdin", *inputs, "-filter_complex_threads", "1", "-filter_complex", ";".join(graph), "-map", "[v]", *(["-map", "[a]", "-c:a", "aac", "-b:a", "128k"] if sounds else ["-an"]), "-t", str(sec), "-r", str(FPS),
            "-c:v", "libx264", "-preset", "veryfast", "-threads", "2", "-crf", "24", "-movflags", "+faststart", "-metadata", "title=Made with LoopVib", os.path.join(d, "out.mp4")]

@router.post("/ads/pictures/video")
def video(b: VideoIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    """The app's own layers, moved by plain ffmpeg, and not kept. Nothing in the photo moves by itself. Sound: our own library, the person's own voice, both or none."""
    need(db, u, "advid")
    from . import magic_edit as ME, render
    from .maker_video import library_sound
    if bool(b.layers) == bool(b.pages): raise HTTPException(422, "Send the parts of one picture, or several finished pictures")
    if sum(len(x or "") for x in (*b.pages, *(b.layers.model_dump().values() if b.layers else ()))) > MAX_B64: raise HTTPException(413, "Too large. Use fewer pictures.")
    if not render.FFMPEG: raise HTTPException(503, "Video isn't ready on this server yet. Save the picture instead.")
    audio, credit = library_sound(db, u, b.sound) if b.sound else (None, None); voice = None
    if b.voice:
        if ME._own(db, u, b.voice).kind != "audio": raise HTTPException(400, "Choose a voice recording")
        voice = render.path_of(b.voice)
        if not voice: raise HTTPException(404, "That recording isn't here any more")
    look = None if unmarked(db, u, b.ad) else mark_of(db, u, b.own)      # the server puts the mark on itself: the app sends the parts without it
    db.commit()      # nothing is held while the video is made
    if not _one.acquire(timeout=20): render.release(voice); raise HTTPException(503, "Another video is being made. Please try again in a moment")
    try:
        with tempfile.TemporaryDirectory(prefix="lvadvid") as d:
            try: subprocess.run(build(b, d, audio, voice, look), check=True, timeout=150, capture_output=True)
            except (subprocess.SubprocessError, OSError): raise HTTPException(503, "The video couldn't be made just now. Try again, or save the picture.")
            with open(os.path.join(d, "out.mp4"), "rb") as f: mp4 = f.read()
    finally: _one.release(); render.release(voice)
    return {"mp4": base64.b64encode(mp4).decode(), "seconds": b.sec, "sound": bool(audio or voice), "soundCredit": credit}
