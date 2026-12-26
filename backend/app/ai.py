"""R71 own small AI models: the shared platform (vibeloop2). Owner rules, kept here so nobody has to remember them:
- OWN models only: trained here on our CPU, no download, no paid API, no GPU.
- Hush private content is NEVER a training input: builders read Glow public text, reports, moderator decisions and counts only
  (`no_hush` below is the one guard every builder goes through; vibeloop6's planted-Hush test checks it).
- Small (< 5 MB) and fast (< 10 ms per answer on CPU). OFF, slow, missing or broken → the rule path answers. No lag, no outage.
- Versioned in ai_models: train → a CANDIDATE → the test gate (held-out score ≥ floor AND ≥ the active version's) → staff activate.
  Rollback = activate the previous version. Every change is audited. One active per (name, mode), also in the database.

A model is registered once:  register(Spec(name, modes, floor, rule, build, train, predict))
  rule(x)            the rule-based answer (always available)
  build(db)          → (rows, held_out): training data, never Hush content
  train(rows)        → bytes (the model blob)
  predict(blob, x)   → the model's answer, same shape as rule(x)
  score(blob, held)  → 0..1 on the held-out rows
Use:  answer(db, name, mode, x)  — the model if ON and active, else the rule; one audit line when a broken blob falls back.
Tests: AI_MODEL_DIR (env) or answer(..., blob=…) inject a model without the database.
Switch per model and mode: features.ai_<name> (OFF), resolved like every switch."""
from __future__ import annotations
import hashlib, logging, os, time
from dataclasses import dataclass
from typing import Any, Callable
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .config_resolver import BASE
from .security import audit
from .perms import perm

log = logging.getLogger("vibeloop.ai")
router = APIRouter()
STAFF = perm("config")
MAX_BYTES = 5 * 1024 * 1024
MODES = ("hush", "glow")


@dataclass
class Spec:
    name: str
    modes: tuple
    floor: float
    rule: Callable[[Any], Any]
    build: Callable[[Session], tuple[list, list]]
    train: Callable[[list], bytes]
    predict: Callable[[bytes, Any], Any]
    score: Callable[[bytes, list], float]


SPECS: dict[str, Spec] = {}


def register(spec: Spec):
    SPECS[spec.name] = spec
    BASE["features"].setdefault(f"ai_{spec.name}", False)


# ---------------- privacy guard ----------------
class HushLeak(Exception):
    pass


def no_hush(rows: list[dict]) -> list[dict]:
    """Every builder's rows pass here. A row from a Hush chat or any private message source is a bug: the whole build stops."""
    for r in rows:
        if r.get("source") in ("chat", "hush", "message", "dm") or r.get("module") == "hush" and r.get("source") not in ("report", "decision", "count"):
            raise HushLeak(f"Hush/private content reached the {r.get('source')} builder")
    return rows


def agrees(u) -> bool:
    """Nothing of somebody under 18, of somebody who switched AI features off, or of an erased account, is learned from or read by a model."""
    from .adult import is_minor
    from .ai_stop import own_off
    return bool(u) and not (u.settings or {}).get("deletedAt") and not is_minor(u) and not own_off(u)


def agreeing(db: Session, ids) -> set[str]:
    """Which of these people agree() says yes for. An account that is gone isn't in it."""
    ids, out = list(set(ids)), set()
    for i in range(0, len(ids), 1000): out |= {x.id for x in db.scalars(select(M.User).where(M.User.id.in_(ids[i:i + 1000]))) if agrees(x)}
    return out


# ---------------- loading and answering ----------------
_cache: dict[tuple[str, str], tuple[int, bytes]] = {}


def active(db: Session, name: str, mode: str) -> M.AiModel | None:
    return db.scalar(select(M.AiModel).where(M.AiModel.name == name, M.AiModel.mode.in_((mode, "both")), M.AiModel.status == "active")
                     .order_by(M.AiModel.mode.desc()))


def _blob(db: Session, name: str, mode: str) -> bytes | None:
    d = os.environ.get("AI_MODEL_DIR")
    if d and os.path.exists(p := os.path.join(d, f"{name}.{mode}.bin")):
        with open(p, "rb") as f: return f.read()
    rk = ("ai_blob", name, mode)                          # one lookup per request (a comment list asks once, not per comment)
    if rk in db.info and time.monotonic() - db.info[rk][0] < 60: return db.info[rk][1]   # long-lived sessions re-check each minute
    m = active(db, name, mode)
    if not m: db.info[rk] = (time.monotonic(), None); return None
    hit = _cache.get((name, mode))
    if hit and hit[0] == m.version: db.info[rk] = (time.monotonic(), hit[1]); return hit[1]
    if hashlib.sha256(m.blob).hexdigest() != m.sha256: raise ValueError("model blob doesn't match its checksum")
    _cache[(name, mode)] = (m.version, m.blob); db.info[rk] = (time.monotonic(), m.blob); return m.blob


