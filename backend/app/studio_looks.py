# Restored by vl9 (22 Dec): this was app/studio_more.py until ded69d9eb gave that name to a new module and dropped these looks, SWITCH and helpers (CI ImportError). studio_more re-exports them.
"""Studio tools, parts 13, 16 and 17 of the owner's 37 (16 Dec): video colour (videoColour), split for Moods (moodSplit), change or shrink a file (fileChange).
The jobs wait in the same queue as every Studio tool (studio_jobs.py) and are made by the same engine (studio_ffmpeg.py); here are their rules and their filters.

LOOKS  KV ("videolook", "<uid>:<id>") {id, owner, name, n, d, at}: a .cube file the person brings. Only its numbers are kept (checked, at most 25 steps a side), never the
       file; at most 5. Only the owner can use it. GET/POST /studio/looks, DELETE /studio/looks/{id}.
PREVIEW POST /studio/colour/preview: one picture of the person's own video with the colour on it, sent back and not kept."""
import base64, math, os, re, subprocess, sys, tempfile
from array import array
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .ratelimit import write_limit
from .security import audit, current_user

router = APIRouter(tags=["studio"])
NS = "videolook"; LOOKS_MAX, STEPS_MAX, CUBE_MAX = 5, 25, 4_000_000
SWITCH = {"colour": "videoColour", "gif": "fileChange", "shrink": "fileChange", "photo_change": "fileChange", "photos_pdf": "fileChange", "project": "studioProjects", "tts": "studioVoice"}      # a tool of these types needs its own switch too
SIZES = {"big": (4096, 90), "medium": (2048, 82), "small": (1280, 74)}      # longest side, quality


# ---------------------------------------------------------------- a look file
def read_cube(text: str) -> tuple[int, array]:
    """The colour table of a .cube file as (steps a side, numbers r g b, red running fastest) or ValueError with a plain reason."""
    n = None; a = array("f"); bad = ValueError("This file is not a .cube look")
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line: continue
        if line[0].isdigit() or line[0] in "-.":
            try: r = [float(x) for x in line.split()]
            except ValueError: raise bad
            if len(r) != 3 or not all(math.isfinite(x) for x in r): raise bad
            a.extend(max(0.0, min(1.0, x)) for x in r)
            if n and len(a) > 3 * n ** 3: raise ValueError("This look file has too many lines")
            continue
        k, _, v = line.partition(" ")
        if k == "LUT_3D_SIZE":
            if not v.strip().isdigit() or not 2 <= int(v) <= 65: raise ValueError("A look file has 2 to 65 steps")
            n = int(v)
        elif k == "LUT_1D_SIZE": raise ValueError("This is a 1D look file. Please use a 3D one")
        elif k == "DOMAIN_MIN" and v.split() and any(x.strip("0.") for x in v.split()) or k == "DOMAIN_MAX" and any(x.rstrip("0").rstrip(".") != "1" for x in v.split()): raise ValueError("Only looks for ordinary video (0 to 1) work")
    if not n or len(a) != 3 * n ** 3: raise ValueError("This look file is not complete")
    if n <= STEPS_MAX: return n, a
    m = STEPS_MAX; at = [(min(int(x), n - 2), x - min(int(x), n - 2)) for x in (i * (n - 1) / (m - 1) for i in range(m))]; out = array("f")      # fewer steps, the colours between them worked out
    for bi, bf in at:
        for gi, gf in at:
            for ri, rf in at:
                for c in range(3):
                    v = 0.0
                    for db, wb in ((0, 1 - bf), (1, bf)):
                        for dg, wg in ((0, 1 - gf), (1, gf)):
                            q = 3 * (((bi + db) * n + gi + dg) * n + ri) + c; v += wb * wg * (a[q] * (1 - rf) + a[q + 3] * rf)
                    out.append(v)
    return m, out

def packed(a: array) -> str:
    w = array("H", (round(x * 65535) for x in a))
    if sys.byteorder == "big": w.byteswap()
    return base64.b64encode(w.tobytes()).decode()

