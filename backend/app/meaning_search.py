"""Meaning search (owner yes 22 Dec, features.meaningSearch OFF): Glow post results are re-ordered by what the words mean,
not only by spelling, using a free multilingual text model (MIT) on our own server. The admin registers the python (bin)
and the model folder; until both exist nothing changes. Nothing leaves the server; no paid service."""
import json, os, subprocess
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .security import audit

BASE["features"].setdefault("meaningSearch", False); META["meaningSearch"] = ("discovery", "vibeloop10", "low", [])
router = APIRouter(tags=["search"])
STAFF = perm("config")
DEFAULTS = {"bin": "", "model": "", "most": 40, "weight": 0.6}
SCRIPT = os.path.join(os.path.dirname(os.path.dirname(__file__)), "scripts", "meaning_rank.py")


def config(db: Session) -> dict:
    r = db.get(M.KV, ("search", "meaning")); v = (r.value if r else None) or {}
    return {**DEFAULTS, **{k: v[k] for k in v if k in DEFAULTS}}


def ready(cfg: dict) -> bool:
    return bool(cfg["bin"] and cfg["model"] and os.path.exists(cfg["bin"]) and os.path.exists(cfg["model"]))


def scores(cfg: dict, q: str, texts: list[str]) -> list[float]:
    r = subprocess.run([cfg["bin"], "-I", SCRIPT, cfg["model"]], input=json.dumps({"q": q, "texts": texts}).encode(), capture_output=True, timeout=20)
    if r.returncode != 0: raise RuntimeError("meaning engine failed")
    out = [float(x) for x in json.loads(r.stdout)]
    if len(out) != len(texts): raise RuntimeError("meaning engine answered wrong")
    return out


def rerank(db: Session, u, q: str, out: dict) -> dict:
    """Post rows keep their places among other rows; only their order among themselves changes. Any failure: unchanged."""
    from .realtime import feature
    res = out.get("results") or []
    idx = [i for i, x in enumerate(res) if x.get("type") == "posts"]
    from .ai_stop import own_off, stopped
    if len(idx) < 2 or feature(db, u, "meaningSearch") is not True or stopped(db) or (u is not None and own_off(u)): return out
    cfg = config(db)
    if not ready(cfg): return out
    idx = idx[: int(cfg["most"])]; rows = [res[i] for i in idx]; w = float(cfg["weight"])
    try: s = scores(cfg, q, [f'{x.get("title") or ""} {x.get("sub") or ""}'.strip() for x in rows])
    except Exception: return out
    n = len(rows); order = sorted(range(n), key=lambda k: -(w * s[k] + (1 - w) * (1 - k / n)))
    new = list(res)
    for slot, k in zip(idx, order): new[slot] = rows[k]
    return {**out, "results": new, "meaning": True}


class MeaningIn(BaseModel):
    bin: str | None = Field(default=None, max_length=300)
    model: str | None = Field(default=None, max_length=300)
    most: int | None = Field(default=None, ge=2, le=100)
    weight: float | None = Field(default=None, ge=0, le=1)


@router.get("/admin/search/meaning")
def admin_get(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    cfg = config(db); return {**cfg, "ready": ready(cfg), "note": "Free model on our own server. Switch: features.meaningSearch (main + per person)."}


@router.put("/admin/search/meaning")
def admin_put(b: MeaningIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    row = kv_lock(db, "search", "meaning", {}); d = b.model_dump(exclude_none=True)
    row.value = {**(row.value or {}), **d}; audit(db, a.handle, "search.meaning", ",".join(sorted(d))); db.commit()
    return admin_get(a, db)