def on(db: Session, u, name: str, mode: str) -> bool:
    """features.ai_<name> (registered for every model, OFF), read through the same per-request cache and holds as realtime.feature."""
    from .feature_registry import asked
    ck = ("vl_features", u.id if u else None)
    if ck not in db.info:
        from . import config_resolver as R
        db.info[ck] = R.resolve(db, u)["features"]
    return mode in MODES and asked(db.info[ck], f"ai_{name}") is True


def answer(db: Session, name: str, mode: str, x, u=None, blob: bytes | None = None):
    """The model's answer when ON and an active, healthy version exists; otherwise the rule's. Never raises because of the model."""
    spec = SPECS[name]
    if blob is None and not on(db, u, name, mode): return spec.rule(x)
    try:
        b = blob if blob is not None else _blob(db, name, mode)
        if not b: return spec.rule(x)
        t = time.perf_counter(); out = spec.predict(b, x)
        if (time.perf_counter() - t) * 1000 > 50: log.warning("ai %s slow: %.1f ms", name, (time.perf_counter() - t) * 1000)
        return out
    except Exception as e:   # corrupt, missing or failing model → rule path, one line
        log.warning("ai %s fell back to rules: %s", name, type(e).__name__)
        try:
            if ("ai_fell", name, mode) not in db.info:       # one audit line per request, not one per item
                db.info[("ai_fell", name, mode)] = True; audit(db, "system", "ai.fallback", f"{name}/{mode} {type(e).__name__}"[:200])
        except Exception: pass
        return spec.rule(x)


# ---------------- training and the gate ----------------
def train_candidate(db: Session, name: str, mode: str, by: str = "system") -> M.AiModel:
    """Builds data (Hush guard), trains, scores on held-out rows, stores a CANDIDATE. Never activates."""
    spec = SPECS[name]
    if mode not in spec.modes: raise HTTPException(400, "That model doesn't exist for this mode")
    rows, held = spec.build(db); no_hush(rows); no_hush(held)
    blob = spec.train(rows)
    if len(blob) > MAX_BYTES: raise HTTPException(422, f"The model is {len(blob)} bytes; the limit is 5 MB")
    sc = float(spec.score(blob, held)) if held else 0.0
    ms = _p95(spec, blob, [r.get("x") for r in held[:200]] or [None])
    cur = active(db, name, mode)
    v = (db.scalar(select(func.max(M.AiModel.version)).where(M.AiModel.name == name)) or 0) + 1
    m = M.AiModel(name=name, version=v, mode=mode, status="candidate", blob=blob, sha256=hashlib.sha256(blob).hexdigest(),
                  metrics={**({"liveVersion": cur.version, "liveScore": round(float(spec.score(cur.blob, held)), 4)} if cur and held else {}), "score": round(sc, 4), "p95ms": ms, "n": len(rows), "held": len(held), "floor": spec.floor}, trained_by=by,
                  parent_version=cur.version if cur else None)
    db.add(m); audit(db, by, "ai.train", f"{name}/{mode} v{v} score {sc:.3f} p95 {ms} ms"); db.commit()
    return m


def _p95(spec: Spec, blob: bytes, xs: list) -> float:
    ts = []
    for i in range(max(20, len(xs))):
        t = time.perf_counter()
        try: spec.predict(blob, xs[i % len(xs)])
        except Exception: pass
        ts.append((time.perf_counter() - t) * 1000)
    ts.sort(); return round(ts[int(len(ts) * 0.95) - 1], 3)


def gate(db: Session, m: M.AiModel) -> str | None:
    """Why it can't go live, or None. Quality ≥ floor and ≥ the active version; fast enough; small enough."""
    spec = SPECS.get(m.name)
    if not spec: return "Unknown model"
    sc, ms = float(m.metrics.get("score", 0)), float(m.metrics.get("p95ms", 999))
    if sc < spec.floor: return f"Score {sc:.3f} is under the floor {spec.floor}"
    cur = active(db, m.name, m.mode)
    if cur and cur.id != m.id and m.metrics.get("liveVersion") == cur.version and "liveScore" in m.metrics:      # both were asked the same held-out lines
        if sc < float(m.metrics["liveScore"]): return f"Score {sc:.3f} is under the live version's {m.metrics['liveScore']} on the same sentences"
    elif cur and cur.id != m.id and cur.metrics.get("elsewhere") and not m.metrics.get("elsewhere"): return "The live version was not measured here on the same sentences. Train again, then both are compared"
    elif cur and cur.id != m.id and sc < float(cur.metrics.get("score", 0)): return f"Score {sc:.3f} is under the live version's {cur.metrics.get('score')}"
    if ms >= 10: return f"Too slow: p95 {ms} ms (limit 10 ms)"
    if len(m.blob) > MAX_BYTES: return "Too big (limit 5 MB)"
    return None


