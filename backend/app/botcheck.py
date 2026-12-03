"""Sign-up bot check (owner "missing" list; no third-party CAPTCHA, no tracking): proof-of-work + honeypot + throwaway-email
block, switched by Admin → User app → security.signupBotCheck (off until the app ships the solver).

  GET /auth/challenge → {id, salt, bits, exp, sig, expiresIn}
  Client finds `nonce` so that sha256(salt + ":" + nonce) starts with `bits` zero bits (~0.2–1 s on a phone at 18 bits),
  then sends bot = {id, salt, bits, exp, sig, nonce} plus `website: ""` (a hidden field people never fill) with
  POST /auth/register or /auth/signup.
A challenge is HMAC-signed (stateless), expires after 10 minutes and is single use (kv ns "botpow"). Refusals are audited.
Throwaway-email domains are refused whenever the check is on (list below + admin can't silently widen it here).
"""
import hashlib, hmac, secrets, time
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import delete
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .ratelimit import enforce, client_ip

router = APIRouter()
NS, TTL = "botpow", 600
DISPOSABLE = {"mailinator.com", "guerrillamail.com", "10minutemail.com", "tempmail.com", "temp-mail.org", "yopmail.com", "trashmail.com",
              "sharklasers.com", "getnada.com", "dispostable.com", "maildrop.cc", "throwawaymail.com", "fakeinbox.com", "mintemail.com"}


def _sig(cid: str, salt: str, bits: int, exp: int, legacy: bool = False) -> str:
    from .hmac_keys import mac, legacy_secret
    msg = f"pow:{cid}:{salt}:{bits}:{exp}".encode()
    return hmac.new(legacy_secret(), msg, hashlib.sha256).hexdigest()[:32] if legacy else mac("botcheck", msg, 32)

def _on(db: Session) -> tuple[bool, int]:
    from .user_app import setting
    return bool(setting(db, "security.signupBotCheck")), int(setting(db, "security.signupPowBits") or 18)

def leading_zero_bits(h: bytes) -> int:
    n = 0
    for byte in h:
        if byte == 0: n += 8; continue
        return n + 8 - byte.bit_length()
    return n


@router.get("/auth/challenge")
def challenge(req: Request, db: Session = Depends(get_db)):
    enforce("otp_request", ip="pow:" + client_ip(req))
    on, bits = _on(db)
    cid, salt, exp = secrets.token_hex(8), secrets.token_hex(8), int(time.time()) + TTL
    return {"required": on, "id": cid, "salt": salt, "bits": bits, "exp": exp, "sig": _sig(cid, salt, bits, exp), "expiresIn": TTL}


def check(db: Session, req: Request, bot: dict | None, website: str | None, email: str | None):
    """Raise 400 when the sign-up looks automated. No-op while security.signupBotCheck is off."""
    on, min_bits = _on(db)
    if not on: return
    why = None
    if website: why = "honeypot"
    elif email and email.rsplit("@", 1)[-1].lower() in DISPOSABLE: why = "disposable email"
    else:
        b = bot or {}
        try: cid, salt, bits, exp, sig, nonce = str(b["id"]), str(b["salt"]), int(b["bits"]), int(b["exp"]), str(b["sig"]), str(b["nonce"])[:64]
        except (KeyError, TypeError, ValueError): cid = None
        if not cid: why = "no challenge"
        elif exp < time.time() or not (hmac.compare_digest(sig.encode(), _sig(cid, salt, bits, exp).encode()) or (__import__('app.hmac_keys', fromlist=['legacy_ok']).legacy_ok() and hmac.compare_digest(sig.encode(), _sig(cid, salt, bits, exp, legacy=True).encode()))) or bits < min_bits: why = "bad or expired challenge"
        elif leading_zero_bits(hashlib.sha256(f"{salt}:{nonce}".encode()).digest()) < bits: why = "work not done"
        elif db.get(M.KV, (NS, cid)): why = "challenge reused"
        else:
            db.execute(delete(M.KV).where(M.KV.ns == NS, M.KV.value["exp"].as_integer() < int(time.time())))
            db.add(M.KV(ns=NS, key=cid, value={"exp": exp})); db.flush()
    if why:
        from .security import audit
        audit(db, "system", "auth.bot_refused", f"{why} ip={client_ip(req)}"); db.commit()
        raise HTTPException(400, "Couldn't verify this sign-up — update the app and try again" if why != "disposable email" else "Use a permanent email address")
