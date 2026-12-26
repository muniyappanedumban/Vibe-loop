"""Four more additions (owner 16 Dec, yes to the features page), each with its own switch, all OFF. They extend what is there.

  paperScan          a photo of a paper, straightened, and the pages as one PDF     POST /paper/page, POST /paper/pdf
  movingPhotos       the short film a phone keeps around a photo, kept with it      POST /media/moving, GET /media/moving/{photo}
  storyMentionShare  a Story that mentions me can be shared to mine from the viewer (reposts.py; its rules stay: public Stories only)
  storyAddYours      a chain (blinkChains) shown as a prompt with all its answers; only adults start one; staff can end one

A moving photo is a photo like any other whose id starts with "mv"; its film is a file of its own, never in a chat or a post, and is
handed out by a short link to whoever may open the photo. A scan keeps nothing but the PDF: the page pictures go when it is made."""
import os, re, secrets, time
from typing import Literal
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .chat_story_extras import need
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .ratelimit import write_limit
from .security import audit, current_user

for _n, _side, _needs in (("paperScan", "hush", []), ("movingPhotos", "glow", []), ("storyMentionShare", "glow", ["blinkReposts"]), ("storyAddYours", "glow", ["blinkChains"])):
    BASE["features"].setdefault(_n, False); META[_n] = (_side, "vibeloop2", "normal", _needs)
router = APIRouter(tags=["extras"])
FILM, PAGE, SIDE, FILM_SEC = "movingphoto", "scan-page.jpg", 2000, 3
URL = r"^/media/[A-Za-z0-9]{1,40}\.[a-z0-9]{1,5}$"


PIC_EXT = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp", "image/gif": "gif"}

def _mine(db: Session, u: M.User, url: str, kind: str) -> M.MediaFile:
    from .magic_edit import _own
    m = _own(db, u, url)
    if m.kind != kind: raise HTTPException(400, "Choose a photo" if kind == "image" else "Choose a video")
    return m

def _keep(db: Session, u: M.User, path: str, mid: str, ext: str, mime: str, kind: str, name: str | None = None, sec: float | None = None, of=()) -> M.MediaFile:
    """A file made here, checked like any upload. of: what it was made from (an AI-made one stays that)."""
    from .render import media_dir
    from .routes_trust import on_new_media
    dest = os.path.join(media_dir(), f"{mid}.{ext}"); os.replace(path, dest)
    m = M.MediaFile(id=mid, owner_id=u.id, mime=mime, size=os.path.getsize(dest), kind=kind, public=False, name=name, duration_sec=sec)
    db.add(m); on_new_media(db, m, dest, u)
    from .avatar_use import pass_on
    pass_on(db, u.id, mid, *of); db.commit()
    from . import storage
    storage.commit(dest, f"{mid}.{ext}", mime); return m

def _gone(db: Session, m: M.MediaFile | None) -> None:
    from .speech import _drop
    if m and not m.public and not any(db.scalar(select(t.media_id).where(t.media_id == m.id).limit(1)) for t in (M.MediaGrant, M.MediaUse)): _drop(db, m, None)


# ---------- scan a paper ----------
def corners(img):
    """The four corners of the paper in the photo, from the top left, clockwise; None when no paper stands out."""
    import cv2, numpy as np
    h, w = img.shape[:2]; k = 600 / max(h, w); small = cv2.resize(img, None, fx=k, fy=k) if k < 1 else img; k = min(k, 1)
    grey = cv2.GaussianBlur(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY), (5, 5), 0)
    for edges in (cv2.Canny(grey, 50, 150), cv2.threshold(grey, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]):
        found, _ = cv2.findContours(cv2.dilate(edges, np.ones((5, 5), np.uint8)), cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        for c in sorted(found, key=cv2.contourArea, reverse=True)[:5]:
            q = cv2.approxPolyDP(c, 0.02 * cv2.arcLength(c, True), True)
            if len(q) == 4 and cv2.isContourConvex(q) and 0.15 < cv2.contourArea(q) / grey.size < 0.98:
                p = q.reshape(4, 2).astype("float32") / k; s, d = p.sum(1), p[:, 0] - p[:, 1]
                return np.array([p[s.argmin()], p[d.argmax()], p[s.argmax()], p[d.argmin()]], dtype="float32")
    return None

def flat(img, look: str):
    """(the page seen from straight above, whether a paper was found)."""
    import cv2, numpy as np
    q = corners(img)
    if q is not None:
        side = lambda a, b: float(np.linalg.norm(q[a] - q[b]))
        w, h = int(max(side(0, 1), side(3, 2))), int(max(side(0, 3), side(1, 2)))
        if min(w, h) > 80: img = cv2.warpPerspective(img, cv2.getPerspectiveTransform(q, np.array([[0, 0], [w, 0], [w, h], [0, h]], dtype="float32")), (w, h))
        else: q = None
    k = SIDE / max(img.shape[:2]); img = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1 else img
    if look != "photo":      # shadows and yellow light: divided by the paper's own brightness
        lit = cv2.medianBlur(cv2.dilate(img, np.ones((7, 7), np.uint8)), 31); img = cv2.divide(img, lit, scale=255)
        if look == "bw": img = cv2.cvtColor(cv2.convertScaleAbs(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), alpha=1.5, beta=-110), cv2.COLOR_GRAY2BGR)
    return img, q is not None