def activate(db: Session, m: M.AiModel, by: str, reason: str, force_previous: bool = False):
    """Exactly one active per (name, mode): the others are retired under the row lock (and the database's partial unique index)."""
    if not force_previous and (why := gate(db, m)): raise HTTPException(409, why)
    clash = (m.mode,) + (("hush", "glow") if m.mode == "both" else ("both",))       # "both" and a single mode never live together
    for o in db.scalars(select(M.AiModel).where(M.AiModel.name == m.name, M.AiModel.mode.in_(clash), M.AiModel.status == "active").with_for_update()):
        o.status = "retired"
    db.flush(); m.status = "active"
    for md in ("hush", "glow", "both"): _cache.pop((m.name, md), None); db.info.pop(("ai_blob", m.name, md), None)
    audit(db, by, "ai.activate", f"{m.name}/{m.mode} v{m.version}: {reason}"[:300]); db.commit()


# ---------------- staff desk (vibeloop5 builds the screen) ----------------
def mj(m: M.AiModel) -> dict:
    return {"id": m.id, "name": m.name, "version": m.version, "mode": m.mode, "status": m.status, "metrics": m.metrics, "bytes": len(m.blob),
            "trainedAt": m.trained_at, "trainedBy": m.trained_by, "parentVersion": m.parent_version, "note": m.note}


@router.get("/admin/ai/models")
def list_models(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    rows = db.scalars(select(M.AiModel).order_by(M.AiModel.name, M.AiModel.version.desc()).limit(500)).all()
    return {"registered": [{"name": s.name, "modes": list(s.modes), "floor": s.floor} for s in SPECS.values()], "versions": [mj(m) for m in rows], "waiting": waiting(db)}


class TrainIn(BaseModel): mode: str = Field(pattern="^(hush|glow|both)$")


@router.post("/admin/ai/models/{name}/train")
def train(name: str, b: TrainIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    if name not in SPECS: raise HTTPException(404, "No such model")
    try: m = train_candidate(db, name, b.mode, a.handle)
    except HushLeak as e: audit(db, a.handle, "ai.train_refused", str(e)[:200]); db.commit(); raise HTTPException(409, "Training stopped: private content reached the builder")
    except ValueError as e: raise HTTPException(409, str(e)[:200])   # too little to learn from yet
    return {**mj(m), "gate": gate(db, m)}


class ReasonIn(BaseModel): reason: str = Field(min_length=5, max_length=300)


# ---------------- a second person switches it on (features.trainTwoPeople, OFF) ----------------
YES_MS = 72 * 3_600_000

def second_yes(db: Session, a: M.User, key: str, reason: str) -> dict | None:
    """None: go on. Else {by, at}: it now waits for somebody else with the same right. Where there is nobody else the owner may do both, and that is written down."""
    from .kvutil import kv_lock
    from .perms import staff_with
    from .realtime import feature
    if feature(db, None, "trainTwoPeople") is not True: return None
    r = kv_lock(db, "ai_yes", key, {}); v = dict(r.value or {}); fresh = v.get("by") and int(v.get("at") or 0) > M.now_ms() - YES_MS
    if fresh and v["by"] != a.id: db.delete(r); audit(db, a.handle, "ai.second_yes", f"{key}: asked by {v.get('handle')}"[:300]); return None
    if not any(x.id != a.id for x in staff_with(db, "config.write")):
        if a.role != "owner": raise HTTPException(409, "A second person has to say yes, and there is nobody else with this right")
        db.delete(r); audit(db, a.handle, "ai.alone", f"{key}: the owner did both, no second person has this right"[:300]); return None
    if not fresh: v = {"by": a.id, "handle": a.handle, "at": M.now_ms(), "reason": reason[:300]}; r.value = v; audit(db, a.handle, "ai.first_yes", f"{key}: {reason}"[:300])
    db.commit(); return {"by": v["handle"], "at": v["at"]}

def waiting(db: Session) -> dict:
    return {r.key: {k: (r.value or {}).get(k) for k in ("handle", "at", "reason")} for r in db.scalars(select(M.KV).where(M.KV.ns == "ai_yes")) if int((r.value or {}).get("at") or 0) > M.now_ms() - YES_MS}

BASE["features"].setdefault("trainTwoPeople", False)


@router.post("/admin/ai/models/{name}/versions/{version}/activate")
def activate_route(name: str, version: int, b: ReasonIn, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    m = db.scalar(select(M.AiModel).where(M.AiModel.name == name, M.AiModel.version == version))
    if not m: raise HTTPException(404, "No such version")
    if why := gate(db, m): raise HTTPException(409, why)
    if wait := second_yes(db, a, f"{name}:{version}", b.reason): return {**mj(m), "waiting": wait}
    activate(db, m, a.handle, b.reason); return mj(m)


@router.post("/admin/ai/models/{name}/rollback")
def rollback(name: str, b: ReasonIn, mode: str = "glow", a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """The version before the live one comes back (one click). Allowed even if it scores lower: going back is always safe."""
    cur = active(db, name, mode)
    if not cur or not cur.parent_version: raise HTTPException(404, "Nothing to roll back to")
    prev = db.scalar(select(M.AiModel).where(M.AiModel.name == name, M.AiModel.version == cur.parent_version))
    if not prev: raise HTTPException(404, "The earlier version is gone")
    activate(db, prev, a.handle, f"rollback from v{cur.version}: {b.reason}", force_previous=True); return mj(prev)
