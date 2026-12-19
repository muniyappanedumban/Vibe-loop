"""Media through a CDN (owner 20 Dec "do it all", vibeloop7). features.mediaCdn, OFF; no paid service is set up by the code.
  GET /media-cdn          {on, base}: where the app loads PUBLIC pictures and videos from; {"on": false} while off or no address
  GET/PUT /admin/media-cdn {base}: the CDN address (https only), typed by the admin once a CDN is chosen; audited
Only files anybody may open go through it: signed, narrow (some people only) and private files always come from the server."""
import time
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

BASE["features"].setdefault("mediaCdn", False); META["mediaCdn"] = ("both", "vibeloop7", "normal", [])
router = APIRouter(tags=["media"])
WRITE = perm("config")


def base(db: Session) -> str:
    r = db.get(M.KV, ("settings", "mediaCdn")); v = r.value if r is not None and isinstance(r.value, dict) else {}
    return str(v.get("base") or "")

@router.get("/media-cdn")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    b = base(db)
    return {"on": True, "base": b} if b and feature(db, u, "mediaCdn") else {"on": False}

class CdnIn(BaseModel): base: str = Field(default="", max_length=200)

@router.get("/admin/media-cdn")
def admin_get(a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    return {"base": base(db)}

@router.put("/admin/media-cdn")
def admin_put(b: CdnIn, a: M.User = Depends(WRITE), db: Session = Depends(get_db)):
    v = b.base.strip().rstrip("/")
    if v and (not v.startswith("https://") or any(c in v for c in " ?#@")): raise HTTPException(422, "Type the CDN address, starting with https://")
    row = kv_lock(db, "settings", "mediaCdn", {}); row.value = {"base": v, "at": int(time.time() * 1000)}
    audit(db, a.handle, "mediaCdn.set", v or "(cleared)"); db.commit()
    return {"base": v}
