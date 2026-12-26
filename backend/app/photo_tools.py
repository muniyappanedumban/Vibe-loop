"""Three more tools of Studio extras (studio_more.py includes this router), each behind its own switch, all OFF. The person's OWN photos only; nothing leaves the server.
  newBackground  POST /studio/new-back {url, colour | photo | festival}   the subject on a plain colour, on another photo of theirs, or on the colours of a festival
  enlargePhoto   POST /studio/enlarge {url}    twice as wide and high, with nothing made up (magic_edit.enlarge)
  thingPlaces    POST /studio/things {url}     what is in the photo and where; needs the pack "places" (engine_packs.py), says so while it isn't here. Never who somebody is
  GET /studio/photo-tools    which of them this person has, and the festivals to choose from
The festivals are festival_looks.py's own list and only while that part is on for the person; without it that choice isn't there. This file makes no scenes.
A picture another person already posted publicly is refused as in Magic Edit; a photo with a new background gets the calm "May be edited" note while that switch is on (edited_signs.py)."""
import os, re, secrets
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
SIDE = 1400      # the size the subject is looked for in


def _on(db: Session, u: M.User, k: str) -> bool:
    from .realtime import feature
    return feature(db, u, k) is True

def _need(db: Session, u: M.User, k: str) -> None:
    from .ai_stop import refuse
    if not _on(db, u, k): raise HTTPException(404, "Not available")
    refuse(db)      # the emergency stop

def _photo(db: Session, u: M.User, url: str, theirs: bool = False):
    """(the file's row, the picture). theirs: also not one that another person has in a public post."""
    from . import magic_edit as ME, render
    mf = ME._own(db, u, url)
    if mf.kind != "image": raise HTTPException(400, "Choose a photo")
    p = ME._file(url)
    try:
        if theirs and (theirs_is := ME._theirs(db, u, p)): raise HTTPException(403, f"This picture is {theirs_is}'s post. It stays as they made it")
        return mf, ME.load(p)
    finally: render.release(p)


def festivals(db: Session, u: M.User) -> list[dict]:
    """[{id, name, look}] of festival_looks.py, or nothing: the part isn't on this server, is off, stopped, or a festival is a quiet one."""
    try:
        from importlib import import_module; FL = import_module("app.festival_looks")      # by name: the file comes with the festivals
        if not _on(db, u, FL.KEY): return []
        v = FL.pack(db); off = set(v.get("off") or ())
        return [] if v.get("stop") else [{"id": x["id"], "name": x["name"], "look": x["look"]} for x in FL.book()["festivals"] if x.get("scene") not in (None, "none") and not x.get("calm") and x["id"] not in off and len(x.get("look") or []) >= 3]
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
    return np.clip(cv2.resize(base * (1 - lights[..., 3:]) + lights[..., :3], (w, h), interpolation=cv2.INTER_CUBIC), 0, 255).astype(np.uint8)

def on_back(img, alpha, back):
    """The subject over the new background. Half-seen edges take a little of it, so no rim of the old place stays."""
    import cv2, numpy as np
    a = cv2.resize(alpha, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_LINEAR).astype(np.float32)[..., None] / 255
    return np.clip(img * a + back * (1 - a), 0, 255).round().astype(np.uint8)


class BackIn(BaseModel):
    url: str = Field(max_length=120, pattern=r"^/media/[\w.-]+$"); colour: str | None = Field(None, pattern=r"^#[0-9A-Fa-f]{6}$"); photo: str | None = Field(None, max_length=120, pattern=r"^/media/[\w.-]+$"); festival: str | None = Field(None, max_length=40)

@router.post("/studio/new-back")
def new_back(b: BackIn, u: M.User = Depends(write_limit("photo_sticker")), db: Session = Depends(get_db)):
    import cv2, numpy as np
    from . import edited_signs as ES, magic_edit as ME, render, social_more as SM
    _need(db, u, "newBackground")
    if sum(x is not None for x in (b.colour, b.photo, b.festival)) != 1: raise HTTPException(400, "Choose one background: a colour, a photo of yours or a festival")
    look = next((f["look"] for f in festivals(db, u) if f["id"] == b.festival), None) if b.festival is not None else None
    if b.festival is not None and not look: raise HTTPException(404, "This festival isn't here")
    behind = _photo(db, u, b.photo, True)[1] if b.photo else None; mf, img = _photo(db, u, b.url, True); h, w = img.shape[:2]; file = SM.cut_file(db, u); db.commit()      # nothing is held while the picture is worked on
    if not SM._cutting.acquire(timeout=10): raise HTTPException(503, "Busy just now. Please try again in a moment")
    try: k = min(1.0, SIDE / max(h, w)); alpha = SM.alpha_of(cv2.resize(img, (max(1, round(w * k)), max(1, round(h * k))), interpolation=cv2.INTER_AREA) if k < 1 else img, os.path.join(render.media_dir(), f"back-{secrets.token_hex(6)}.png"), SIDE, file)
    finally: SM._cutting.release()
    if alpha is None: raise HTTPException(422, "Nothing stands out in this photo. Try one with a clear subject in the middle")
    if b.colour: back = np.empty_like(img); back[:] = _bgr(b.colour)
    else: back = ME.fit(behind, (w, h), "crop") if behind is not None else festival_back(look, w, h)
    url = ME._save(db, u, on_back(img, alpha, back), mf); made = db.get(M.MediaFile, url.split("/")[-1].split(".")[0])
    if ES.on(db, u): ES.keep(db, made, {"signs": ["tool"]}); db.commit()
    return {"url": url, "view": ME.shown(db, url, u.id), "says": "The first photo stays as it was."}


class OneIn(BaseModel): url: str = Field(max_length=120, pattern=r"^/media/[\w.-]+$")

@router.post("/studio/enlarge")
def bigger(b: OneIn, u: M.User = Depends(write_limit("photo_sticker")), db: Session = Depends(get_db)):
    from . import magic_edit as ME
    _need(db, u, "enlargePhoto"); mf, img = _photo(db, u, b.url); db.commit(); out = ME.enlarge(img)
    if out is None: raise HTTPException(409, "This photo is already large enough")
    url = ME._save(db, u, out, mf); return {"url": url, "view": ME.shown(db, url, u.id), "width": int(out.shape[1]), "height": int(out.shape[0]), "says": ME.ENLARGED}

@router.post("/studio/things")
def things(b: OneIn, u: M.User = Depends(write_limit("photo_sticker")), db: Session = Depends(get_db)):
    """Looked at in a copy that is gone afterwards; what was seen is answered and not kept."""
    from . import engine_packs as EP, see_files, social_more as SM
    _need(db, u, "thingPlaces"); file = EP.file_of(db, "places")
    if not file: raise HTTPException(409, "This isn't ready yet. Our team is still putting it in place")
    img = _photo(db, u, b.url)[1]; db.commit()
    if not SM._cutting.acquire(timeout=10): raise HTTPException(503, "Busy just now. Please try again in a moment")
    try: got = see_files.ask("places", file, img)
    finally: SM._cutting.release()
    if got is None: raise HTTPException(503, "Busy just now. Please try again in a moment")
    return {"things": got, "says": "It can be wrong, and it only knows eighty kinds of things. It never says who somebody is."}

@router.get("/studio/photo-tools")
def which(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import engine_packs as EP
    on = {k: _on(db, u, k) for k in KEYS}
    return {**on, "thingsReady": on["thingPlaces"] and EP.file_of(db, "places") is not None, "festivals": festivals(db, u) if on["newBackground"] else []}
