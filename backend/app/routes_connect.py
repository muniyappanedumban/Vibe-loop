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
    from .kvutil import kv_put
    kv_put(db, C.NS, key, val)   # race-safe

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
    caps = C.capabilities(db); cu = C.custom(db)["plugs"]
    for name in SPEC:
        v = public_view(db, name)
        plugs[name] = {"configured": bool(v.get("configured")), "mode": v.get("mode"), "policy": C.policy(db, name), "usage": C.usage(name),
                       "capabilities": [c for c, ps in caps.items() if name in ps], "custom": False}
    for name, p in cu.items():
        plugs[name] = {"configured": True, "mode": None, "policy": C.policy(db, name), "usage": C.usage(name), "capabilities": [p["capability"]], "custom": True,
                       "label": p["label"], "baseUrl": p["baseUrl"], "apiKey": p.get("apiKeyMasked"), "costPerCallPaise": p.get("costPerCallPaise", 0),
                       "status": "registered, not wired — no app code calls this provider yet"}
    return {"global": C.global_state(db), "routes": C.routes(db), "capabilities": caps, "plugs": plugs, "other": other_capabilities()}

class PolicyIn(BaseModel):
    enabled: bool | None = None; timeoutSec: int | None = Field(default=None, ge=1, le=120); retries: int | None = Field(default=None, ge=0, le=5)
    ratePerMin: int | None = Field(default=None, ge=0, le=100_000); dailyCallQuota: int | None = Field(default=None, ge=0, le=10_000_000)
    dailySpendCapPaise: int | None = Field(default=None, ge=0); monthlySpendCapPaise: int | None = Field(default=None, ge=0)
    callCostPaise: int | None = Field(default=None, ge=0, le=100_000)
    modules: list[str] | None = Field(default=None, max_length=30); zones: list[str] | None = Field(default=None, max_length=200)
    reason: str = Field(min_length=3, max_length=300)

