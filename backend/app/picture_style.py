"""The standing picture style (owner 29 Dec 2026): every picture a model draws for LoopVib follows one photoreal, cinematic look, not a cartoon.
The look is one admin-editable text; the default is the owner's own words. Every image-making path (RAJI pictures, series cards, 3D people, posters,
map looks) reads it from here: styled(db, prompt) returns the prompt with the style added once, or unchanged while the switch is off.
  features.photorealStyle (OFF) · KV look/pictureStyle {text} · GET|PUT /admin/picture-style {text}; an empty text puts the owner's default back.
Rules kept by the callers: invented Indian figures only, never a real face, free tools only, nothing is drawn before staff look at it."""
import logging
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .feature_registry import META
from .db import get_db
from .kvutil import kv_lock
from .perms import perm
from .security import audit

log, router = logging.getLogger("vibeloop.style"), APIRouter(tags=["rji"])
KEY, NS, ROW, MAX = "photorealStyle", "look", "pictureStyle", 1200
BASE["features"].setdefault(KEY, False); META[KEY] = ("rji", "vibeloop10", "medium", [])      # platform-wide: posters and the map read it too, so it needs no other switch

DEFAULT = ("premium photorealistic 3D cinematic scene, high-resolution textures, roughness maps, normal maps, ambient occlusion, cinematic key lighting, "
           "subsurface scattering, emission and bloom, planar reflections, volumetric lighting, depth of field, filmic tone mapping, physically based rendering, "
           "ray tracing, global illumination, HDRI lighting, realistic soft shadows, ultra-detailed geometry, cinematic colour grading, physically accurate materials, "
           "professional studio-quality rendering with natural lighting and realistic environmental details, not a cartoon")


def clean(t: str | None) -> str:
    """One line, trimmed, at most MAX letters; nothing else is done to the owner's words."""
    return " ".join(str(t or "").split())[:MAX]

def text(db: Session) -> str:
    """The style text as set, or the owner's default."""
    v = (r.value if (r := db.get(M.KV, (NS, ROW))) else None) or {}; return clean(v.get("text")) or DEFAULT

def on(db: Session, u: M.User | None = None) -> bool:
    """Resolved for the person whose picture it is (per-person holds count); a path with nobody behind it asks as the server itself."""
    from .realtime import feature
    return feature(db, u, "photorealStyle") is True

def join(prompt: str, style: str) -> str:
    """The prompt with the style after it, once: a prompt that already carries it is left alone."""
    p, s = clean(prompt), clean(style)
    if not s or s.lower() in p.lower(): return p
    return f"{p}, {s}" if p else s

def styled(db: Session, prompt: str, u: M.User | None = None) -> str:
    """What every picture path sends to its drawing program: the words plus the standing style while the switch is on for that person."""
    return join(prompt, text(db)) if on(db, u) else clean(prompt)


class StyleIn(BaseModel):
    text: str = Field("", max_length=MAX)

def _view(db: Session, a: M.User) -> dict:
    return {"on": on(db, a), "text": text(db), "default": DEFAULT, "isDefault": text(db) == DEFAULT,
            "note": "Every picture a model draws for LoopVib gets these words after the person's own, so the look is the same everywhere. Leave the box empty to go back to the default."}

@router.get("/admin/picture-style")
def admin_get(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)): return _view(db, a)

@router.put("/admin/picture-style")
def admin_put(b: StyleIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    row = kv_lock(db, NS, ROW, {}); row.value = {"text": clean(b.text), "at": M.now_ms(), "by": a.handle}
    audit(db, a.handle, "picture.style", "default" if not clean(b.text) else "set"); db.commit(); return _view(db, a)
