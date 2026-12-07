"""Temporary account deactivation (EM-17-044). Reversible by signing in again; nothing is deleted.

  POST /me/deactivate   {confirm: "@handle", password? | totp?}   (accounts without a password: a sign-in from the last 10 min)
  → every device is signed out, push tokens removed, and the account is hidden everywhere a suspended account is hidden
    (profile 404, posts/Blinks/Moods out of feeds, search and the public site, no new messages, calls or follows), because it
    reuses the same flag: users.suspended = True with settings._deactivatedAt (staff suspension sets settings.suspendedAt).
  Reactivation: the next successful sign-in (password, email/SMS code) clears it — reactivate(). A staff suspension is never
  lifted this way: if settings.suspendedAt is present the account stays suspended.
"""
import time
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import event
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit, decode_access, verify_password

router = APIRouter()
FRESH_SEC = 600


# "_" keys are server-owned: PUT /settings can neither write nor read them, so nobody can plant this on their own account.
KEY = "_deactivatedAt"

@event.listens_for(M.User.suspended, "set", propagate=True)
def _any_other_change_ends_it(u, value, old, initiator):
    """Whatever sets `suspended` next (Speak Up, risk, admin, appeals, code not written yet) is a staff decision, so the marker goes:
    signing in must never lift it. deactivate() sets the flag first and adds the marker afterwards."""
    if (u.settings or {}).get(KEY): u.settings = {k: v for k, v in u.settings.items() if k != KEY}

def refused(u: M.User) -> bool:
    """For sign-in routes: suspended by staff. A self-deactivated account may come back."""
    return bool(u.suspended and not is_deactivated(u))

def is_deactivated(u: M.User) -> bool:
    s = u.settings or {}
    return bool(u.suspended and s.get(KEY) and not s.get("suspendedAt"))

def reactivate(db: Session, u: M.User, how: str) -> bool:
    """Called on every successful sign-in. Returns True if the account was reactivated (caller commits)."""
    if not is_deactivated(u): return False
    from .private_account import fresh_settings
    db.flush(); db.refresh(u, with_for_update=True); fresh_settings(db, u)   # a staff suspension may have landed meanwhile; settings read anew under the lock
    if not is_deactivated(u):
        if u.suspended: raise HTTPException(403, "Account suspended")
        return False
    at = (u.settings or {}).get(KEY); u.suspended = False   # the listener drops the marker
    from .privacy_act import after_suspension; after_suspension(db, u)   # a deletion whose date passed while they were away gets its days back (settings_lock)
    from .v2common import forget_pending_deletion; forget_pending_deletion(db)   # visible again
    from .routes_security import event as sec_event
    sec_event(db, u, "account_reactivated", how)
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
    enforce("mfa_verify", "deact:" + u.id, ip=client_ip(req))
    if b.confirm.strip().lstrip("@").lower() != u.handle.lstrip("@").lower(): raise HTTPException(400, f"Type your @ID ({u.handle}) to confirm")
    if u.role in STAFF_ROLES: raise HTTPException(409, "Staff accounts can't be deactivated from the app")
    ok = False
    if b.password and u.password_hash and not u.password_hash.startswith("!"): ok = verify_password(b.password, u.password_hash)
    elif b.totp and u.totp_secret:
        from .routes_security import use_totp
        ok = use_totp(db, u, b.totp)   # the one check, and the code is used up (second_factor_once)
    else:
        from .security import proved_within
        ok = proved_within(authorization, FRESH_SEC)   # the last real proof (password/code), carried by refreshes; not iat, which a refresh renews (vibeloop3 D2)
    if not ok: raise HTTPException(403, "Confirm it's you: enter your password or authenticator code (or sign in again first)")
    now = M.now_ms()
    from .private_account import fresh_settings
    fresh_settings(db, u, whole=True)   # FOR UPDATE, settings read anew: nothing a save that began earlier wrote is lost
    db.refresh(u, ["suspended"])   # under that lock: a staff suspension may have landed meanwhile
    if u.suspended: raise HTTPException(403, "Account suspended")
    u.suspended = True; u.settings = {**(u.settings or {}), KEY: now}   # this order: see the listener
    u.token_version = (u.token_version or 0) + 1
    from .session_end import end; end(db, u.id, tell=False)   # every session and its push tokens (push_session)
    from .routes_security import event as sec_event
    sec_event(db, u, "account_deactivated", (b.reason or "")[:120], client_ip(req))
    from .v2common import forget_pending_deletion; forget_pending_deletion(db)
    from .routes_orbit import end_for; end_for(db, u.id)   # R114 orbit port: a deactivated account shares no location and is shown none
    audit(db, u.handle, "account.deactivate", (b.reason or "")[:120]); db.commit()
    return {"deactivated": True, "at": now, "howToReturn": "Sign in again with your password or a sign-in code to reactivate."}
