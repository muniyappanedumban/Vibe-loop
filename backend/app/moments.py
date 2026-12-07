"""Moments (social spec §6/§12, vlq #335) — what used to be called "snaps", extended (no new table; kv + existing rows).

- Names are admin-set: Hush calls them "Zaps" (owner 29 Nov), Glow "Sparks" by default (GET /moments/config, PUT /admin/moments).
- The sender picks how long it shows (1 s … 1 h, capped by the admin; default cap 60 s) and whether it can be replayed: once (default),
  one replay, or a few replays (admin max). Stored on the message as ref {"type": "moment", showSec, replay}.
- Moods (stories) can be set to disappear sooner than the admin's maximum (1 h … limits.statusHours).
"""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import layers, models as M
from .db import get_db
from .perms import perm
from .security import audit

router = APIRouter(tags=["moments"])
DEFAULTS = {"labelHush": "Zaps", "labelGlow": "Sparks", "maxShowSec": 60, "defaultShowSec": 10,
            "replays": ["once", "one", "many"], "manyMax": 5}   # owner device test #8: timers up to 1 h, up to 5 views

def config(db: Session) -> dict:
    r = db.get(M.KV, ("moments", "config")); return {**DEFAULTS, **((r.value if r else None) or {})}

@router.get("/moments/config")
def public_config(db: Session = Depends(get_db)):
    c = config(db); return {k: c[k] for k in ("labelHush", "labelGlow", "maxShowSec", "defaultShowSec", "replays", "manyMax")}

class ConfigIn(BaseModel):
    labelHush: str = Field(min_length=2, max_length=24); labelGlow: str = Field(min_length=2, max_length=24)
    maxShowSec: int = Field(ge=1, le=3600); defaultShowSec: int = Field(ge=1, le=3600)
    replays: list[Literal["once", "one", "many"]] = Field(min_length=1); manyMax: int = Field(ge=2, le=10)

@router.get("/admin/moments")
def get_admin(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)): return config(db)

@router.put("/admin/moments")
def put_admin(b: ConfigIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    if "once" not in b.replays: raise HTTPException(400, "'once' must stay available")
    if b.defaultShowSec > b.maxShowSec: raise HTTPException(400, "Default can't be longer than the maximum")
    v = b.model_dump(); db.merge(M.KV(ns="moments", key="config", value=v)); audit(db, a.id, "moments.config", str(v)); db.commit()
    return config(db)

def moment_ref(db: Session, show_sec: int | None, replay: str | None) -> dict:
    """Validate the sender's choice against the admin limits; returns the ref stored on the message."""
    c = config(db)
    sec = c["defaultShowSec"] if show_sec is None else show_sec
    if not 1 <= sec <= c["maxShowSec"]: raise HTTPException(400, f"Show for 1–{c['maxShowSec']} seconds")
    rp = replay or "once"
    if rp not in c["replays"]: raise HTTPException(400, "That replay option is turned off")
    return {"type": "moment", "showSec": sec, "replay": rp}

_Sticker, _MOST = layers.Sticker, layers.BLINK_MAX   # in the class below `layers` is the field
class SnapLook(BaseModel):
    """R150 (features.snapLooks, off): the lens, words, drawings and town over a Zap. Kept with the message, given out only when it is opened."""
    lens: str | None = Field(default=None, pattern=r"^[a-z]{1,20}$"); layers: list[_Sticker] = Field(default_factory=list, max_length=_MOST)
    def words(self) -> str: return layers.words([s.model_dump() for s in self.layers])

def snap_look(db: Session, u: M.User, look: SnapLook | None) -> dict:
    if not look or not (look.lens or look.layers): return {}
    from .realtime import feature
    if not feature(db, u, "snapLooks"): raise HTTPException(403, "Not enabled")
    return {"look": {"lens": look.lens, "layers": layers.check(look.layers, feature(db, u, "lookRecipes") is True)}}

def open_limit(db: Session, ref: dict | None) -> int:
    rp = (ref or {}).get("replay", "once")
    return {"once": 1, "one": 2}.get(rp, int(config(db)["manyMax"]))

# ---- Moods that end sooner (per Mood; the admin's limits.statusHours stays the maximum) ----
def set_mood_hours(db: Session, sid: str, hours: int | None, max_ms: int):
    if hours is None: return
    if not 1 <= hours <= max_ms // 3600_000: raise HTTPException(400, f"A Mood can last 1–{max_ms // 3600_000} hours")
    db.merge(M.KV(ns="mood_exp", key=sid, value={"ms": hours * 3600_000}))

def mood_life_ms(db: Session, sid: str, default_ms: int, ends: dict | None = None) -> int:
    """ends: mood_ends() for a list."""
    if ends is None: ends = mood_ends(db, [sid])
    return min(default_ms, int((ends.get(sid) or {}).get("ms", default_ms)))


def mood_ends(db: Session, sids: list) -> dict[str, dict]:
    return {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == "mood_exp", M.KV.key.in_(sids)))} if sids else {}
