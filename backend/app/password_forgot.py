"""vl5 audit #31: self-service "forgot password" for the Ads Manager (and app) sign-in. features.forgotPassword, OFF by default.
1) POST /auth/password-forgot {identifier}: an email or phone. If it belongs to an account, a 6-digit code goes to that address or
   number (the same delivery as sign-in codes, so the admin's SMS caps and provider switches apply). The answer is always the same,
   so it never says whether an account exists. Rate-limited per identifier, per network and per day.
2) POST /auth/password-forgot/reset {identifier, code, new, totp?}: 5 tries a code, 30 minutes; 2-step sign-in still asked;
   owners are never reset here. On success every device is signed out (same as the admin reset) and the password-guessing lock
   (ato) on that identifier is lifted: the lock pauses password sign-in, it never blocks this way back in."""
import hashlib, hmac, secrets
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .ratelimit import client_ip, enforce, enforce_daily

router = APIRouter()
NS, TTL_MS, MAX_TRIES = "pwforgot", 30 * 60_000, 5
SENT = {"ok": True, "message": "If that matches an account, a code is on its way. It works once, for 30 minutes."}
BAD = "That code is wrong, used or expired. Ask for a new one."


def _on(db: Session):
    from .realtime import feature
    if not feature(db, None, "forgotPassword"): raise HTTPException(404, "Not found")

def _key(ident: str) -> str:
    """One spelling per account: an @handle, an email in small letters, or an Indian number as +91…"""
    from .auth_otp import normalize_phone
    from .v2common import bare_handle
    t = ident.strip().lower()[:200]
    return "@" + bare_handle(t) if t.startswith("@") else t if "@" in t else (normalize_phone(t) or t)
def _hash(code: str) -> str: return hashlib.sha256(code.encode()).hexdigest()

def _find(db: Session, ident: str) -> tuple[M.User | None, str, str]:
    """(the account, email | sms, where the code goes). An email can hold several accounts: the @handle says which one is meant."""
    from . import pii
    from .auth_otp import is_nomail
    if ident.startswith("@"): q = M.User.handle == ident
    elif "@" in ident: q = pii.email_is(db, ident)
    else: q = pii.phone_is(db, ident)
    u = db.scalars(select(M.User).where(q).order_by(M.User.created_at)).first()
    if u and (u.role == "owner" or (u.settings or {}).get("deletedAt") or not u.password_hash): u = None
    if not u: return None, "email", ""
    if ident.startswith("+"): return u, "sms", ident
    if u.email and not is_nomail(u.email): return u, "email", u.email
    return None, "email", ""


class AskIn(BaseModel):
    identifier: str = Field(min_length=3, max_length=200)

@router.post("/auth/password-forgot")
def ask(b: AskIn, req: Request, db: Session = Depends(get_db)):
    _on(db); ident = _key(b.identifier); ip = client_ip(req)
    enforce("otp_request", ident, ip=ip); enforce_daily("otp_send", ident)
    u, ch, to = _find(db, ident)
    if not u: return SENT
    if ch == "sms":
        from .auth_otp import sms_total; sms_total(db)
    code = f"{secrets.randbelow(10**6):06d}"
    r = db.get(M.KV, (NS, ident), with_for_update=True)
    if r: r.value = {"uid": u.id, "h": _hash(code), "exp": M.now_ms() + TTL_MS, "tries": 0}
    else: db.add(M.KV(ns=NS, key=ident, value={"uid": u.id, "h": _hash(code), "exp": M.now_ms() + TTL_MS, "tries": 0}))
    from .routes_security import event
    event(db, u, "password_forgot_code", ch, ip); db.commit()
    from .auth_otp import deliver
    deliver(db, ch, to, u.name or "", code, kind="password reset")
    return SENT


class ResetIn(BaseModel):
    identifier: str = Field(min_length=3, max_length=200); code: str = Field(min_length=6, max_length=6)
    new: str = Field(max_length=200); totp: str | None = Field(default=None, max_length=24)

@router.post("/auth/password-forgot/reset")
def reset(b: ResetIn, req: Request, db: Session = Depends(get_db)):
    _on(db); ident = _key(b.identifier); ip = client_ip(req)
    enforce("mfa_verify", "forgot:" + ident); enforce("password", ip=ip)
    r = db.get(M.KV, (NS, ident), with_for_update=True, populate_existing=True)
    if not r or r.value["exp"] < M.now_ms() or r.value["tries"] >= MAX_TRIES: raise HTTPException(400, BAD)
    from .routes_password import _factor_ok, _new_ok, _apply, _lock
    u = _lock(db, r.value["uid"])
    if not u or u.role == "owner" or (u.settings or {}).get("deletedAt"): raise HTTPException(400, BAD)
    if not hmac.compare_digest(r.value["h"], _hash(b.code)) or not _factor_ok(db, u, b.totp):
        r.value = {**r.value, "tries": r.value["tries"] + 1}; db.commit(); raise HTTPException(400, BAD)
    _new_ok(u, b.new)
    db.delete(r); _apply(db, u, b.new, "password_forgot_reset", ip)
    from .routes_recovery import start_cooldown
    start_cooldown(db, u.id, "password reset"); db.commit()
    from . import ato
    for k in {ident, u.handle.lower(), (u.email or "").lower()} - {""}: ato.unlock(k)      # every spelling this person signs in with
    return {"ok": True, "message": "Password set. Every device was signed out. You can sign in now."}
