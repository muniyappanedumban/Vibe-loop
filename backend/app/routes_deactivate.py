"""Temporary account deactivation (EM-17-044). Reversible by signing in again; nothing is deleted.

  POST /me/deactivate   {confirm: "@handle", password? | totp?}   (accounts without a password: a sign-in from the last 10 min)
  → every device is signed out, push tokens removed, and the account is hidden everywhere a suspended account is hidden
    (profile 404, posts/Blinks/Moods out of feeds, search and the public site, no new messages, calls or follows), because it
    reuses the same flag: users.suspended = True with settings.deactivatedAt (staff suspension sets settings.suspendedAt).
  Reactivation: the next successful sign-in (password, email/SMS code) clears it — reactivate(). A staff suspension is never
  lifted this way: if settings.suspendedAt is present the account stays suspended.
"""
import time
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit, decode_access, verify_password

router = APIRouter()
FRESH_SEC = 600


def is_deactivated(u: M.User) -> bool:
    s = u.settings or {}
    return bool(u.suspended and s.get("deactivatedAt") and not s.get("suspendedAt"))

def reactivate(db: Session, u: M.User, how: str) -> bool:
    """Called on every successful sign-in. Returns True if the account was reactivated (caller commits)."""
    if not is_deactivated(u): return False
    s = dict(u.settings or {}); at = s.pop("deactivatedAt", None); u.settings = s; u.suspended = False
    from .routes_security import event
    event(db, u, "account_reactivated", how)
    db.add(M.Notice(user_id=u.id, kind="system", title="Welcome back", body="Your account is active again and visible to others."))
    audit(db, u.handle, "account.reactivate", f"{how} after {round((M.now_ms() - (at or M.now_ms())) / 86_400_000, 1)} d")
    return True


class DeactivateIn(BaseModel):
    confirm: str = Field(min_length=2, max_length=60); password: str | None = Field(default=None, max_length=200)
    totp: str | None = Field(default=None, pattern=r"^\d{6}$"); reason: str | None = Field(default=None, max_length=300)

@router.post("/me/deactivate")
def deactivate(b: DeactivateIn, req: Request, authorization: str = Header(default=""), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .perms import STAFF_ROLES
    from .ratelimit import enforce, client_ip
    enforce("mfa_verify", "deact:" + u.id, client_ip(req))
    if b.confirm.strip().lstrip("@").lower() != u.handle.lstrip("@").lower(): raise HTTPException(400, f"Type your @ID ({u.handle}) to confirm")
    if u.role in STAFF_ROLES: raise HTTPException(409, "Staff accounts can't be deactivated from the app")
    ok = False
    if b.password and u.password_hash and not u.password_hash.startswith("!"): ok = verify_password(b.password, u.password_hash)
    elif b.totp and u.totp_secret:
        from .crypto_store import decrypt
        from .routes_security import totp_match
        ok = totp_match(decrypt(u.totp_secret) or "", b.totp) is not None
    else:
        try: ok = time.time() - int(decode_access(authorization.split(" ", 1)[1]).get("iat", 0)) <= FRESH_SEC
        except Exception: ok = False
    if not ok: raise HTTPException(401, "Confirm it's you: enter your password or authenticator code (or sign in again first)")
    now = M.now_ms()
    s = dict(u.settings or {}); s["deactivatedAt"] = now; u.settings = s; u.suspended = True
    for x in db.query(M.AuthSession).filter(M.AuthSession.user_id == u.id, M.AuthSession.revoked_at == None): x.revoked_at = now  # noqa: E711
    u.token_version = (u.token_version or 0) + 1
    db.query(M.PushToken).filter(M.PushToken.user_id == u.id).delete()
    from .routes_security import event
    event(db, u, "account_deactivated", (b.reason or "")[:120], client_ip(req))
    audit(db, u.handle, "account.deactivate", (b.reason or "")[:120]); db.commit()
    return {"deactivated": True, "at": now, "howToReturn": "Sign in again with your password or a sign-in code to reactivate."}
