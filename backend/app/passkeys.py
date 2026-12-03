"""Passkeys (A11, B/9): sign in with the phone's own lock (WebAuthn). features.passkeys, OFF. Not a second way around anything: a passkey ends in
sign_in_or_challenge like every other sign-in, so two-step, suspension and unfinished sign-ups count as always.

  GET /me/passkeys · POST /me/passkeys/begin → options · POST /me/passkeys {name, clientDataJSON, attestationObject} · DELETE /me/passkeys/{id}
  POST /auth/passkey/begin → {challenge, rpId}      POST /auth/passkey/finish {id, userHandle, clientDataJSON, authenticatorData, signature}

Adding one needs a sign-in of the last 5 minutes or a step-up (scope "passkey"), whatever security.stepUp says. Only public keys are kept: KV ns
"passkeys", key = the person, so it goes with the account. Each is bound to the account's token_version: "sign out everywhere", a recovery, a theft
report or a suspension ends every passkey made before it, a stranger's too.
Env: PASSKEY_RP_ID (the website's domain) and PASSKEY_ORIGINS (comma-separated: https://… and android:apk-key-hash:…). Without both: 503."""
import base64, hashlib, hmac, json, os, re, secrets, time
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .ratelimit import client_ip, ip_limit
from .security import audit, current_user

router = APIRouter(tags=["auth"])
NS, MAX, TTL = "passkeys", 10, 300
BAD = "That passkey didn't work. Try another way to sign in"
UP, UV, AT = 1, 4, 64      # present, verified (face, finger or PIN), carries a new key

def b64(b: bytes) -> str: return base64.urlsafe_b64encode(b).decode().rstrip("=")
def unb64(s: str) -> bytes: return base64.b64decode(s.encode() + b"=" * (-len(s) % 4), altchars=b"-_", validate=True)

def _site(db: Session, u: M.User | None) -> tuple[str, list[str]]:
    from .realtime import feature
    rp = (os.environ.get("PASSKEY_RP_ID") or "").strip(); origins = [o.strip() for o in (os.environ.get("PASSKEY_ORIGINS") or "").split(",") if o.strip()]
    if not feature(db, u, "passkeys") or not rp or not origins: raise HTTPException(503, "Passkeys aren't available right now")
    return rp, origins

# ---------- the challenge: signed, 5 minutes, for one purpose, used once ----------
def _mac(purpose: str, head: bytes) -> bytes:
    from .hmac_keys import subkey
    return hmac.new(subkey("passkey"), purpose.encode() + b"|" + head, hashlib.sha256).digest()[:16]
def challenge(purpose: str) -> str:
    head = secrets.token_bytes(16) + int(time.time() + TTL).to_bytes(8, "big"); return b64(head + _mac(purpose, head))
def _challenge_ok(purpose: str, raw: bytes) -> int:
    """Its end, or a ValueError."""
    if len(raw) != 40 or not hmac.compare_digest(raw[24:], _mac(purpose, raw[:24])): raise ValueError("challenge")
    end = int.from_bytes(raw[16:24], "big")
    if end < time.time(): raise ValueError("expired")
    return end

# ---------- reading what the device sends ----------
def cbor(b: bytes, i: int = 0, depth: int = 0):
    """The part of CBOR that passkeys use: whole numbers, bytes, text, lists and maps of a given length. → (value, where it ended)"""
    if depth > 6: raise ValueError("cbor")
    kind, n = b[i] >> 5, b[i] & 31; i += 1
    if n in (24, 25, 26, 27):
        size = 1 << (n - 24)
        if i + size > len(b): raise ValueError("cbor")
        n = int.from_bytes(b[i:i + size], "big"); i += size
    elif n > 27: raise ValueError("cbor")
    if kind == 0: return n, i
    if kind == 1: return -1 - n, i
    if kind in (2, 3):
        if i + n > len(b): raise ValueError("cbor")
        return (b[i:i + n] if kind == 2 else b[i:i + n].decode()), i + n
    if kind not in (4, 5) or n > 64: raise ValueError("cbor")
    out: list = []
    for _ in range(n * (kind - 3)): v, i = cbor(b, i, depth + 1); out.append(v)
    return (out if kind == 4 else dict(zip(out[::2], out[1::2]))), i

def public_key(k: dict):
    """ES256 or RS256, nothing else."""
    if (k.get(1), k.get(3), k.get(-1)) == (2, -7, 1): return ec.EllipticCurvePublicNumbers(int.from_bytes(k[-2], "big"), int.from_bytes(k[-3], "big"), ec.SECP256R1()).public_key()
    if (k.get(1), k.get(3)) == (3, -257):
        key = rsa.RSAPublicNumbers(int.from_bytes(k[-2], "big"), int.from_bytes(k[-1], "big")).public_key()
        if 2048 <= key.key_size <= 4096: return key
    raise ValueError("key")

