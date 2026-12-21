"""Pets, part 3 (owner 15 Dec preview of 38 screens; the gaps after pet_care): sound library, stickers with words, magic looks.

Switches, all OFF, all only while Pet Corner (and the part they extend) is on:
  petSounds     sound library (home / wild) the admin fills with sound links; empty until the admin adds them. Playing a sound is the owner's tap.
  petStickers   word stickers per feeling ("Feed me!", "Nap time"); admin can add or replace the words.
  petMagic      the names of the photo looks the camera already has, picked for pets; the look itself runs on the phone (lensFx).
  petStories   the owner links their own posts and stories to a pet; the pet page lists them. Anyone opening a post still goes through the
               normal post check, so a private post stays private. Unlinking is always allowed.
Admin: GET/PUT /admin/pets/fun (sounds, stickers)."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .security import audit, current_user
from . import pet_care as PC
from .addons.routes_addons_b12 import B12Pet

for _k, _d in (("petSounds", []), ("petStickers", []), ("petMagic", []), ("petStories", [])):
    BASE["features"].setdefault(_k, False); META[_k] = ("glow", "vibeloop10", "normal", _d)
router = APIRouter(tags=["pets"])
CFG = "petfun_admin"
STICKERS = {"happy": ["Best day ever", "So happy"], "playful": ["Play with me!", "Ball time"], "calm": ["Chill mode"], "love": ["Love you"],
            "sleepy": ["Nap time", "Do not disturb"], "hungry": ["Feed me!", "Snack please"], "sad": ["Miss you"], "afraid": ["Hold me"]}
MAGIC = ["warm", "sparkle", "festival", "vintage", "blush", "movie", "portraitblur"]   # keys of the camera lenses (Lens.tsx, lensFx.ts)

def _on(db: Session, u: M.User, key: str) -> bool:
    return PC._feature(db, u, key)

def _need(db, u, key):
    if not _on(db, u, key): raise HTTPException(404, "Not available")

def cfg(db: Session) -> dict:
    r = db.get(M.KV, ("config", CFG)); return dict((r.value if r else None) or {})

@router.get("/pets/fun/sounds")
def sounds(kind: str = "home", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "petSounds")
    return {"kind": kind, "sounds": [s for s in cfg(db).get("sounds", []) if s.get("kind") == kind]}

@router.get("/pets/fun/stickers")
def stickers(mood: str | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "petStickers"); s = {**STICKERS, **(cfg(db).get("stickers") or {})}
    return {"stickers": {mood: s.get(mood, [])} if mood else s}

@router.get("/pets/fun/magic")
def magic(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "petMagic"); return {"looks": MAGIC}

class Sound(BaseModel):
    name: str = Field(min_length=1, max_length=40); kind: str = Field(pattern="^(home|wild)$"); url: str = Field(pattern=r"^https://", max_length=400)
class FunIn(BaseModel):
    sounds: list[Sound] | None = Field(None, max_length=200); stickers: dict[str, list[str]] | None = None

@router.get("/admin/pets/fun")
def admin_get(db: Session = Depends(get_db), _=Depends(perm("config.read"))): return {"defaults": STICKERS, **cfg(db)}

@router.put("/admin/pets/fun")
def admin_put(b: FunIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    row = kv_lock(db, "config", CFG); v = dict(row.value or {})
    if b.sounds is not None: v["sounds"] = [s.model_dump() for s in b.sounds]
    if b.stickers is not None: v["stickers"] = {k: [w[:30] for w in ws[:10]] for k, ws in b.stickers.items() if k in PC.MOODS}
    row.value = v; audit(db, a.id, "pets.fun", f"{len(v.get('sounds', []))} sounds"); db.commit(); return v


NS_ST = "petstories"; MAX_ST = 300

def _ids(db: Session, pid: str) -> list[str]:
    r = db.get(M.KV, (NS_ST, pid)); return list(((r.value if r else None) or {}).get("posts") or [])

@router.get("/pets/fun/{pid}/posts")
def pet_posts(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "petStories")
    if not db.get(B12Pet, pid): raise HTTPException(404, "Not found")
    return {"posts": _ids(db, pid)[::-1]}   # newest first; the phone opens each through the normal post route

class LinkIn(BaseModel):
    post: str = Field(min_length=1, max_length=64)

@router.post("/pets/fun/{pid}/posts")
def link_post(pid: str, b: LinkIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, "petStories"); PC._own(db, u, pid); post = db.get(M.Post, b.post)
    if not post or post.author_id != u.id: raise HTTPException(404, "Post not found")
    row = kv_lock(db, NS_ST, pid); ids = [i for i in _ids(db, pid) if i != b.post] + [b.post]
    row.value = {"posts": ids[-MAX_ST:]}; db.commit(); return {"posts": row.value["posts"][::-1]}

@router.delete("/pets/fun/{pid}/posts/{post}")
def unlink_post(pid: str, post: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    PC._own(db, u, pid); row = kv_lock(db, NS_ST, pid); row.value = {"posts": [i for i in _ids(db, pid) if i != post]}; db.commit(); return {"posts": row.value["posts"][::-1]}
