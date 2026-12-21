"""Propagation board (owner 20 Dec: an admin change must reach the app's config, the API and the server's own checks alike; features.configPropagation, OFF).
Read-only, staff with config. For every switch it asks the two ways the code reads one, the app config (/app-config, resolve) and the
server's check (realtime.feature), and lists any that disagree; with the stored version and the version this server has in its cache.
It changes nothing. The same agreement is pinned by tests/test_config_propagation.py on every run."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from . import config_resolver as R
from . import models as M
from .db import get_db
from .perms import perm

router = APIRouter(tags=["config"])


def on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, "configPropagation") is True


def disagree(db: Session) -> list[str]:
    from .feature_registry import CLIENT, asked      # the server's check (realtime.feature) without the per-request cache: asked on the same switches
    app = R.resolve(db).get("features") or {}; server = R.features_of(db, None, client=CLIENT.get())
    return sorted(k for k, v in app.items() if isinstance(v, bool) and asked(server, k) is not v)


@router.get("/admin/config/propagation")
def board(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    if not on(db): raise HTTPException(404, "Not found")
    bad = disagree(db); cached = R.meta_cached(db, 30).get("ver")
    return {"version": R.version(db), "cachedVersion": cached, "sameVersion": cached == R.version(db), "layers": sorted(R.layers(db)),
            "switches": len(R.resolve(db).get("features") or {}), "disagree": bad, "ok": not bad and cached == R.version(db),
            "order": "owner (rulePrecedence on)" if R.resolve(db).get("features", {}).get("rulePrecedence") else "standard", "locked": R.locked_paths()}
