"""Sign in with Google (owner 28 Nov 2026, vlq #357) — for the app, the web app and the Ads Manager website.

  POST /auth/google {idToken}
    → the same response as /auth/login ({token, user} or the 2FA challenge) for an EXISTING account whose verified email
      matches the Google account's verified email;
    → 404 {needsSignup: true, email} when no account has that email — the client then runs the normal sign-up (age gate,
      handle, +91 rules) with the email pre-filled. Google sign-in never creates accounts on its own, so no rule is bypassed.
Verification: the ID token's RS256 signature is checked against Google's published keys (JWKS, cached 1 h), issuer must be
accounts.google.com, audience must be one of the admin's OAuth client ids, email_verified must be true, not expired.
Switch: Admin → Integrations → googleSignIn {clientIds, enabled}. Off (or no client id) → 503. Google's OAuth client is free;
the owner creates it in Google Cloud Console — nothing is invented here. No Google API key or secret is needed for this flow."""
import time, threading
import httpx, jwt
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import audit

router = APIRouter(tags=["auth"])
JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs"
ISSUERS = ("accounts.google.com", "https://accounts.google.com")
_jwks: dict = {"at": 0.0, "keys": {}}; _lock = threading.Lock()


def _keys(force: bool = False) -> dict:
    with _lock:
        if force or time.time() - _jwks["at"] > 3600:
            r = httpx.get(JWKS_URL, timeout=5); r.raise_for_status()
            _jwks["keys"] = {k["kid"]: jwt.algorithms.RSAAlgorithm.from_jwk(k) for k in r.json().get("keys", [])}; _jwks["at"] = time.time()
        return _jwks["keys"]


def verify(id_token: str, client_ids: list[str]) -> dict:
    try: kid = jwt.get_unverified_header(id_token).get("kid")
    except jwt.PyJWTError: raise HTTPException(401, "Google sign-in failed")
    try:
        keys = _keys()
        if kid not in keys: keys = _keys(force=True)   # Google rotated its keys
    except httpx.HTTPError: raise HTTPException(503, "Google sign-in is unavailable right now — try another way")
    if kid not in keys: raise HTTPException(401, "Google sign-in failed")
    try:
        claims = jwt.decode(id_token, keys[kid], algorithms=["RS256"], audience=client_ids, options={"require": ["exp", "iat", "iss", "aud", "sub"]})
    except jwt.PyJWTError: raise HTTPException(401, "Google sign-in failed")
    if claims.get("iss") not in ISSUERS or claims.get("email_verified") not in (True, "true") or not claims.get("email"):
        raise HTTPException(401, "Your Google account's email isn't verified")
    return claims


class GoogleIn(BaseModel): idToken: str = Field(min_length=20, max_length=4096)


def _just_now(claims: dict) -> bool:
    """Google's answer is good for an hour. It proves the person only when it was made now: an older or copied one signs in, without the proof time."""
    import time
    from .stepup import FRESH_SIGNIN
    t = claims.get("iat"); return isinstance(t, (int, float)) and not isinstance(t, bool) and -60 <= time.time() - t <= FRESH_SIGNIN

@router.post("/auth/google")
def google_sign_in(b: GoogleIn, req: Request, db: Session = Depends(get_db)):
    from .routes_integrations import get_config
    from .ratelimit import enforce, client_ip
    cfg = get_config(db, "googleSignIn") or {}
    ids = [x.strip() for x in str(cfg.get("clientIds") or "").split(",") if x.strip()]
    if not (cfg.get("enabled") and ids): raise HTTPException(503, "Sign in with Google isn't switched on")
    enforce("login", ip=client_ip(req))      # per connection only: a fixed word here was one limit for everybody together
    db.commit(); claims = verify(b.idToken, ids)      # nothing is held while Google is asked for its keys
    email = claims["email"].strip().lower()
    from .routes_deactivate import refused
    users = sorted((u for u in db.scalars(select(M.User).where(__import__("app.pii", fromlist=["email_is"]).email_is(db, email)).order_by(M.User.created_at)) if not refused(u)), key=lambda u: u.suspended)   # active first; a self-deactivated one may come back
    if not users:
        if db.scalar(select(M.User.id).where(__import__("app.pii", fromlist=["email_is"]).email_is(db, email), M.User.suspended == True)): raise HTTPException(403, "Account suspended")  # noqa: E712
        return JSONResponse({"needsSignup": True, "email": email, "name": (claims.get("name") or "")[:80]}, status_code=404)
    from . import signup_proof as SP
    users = [x for x in users if not SP.by_phone_only(x) and (x.verified or not x.phone or x.phone_verified) and SP.not_anothers(db, x, req)]   # a sign-up that still waits for its phone isn't finished this way
    if not users: return JSONResponse({"needsSignup": True, "email": email, "name": (claims.get("name") or "")[:80]}, status_code=404)
    SP.hold(db, email)
    db.expire_all()   # the list itself is asked again: somebody may have finished, moved here or away, been suspended or erased while this waited
    users = [x for x in SP.accounts(db, email) if not refused(x) and not SP.by_phone_only(x) and (x.verified or not x.phone or x.phone_verified) and SP.not_anothers(db, x, req)]
    if not users: raise HTTPException(401, "Sign in again")
    users.sort(key=lambda x: x.suspended)   # active first again; a self-deactivated one (refused() lets it through) may still come back, as before the hold
    # Every unfinished one left was begun on this phone (not_anothers), so a date moves nobody else's forward: one without a date doesn't stand in the way of this person's new one.
    least = SP.least_age(db)
    users.sort(key=lambda x: (not x.verified, not x.verified and SP.too_young(db, x, least) is not None, SP.given_back(db, x), SP.late(db, x), *SP.in_front(x)))   # a finished one first; Google proves the address, so whatever stood on an unproved one before ends
    SP.of_age(db, users[0])
    if not users[0].verified: SP.room(db, email)
    if not SP.waits_for_second_step(db, users[0]): SP.proved(db, users[0], client_ip(req)); SP.done(db, users[0])
    u = users[0]   # an email may hold several accounts: Google signs in to the first; switch accounts in the app as usual
    audit(db, u.handle, "auth.login.google", claims["sub"][-6:])
    from .routes_security import sign_in_or_challenge
    from .serial import user_admin_json
    return sign_in_or_challenge(db, u, req, "google", {"user": user_admin_json(u)}, proved=_just_now(claims))


@router.get("/auth/google/config")
def public_config(db: Session = Depends(get_db)):
    """Public: what a sign-in screen needs to show the Google button (client ids are public by design; no secret here)."""
    from .routes_integrations import get_config
    cfg = get_config(db, "googleSignIn") or {}
    ids = [x.strip() for x in str(cfg.get("clientIds") or "").split(",") if x.strip()]
    on = bool(cfg.get("enabled") and ids)
    return {"enabled": on, "clientId": ids[0] if on else None}