def cube_text(v: dict) -> str:
    w = array("H"); w.frombytes(base64.b64decode(v["d"]))
    if sys.byteorder == "big": w.byteswap()
    return f"LUT_3D_SIZE {v['n']}\n" + "".join("%.5f %.5f %.5f\n" % (w[i] / 65535, w[i + 1] / 65535, w[i + 2] / 65535) for i in range(0, len(w), 3))

def _need(db: Session, u: M.User):
    from .realtime import feature
    if not (feature(db, u, "studioJobs") and feature(db, u, "videoColour") is True): raise HTTPException(404, "Not available")

def own_looks(db: Session, uid: str) -> list: return [r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(f"{uid}:", autoescape=True)).order_by(M.KV.key).limit(LOOKS_MAX + 5))]

class LookIn(BaseModel): name: str = Field(min_length=1, max_length=40); text: str = Field(min_length=20, max_length=CUBE_MAX)

@router.get("/studio/looks")
def looks(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); return {"items": [{"id": v["id"], "name": v["name"]} for v in own_looks(db, u.id)], "max": LOOKS_MAX}

@router.post("/studio/looks")
def add_look(b: LookIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    _need(db, u)
    if len(own_looks(db, u.id)) >= LOOKS_MAX: raise HTTPException(409, f"You can keep {LOOKS_MAX} looks. Delete one first.")
    try: n, a = read_cube(b.text)
    except ValueError as e: raise HTTPException(422, str(e))
    name = " ".join(re.sub(r"\.cube$", "", b.name, flags=re.I).split())[:40] or "My look"; lid = M.nid("look")
    db.add(M.KV(ns=NS, key=f"{u.id}:{lid}", value={"id": lid, "owner": u.id, "name": name, "n": n, "d": packed(a), "at": M.now_ms()}))
    audit(db, u.handle, "studio.look", lid); db.commit(); return {"id": lid, "name": name}

@router.delete("/studio/looks/{lid}")
def drop_look(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(M.KV, (NS, f"{u.id}:{lid[:60]}"))
    if r: db.delete(r); db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- filters
def colour_vf(p: dict, cube: str | None) -> str:
    """Temperature, tint and the look, in that order. Nothing chosen: the picture as it is."""
    t, g, s = float(p.get("temp") or 0), float(p.get("tint") or 0), max(0.0, min(1.0, float(p.get("strength", 100)) / 100)); f = []
    if t: f.append(f"colortemperature=temperature={round(6500 - t * 25 if t > 0 else 6500 - t * 55)}:pl=1")
    if g: f.append(f"colorbalance=gm={-g / 100 * 0.3:.3f}:gs={-g / 100 * 0.1:.3f}:gh={-g / 100 * 0.1:.3f}")
    if cube and s > 0: f.append("format=gbrp" + (f",lut3d=file={cube}" if s >= 1 else f",split[la][lb];[lb]lut3d=file={cube}[lc];[lc][la]blend=all_mode=normal:all_opacity={s:.2f}"))
    return ",".join(f + ["format=yuv420p"]) if f else ""

def look_file(owner: str, lid: str | None, tmp: str) -> str | None:
    """The person's look written out for the engine; None: none chosen, or deleted since."""
    if not lid: return None
    from .db import SessionLocal
    with SessionLocal() as db: r = db.get(M.KV, (NS, f"{owner}:{lid}")); v = dict(r.value) if r else None
    if not v: return None
    path = os.path.join(tmp, "look.cube")
    with open(path, "w") as f: f.write(cube_text(v))
    return path

class ColourIn(BaseModel):
    src: str = Field(pattern=r"^/media/[A-Za-z0-9]{1,40}\.[a-z0-9]{1,5}$"); temp: int = Field(default=0, ge=-100, le=100); tint: int = Field(default=0, ge=-100, le=100); strength: int = Field(default=100, ge=0, le=100); look: str | None = Field(default=None, max_length=60); at: float = Field(default=0, ge=0, le=7200)

@router.post("/studio/colour/preview")
def preview(b: ColourIn, u: M.User = Depends(write_limit("upload_init")), db: Session = Depends(get_db)):
    from .ai_stop import refuse
    from .render import path_of, release
    from .studio_ffmpeg import ONLY, binary
    _need(db, u); refuse(db)
    mf = db.get(M.MediaFile, b.src[7:].split(".")[0])
    if not mf or mf.owner_id != u.id or mf.kind != "video": raise HTTPException(404, "Choose a video of yours")
    if mf.scan_status != "clean": raise HTTPException(409, "This file is still being checked")
    e = binary()
    if not e: raise HTTPException(503, "Studio tools aren't ready yet")
    if b.look and not db.get(M.KV, (NS, f"{u.id}:{b.look}")): raise HTTPException(404, "That look is gone")
    dur = mf.duration_sec or 0; uid = u.id; db.commit(); src = path_of(b.src)
    if not src: raise HTTPException(404, "Choose a video of yours")
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "p.jpg"); vf = colour_vf(b.model_dump(), look_file(uid, b.look, tmp))
        try: subprocess.run([e, "-hide_banner", "-nostdin", "-y", "-ss", f"{min(b.at, max(0, dur - 0.2)):.2f}", *ONLY, "-i", src, "-map", "0:v:0", "-frames:v", "1", "-vf", "scale='min(540,iw)':-2" + ("," + vf if vf else ""), "-c:v", "mjpeg", "-pix_fmt", "yuvj420p", "-q:v", "4", "-f", "image2", "-update", "1", out], capture_output=True, timeout=25, check=True)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired): raise HTTPException(422, "This picture could not be made")
        finally: release(src)
        if not os.path.exists(out): raise HTTPException(422, "There is no picture at that moment")
        with open(out, "rb") as f: return {"jpg": base64.b64encode(f.read()).decode()}


