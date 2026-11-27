"""Refresh-token rotation with reuse detection (EM-20-006). Every sign-in now also returns a refreshToken bound to its
auth session. POST /auth/refresh swaps it for a new access token AND a new refresh token (rotation); the old one stops working.
If an old (already-rotated) refresh token is ever presented again, someone copied it: the whole session is revoked, the user
is alerted, and both copies stop working (reuse detection, as recommended for OAuth public clients).

Token: "<sessionId>.<generation>.<secret>" — only a SHA-256 of each secret is stored (kv ns "refresh", key = session id).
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
KEEP_OLD = 10


def _h(secret: str) -> str: return hashlib.sha256(secret.encode()).hexdigest()

def sid_of(access_token: str) -> str | None:
    from .security import decode_access
    try: return decode_access(access_token).get("sid")
    except Exception: return None

def issue(db: Session, u: M.User, sid: str | None) -> str | None:
    """New refresh token for this session (caller commits). None if the session has no id."""
    if not sid: return None
    secret = secrets.token_urlsafe(32); r = db.get(M.KV, (NS, sid)); now = M.now_ms()
    old = (r.value or {}) if r else {}
    gen = int(old.get("gen", 0)) + 1
    val = {"uid": u.id, "tv": u.token_version or 0, "gen": gen, "hash": _h(secret), "exp": now + REFRESH_DAYS * 86_400_000,
           "old": ([*old.get("old", []), {"gen": old["gen"], "hash": old["hash"]}][-KEEP_OLD:] if old.get("hash") else [])}
    if r: r.value = val
    else: db.add(M.KV(ns=NS, key=sid, value=val))
    return f"{sid}.{gen}.{secret}"


class RefreshIn(BaseModel): refreshToken: str = Field(min_length=20, max_length=200)

@router.post("/auth/refresh")
def refresh(b: RefreshIn, req: Request, db: Session = Depends(get_db)):
    from .security import make_access
    from .ratelimit import enforce, client_ip
    enforce("login", "refresh:" + b.refreshToken[:24], client_ip(req))
    bad = HTTPException(401, "Session ended — sign in again")
    try: sid, gen_s, secret = b.refreshToken.split(".", 2); gen = int(gen_s)
    except ValueError: raise bad
    r = db.get(M.KV, (NS, sid), with_for_update=True)
    if not r: raise bad
    v = dict(r.value or {}); s = db.get(M.AuthSession, sid); u = db.get(M.User, v.get("uid", ""))
    if not s or s.revoked_at or not u or s.user_id != u.id: raise bad
    if gen == v.get("gen") and hmac.compare_digest(_h(secret), v.get("hash", "")):
        if v.get("exp", 0) < M.now_ms() or (u.token_version or 0) != v.get("tv") or u.suspended: raise bad
        new = issue(db, u, sid); s.last_seen = M.now_ms(); db.commit()
        return {"token": make_access(u, sid), "refreshToken": new}
    if any(o["gen"] == gen and hmac.compare_digest(_h(secret), o["hash"]) for o in v.get("old", [])):
        # a genuine but already-used token: it was copied. End the session for everyone holding it.
        s.revoked_at = M.now_ms(); db.delete(r)
        from .routes_security import event
        event(db, u, "refresh_token_reuse", f"session {sid[-6:]} ended", client_ip(req))
        db.add(M.Notice(user_id=u.id, kind="system", title="We signed out a device to protect you",
                        body="A sign-in token was used twice, which can mean it was copied. That device was signed out. If this wasn't you, change your password."))
        db.commit()
    raise bad
