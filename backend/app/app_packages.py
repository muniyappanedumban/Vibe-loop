"""Owner decision 5 (4 Dec): three free app packages in one new app version. The native parts wait for the install; this is
what the server and admin need, all OFF:
  features.certPinning    the app pins the API's certificate keys. Safe way out: each launch starts UNpinned, asks GET /app/pinning first
                          and pins only when that answer says so. If the certificate changes, the admin turns certPinning off (or adds
                          the new key) and every phone stops pinning on its next launch. A host always has at least two keys (a backup).
  features.shareReceive   other apps can share photos, videos, links and text into VibeLoop (the app shows a picker; nothing is sent unasked)
  features.view360Sphere  360° photos on phones as a real sphere (bundled viewer, no outside address), beside R154's view360
Admin: GET/PUT /admin/pinning (security). Each change is audited."""
import base64
import re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_put
from .perms import perm
from .security import audit

for _k in ("certPinning", "shareReceive", "view360Sphere"): BASE["features"].setdefault(_k, False)
META.update({"certPinning": ("core", "vibeloop4", "normal", []), "shareReceive": ("core", "vibeloop4", "normal", []), "view360Sphere": ("glow", "vibeloop4", "normal", ["view360"])})
router = APIRouter()
NS, KEY = "appcfg", "pinning"
HOST = re.compile(r"^(\*\.)?([a-z0-9-]+\.)+[a-z]{2,}$")


def _pin_ok(p: str) -> bool:
    try: return len(base64.b64decode(p, validate=True)) == 32      # a SHA-256 of the public key, base64
    except Exception: return False


class PinsIn(BaseModel):
    hosts: dict[str, list[str]] = Field(default_factory=dict)


def _get(db: Session) -> dict:
    r = db.get(M.KV, (NS, KEY)); return dict(r.value) if r and r.value else {"hosts": {}}


@router.get("/app/pinning")
def public_pins(db: Session = Depends(get_db)):
    """Asked by the app at every launch BEFORE it pins anything, so this answer can always switch pinning off."""
    from .realtime import feature
    if not feature(db, None, "certPinning"): return {"on": False, "hosts": {}}
    hosts = {h: p for h, p in _get(db).get("hosts", {}).items() if len(set(p)) >= 2}
    return {"on": bool(hosts), "hosts": hosts}


@router.get("/admin/pinning")
def admin_pins(_: M.User = Depends(perm("security")), db: Session = Depends(get_db)):
    return _get(db)


@router.put("/admin/pinning")
def admin_put(b: PinsIn, a: M.User = Depends(perm("security")), db: Session = Depends(get_db)):
    out = {}
    for h, pins in b.hosts.items():
        h = h.strip().lower(); pins = list(dict.fromkeys(x.strip() for x in pins if x.strip()))
        if not HOST.match(h): raise HTTPException(400, f"Not a host name: {h}")
        if len(pins) < 2: raise HTTPException(400, f"{h}: give at least two keys, the live one and a backup, or nobody can be let back in when it changes")
        if not all(_pin_ok(p) for p in pins): raise HTTPException(400, f"{h}: each key is the base64 SHA-256 of the public key (44 characters)")
        out[h] = pins
    kv_put(db, NS, KEY, {"hosts": out}); audit(db, a.handle, "pinning.save", ", ".join(f"{h}:{len(p)}" for h, p in out.items())[:300]); db.commit()
    return {"hosts": out}
