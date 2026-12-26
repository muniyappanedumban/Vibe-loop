"""EM-17-128 public service status: what people can check when something seems broken.

  GET  /status/public                 no sign-in; overall + per-part status + staff notices (never internal incident text)
  GET  /admin/status/notices          staff (ops)
  PUT  /admin/status/notices          staff (ops): [{title, body, level: info|degraded|outage, part, until?}] — audited

`checked` names the parts measured this time; for the others nothing was measured, and the pages say "No problem reported" instead of "Working".
Parts are measured live where we can (API answering this request, database reachable, realtime/Redis when configured,
maintenance switch from the access config); anything else comes only from notices staff post. Cached 20 s.
A notice may say when planned work starts (startsAt): until then it changes no part, and the app shows a soft note that can be closed
(features.maintenanceHeadsUp, OFF) instead of waiting for the full-screen block.
"""
import time
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db, SessionLocal
from .perms import perm
from .security import audit
from .config_resolver import BASE
from .feature_registry import META

BASE["features"].setdefault("maintenanceHeadsUp", False); META["maintenanceHeadsUp"] = ("core", "vibeloop8", "normal", [])      # 26 Dec UX gap 10: a soft note before planned work (the app part)
router = APIRouter(tags=["status"])
OPS = perm("ops")
PARTS = ("api", "database", "realtime", "media", "payments", "notifications", "calls")
_cache: dict = {"at": 0.0, "v": None}

class Notice(BaseModel):
    title: str = Field(min_length=3, max_length=120); body: str = Field(default="", max_length=600)
    level: Literal["info", "degraded", "outage"] = "info"; part: Literal[PARTS] | None = None  # type: ignore[valid-type]
    until: int | None = None
    startsAt: int | None = Field(default=None, ge=0)      # planned work: shown ahead, counts only from then

def _notices(db: Session) -> list[dict]:
    r = db.get(M.KV, ("status", "notices")); now = M.now_ms()
    return [n for n in ((r.value if r else None) or []) if not n.get("until") or n["until"] > now]

@router.get("/status/public")
def public_status():
    if _cache["v"] and time.time() - _cache["at"] < 20: return _cache["v"]
    db = SessionLocal(); parts = {p: "operational" for p in PARTS}; checked = ["api", "database"]
    try:
        notices, maint = [], False
        try: db.execute(select(1))
        except Exception: parts["database"] = "outage"; db.rollback()
        from .config import REDIS_URL
        if REDIS_URL:
            checked.append("realtime")
            try:
                from .cache import cache
                if not cache.ping(): parts["realtime"] = "degraded"
            except Exception: parts["realtime"] = "degraded"
        from .config_resolver import resolve
        try:
            if parts["database"] == "operational":
                from .planned_work import for_status
                now_cfg = resolve(db, None); notices = _notices(db) + for_status(db, now_cfg, M.now_ms())
                maint = bool((now_cfg.get("access") or {}).get("maintenance"))   # same switch the access gate uses
        except Exception: parts["database"] = "outage"      # lost between the two: this page answers, above all then
    finally: db.close()
    rank = {"operational": 0, "info": 0, "degraded": 1, "outage": 2}
    now_ms = M.now_ms(); begun = [n for n in notices if not n.get("startsAt") or n["startsAt"] <= now_ms]      # planned work that hasn't started changes nothing yet
    for n in begun:
        if n.get("part") in parts and rank[n["level"]] > rank[parts[n["part"]]]: parts[n["part"]] = n["level"]
    worst = max([rank[v] for v in parts.values()] + [rank[n["level"]] for n in begun if not n.get("part")] + [0])
    overall = "maintenance" if maint else ("outage" if worst == 2 else "degraded" if worst == 1 else "operational")
    out = {"overall": overall, "parts": parts, "checked": checked, "notices": [{k: n.get(k) for k in ("title", "body", "level", "part", "until", "at", "startsAt")} | ({"planned": True} if n.get("planned") else {}) for n in notices],
           "checkedAt": M.now_ms()}
    _cache.update(at=time.time(), v=out); return out

@router.get("/admin/status/notices")
def get_notices(a: M.User = Depends(OPS), db: Session = Depends(get_db)): return _notices(db)

@router.put("/admin/status/notices")
def put_notices(b: list[Notice], a: M.User = Depends(OPS), db: Session = Depends(get_db)):
    if any(n.startsAt and n.until and n.until <= n.startsAt for n in b): raise HTTPException(400, "The end must be after the start")
    now = M.now_ms(); v = [{**n.model_dump(), "at": now} for n in b[:20]]
    db.merge(M.KV(ns="status", key="notices", value=v)); audit(db, a.id, "status.notices", f"{len(v)} notices"); db.commit()
    _cache.update(at=0.0, v=None); return v

from .config_resolver import BASE as _BASE  # noqa: E402
from .feature_registry import META as _META  # noqa: E402
_BASE["features"].setdefault("statusPage", False); _META["statusPage"] = ("website", "vibeloop8", "normal", [])   # UX gap 37: the Ads Manager website's #/status and the parts on the website's /status, from GET /status/public (always open), OFF
