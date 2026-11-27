"""Vibe Connect admin API (EM-10, vlq #206). See app/connect.py for the runtime. Every change is audited with before/after.

  GET  /admin/connect                         emergency state, capability routes, per plug: configured, policy, today's usage
  PUT  /admin/connect/plugs/{plug}            policy fields (see connect.DEFAULT)
  PUT  /admin/connect/routes                  {capability: {primary, fallback}}
  POST /admin/connect/emergency               {on: bool, reason}  — stops every metered external provider at once
Capabilities with no external provider yet are listed honestly ("internal" / "not connected"), never as working integrations.
"""
import os, shutil
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from . import connect as C
from .security import audit
from .perms import perm

router = APIRouter()
READ = perm("config.read")
WRITE = perm("config.write")

def _save(db: Session, key: str, val: dict):
    r = db.get(M.KV, (C.NS, key))
    if r: r.value = val
    else: db.add(M.KV(ns=C.NS, key=key, value=val))

def other_capabilities() -> list[dict]:
    from . import storage
    return [
        {"capability": "storage", "provider": "Amazon S3" if storage.is_s3() else "server disk", "status": "connected" if storage.is_s3() else "internal", "controlledIn": "server"},
        {"capability": "cdn", "provider": "CloudFront", "status": "not used yet (AWS account verification pending)", "controlledIn": "server"},
        {"capability": "crash_reporting", "provider": "Sentry", "status": "connected" if os.environ.get("SENTRY_DSN") else "not connected", "controlledIn": "server"},
        {"capability": "analytics", "provider": "built-in (Postgres)", "status": "internal", "controlledIn": "n/a"},
        {"capability": "search", "provider": "built-in (Postgres)", "status": "internal", "controlledIn": "n/a"},
        {"capability": "media_processing", "provider": "FFmpeg on the server", "status": "available" if shutil.which("ffmpeg") else "not installed", "controlledIn": "server"},
        {"capability": "speech_to_text", "provider": "whisper.cpp (self-hosted)", "status": "available" if shutil.which("whisper-cli") or os.environ.get("WHISPER_BIN") else "not installed", "controlledIn": "server"},
        {"capability": "text_to_speech", "provider": None, "status": "not connected", "controlledIn": "admin (add as a plug when chosen)"},
        {"capability": "translation", "provider": None, "status": "not connected", "controlledIn": "admin (add as a plug when chosen)"},
    ]

@router.get("/admin/connect")
def overview(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    from .routes_integrations import SPEC, public_view
    plugs = {}
    for name in SPEC:
        v = public_view(db, name)
        plugs[name] = {"configured": bool(v.get("configured")), "mode": v.get("mode"), "policy": C.policy(db, name), "usage": C.usage(name),
                       "capabilities": [c for c, ps in C.CAPABILITIES.items() if name in ps]}
    return {"global": C.global_state(db), "routes": C.routes(db), "capabilities": C.CAPABILITIES, "plugs": plugs, "other": other_capabilities()}

class PolicyIn(BaseModel):
    enabled: bool | None = None; timeoutSec: int | None = Field(default=None, ge=1, le=120); retries: int | None = Field(default=None, ge=0, le=5)
    ratePerMin: int | None = Field(default=None, ge=0, le=100_000); dailyCallQuota: int | None = Field(default=None, ge=0, le=10_000_000)
    dailySpendCapPaise: int | None = Field(default=None, ge=0); monthlySpendCapPaise: int | None = Field(default=None, ge=0)
    modules: list[str] | None = Field(default=None, max_length=30); zones: list[str] | None = Field(default=None, max_length=200)
    reason: str = Field(min_length=3, max_length=300)

@router.put("/admin/connect/plugs/{plug}")
def put_policy(plug: str, b: PolicyIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    from .routes_integrations import SPEC
    if plug not in SPEC: raise HTTPException(404, "Unknown provider")
    before = C.policy(db, plug); after = {**before, **b.model_dump(exclude_none=True, exclude={"reason"})}
    if after["dailySpendCapPaise"] and after["monthlySpendCapPaise"] and after["dailySpendCapPaise"] > after["monthlySpendCapPaise"]:
        raise HTTPException(400, "Daily spend cap can't be above the monthly cap")
    _save(db, plug, {k: after[k] for k in C.DEFAULT})
    changed = {k: [before[k], after[k]] for k in C.DEFAULT if before[k] != after[k]}
    audit(db, a.handle, "connect.policy", f"{plug} {changed} · {b.reason[:120]}"); db.commit()
    return overview(a, db)

class RoutesIn(BaseModel):
    routes: dict[str, dict]; reason: str = Field(min_length=3, max_length=300)

@router.put("/admin/connect/routes")
def put_routes(b: RoutesIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    cur = C.routes(db)
    for cap, r in b.routes.items():
        if cap not in C.CAPABILITIES: raise HTTPException(400, f"Unknown capability {cap}")
        p, f = r.get("primary"), r.get("fallback")
        if p not in C.CAPABILITIES[cap] or (f is not None and f not in C.CAPABILITIES[cap]): raise HTTPException(400, f"{cap}: choose from {C.CAPABILITIES[cap]}")
        if p == f: raise HTTPException(400, f"{cap}: fallback must differ from primary")
        cur[cap] = {"primary": p, "fallback": f}
    _save(db, "routes", cur); audit(db, a.handle, "connect.routes", f"{b.routes} · {b.reason[:120]}"); db.commit()
    return overview(a, db)

class EmergencyIn(BaseModel): on: bool; reason: str = Field(min_length=5, max_length=300)

@router.post("/admin/connect/emergency")
def emergency(b: EmergencyIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    _save(db, "global", {"emergencyOff": b.on, "reason": b.reason, "by": a.handle, "at": M.now_ms()})
    audit(db, a.handle, "connect.emergency_" + ("on" if b.on else "off"), b.reason[:200]); db.commit()
    return overview(a, db)
