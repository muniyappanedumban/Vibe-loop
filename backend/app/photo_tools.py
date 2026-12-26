"""Three more tools of Studio extras (studio_more.py includes this router), each behind its own switch, all OFF. The person's OWN photos only; nothing leaves the server.
  newBackground  POST /studio/new-back {url, colour | photo | festival [scene]}   the subject on a plain colour, on another photo of theirs, or on a festival: its drawn scene, or its colours
  enlargePhoto   POST /studio/enlarge {url}    twice as wide and high, with nothing made up (magic_edit.enlarge)
  thingPlaces    POST /studio/things {url}     what is in the photo and where; needs the pack "places" (engine_packs.py), says so while it isn't here. Never who somebody is
  GET /studio/photo-tools    which of them this person has, and the festivals to choose from
The festivals are festival_looks.py's own list and only while that part is on for the person; without it that choice isn't there. Its scenes are our own drawings, made large beforehand (backend/scripts/festival_pictures.py large); without one, or while staff gave the festival other colours, its colours stand in.
New background and Enlarge refuse a picture that another person posted publicly, as Magic Edit does; a photo with a new background gets the calm "May be edited" note while that switch is on (edited_signs.py)."""
import contextlib, os, secrets, tempfile
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE as _BASE
from .db import get_db
from .feature_registry import META as _META
from .ratelimit import write_limit
from .security import current_user

router = APIRouter(tags=["studio-more"])
KEYS = ("newBackground", "enlargePhoto", "thingPlaces")
for _k in (*KEYS, "cleanCut"): _BASE["features"].setdefault(_k, False); _META[_k] = ("glow", "LoopVib15", "normal", [])
SCENES = Path(__file__).parent / "assets" / "festback"
SIDE = 1400      # the size the subject is looked for in


def _on(db: Session, u: M.User, k: str) -> bool:
    from .realtime import feature
    return feature(db, u, k) is True

def _need(db: Session, u: M.User, k: str) -> None:
    from .ai_stop import refuse
    if not _on(db, u, k): raise HTTPException(404, "Not available")
    refuse(db)      # the emergency stop

@contextlib.contextmanager
def _photo(db: Session, u: M.User, url: str, side: int, theirs: bool = False):
    """(the file's row, where it lies, a copy of at most `side`). theirs: also not one that another person has in a public post."""
    from . import magic_edit as ME, render
    mf = ME._own(db, u, url)
    if mf.kind != "image": raise HTTPException(400, "Choose a photo")
    p = ME._file(url)
    try:
        small = ME.load(p, side)
        if theirs and (theirs_is := ME._theirs(db, u, p, small)): raise HTTPException(403, f"This picture is {theirs_is}'s post. It stays as they made it")
        db.commit(); yield mf, p, small      # no database connection is held while the picture is worked on
    finally: render.release(p)


def festivals(db: Session, u: M.User) -> list[dict]:
    """[{id, name, look, pic}] of festival_looks.py (pic: the small picture of its scene, "" when only its colours are here), or nothing: the part isn't on this server, is off, stopped, or a festival is a quiet one."""
    try:
        from importlib import import_module; FL = import_module("app.festival_looks")      # by name: the file comes with the festivals
        if not _on(db, u, FL.KEY): return []
        v = FL.pack(db); small = lambda i: FL.pic(FL.row(v, i)) if hasattr(FL, "pic") and (SCENES / f"{i}.webp").is_file() else ""; off = set(v.get("off") or ())
        return [] if v.get("stop") else [{"id": x["id"], "name": x["name"], "look": x["look"], "pic": small(x["id"])} for x in FL.book()["festivals"] if x.get("scene") not in (None, "none") and not x.get("calm") and x["id"] not in off and len(x.get("look") or []) >= 3]
    except (ImportError, AttributeError, KeyError, TypeError): return []

def _bgr(hex_: str) -> tuple[int, int, int]: return tuple(int(hex_[i:i + 2], 16) for i in (5, 3, 1))

def festival_back(look: list[str], w: int, h: int):
    """The festival's own colours: the first two from top to bottom, the others as soft round lights. The same festival always looks the same."""
    import cv2, numpy as np
    t = np.linspace(0, 1, 256, dtype=np.float32)[:, None, None]; base = np.repeat(np.array(_bgr(look[0]), np.float32) * (1 - t) + np.array(_bgr(look[1]), np.float32) * t, 256, axis=1); r = np.random.default_rng(sum(map(ord, "".join(look))))
    lights = np.zeros((256, 256, 4), np.float32)
    for i in range(26):
        one = np.zeros((256, 256), np.float32); cv2.circle(one, (int(r.integers(0, 256)), int(r.integers(0, 256))), int(r.integers(5, 22)), 1.0, -1, cv2.LINE_AA); a = cv2.GaussianBlur(one, (0, 0), 1.6)[..., None] * float(r.uniform(0.15, 0.55)); c = np.array(_bgr(look[2 + i % (len(look) - 2)]), np.float32)
        lights = np.concatenate([lights[..., :3] * (1 - a) + c * a, lights[..., 3:] * (1 - a) + a], -1)
    return cv2.resize(np.clip(base * (1 - lights[..., 3:]) + lights[..., :3], 0, 255).round().astype(np.uint8), (w, h), interpolation=cv2.INTER_CUBIC)

