"""AUDIT20 A3-31/A3-32 (owner "do it all", 20 Dec): provider health and key-age reminders on the admin keys page.
features.integrationHealth, OFF. Dates and yes/no only: never a key, never part of one, never an error body with a key in it.

  GET /admin/integrations/health   staff with "config" -> per provider: configured, keySetAt, keyAgeDays, rotateDue,
                                   lastOk / lastFail (time), failsInRow, alert (failsInRow >= admin setting)
  note(db, name, ok)               call after any outside call to a provider (the keys page "Test connection" does)

Settings (admin limits): integrationRotateDays 90, integrationAlertAfter 3. KV "intghealth" "<name>" {lastOk, lastFail, failsInRow}."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from . import models as M
from .perms import perm

BASE["features"].setdefault("integrationHealth", False); META["integrationHealth"] = ("admin", "vibeloop3", "normal", [])
router = APIRouter(tags=["integrations"])
NS, DAY = "intghealth", 86_400_000
DEFAULTS = {"rotateDays": 90, "alertAfter": 3}


def _cfg(db: Session, u: M.User) -> dict:
    from . import config_resolver as R
    lim = R.resolve(db, u).get("limits") or {}
    out = dict(DEFAULTS)
    for k, lk in (("rotateDays", "integrationRotateDays"), ("alertAfter", "integrationAlertAfter")):
        v = lim.get(lk)
        if isinstance(v, (int, float)) and 1 <= v <= 3650: out[k] = int(v)
    return out


def note(db: Session, name: str, ok: bool) -> None:
    """Remember one outside call's result (times and a count only). The caller commits."""
    from .kvutil import kv_lock
    r = kv_lock(db, NS, name, {}); v = dict(r.value) if isinstance(r.value, dict) else {}
    now = M.now_ms()
    v = {**v, "lastOk": now, "failsInRow": 0} if ok else {**v, "lastFail": now, "failsInRow": int(v.get("failsInRow") or 0) + 1}
    r.value = v; db.flush()


@router.get("/admin/integrations/health")
def health(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, a, "integrationHealth"): raise HTTPException(404, "Not found")
    from .routes_integrations import SPEC
    c, now, out = _cfg(db, a), M.now_ms(), []
    for name in SPEC:
        raw = db.get(M.KV, ("integrations", name)); raw = raw.value if raw and isinstance(raw.value, dict) else {}
        h = db.get(M.KV, (NS, name)); h = h.value if h and isinstance(h.value, dict) else {}
        set_at = raw.get("updatedAt") if isinstance(raw.get("updatedAt"), int) else None
        age = (now - set_at) // DAY if set_at else None
        fails = int(h.get("failsInRow") or 0)
        out.append({"name": name, "configured": bool(set_at), "keySetAt": set_at, "keyAgeDays": age,
                    "rotateDue": age is not None and age >= c["rotateDays"], "lastOk": h.get("lastOk"), "lastFail": h.get("lastFail"),
                    "failsInRow": fails, "alert": fails >= c["alertAfter"]})
    return {"settings": c, "items": out}
