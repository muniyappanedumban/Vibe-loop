"""Staff sign-in to the admin panel with Google (Workspace). Owner 14 Dec: one admin switch, OFF until the owner turns it on.

Rules, all on the server:
- features.staffGoogleSignIn must be ON, and "Sign in with Google" (admin Integrations) must be on with a client id: the same check of Google's
  answer as the app uses (google_signin.verify), nothing new.
- Only an address on the allowed list signs in, and only into a staff account that already has that address. No account is ever made here.
- The second step is still needed: a staff account without one is refused, and one with it gets the usual ticket, never a session.
- Every refusal says the same thing, so the answer does not tell which addresses are staff.
The list lives in kv ("appcfg", "staffGoogle") = {"allowed": [addresses]}; changing it needs the security permission and a reason, and is written to the audit log.
"""
import re
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import audit
from .perms import perm, is_staff
from .config_resolver import BASE
from .feature_center import META

router = APIRouter(tags=["auth"])
NAME = "staffGoogleSignIn"
BASE["features"].setdefault(NAME, False); META[NAME] = ("security", "vibeloop5", "high", [])
MAX = 200
EMAIL = re.compile(r"^[a-z0-9._%+-]{1,64}@[a-z0-9-]+(\.[a-z0-9-]+)+$")
REFUSED = "This Google account can't sign in to the admin panel"


def on(db: Session) -> bool:
    from .realtime import feature
    return feature(db, None, NAME) is True

def _client_ids(db: Session) -> list[str]:
    from .routes_integrations import get_config
    cfg = get_config(db, "googleSignIn") or {}
    return [x.strip() for x in str(cfg.get("clientIds") or "").split(",") if x.strip()] if cfg.get("enabled") else []

def allowed(db: Session) -> list[str]:
    r = db.get(M.KV, ("appcfg", "staffGoogle"))
    return list((r.value or {}).get("allowed") or []) if r and isinstance(r.value, dict) else []


class TokenIn(BaseModel): idToken: str = Field(min_length=20, max_length=4096)

@router.get("/auth/staff/google/config")
def public_config(db: Session = Depends(get_db)):
    """What the admin sign-in page needs to show the button. The client id is public by design; the allowed list is never sent."""
    ids = _client_ids(db) if on(db) else []
    return {"enabled": bool(ids), "clientId": ids[0] if ids else None}

@router.post("/auth/staff/google")
def staff_google(b: TokenIn, req: Request, db: Session = Depends(get_db)):
    if not on(db): raise HTTPException(404, "Not available")
    ids = _client_ids(db)
    if not ids: raise HTTPException(503, "Sign in with Google isn't switched on")
    from .ratelimit import enforce, client_ip
    enforce("login", ip=client_ip(req)); db.commit()
    from .google_signin import verify, _just_now
    claims = verify(b.idToken, ids); email = claims["email"].strip().lower()
    from .pii import email_is
    from .routes_deactivate import refused
    u = next((x for x in db.scalars(select(M.User).where(email_is(db, email)).order_by(M.User.created_at)) if is_staff(x) and not x.suspended and not refused(x)), None) if email in allowed(db) else None
    if not u:
        audit(db, "system", "auth.staff.google.refused", claims["sub"][-6:]); db.commit()
        raise HTTPException(403, REFUSED)
    from .routes_security import sign_in_or_challenge, mfa_on
    if not mfa_on(db, u): raise HTTPException(403, "Turn on the second step for this account first: sign in with your password, then add it in your security settings")
    audit(db, u.handle, "auth.login.staff.google", claims["sub"][-6:])
    from .serial import user_admin_json
    return sign_in_or_challenge(db, u, req, "google", {"user": user_admin_json(u)}, proved=_just_now(claims))


class ListIn(BaseModel): allowed: list[str] = Field(max_length=MAX); reason: str = Field(min_length=5, max_length=300)

@router.get("/admin/staff-google")
def admin_read(_: M.User = Depends(perm("security")), db: Session = Depends(get_db)):
    ids = _client_ids(db)
    return {"on": on(db), "googleReady": bool(ids), "allowed": allowed(db), "max": MAX}

@router.put("/admin/staff-google")
def admin_write(b: ListIn, a: M.User = Depends(perm("security")), db: Session = Depends(get_db)):
    out: list[str] = []
    for raw in b.allowed:
        e = raw.strip().lower()
        if not EMAIL.match(e): raise HTTPException(422, f"Not an email address: {raw[:60]}")
        if e not in out: out.append(e)
    from .kvutil import kv_put
    kv_put(db, "appcfg", "staffGoogle", {"allowed": out})
    audit(db, a.handle, "admin.staffGoogle.list", f"{len(out)} addresses: {b.reason.strip()[:200]}"); db.commit()
    return {"on": on(db), "googleReady": bool(_client_ids(db)), "allowed": out, "max": MAX}
