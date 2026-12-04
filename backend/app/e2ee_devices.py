"""R164 (owner, 4 Dec; design agreed with tab vibeloop7): a new device of a person gets encrypted messages only after one of their devices
that is already trusted has confirmed it. features.e2eeDeviceCheck, OFF (needs e2ee).

Why signatures: the server must not be the one deciding which keys may read a chat, or E2EE would trust the server. So each device also
publishes an Ed25519 signing key, and a trusted device signs the new device's box key ("vouch") after its owner compared the safety code
on both screens. The server keeps the statement and checks the signature; it can refuse, never invent.

Trusted devices of a person: their oldest published box key (the first device), and every device whose current box key carries a valid
vouch from a trusted device. A vouch names the box key it was made for: a replaced key needs a new one. While the switch is on:
  - e2ee_ready.ready() counts only trusted devices (a new, unconfirmed phone simply can't read yet, and doesn't make the chat unready);
  - e2ee_ready.check() refuses a message with a box for an untrusted key (nothing is sealed to it, whatever an app sends).
Switched off: as before. Statements stay; they are only read while it is on.
  PUT  /keys/sign {signKey}                    this device's Ed25519 public key (32 bytes, base64)
  POST /keys/{deviceId}/vouch {by, sig}        `by` (one of my trusted devices) signs MSG(me, deviceId, its box key)
  DELETE /keys/{deviceId}/vouch                 take a confirmation back (e.g. a phone that was lost)"""
import base64
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .security import audit, current_sid, current_user

BASE["features"].setdefault("e2eeDeviceCheck", False); META["e2eeDeviceCheck"] = ("hush", "vibeloop2", "normal", ["e2ee"])
router = APIRouter(tags=["e2ee"])
SIGN, VOUCH = "e2eesign", "e2eevouch"


def msg(uid: str, device: str, box_key: str) -> bytes: return f"vibeloop-vouch:v1:{uid}:{device}:{box_key}".encode()


def on(db: Session) -> bool:
    from .realtime import feature
    return bool(feature(db, None, "e2eeDeviceCheck"))


def _b64(v: str, n: int, what: str) -> bytes:
    try: raw = base64.b64decode(v, validate=True)
    except Exception: raise HTTPException(400, f"{what} must be base64")
    if len(raw) != n: raise HTTPException(400, f"{what} must be {n} bytes")
    return raw


def valid(sign_key: str | None, uid: str, device: str, box_key: str, sig: str) -> bool:
    if not sign_key: return False
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    try: Ed25519PublicKey.from_public_bytes(base64.b64decode(sign_key)).verify(base64.b64decode(sig), msg(uid, device, box_key)); return True
    except (InvalidSignature, ValueError): return False


def trusted(db: Session, uids) -> dict[str, set[str]]:
    """person -> device ids whose box key may read their chats. Three queries for any number of people."""
    uids = set(uids or ())
    if not uids: return {}
    keys: dict[str, list] = {}
    for k in db.scalars(select(M.DeviceKey).where(M.DeviceKey.user_id.in_(uids)).order_by(M.DeviceKey.at, M.DeviceKey.device_id)): keys.setdefault(k.user_id, []).append(k)
    like = lambda ns: select(M.KV).where(M.KV.ns == ns, M.KV.key.in_([f"{k.user_id}:{k.device_id}" for ks in keys.values() for k in ks] or [""]))  # noqa: E731
    signs = {r.key: (r.value or {}).get("sign") for r in db.scalars(like(SIGN))}; vouches = {r.key: r.value or {} for r in db.scalars(like(VOUCH))}
    out: dict[str, set[str]] = {}
    for uid, ks in keys.items():
        live = [k for k in ks if not k.device_id.startswith("out-")]
        if not live: out[uid] = set(); continue
        ok = {live[0].device_id}; grew = True
        while grew:      # a chain: a device confirmed by a confirmed device
            grew = False
            for k in live:
                v = vouches.get(f"{uid}:{k.device_id}")
                if k.device_id not in ok and v and v.get("by") in ok and v.get("pk") == k.public_key and valid(signs.get(f"{uid}:{v['by']}"), uid, k.device_id, k.public_key, v.get("sig", "")):
                    ok.add(k.device_id); grew = True
        out[uid] = ok
    return out