@router.put("/admin/connect/plugs/{plug}")
def put_policy(plug: str, b: PolicyIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    if plug not in C.all_plugs(db): raise HTTPException(404, "Unknown provider")
    from .settings_guard import plug_key; plug_key(db, a, plug)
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
    from .settings_guard import plug_key
    for cap, r in b.routes.items():
        caps = C.capabilities(db)
        if cap not in caps: raise HTTPException(400, f"Unknown capability {cap}")
        p, f = r.get("primary"), r.get("fallback")
        if p not in caps[cap] or (f is not None and f not in caps[cap]): raise HTTPException(400, f"{cap}: choose from {caps[cap]}")
        if p == f: raise HTTPException(400, f"{cap}: fallback must differ from primary")
        for x in {p, f, *(cur.get(cap) or {}).values()} if (cur.get(cap) or {}) != {"primary": p, "fallback": f} else (): plug_key(db, a, x or "")
        cur[cap] = {"primary": p, "fallback": f}
    _save(db, "routes", cur); audit(db, a.handle, "connect.routes", f"{b.routes} · {b.reason[:120]}"); db.commit()
    return overview(a, db)

class EmergencyIn(BaseModel): on: bool; reason: str = Field(min_length=5, max_length=300)

@router.post("/admin/connect/emergency")
def emergency(b: EmergencyIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    from . import makerchecker as MC
    if not b.on and (g := MC.stop_off(db, a, "connect.emergency", b.model_dump(), f"outside services run again: {b.reason}")): return g      # decision 50
    _save(db, "global", {"emergencyOff": b.on, "reason": b.reason, "by": a.handle, "at": M.now_ms()})
    audit(db, a.handle, "connect.emergency_" + ("on" if b.on else "off"), b.reason[:200]); db.commit()
    return overview(a, db)

from . import makerchecker as _MC
_MC.register("connect.emergency")(lambda db, p, ap: emergency(EmergencyIn(**p), ap, db))

# ---------- EM-10-021 add / remove a provider ----------
import re as _re
class ProviderIn(BaseModel):
    name: str = Field(pattern=r"^[a-z][a-zA-Z0-9]{2,30}$"); label: str = Field(min_length=2, max_length=60)
    capability: str = Field(pattern=r"^[a-z][a-z_]{1,30}$"); baseUrl: str = Field(pattern=r"^https://[^\s<>\"']{4,200}$")
    apiKey: str | None = Field(default=None, max_length=400); costPerCallPaise: int = Field(default=0, ge=0, le=10_000_000)
    reason: str = Field(min_length=3, max_length=300)

@router.post("/admin/connect/providers")
def add_provider(b: ProviderIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    from .routes_integrations import SPEC
    from . import crypto_store as K
    from .kvutil import kv_lock
    if b.name in ("global", "routes", "custom"): raise HTTPException(409, "That name is used by the settings themselves")      # "global" is the emergency stop
    if b.name in SPEC: raise HTTPException(409, "That's a built-in provider")
    row = kv_lock(db, C.NS, "custom", {"plugs": {}, "capabilities": {}})
    v = {"plugs": dict((row.value or {}).get("plugs") or {}), "capabilities": dict((row.value or {}).get("capabilities") or {})}
    if b.name in v["plugs"]: raise HTTPException(409, "A provider with that name exists — remove it first")
    if len(v["plugs"]) >= 50: raise HTTPException(400, "Up to 50 added providers")
    if b.capability not in C.CAPABILITIES and b.capability not in v["capabilities"]: v["capabilities"][b.capability] = {"by": a.handle, "at": M.now_ms()}
    v["plugs"][b.name] = {"label": b.label.strip(), "capability": b.capability, "baseUrl": b.baseUrl, "costPerCallPaise": b.costPerCallPaise,
                          "apiKey": K.encrypt(b.apiKey) if b.apiKey else None, "apiKeyMasked": K.mask(b.apiKey) if b.apiKey else None, "by": a.handle, "at": M.now_ms()}
    row.value = v
    audit(db, a.handle, "connect.provider_add", f"{b.name} ({b.capability}) · {b.reason[:120]}"); db.commit()   # never the key
    return overview(a, db)

@router.delete("/admin/connect/providers/{name}")
def remove_provider(name: str, reason: str, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    from .kvutil import kv_lock
    row = kv_lock(db, C.NS, "custom", {"plugs": {}, "capabilities": {}})
    v = {"plugs": dict((row.value or {}).get("plugs") or {}), "capabilities": dict((row.value or {}).get("capabilities") or {})}
    if name not in v["plugs"]: raise HTTPException(404, "Not an added provider (built-in ones can only be switched off)")
    rt = C._kv(db, "routes")
    if any((r or {}).get("primary") == name or (r or {}).get("fallback") == name for r in rt.values()): raise HTTPException(409, "Change the routing away from it first")
    cap = v["plugs"].pop(name)["capability"]
    if cap in v["capabilities"] and not any(p["capability"] == cap for p in v["plugs"].values()): v["capabilities"].pop(cap)
    row.value = v
    audit(db, a.handle, "connect.provider_remove", f"{name} · {reason[:120]}"); db.commit()
    return overview(a, db)


# ---------- EM-22-018 AI usage and cost ----------
@router.get("/admin/connect/ai-usage")
def ai_usage(a: M.User = Depends(READ), db: Session = Depends(get_db)):
    """Today's calls / failures / spend and this month's spend for every plug serving the "ai" capability, against its caps.
    Spend is what callers record per call (cost_paise); a provider with no recorded calls shows zero, not an estimate."""
    out = []
    for name in C.capabilities(db).get("ai", []):
        u, p = C.usage(name), C.policy(db, name)
        out.append({"plug": name, "enabled": p["enabled"], "today": {"calls": u["calls"], "failures": u["failures"], "spendPaise": u["spendPaise"]},
                    "monthSpendPaise": u["monthSpendPaise"], "dailySpendCapPaise": p["dailySpendCapPaise"], "monthlySpendCapPaise": p["monthlySpendCapPaise"],
                    "monthCapUsed": round(u["monthSpendPaise"] / p["monthlySpendCapPaise"], 4) if p["monthlySpendCapPaise"] else None,
                    "p95Ms": u["p95Ms"], "scope": u.get("scope")})
    return {"day": C._day(), "month": C._month(), "items": out, "totalMonthSpendPaise": sum(x["monthSpendPaise"] for x in out),
            "note": "No paid AI service is used until the owner approves one; the help assistant works without it."}
