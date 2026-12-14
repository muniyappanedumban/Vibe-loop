"""RAJI Vision (R192, owner decision 8, 12 Dec): the 15 AI/vision features under one admin-controlled engine.
features.rjiVision OFF by default; every feature has its own admin on/off. No outside AI spend: the ready ones
run on tools already here (ffmpeg via video_ops, Whisper via captions, the free local text model via rji_models);
the ones that need an image/audio model stay honestly 'waiting for the model' until the owner installs one and the
admin registers its path — never faked (same honest rule as RAJI Studio's lip-sync). The Hugging Face account that
downloads a model is the owner's; its token lives on the server, never in the app or repo."""
from typing import Literal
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

BASE["features"].setdefault("rjiVision", False); META["rjiVision"] = ("core", "vibeloop-rji", "low", ["rji"])
router = APIRouter(tags=["rji"])
NS = "rji"
STAFF = perm("config")

# needs: ffmpeg | whisper | text | audio-model | vision-model | client. The ready ones reuse code already in the app.
FEATURES = {
    "altText":        {"name": "Photo alt-text",            "needs": "vision-model"},
    "objectTags":     {"name": "Object & scene tags",       "needs": "vision-model"},
    "bgRemoval":      {"name": "Background removal",         "needs": "vision-model"},
    "upscale":        {"name": "Image upscaling",            "needs": "vision-model"},
    "snapFilter":     {"name": "Smart snap filter",          "needs": "vision-model"},
    "faceLight":      {"name": "Face-aware light",           "needs": "vision-model"},
    "thumbnail":      {"name": "Thumbnail suggestion",       "needs": "vision-model"},
    "storyboard":     {"name": "Storyboard from a script",   "needs": "text"},
    "aiMusic":        {"name": "AI background music",         "needs": "audio-model"},
    "sceneDetect":    {"name": "Scene detection",            "needs": "ffmpeg"},
    "reelTrim":       {"name": "Best-moments reel trim",      "needs": "ffmpeg"},
    "colourLook":     {"name": "Colour & look suggestions",   "needs": "ffmpeg"},
    "captions":       {"name": "Video captions & subtitles",  "needs": "whisper"},
    "subtitleXlate":  {"name": "Translated subtitles",        "needs": "whisper"},
    "panoramaView":   {"name": "360 panorama viewer",         "needs": "client"},
}
MODEL_NEEDS = ("vision-model", "audio-model")
DEFAULTS = {"features": {k: False for k in FEATURES}, "device": "cpu", "hfAccount": "", "engines": {}, "perDayAll": 200}
DEVICES = ("cpu", "gpu", "phone")


def config(db: Session) -> dict:
    r = db.get(M.KV, (NS, "vision")); v = (r.value if r else None) or {}
    out = {**DEFAULTS, **{k: v[k] for k in v if k in DEFAULTS}}
    out["features"] = {**DEFAULTS["features"], **(v.get("features") or {})}
    out["engines"] = dict(v.get("engines") or {})
    return out


def _ready(db: Session, cfg: dict, needs: str) -> bool:
    """Is the tool a feature needs actually here right now? Never guesses yes."""
    if needs in ("ffmpeg", "client"): return True                 # ffmpeg ships on the media server; the panorama viewer is client-side
    if needs == "whisper":
        from .captions import capable; return capable()
    if needs == "text":
        from .rji_models import config as mc; return bool(mc(db).get("serverOn"))
    eng = (cfg.get("engines") or {}).get(needs) or {}             # vision-model / audio-model: only when the owner installed one and the admin registered its bin+model
    import os
    return bool(eng.get("bin") and eng.get("model") and os.path.exists(eng["bin"]) and os.path.exists(eng["model"]))


def status_of(db: Session, cfg: dict, key: str) -> str:
    f = FEATURES[key]
    if not cfg["features"].get(key): return "off"
    return "ready" if _ready(db, cfg, f["needs"]) else "waiting_model"


def ensure(db: Session, key: str) -> dict:
    """Run-time guard for a Vision feature. Raises until the engine is really present. Callers get the needs/engine back."""
    from .realtime import feature
    if feature(db, None, "rjiVision") is not True: raise HTTPException(404, "RAJI Vision is off")
    if key not in FEATURES: raise HTTPException(404, "Unknown vision feature")
    cfg = config(db); st = status_of(db, cfg, key)
    if st == "off": raise HTTPException(403, f"{FEATURES[key]['name']} is off in RAJI Vision settings")
    if st == "waiting_model": raise HTTPException(409, f"engine_waiting: {FEATURES[key]['name']} needs a model the owner has not installed yet")
    return {"needs": FEATURES[key]["needs"], "cfg": cfg}


@router.get("/rji/vision/capabilities")
def capabilities(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    from .rji_ai import on_for
    if not on_for(db, u) or feature(db, u, "rjiVision") is not True: raise HTTPException(404, "Not available")
    cfg = config(db)
    items = [{"key": k, "name": FEATURES[k]["name"], "needs": FEATURES[k]["needs"], "status": status_of(db, cfg, k)} for k in FEATURES]
    return {"items": items, "note": "A tool marked Waiting needs a picture or sound model that is not installed yet. Nothing is faked and no paid cloud is used. The rest run on your phone or our server at no cost."}


class VisionIn(BaseModel):
    features: dict[str, bool] | None = None
    device: Literal["cpu", "gpu", "phone"] | None = None
    hfAccount: str | None = Field(default=None, max_length=120)
    engines: dict[str, dict] | None = None
    perDayAll: int | None = Field(default=None, ge=0, le=1_000_000)


@router.get("/admin/rji/vision")
def admin_get(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    cfg = config(db)
    return {**cfg, "devices": list(DEVICES),
            "catalogue": {k: {"name": v["name"], "needs": v["needs"], "status": status_of(db, cfg, k)} for k, v in FEATURES.items()},
            "note": "Free: features on ffmpeg/Whisper/the local text model. 'waiting_model': register an owner-installed image/audio engine (bin+model path) to turn them on. No outside AI spend."}


@router.put("/admin/rji/vision")
def admin_put(b: VisionIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if b.features and any(k not in FEATURES for k in b.features): raise HTTPException(422, "unknown vision feature")
    if b.engines and any(n not in MODEL_NEEDS for n in b.engines): raise HTTPException(422, "engine keys are vision-model / audio-model")
    row = kv_lock(db, NS, "vision", {}); v = dict(row.value or {}); d = b.model_dump(exclude_none=True)
    if "features" in d: d["features"] = {**(v.get("features") or {}), **d["features"]}
    if "engines" in d: d["engines"] = {**(v.get("engines") or {}), **d["engines"]}
    row.value = {**v, **d}; audit(db, a.handle, "rji.vision", ",".join(sorted(d))); db.commit()
    return admin_get(a, db)