def trusted_keys(db: Session, uids) -> dict[str, set[str]]:
    """person -> the box keys of their trusted devices."""
    t = trusted(db, uids); out: dict[str, set[str]] = {}
    for k in db.scalars(select(M.DeviceKey).where(M.DeviceKey.user_id.in_(set(t) or {""}))):
        if k.device_id in t.get(k.user_id, ()): out.setdefault(k.user_id, set()).add(k.public_key)
    return out


def _mine(db: Session, u: M.User, sid: str | None) -> str:
    from .e2ee_ready import name_of
    s = db.get(M.AuthSession, sid) if sid else None
    if not s or s.user_id != u.id or not s.device_id or s.device_id.startswith("ua-"): raise HTTPException(409, "This device has no device id")
    return name_of(db, u.id, sid, s.device_id)


def _need(db: Session, u: M.User):
    from .realtime import feature
    if not (feature(db, u, "e2ee") and on(db)): raise HTTPException(404, "Not available")


class SignIn_(BaseModel): signKey: str = Field(min_length=40, max_length=48)

@router.put("/keys/sign")
def put_sign(b: SignIn_, u: M.User = Depends(current_user), sid: str | None = Depends(current_sid), db: Session = Depends(get_db)):
    _need(db, u); _b64(b.signKey, 32, "signKey"); dev = _mine(db, u, sid)
    from .kvutil import kv_lock
    r = kv_lock(db, SIGN, f"{u.id}:{dev}"); old = (r.value or {}).get("sign")
    if old and old != b.signKey:      # a new signing key voids what this device confirmed: its statements can't be checked any more
        for v in db.scalars(select(M.KV).where(M.KV.ns == VOUCH, M.KV.key.startswith(f"{u.id}:", autoescape=True))):
            if (v.value or {}).get("by") == dev: db.delete(v)
        audit(db, u.handle, "e2ee.sign_replaced", dev)
    r.value = {"sign": b.signKey, "at": M.now_ms()}; db.commit(); return {"deviceId": dev}


class VouchIn(BaseModel): by: str = Field(min_length=1, max_length=64); sig: str = Field(min_length=80, max_length=100)

@router.post("/keys/{device_id}/vouch")
def vouch(device_id: str, b: VouchIn, u: M.User = Depends(current_user), sid: str | None = Depends(current_sid), db: Session = Depends(get_db)):
    """Made on a trusted device of mine, for another device of mine, after comparing the safety code. The signature is checked here; the app made it."""
    _need(db, u); _b64(b.sig, 64, "sig")
    if b.by != _mine(db, u, sid): raise HTTPException(403, "A device confirms others from itself")
    k = db.get(M.DeviceKey, (u.id, device_id[:64]))
    if not k or k.device_id.startswith("out-") or k.device_id == b.by: raise HTTPException(404, "No such device")
    if b.by not in trusted(db, {u.id}).get(u.id, set()): raise HTTPException(403, "Confirm this device from one that is already trusted")
    s = db.get(M.KV, (SIGN, f"{u.id}:{b.by}"))
    if not valid((s.value or {}).get("sign") if s else None, u.id, k.device_id, k.public_key, b.sig): raise HTTPException(400, "The confirmation doesn't match this device's key")
    from .kvutil import kv_put
    kv_put(db, VOUCH, f"{u.id}:{k.device_id}", {"by": b.by, "sig": b.sig, "pk": k.public_key, "at": M.now_ms()}); audit(db, u.handle, "e2ee.vouch", f"{b.by} -> {k.device_id}"); db.commit()
    return {"deviceId": k.device_id, "trusted": True}


@router.delete("/keys/{device_id}/vouch")
def unvouch(device_id: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always possible, also with the switch off."""
    if r := db.get(M.KV, (VOUCH, f"{u.id}:{device_id[:64]}")): db.delete(r); audit(db, u.handle, "e2ee.unvouch", device_id[:64])
    db.commit(); return {"deviceId": device_id[:64], "trusted": False}


def key_rows(db: Session, uid: str) -> dict[str, dict]:
    """For GET /users/{uid}/keys while on: device id -> {signKey, trusted}."""
    t = trusted(db, {uid}).get(uid, set())
    signs = {r.key.split(":", 1)[1]: (r.value or {}).get("sign") for r in db.scalars(select(M.KV).where(M.KV.ns == SIGN, M.KV.key.startswith(f"{uid}:", autoescape=True)))}
    return {d: {"signKey": signs.get(d), "trusted": d in t} for d in set(signs) | t}
