"""Owner decision 5 (4 Dec): three free app packages in one new app version. The native parts wait for the install; this is
what the server and admin need, all OFF:
  features.certPinning    the app pins the API's certificate keys. GET /app/pinning is SIGNED (Ed25519, key in VL_PIN_SIGNING_KEY,
                          public key in the app; vibeloop2's read: an unsigned answer could be faked by whoever sits in the middle).
                          The phone pins on the first signed "on" and keeps the pins; "off" or new keys count only when signed and newer.
                          Way out when the certificate changes: the backup key (every host has at least two), or a signed "off".
  features.shareReceive   other apps can share photos, videos, links and text into LoopVib (the app shows a picker; nothing is sent unasked)
  features.view360Sphere  360° photos on phones as a real sphere (bundled viewer, no outside address), beside R154's view360
Admin: GET/PUT /admin/pinning (security). Each change is audited."""
import base64
import re
from fastapi import APIRouter, Depends, HTTPException, Request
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


SIGN_ENV = "VL_PIN_SIGNING_KEY"      # base64 of a raw Ed25519 private key (32 bytes); its public key is built into the app
TTL_MS = 7 * 86_400_000             # how long a signed answer counts on the phone


def _signer():
    import os
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    raw = os.environ.get(SIGN_ENV, "").strip()
    if not raw: return None
    try: return Ed25519PrivateKey.from_private_bytes(base64.b64decode(raw))
    except Exception: return None


def answer(db: Session) -> dict:
    """Signed, so a man in the middle can't fake it. The phone pins on the first signed "on" and keeps the pins; afterwards it accepts
    "off" (or new keys) only with a valid signature, newer than the one it holds. No signing key on the server: nobody pins."""
    import json
    from .realtime import feature
    k = _signer(); on = bool(feature(db, None, "certPinning")) and k is not None
    hosts = {h: p for h, p in _get(db).get("hosts", {}).items() if len(set(p)) >= 2} if on else {}
    body = {"on": bool(hosts), "hosts": hosts, "at": M.now_ms(), "until": M.now_ms() + TTL_MS}
    if k is None: return {**body, "sig": None}
    msg = json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
    return {**body, "sig": base64.b64encode(k.sign(msg)).decode()}


@router.get("/app/pinning")
def public_pins(request: Request, db: Session = Depends(get_db)):
    """No sign-in (it's asked at launch). Limited per network address and cached for a minute: one database read a minute, whoever asks."""
    from .cache import cache
    from .ratelimit import NET_LIMITS, client_ip, enforce
    NET_LIMITS.setdefault("pinning", 600)
    enforce("pinning", ip=client_ip(request))
    return cache.get_or_set("app:pinning", 60, lambda: answer(db))


@router.get("/admin/pinning")
def admin_pins(_: M.User = Depends(perm("security")), db: Session = Depends(get_db)):
    return {**_get(db), **state(db)}


def state(db: Session) -> dict:
    """What it still waits for. The public key goes into the app build (EXPO_PUBLIC_PIN_SIGN_KEY); the private one stays on the server and is never shown."""
    from .realtime import feature
    k = _signer(); pub = None
    if k:
        from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
        pub = base64.b64encode(k.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)).decode()
    waits = [*([] if k else ["the signing key on the server"]), *([] if _get(db).get("hosts") else ["the two certificate keys of our address, below"])]
    return {"publicKey": pub, "waitsFor": waits, "on": feature(db, None, "certPinning") is True, "rootedWarning": feature(db, None, "rootedWarning") is True}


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
