"""Refresh-token rotation with reuse detection (EM-20-006). Every sign-in now also returns a refreshToken bound to its
auth session. POST /auth/refresh swaps it for a new access token AND a new refresh token (rotation); the old one stops working.
If an old (already-rotated) refresh token is ever presented again, someone copied it: the whole session is revoked, the user
is alerted, and both copies stop working (reuse detection, as recommended for OAuth public clients).

Token: "<sessionId>.<generation>.<secret>". Each session has a random family key (stored encrypted, kv ns "refresh", key = session
id); the secret for generation n is HMAC(familyKey, n). So the server can recognise ANY earlier generation for the session's
whole life (reuse detection never runs out of history), and can re-issue the same pair without storing tokens.
Grace window: two refreshes racing (e.g. two app tabs, a retry after a dropped response) present the same token; within
GRACE_SEC of a rotation the just-replaced generation gets the SAME current pair back instead of tripping reuse detection.
Rate limit: per user + IP (not per token prefix). Sessions created before this change carry a single stored hash and move to
the family-key scheme on their next refresh.
Lifetime: REFRESH_DAYS sliding (each rotation extends it); signing out, "sign out everywhere", a password/email change
(token_version bump) or a revoked session end it. Once the apps refresh automatically, ACCESS_TTL_MIN can be shortened.
"""
import hashlib, hmac, secrets
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M

router = APIRouter()
NS = "refresh"
REFRESH_DAYS = 30
GRACE_SEC = 30


def _h(secret: str) -> str: return hashlib.sha256(secret.encode()).hexdigest()

def sid_of(access_token: str) -> str | None:
    from .security import decode_access
    try: return decode_access(access_token).get("sid")
    except Exception: return None

def _fk(v: dict) -> bytes:
    from .crypto_store import decrypt
    return decrypt(v["fk"]).encode()

def _secret(fk: bytes, gen: int) -> str:
    return hmac.new(fk, f"rt:{gen}".encode(), hashlib.sha256).hexdigest()

def issue(db: Session, u: M.User, sid: str | None) -> str | None:
    """Rotate to the next generation for this session (caller commits). None if the session has no id."""
    if not sid: return None
    from .crypto_store import encrypt
    r = db.get(M.KV, (NS, sid)); now = M.now_ms(); old = dict((r.value or {}) if r else {})
    fk = old.get("fk") or encrypt(secrets.token_urlsafe(32))
    gen = int(old.get("gen", 0)) + 1
    val = {"uid": u.id, "tv": u.token_version or 0, "gen": gen, "fk": fk, "exp": now + REFRESH_DAYS * 86_400_000, "rotAt": now}
    if r: r.value = val
    else: db.add(M.KV(ns=NS, key=sid, value=val))
    return f"{sid}.{gen}.{_secret(_fk(val), gen)}"


class RefreshIn(BaseModel): refreshToken: str = Field(min_length=20, max_length=200)

ENDED = "Session ended — sign in again"

@router.post("/auth/refresh")
def refresh(b: RefreshIn, req: Request, db: Session = Depends(get_db)):
    """The app signs the account out on this answer's code only, so a proxy's 401 can't (older apps read the words)."""
    try: return _refresh(b, req, db)
    except HTTPException as e:
        if e.status_code != 401 or e.detail != ENDED: raise
        from fastapi.responses import JSONResponse
        return JSONResponse({"detail": ENDED, "code": "session_ended"}, 401)

def _refresh(b: RefreshIn, req: Request, db: Session):
    from .security import make_access
    from .ratelimit import enforce, client_ip
    ip = client_ip(req)
    bad = HTTPException(401, ENDED)
    try: sid, gen_s, secret = b.refreshToken.split(".", 2); gen = int(gen_s)
    except ValueError: raise bad
    r = db.get(M.KV, (NS, sid), with_for_update=True)
    if not r: raise bad
    v = dict(r.value or {}); s = db.get(M.AuthSession, sid); u = db.get(M.User, v.get("uid", ""))
    enforce("login", "refresh:" + (v.get("uid") or sid), ip)          # per user + IP
    if not s or s.revoked_at or not u or s.user_id != u.id: raise bad
    usable = v.get("exp", 0) >= M.now_ms() and (u.token_version or 0) == v.get("tv") and not u.suspended
    if "fk" not in v:                                                   # legacy single-hash token → move to the family-key scheme
        if gen == v.get("gen") and hmac.compare_digest(_h(secret), v.get("hash", "")) and usable:
            r.value = {k: x for k, x in v.items() if k not in ("hash", "old")}; new = issue(db, u, sid); s.last_seen = M.now_ms(); db.commit()
            return {"token": make_access(u, sid), "refreshToken": new}
        raise bad
    fk, cur = _fk(v), int(v.get("gen", 0))
    if not (1 <= gen <= cur and hmac.compare_digest(_secret(fk, gen), secret)): raise bad     # not a token we ever issued
    if gen == cur:
        if not usable: raise bad
        new = issue(db, u, sid); s.last_seen = M.now_ms(); db.commit()
        return {"token": make_access(u, sid), "refreshToken": new}
    if gen == cur - 1 and M.now_ms() - int(v.get("rotAt", 0)) <= GRACE_SEC * 1000 and usable:
        # two refreshes raced: the other one already rotated — hand back the same current pair
        return {"token": make_access(u, sid), "refreshToken": f"{sid}.{cur}.{_secret(fk, cur)}"}
    # a genuine but already-used token (outside the grace window): it was copied. End the session for everyone holding it.
    s.revoked_at = M.now_ms(); db.delete(r)
    from .routes_security import event
    event(db, u, "refresh_token_reuse", f"session {sid[-6:]} ended", ip)
    db.add(M.Notice(user_id=u.id, kind="system", title="We signed out a device to protect you",
                    body="A sign-in token was used twice, which can mean it was copied. That device was signed out. If this wasn't you, change your password."))
    db.commit()
    raise bad