# ---------------------------------------------------------------- photos and papers
def change_photo(src: str, out: str, fmt: str, size: str):
    """Another type or a smaller copy. Nothing of the photo's hidden notes (place, phone) goes along."""
    from PIL import Image, ImageOps
    from . import image_limits  # noqa: F401
    side, q = SIZES.get(size, SIZES["big"])
    with Image.open(src) as i:
        i = ImageOps.exif_transpose(i); i.thumbnail((side, side), Image.LANCZOS)
        if fmt == "jpg":
            if i.mode in ("RGBA", "LA", "P"): i = i.convert("RGBA"); paper = Image.new("RGB", i.size, "white"); paper.paste(i, mask=i.split()[-1]); i = paper
            i.convert("RGB").save(out, "JPEG", quality=q, optimize=True)
        elif fmt == "webp": (i if i.mode in ("RGB", "RGBA") else i.convert("RGBA")).save(out, "WEBP", quality=q)
        else: (i if i.mode in ("RGB", "RGBA", "L") else i.convert("RGBA")).save(out, "PNG", optimize=True)

def photos_pdf(paths: list[str], out: str):
    """One photo on each A4 page, whole, upright or lying down as the photo is."""
    from PIL import Image, ImageOps
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas
    from . import image_limits  # noqa: F401
    import io
    c = canvas.Canvas(out); c.setTitle("Photos")
    for p in paths:
        with Image.open(p) as i:
            i = ImageOps.exif_transpose(i).convert("RGB"); i.thumbnail((2200, 2200), Image.LANCZOS); w, h = (842, 595) if i.width > i.height else (595, 842)
            k = min((w - 48) / i.width, (h - 48) / i.height); b = io.BytesIO(); i.save(b, "JPEG", quality=85); b.seek(0)
            c.setPageSize((w, h)); c.drawImage(ImageReader(b), (w - i.width * k) / 2, (h - i.height * k) / 2, i.width * k, i.height * k); c.showPage()
    c.save()