class PageIn(BaseModel): url: str = Field(pattern=URL); look: Literal["bw", "colour", "photo"] = "bw"

@router.post("/paper/page")
def page(b: PageIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    from . import image_limits, render  # noqa: F401  (the size limit for pictures)
    from .media_links import link
    import cv2
    need(db, u, "paperScan"); _mine(db, u, b.url, "image"); db.commit()      # nothing is held while OpenCV works
    src = render.path_of(b.url)
    if not src: raise HTTPException(409, "This photo isn't ready yet. Try again in a moment")
    try:
        from PIL import Image
        with Image.open(src) as im:
            if im.width * im.height > 50_000_000: raise HTTPException(413, "This photo is too big to scan")
        img = cv2.imread(src)
    except HTTPException: raise
    except Exception: img = None
    finally: render.release(src)
    if img is None: raise HTTPException(422, "This photo can't be read")
    out, found = flat(img, b.look); mid = secrets.token_hex(12); tmp = os.path.join(render.media_dir(), f"scan-{mid}.jpg")
    if not cv2.imwrite(tmp, out, [cv2.IMWRITE_JPEG_QUALITY, 85]): raise HTTPException(422, "This photo can't be read")
    _keep(db, u, tmp, mid, "jpg", "image/jpeg", "image", PAGE, of=[b.url]); url = f"/media/{mid}.jpg"
    return {"url": url, "view": link(db, url, u.id), "found": found}

class PdfIn(BaseModel):
    pages: list[str] = Field(min_length=1, max_length=50); name: str = Field(default="", max_length=60); photos: list[str] = Field(default=[], max_length=200)      # photos: the pictures the pages came from, taken away too

@router.post("/paper/pdf")
def pdf(b: PdfIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    from PIL import Image
    from . import image_limits, render  # noqa: F401
    from .user_app import setting
    need(db, u, "paperScan"); most = int(setting(db, "limits.paperScanPages", u) or 20)
    if len(b.pages) > most: raise HTTPException(400, f"A scan can have up to {most} pages")
    if any(not re.fullmatch(URL, x) for x in (*b.pages, *b.photos)): raise HTTPException(400, "Scan the pages first")
    rows = [_mine(db, u, x, "image") for x in b.pages]
    if any(m.name != PAGE for m in rows): raise HTTPException(400, "Scan the pages first")
    db.commit(); mid = secrets.token_hex(12); tmp = os.path.join(render.media_dir(), f"scan-{mid}.pdf"); imgs, paths = [], []
    try:
        for x in b.pages:
            p = render.path_of(x)
            if not p: raise HTTPException(409, "A page isn't ready yet. Try again in a moment")
            paths.append(p); imgs.append(Image.open(p))
        imgs[0].save(tmp, "PDF", save_all=True, append_images=imgs[1:], resolution=150, producer="LoopVib")
    finally:
        for i in imgs: i.close()
        for p in paths: render.release(p)
    name = (re.sub(r"[^\w .()-]", "", b.name).strip(" .") or "Scan") + ".pdf"
    m = _keep(db, u, tmp, mid, "pdf", "application/pdf", "file", name, of=b.pages); size = m.size
    for x in {*b.pages, *b.photos}:
        f = db.get(M.MediaFile, x.split("/")[-1].split(".")[0])
        if f and f.owner_id == u.id and f.kind == "image": _gone(db, f)
    return {"url": f"/media/{mid}.pdf", "name": name, "mime": "application/pdf", "size": size, "pages": len(b.pages)}


# ---------- moving photos ----------
class MovingIn(BaseModel): photo: str = Field(pattern=URL); film: str = Field(pattern=URL); sound: bool = False

def film_cmd(src: str, out: str, sec: int, sound: bool) -> list[str]:
    from .render import FFMPEG
    return [FFMPEG, "-y", "-i", src, "-t", str(sec), "-map", "0:v:0", *(["-map", "0:a:0?", "-c:a", "aac", "-b:a", "96k"] if sound else ["-an"]), "-vf", "scale='min(1080,iw)':-2", "-c:v", "libx264", "-preset", "veryfast", "-crf", "26",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-map_metadata", "-1", out]

@router.post("/media/moving")
def moving(b: MovingIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    """My photo and the film my phone kept with it → the same photo under a new link that can move. The film as it was sent is taken away."""
    import shutil
    from . import render
    from .media_links import link
    from .routes_uploads import probe_duration
    from .user_app import setting
    need(db, u, "movingPhotos"); ph = _mine(db, u, b.photo, "image"); _mine(db, u, b.film, "video"); sec = int(setting(db, "limits.movingPhotoSec", u) or FILM_SEC)
    if not render.FFMPEG: raise HTTPException(503, "Moving photos aren't ready on this server")
    mime, name = ph.mime, ph.name; ext = PIC_EXT.get(mime); db.commit()      # the ending comes from what the file is, not from the sent link
    if ext is None: raise HTTPException(400, "Choose a photo")
    mid = "mv" + secrets.token_hex(12); d = render.media_dir(); tp, tf = os.path.join(d, f"mov-{mid}.{ext}"), os.path.join(d, f"mov-{mid}.mp4"); a = c = None
    try:
        a, c = render.path_of(b.photo), render.path_of(b.film)
        if not a or not c: raise HTTPException(409, "This photo isn't ready yet. Try again in a moment")
        try: render.run(film_cmd(c, tf, sec, b.sound))
        except Exception: raise HTTPException(422, "The moving part of this photo can't be read")
        shutil.copyfile(a, tp)
        _keep(db, u, tf, mid + "f", "mp4", "video/mp4", "video", None, probe_duration(tf), of=[b.film])
        _keep(db, u, tp, mid, ext, mime, "image", name, of=[b.photo, b.film])
    finally:
        for x in (a, c): x and render.release(x)
        for x in (tp, tf):
            if os.path.exists(x): os.remove(x)
    db.add(M.KV(ns=FILM, key=mid, value={"by": u.id, "film": mid + "f"})); db.commit()
    for x in (b.film, b.photo): _gone(db, db.get(M.MediaFile, x.split("/")[-1].split(".")[0]))
    url = f"/media/{mid}.{ext}"; return {"url": url, "view": link(db, url, u.id), "kind": "image", "mime": mime}

@router.get("/media/moving/{name}")
def film(name: str, exp: int | None = Query(default=None), sig: str | None = Query(default=None, max_length=64), v: str | None = Query(default=None, max_length=40), vsig: str | None = Query(default=None, max_length=64),
         gc: str | None = Query(default=None, max_length=40), gv: str | None = Query(default=None, max_length=40), gsig: str | None = Query(default=None, max_length=64),
         authorization: str = Header(default=""), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A link to the film, for a person who may open the photo itself: the same rules, asked again here."""
    from .media_links import PRIVATE_TTL_SEC
    from .routes_media import _access, _file, _media_sig
    need(db, u, "movingPhotos"); m, mid, *_ = _file(db, name); _access(db, m, name, authorization, exp, sig, v, vsig, gc, gv, gsig)
    r = db.get(M.KV, (FILM, mid)); f = db.get(M.MediaFile, r.value["film"]) if r else None
    if f is None or f.scan_status != "clean": raise HTTPException(404, "Not found")
    n = f"{f.id}.mp4"; till = int(time.time()) + PRIVATE_TTL_SEC
    return {"url": f"/media/{n}?exp={till}&sig={_media_sig(n, till)}", "sec": f.duration_sec}

def purge(db: Session) -> int:
    """A film goes with its photo."""
    rows = db.scalars(select(M.KV).where(M.KV.ns == FILM, ~select(M.MediaFile.id).where(M.MediaFile.id == M.KV.key).exists()).limit(500)).all()
    for r in rows:
        f = db.get(M.MediaFile, r.value.get("film") or ""); db.delete(r); db.commit(); _gone(db, f)
    return len(rows)


# ---------- "Add yours" ----------
def may_start(db: Session, u: M.User) -> None:
    """A chain is a prompt for others once storyAddYours is on: adults start one, anyone who may see it answers."""
    from .adult import need_adult
    from .realtime import feature
    if feature(db, u, "storyAddYours"): need_adult(u, "Only people aged 18 and over can start an Add yours")

@router.post("/admin/chains/{sid}/end")
def end_prompt(sid: str, a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    """Nobody can add to it any more; what is there stays until it ends by itself."""
    s = db.get(M.Spark, sid[:40]); s = db.get(M.Spark, s.chain_id) if s and s.chain_id else s
    if not s: raise HTTPException(404, "Story not found")
    s.chain_open = False; audit(db, a.handle, "story.prompt_ended", s.id); db.commit(); return {"ok": True, "id": s.id}

@router.get("/admin/chains")
def prompts(a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    """Open prompts on Stories everyone can see, newest first: for the staff to end one. Private ones are not listed."""
    from sqlalchemy import func
    f = M.Spark.__table__.alias()
    rows = db.execute(select(M.Spark, M.User.handle, select(func.count()).select_from(f).where(f.c.chain_id == M.Spark.id).scalar_subquery()).join(M.User, M.User.id == M.Spark.author_id)
                      .where(M.Spark.chain_open == True, M.Spark.chain_id.is_(None), M.Spark.close == False, M.Spark.include_ids.is_(None), M.Spark.expires_at > M.now_ms())  # noqa: E712
                      .order_by(M.Spark.at.desc()).limit(100)).all()
    return {"items": [{"id": s.id, "text": s.text, "by": h, "at": s.at, "answers": n} for s, h, n in rows]}