def scene_back(i: str, w: int, h: int):
    """The festival's drawn scene, cut to the photo's shape and not made larger here (over() does that a part at a time). None if the file can't be read."""
    import cv2, numpy as np
    from .magic_edit import fit
    try: img = cv2.imdecode(np.frombuffer((SCENES / f"{i}.webp").read_bytes(), np.uint8), cv2.IMREAD_COLOR)
    except OSError: return None
    if img is None: return None
    H, W = img.shape[:2]; k = min(1.0, W / w, H / h); return fit(img, (max(1, round(w * k)), max(1, round(h * k))), "crop")

def on_back(img, alpha, back):
    """The subject over the new background (a picture, or one colour), in img itself. Half-seen edges take a little of it, so no rim of the old place stays."""
    import numpy as np
    from .magic_edit import over
    over(img, back, 1 - alpha.astype(np.float32) / 255); return img


class BackIn(BaseModel):
    url: str = Field(max_length=120, pattern=r"^/media/[\w.-]+$"); colour: str | None = Field(None, pattern=r"^#[0-9A-Fa-f]{6}$"); photo: str | None = Field(None, max_length=120, pattern=r"^/media/[\w.-]+$"); festival: str | None = Field(None, max_length=40); scene: bool = False      # scene: its drawing, not only its colours

@router.post("/studio/new-back")
def new_back(b: BackIn, u: M.User = Depends(write_limit("photo_sticker")), db: Session = Depends(get_db)):
    import numpy as np
    from . import edited_signs as ES, magic_edit as ME, render, social_more as SM
    _need(db, u, "newBackground")
    if sum(x is not None for x in (b.colour, b.photo, b.festival)) != 1: raise HTTPException(400, "Choose one background: a colour, a photo of yours or a festival")
    fest = next((f for f in festivals(db, u) if f["id"] == b.festival), None) if b.festival is not None else None; look = fest and fest["look"]
    if b.festival is not None and not look: raise HTTPException(404, "This festival isn't here")
    file = SM.cut_file(db, u); db.commit()
    with SM.a_place(), _photo(db, u, b.url, SIDE, True) as (first, p, small):
        cut = SM.alpha_of(small, os.path.join(render.media_dir(), f"back-{secrets.token_hex(6)}.png"), SIDE, file)      # on a copy, before anything big is open
        if cut is None: raise HTTPException(422, "Nothing stands out in this photo. Try one with a clear subject in the middle")
        w, h = ME.size_of(p); k = min(1.0, ME.MAX_SIDE / max(w, h)); w, h = max(1, round(w * k)), max(1, round(h * k)); drawn = scene_back(b.festival, w, h) if fest and b.scene and fest["pic"] else None; back = _bgr(b.colour) if b.colour else drawn if drawn is not None else festival_back(look, *(max(1, round(x * min(1.0, 1000 / max(w, h)))) for x in (w, h))) if look else None      # only soft colours: a small copy is enough
        with tempfile.TemporaryFile() as f:
            if b.photo:
                with _photo(db, u, b.photo, ME.MAX_SIDE, True) as (_, _p, behind): ME.fit(behind, (w, h), "crop").tofile(f)      # on the disk while the other one is opened: never two big pictures at once
                del behind; f.flush(); back = np.memmap(f, np.uint8, "r", shape=(h, w, 3))
            url = ME._save(db, u, on_back(ME.load(p), cut, back), first)
    made = db.get(M.MediaFile, url.split("/")[-1].split(".")[0])
    if ES.on(db, u): ES.keep(db, made, {"signs": ["tool"]}); db.commit()
    return {"url": url, "view": ME.shown(db, url, u.id), "says": "The first photo stays as it was."} | ({"scene": drawn is not None} if fest else {})


class OneIn(BaseModel): url: str = Field(max_length=120, pattern=r"^/media/[\w.-]+$")

@router.post("/studio/enlarge")
def bigger(b: OneIn, u: M.User = Depends(write_limit("photo_sticker")), db: Session = Depends(get_db)):
    from . import magic_edit as ME, social_more as SM
    _need(db, u, "enlargePhoto"); db.commit()
    with SM.a_place(), _photo(db, u, b.url, ME.MAX_SIDE // 2, True) as (mf, p, img):
        if max(ME.size_of(p)) * 2 > ME.MAX_SIDE: raise HTTPException(409, "This photo is already large enough")
        out = ME.enlarge(img); url = ME._save(db, u, out, mf)
    return {"url": url, "view": ME.shown(db, url, u.id), "width": int(out.shape[1]), "height": int(out.shape[0]), "says": ME.ENLARGED}

@router.post("/studio/things")
def things(b: OneIn, u: M.User = Depends(write_limit("photo_sticker")), db: Session = Depends(get_db)):
    """Looked at in a copy that is gone afterwards; what was seen is answered and not kept."""
    from . import engine_packs as EP, magic_edit as ME, see_files, social_more as SM
    _need(db, u, "thingPlaces"); file = EP.file_of(db, "places")
    if not file: raise HTTPException(409, "This isn't ready yet. Our team is still putting it in place")
    db.commit()
    with SM.a_place(), _photo(db, u, b.url, 832) as (_, _p, img): got = see_files.ask("places", file, img)
    if got is None: raise HTTPException(503, "Busy just now. Please try again in a moment")
    return {"things": got, "says": "It can be wrong, and it only knows eighty kinds of things. It never says who somebody is."}

@router.get("/studio/photo-tools")
def which(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import engine_packs as EP
    on = {k: _on(db, u, k) for k in KEYS}
    return {**on, "thingsReady": on["thingPlaces"] and EP.file_of(db, "places") is not None, "festivals": festivals(db, u) if on["newBackground"] else []}