def _client(text: str, kind: str, purpose: str, origins: list[str]) -> tuple[bytes, str, int]:
    """→ (hash of what the device signed, the challenge's mark, the challenge's end)"""
    raw = unb64(text); c = json.loads(raw)
    if c.get("type") != kind or c.get("origin") not in origins or c.get("crossOrigin"): raise ValueError("client")
    ch = unb64(c["challenge"]); end = _challenge_ok(purpose, ch)
    return hashlib.sha256(raw).digest(), hashlib.sha256(ch).hexdigest()[:32], end

def _device(d: bytes, rp: str) -> tuple[int, int]:
    """→ (flags, counter). The right site, and the person was verified: without that a found phone would be enough."""
    if len(d) < 37 or not hmac.compare_digest(d[:32], hashlib.sha256(rp.encode()).digest()) or d[32] & (UP | UV) != UP | UV: raise ValueError("device")
    return d[32], int.from_bytes(d[33:37], "big")

WRONG = (ValueError, KeyError, IndexError, TypeError, AttributeError, OverflowError, RecursionError)

# ---------- one's own passkeys ----------
def _row(db: Session, uid: str) -> dict:
    """Read and written only while the person's row is held."""
    r = db.get(M.KV, (NS, uid), populate_existing=True); return {"keys": [], "used": {}, **((r.value if r else None) or {})}
def _live(u: M.User, v: dict) -> list[dict]: return [k for k in v["keys"] if k.get("tv") == (u.token_version or 0)]
def _json(k: dict) -> dict: return {"id": k["id"], "name": k["name"], "at": k["at"], "lastUsedAt": k.get("last")}
def _hold(db: Session, uid: str) -> M.User | None: return db.get(M.User, uid, with_for_update=True, populate_existing=True)
def _use(v: dict, mark: str, end: int) -> None:
    now = time.time(); v["used"] = {m: e for m, e in v["used"].items() if e >= now}
    if mark in v["used"]: raise ValueError("used")
    v["used"][mark] = end

def _just_proved(u: M.User, authorization: str, x_step_up: str, db: Session) -> None:
    from .stepup import _token_ok, fresh, methods
    if not fresh(authorization) and not (x_step_up and _token_ok(x_step_up, u, "passkey")):
        raise HTTPException(401, {"code": "step_up_required", "scope": "passkey", "methods": methods(db, u), "message": "Confirm it's you to continue"})

@router.get("/me/passkeys")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)): return {"items": [_json(k) for k in _live(u, _row(db, u.id))]}

