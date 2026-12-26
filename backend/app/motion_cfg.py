"""Motion & graphics (owner approval 28 Nov 2026: 266 places, .coord/OWNER_DECISION_MOTION_266_APPROVED_2026-11-28.md).

Master switch and strength are NOT duplicated here: they stay the existing Theme Studio tokens
theme.<social|chat>.motion.enabled / .durationMs. This adds only the per-area and per-place switches:
Config top-key `motion` (all config layers: base / zone / slab …; preview, versions and rollback come from routes_config):
  {"areas": {areaId: bool}, "places": {key: bool}}
R124 master kill switch: motion.master=false stops every motion everywhere, games included (one switch, any layer; Theme Studio's per-module
switch stays for social/chat). Effective rule for a place (the app's useMotion): motion.master != false AND theme motion enabled AND areas[area] != false AND places[key] (default
from the catalogue) AND the phone's Reduce Motion is off. Keys come only from the catalogue.
Admin artwork slots (catalogue rows with upload=true):
  GET  /motion/assets                     live artwork per slot (public; only inside its schedule)
  GET  /admin/motion/assets               all slots + current artwork   (perm config)
  PUT  /admin/motion/assets/{key} {mediaUrl|null, startAt?, endAt?, alt}   image already uploaded via /uploads; audited
Images only (PNG/WebP/SVG/GIF) that passed the safety scan; no Lottie or executable content."""
import json
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import audit
from .perms import perm

router = APIRouter()
STAFF = perm("config")
CATALOGUE: list[dict] = json.loads(Path(__file__).with_name("data").joinpath("motion_catalogue.json").read_text(encoding="utf-8"))
KEYS = {r["key"]: r for r in CATALOGUE}
GAMES = "games"   # R124 item 6: games have their own area switch even before their keys are listed (never on a game loop's critical path)
AREAS = sorted({r["area"] for r in CATALOGUE} | {GAMES})
SLOTS = [r["key"] for r in CATALOGUE if r["upload"]]
IMAGE_MIMES = {"image/png", "image/webp", "image/gif", "image/jpeg"}   # no SVG: it can carry script when opened from the media origin

DEFAULT = {"master": True, "areas": {}, "places": {r["key"]: r["default"] for r in CATALOGUE},
           "reduced": {"social": False, "chat": False}, "userControl": {"social": False, "chat": False},
           "heavyLowEnd": False}      # R190 Skyline (preview "Heavy motion on low-end phones"): OFF = places marked heavy stay still on low-end phones
_FX = json.loads(Path(__file__).with_name("data").joinpath("effects.json").read_text(encoding="utf-8"))   # effects engine (effects_engine.py): everything OFF, places = today's movement until a side is on
DEFAULT["effects"] = {"sides": {k: False for k, _ in _FX["sides"]}, "groups": {}, "families": {}, "items": {}, "speed": 1, "strength": 1, "presets": {}, "places": _FX["places"], "ads": {}}

def validate(v: dict) -> str | None:
    bad = set(v) - {"master", "areas", "places", "reduced", "userControl", "heavyLowEnd", "effects"}
    if "effects" in v:
        from .effects_engine import validate as _fx
        if (err := _fx(v["effects"])): return err
    if "master" in v and not isinstance(v["master"], bool): return "motion.master must be true/false"
    if "heavyLowEnd" in v and not isinstance(v["heavyLowEnd"], bool): return "motion.heavyLowEnd must be true/false"
    if bad: return f"motion: unknown keys {sorted(bad)} (master switch and speed are Theme Studio motion tokens)"
    for name, allowed in (("areas", set(AREAS)), ("places", set(KEYS)),
                          ("reduced", {"social", "chat"}), ("userControl", {"social", "chat"})):
        m = v.get(name, {})
        if not isinstance(m, dict): return f"motion.{name} must be an object"
        unk = set(m) - allowed
        if unk: return f"motion.{name}: unknown {sorted(unk)[:5]}"
        if any(not isinstance(x, bool) for x in m.values()): return f"motion.{name} values must be true/false"
    return None

def _kv(db, key):
    r = db.get(M.KV, ("motionAssets", key)); return r.value if r else None

def _all(db) -> dict:
    """Every picture at once: the app asks for this list each time it starts, and it was one question for each of the 57 places."""
    return {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == "motionAssets"))}

@router.get("/motion/assets")
def live_assets(db: Session = Depends(get_db)):
    now = M.now_ms(); out = {}; have = _all(db)
    for k in SLOTS:
        a = have.get(k)
        if a and a.get("mediaUrl") and (a.get("startAt") or 0) <= now and (not a.get("endAt") or now < a["endAt"]):
            out[k] = {"url": a["mediaUrl"], "alt": a.get("alt", "")}
    return out

@router.get("/admin/motion/catalogue")
def catalogue(a: M.User = Depends(STAFF)):
    """The approved 266 places (key, area, default, upload, heavy) for the admin page."""
    return {"areas": AREAS, "places": CATALOGUE}

@router.get("/admin/motion/assets")
def admin_assets(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    have = _all(db); return [{"key": k, "area": KEYS[k]["area"], "asset": have.get(k)} for k in SLOTS]

def clean_image(db: Session, url: str) -> M.MediaFile:
    """The uploaded image behind a /media/ link staff want to show to everybody."""
    mf = db.get(M.MediaFile, url.split("/")[-1].split("?")[0].split(".")[0]) if url.startswith("/media/") else None
    if not mf: raise HTTPException(400, "Upload the image first, then use its /media/ link")
    if mf.mime not in IMAGE_MIMES: raise HTTPException(400, "Images only (PNG, WebP, GIF, JPEG)")
    if mf.scan_status != "clean": raise HTTPException(409, "This image hasn't passed the safety check yet")
    return mf

class AssetIn(BaseModel):
    mediaUrl: str | None = Field(default=None, max_length=200); alt: str = Field(default="", max_length=120)
    startAt: int | None = None; endAt: int | None = None

@router.put("/admin/motion/assets/{key}")
def put_asset(key: str, b: AssetIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if key not in SLOTS: raise HTTPException(404, "This place doesn't take artwork")
    if b.startAt and b.endAt and b.endAt <= b.startAt: raise HTTPException(400, "End must be after start")
    if b.mediaUrl:
        mf = clean_image(db, b.mediaUrl)
        from .media_publish import publish
        publish(db, mf, a.id)   # the one door that makes a file public (as routes_schedule.publish_files)
    old = _kv(db, key)
    val = {"mediaUrl": b.mediaUrl, "alt": b.alt.strip(), "startAt": b.startAt, "endAt": b.endAt, "by": a.handle, "at": M.now_ms()}
    if b.mediaUrl is None:
        r = db.get(M.KV, ("motionAssets", key))
        if r: db.delete(r)
    else: db.merge(M.KV(ns="motionAssets", key=key, value=val))
    audit(db, a.handle, "motion.asset", f"{key} {(old or {}).get('mediaUrl')} -> {b.mediaUrl}"[:300]); db.commit()
    return {"key": key, "asset": val if b.mediaUrl else None}