@router.post("/me/passkeys/begin")
def add_begin(authorization: str = Header(default=""), x_step_up: str = Header(default=""), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    rp, _ = _site(db, u); _just_proved(u, authorization, x_step_up, db)
    return {"challenge": challenge("add:" + u.id), "rp": {"id": rp, "name": "VibeLoop"}, "user": {"id": b64(u.id.encode()), "name": u.handle, "displayName": u.name}, "timeout": TTL * 1000,
            "pubKeyCredParams": [{"type": "public-key", "alg": -7}, {"type": "public-key", "alg": -257}], "attestation": "none",
            "authenticatorSelection": {"residentKey": "required", "requireResidentKey": True, "userVerification": "required"},
            "excludeCredentials": [{"type": "public-key", "id": k["id"]} for k in _live(u, _row(db, u.id))]}

class AddIn(BaseModel):
    name: str = Field(min_length=1, max_length=60); clientDataJSON: str = Field(max_length=4000); attestationObject: str = Field(max_length=20_000)

@router.post("/me/passkeys")
def add(b: AddIn, req: Request, authorization: str = Header(default=""), x_step_up: str = Header(default=""), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    rp, origins = _site(db, u); _just_proved(u, authorization, x_step_up, db); tv = u.token_version or 0
    try:
        _, mark, end = _client(b.clientDataJSON, "webauthn.create", "add:" + u.id, origins)
        att, _ = cbor(unb64(b.attestationObject)); d = att["authData"]; flags, count = _device(d, rp)
        n = int.from_bytes(d[53:55], "big"); cid = d[55:55 + n]
        if not flags & AT or not 16 <= n <= 1023 or len(cid) != n: raise ValueError("credential")
        key, stop = cbor(d, 55 + n); public_key(key)
    except WRONG: raise HTTPException(400, "This passkey couldn't be saved. Try again")
    u = _hold(db, u.id)      # held until saved: an erasure or a recovery comes before or after this, never in between
    if not u or u.suspended or (u.settings or {}).get("deletedAt") or (u.token_version or 0) != tv: db.rollback(); raise HTTPException(401, "Session ended. Sign in again")
    v = _row(db, u.id); live = _live(u, v)
    try: _use(v, mark, end)
    except ValueError: db.rollback(); raise HTTPException(400, "This passkey couldn't be saved. Try again")
    if any(k["id"] == b64(cid) for k in live): db.rollback(); raise HTTPException(409, "This passkey is already saved")
    if len(live) >= MAX: db.rollback(); raise HTTPException(409, f"At most {MAX} passkeys. Remove one first")
    k = {"id": b64(cid), "key": b64(d[55 + n:stop]), "count": count, "name": b.name.strip() or "Passkey", "at": M.now_ms(), "tv": tv}
    db.merge(M.KV(ns=NS, key=u.id, value={**v, "keys": [*live, k]}))      # ended ones go with this
    from .routes_security import event
    event(db, u, "passkey_added", k["name"], client_ip(req)); audit(db, u.handle, "auth.passkey_added")
    db.add(M.Notice(user_id=u.id, kind="system", title="A passkey was added to your account", body=f"{k['name']}. Not you? Remove it in Settings, then sign out everywhere.", route="Devices"))
    db.commit(); return _json(k)

@router.delete("/me/passkeys/{pid}")
def remove(pid: str, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Also while the feature is OFF."""
    u = _hold(db, u.id); v = _row(db, u.id); left = [k for k in v["keys"] if k["id"] != pid]
    if len(left) == len(v["keys"]): db.rollback(); raise HTTPException(404, "No such passkey")
    db.merge(M.KV(ns=NS, key=u.id, value={**v, "keys": left}))
    from .routes_security import event
    event(db, u, "passkey_removed", "", client_ip(req)); audit(db, u.handle, "auth.passkey_removed")
    db.add(M.Notice(user_id=u.id, kind="system", title="A passkey was removed from your account", body="Not you? Change your password and sign out everywhere.", route="Devices"))
    db.commit(); return {"ok": True}

# ---------- signing in ----------
@router.post("/auth/passkey/begin")
def begin(_=Depends(ip_limit("passkey")), db: Session = Depends(get_db)):
    """The same answer for everybody: no name is asked, the phone offers its own passkeys."""
    rp, _ = _site(db, None)
    return {"challenge": challenge("in"), "rpId": rp, "timeout": TTL * 1000, "userVerification": "required", "allowCredentials": []}

class FinishIn(BaseModel):
    id: str = Field(max_length=1400); userHandle: str = Field(max_length=100); clientDataJSON: str = Field(max_length=4000)
    authenticatorData: str = Field(max_length=4000); signature: str = Field(max_length=1400)

@router.post("/auth/passkey/finish")
def finish(b: FinishIn, req: Request, _=Depends(ip_limit("passkey")), db: Session = Depends(get_db)):
    rp, origins = _site(db, None)
    try:
        uid = unb64(b.userHandle).decode()
        if not re.fullmatch(r"[\w-]{1,40}", uid, re.ASCII): raise ValueError("nobody")
        signed, mark, end = _client(b.clientDataJSON, "webauthn.get", "in", origins)
        d = unb64(b.authenticatorData); _, count = _device(d, rp); sig = unb64(b.signature)
        u = _hold(db, uid)
        if not u or (u.settings or {}).get("deletedAt"): raise ValueError("nobody")
        v = _row(db, uid); k = next(x for x in _live(u, v) if x["id"] == b.id)
        key = public_key(cbor(unb64(k["key"]))[0])
        if isinstance(key, rsa.RSAPublicKey): key.verify(sig, d + signed, padding.PKCS1v15(), hashes.SHA256())
        else: key.verify(sig, d + signed, ec.ECDSA(hashes.SHA256()))
        if (count or k["count"]) and count <= k["count"]: raise ValueError("a copy of this passkey")      # many phones always send 0
        _use(v, mark, end)
    except (*WRONG, StopIteration, InvalidSignature): db.rollback(); raise HTTPException(401, BAD)
    from .routes_deactivate import refused
    if refused(u): db.rollback(); raise HTTPException(403, "Account suspended")
    k["count"], k["last"] = count, M.now_ms(); db.merge(M.KV(ns=NS, key=uid, value={**v, "keys": [dict(x) for x in v["keys"]]}))
    audit(db, u.handle, "auth.login.passkey")
    from .routes_security import sign_in_or_challenge
    from .serial import user_admin_json
    return sign_in_or_challenge(db, u, req, "passkey", {"user": user_admin_json(u)}, proved=True)
