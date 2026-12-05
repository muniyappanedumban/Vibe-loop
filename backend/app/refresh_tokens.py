"""Refresh-token rotation with reuse detection (EM-20-006). Every sign-in now also returns a refreshToken bound to its
auth session. POST /auth/refresh swaps it for a new access token AND a new refresh token (rotation); the old one stops working.
If an old (already-rotated) refresh token is ever presented again, someone copied it: the whole session is revoked, the user
is alerted, and both copies stop working (reuse detection, as recommended for OAuth public clients).

Token: "<sessionId>.<generation>.<secret>". Each session has a random family key (stored encrypted, kv ns "refresh", key = session
id); the secret for generation n is HMAC(familyKey, n). So the server can recognise ANY earlier generation for the session's
whole life (reuse detection never runs out of history), and can re-issue the same pair without storing tokens.
Grace window: two refreshes racing (e.g. two app tabs, a retry after a dropped response) present the same token; within
GRACE_SEC of a rotation the just-replaced generation gets the SAME current pair back instead of tripping reuse detection. The same later on, as long as
nobody has used the new pair: a phone that lost its connection before the answer came is not a thief.
Rate limit: its own, per session and (high) per IP. Sessions created before this change carry a single stored hash and move to
the family-key scheme on their next refresh.
Lifetime: REFRESH_DAYS sliding (each rotation extends it); signing out, "sign out everywhere", a password/email change
(token_version bump) or a revoked session end it. Once the apps refresh automatically, ACCESS_TTL_MIN can be shortened.
"""
import hashlib, hmac, logging, secrets
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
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

def issue(db: Session, u: M.User, sid: str | None, auth: int | None = None) -> str | None:
    """Rotate to the next generation for this session (caller commits). None if the session has no id.
    auth: a sign-in's proof time, taken only for a new session; a renewal keeps the stored one, and a session without one never gets one."""
    if not sid: return None
    from .crypto_store import encrypt
    r = db.get(M.KV, (NS, sid)); now = M.now_ms(); old = dict((r.value or {}) if r else {})
    fk = old.get("fk") or encrypt(secrets.token_urlsafe(32))
    gen = int(old.get("gen", 0)) + 1
    val = {"uid": u.id, "tv": u.token_version or 0, "gen": gen, "fk": fk, "exp": now + REFRESH_DAYS * 86_400_000, "rotAt": now}
    if (t := old.get("auth") if r else auth): val["auth"] = t
    if r:
        r.value = val
        # A minute back, so the first request with the new pair is written down at once (security._auth writes once a minute): last_seen < rotAt = nobody has used it yet.
        if ses := db.get(M.AuthSession, sid): ses.last_seen = now - 60_001
    else: db.add(M.KV(ns=NS, key=sid, value=val))
    return f"{sid}.{gen}.{_secret(_fk(val), gen)}"


END = "vibeloop/session-end/1|"   # can never equal "rt:<n>"
def _end_secret(fk: bytes, uid: str, sid: str) -> str: return hmac.new(fk, f"{END}{uid}|{sid}".encode(), hashlib.sha256).hexdigest()

def end_code(db: Session, sid: str | None) -> str | None:
    """A code that can END this one sign-in and nothing else (POST /auth/session/end): the phone keeps it for a sign-out the server didn't hear. It is the same for the life of
    the session, opens nothing, and is given only in the answer to a proven sign-in or renewal. None: a session from before the family key gets it with its next renewal."""
    r = db.get(M.KV, (NS, sid)) if sid else None; v = r.value if r and isinstance(r.value, dict) else {}
    if not v.get("fk") or not v.get("uid"): return None
    try: return f"{sid}.{_end_secret(_fk(v), v['uid'], sid)}"
    except Exception: return None   # its key can't be read any more: the sign-in itself goes on

class EndIn(BaseModel): endCode: str = Field(min_length=20, max_length=200)
_DECOY = secrets.token_bytes(32)

@router.post("/auth/session/end")
def end_by_code(b: EndIn, req: Request, db: Session = Depends(get_db)):
    """A sign-out told later. The answer is the same whatever the code was: nobody learns from it whether a code, a session or a person exists. It ends exactly the session the code
    proves and its push messages; it never renews, and token version, expiry, suspension and a planned deletion aren't asked: ending is always allowed."""
    from .ratelimit import enforce, client_ip
    sid, _, secret = b.endCode.partition("."); sid = sid[:40]
    enforce("session_end", ip=client_ip(req)); enforce("session_end_one", hashlib.sha256(sid.encode()).hexdigest())
    k = db.get(M.KV, (NS, sid)); who = str((k.value or {}).get("uid") or "") if k and isinstance(k.value, dict) else ""
    db.execute(select(M.User.id).where(M.User.id == who).with_for_update(read=True, key_share=True))   # the person first, as an erasure takes them; then their sign-in
    r = db.get(M.KV, (NS, sid), with_for_update=True, populate_existing=True); v = r.value if r and isinstance(r.value, dict) else {}
    try: fk = _fk(v) if v.get("fk") else _DECOY
    except Exception: fk = _DECOY
    right = hmac.compare_digest(_end_secret(fk, str(v.get("uid") or ""), sid).encode(), secret.encode()) and fk is not _DECOY
    s = db.get(M.AuthSession, sid, populate_existing=True) if right else None; u = db.get(M.User, v.get("uid", ""), populate_existing=True) if right else None
    if s and u and s.user_id == u.id and not (u.settings or {}).get("deletedAt"):
        from .session_end import end
        if not s.revoked_at and end(db, u.id, [s.id], by=s.id):   # ended now (not before): its push tokens go, no last line to the phone that asked
            from .perms import STAFF_ROLES
            from .routes_security import event
            from .security import audit
            event(db, u, "sign_out", f"{s.device_name} · told later", client_ip(req))
            if u.role in STAFF_ROLES: audit(db, u.handle, "auth.sign_out_later", sid[-6:])
        db.delete(r)
    db.commit(); return {"ok": True}


class RefreshIn(BaseModel): refreshToken: str = Field(min_length=20, max_length=200)

ENDED = "Session ended — sign in again"

@router.post("/auth/refresh")
def refresh(b: RefreshIn, req: Request, db: Session = Depends(get_db)):
    """The app signs an account out on this answer's code only, so a 401 page from something in front of the server can't (older apps read the status)."""
    try: return _refresh(b, req, db)
    except HTTPException as e:
        if e.status_code != 401 or e.detail != ENDED: raise
        return JSONResponse({"detail": ENDED, "code": "session_ended"}, status_code=401)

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
    enforce("refresh", sid, ip=ip)      # not the limit of signing in: ten phones behind one address used it up for everybody there
    def refused():
        """The same refusal for every reason. Only who proves to hold the CURRENT code of this very sign-in hears more: that the account is set to be deleted, and until when that can
        be cancelled (the phone keeps the unsent messages until then). "Deleted" is never said: nothing is left that could prove it."""
        st = (u.settings or {}) if u else {}
        try: holds = bool(v.get("fk")) and gen == int(v.get("gen", 0)) and hmac.compare_digest(_secret(_fk(v), gen).encode(), secret.encode())
        except Exception: holds = False   # its key can't be read: nothing is proved
        if not (holds and s and u and s.user_id == u.id and isinstance(st.get("deleteAt"), int) and not st.get("deletedAt")): raise bad
        db.rollback(); return JSONResponse({"detail": bad.detail, "code": "session_ended", "account": "deleting", "deleteAt": st["deleteAt"]}, status_code=401)
    if not s or s.revoked_at or not u or s.user_id != u.id: return refused()
    usable = v.get("exp", 0) >= M.now_ms() and (u.token_version or 0) == v.get("tv") and not u.suspended
    if "fk" not in v:                                                   # legacy single-hash token → move to the family-key scheme
        if gen == v.get("gen") and hmac.compare_digest(_h(secret).encode(), str(v.get("hash") or "").encode()) and usable:
            r.value = {k: x for k, x in v.items() if k not in ("hash", "old")}; new = issue(db, u, sid); db.commit()
            return {"token": make_access(u, sid, v.get("auth")), "refreshToken": new, "endCode": end_code(db, sid)}
        raise bad
    try: fk, cur = _fk(v), int(v.get("gen", 0))
    except Exception: raise bad   # its key can't be read (any more): nothing is proved
    if not (1 <= gen <= cur and hmac.compare_digest(_secret(fk, gen).encode(), secret.encode())): raise bad     # not a token we ever issued
    if gen == cur:
        if not usable: return refused()
        new = issue(db, u, sid); db.commit()
        return {"token": make_access(u, sid, v.get("auth")), "refreshToken": new, "endCode": end_code(db, sid)}
    rot = int(v.get("rotAt", 0))
    if gen == cur - 1 and usable and (M.now_ms() - rot <= GRACE_SEC * 1000 or (s.last_seen or 0) < rot):
        # two refreshes raced, or the answer never arrived (nobody has used the new pair, however long ago that was): hand back the same current pair
        return {"token": make_access(u, sid, v.get("auth")), "refreshToken": f"{sid}.{cur}.{_secret(fk, cur)}", "endCode": end_code(db, sid)}
    # a genuine but already-used token (outside the grace window): it was copied. End the session for everyone holding it.
    from .session_end import end
    end(db, u.id, [s.id], words="refresh_token_reuse"); db.delete(r); uid = u.id
    db.commit()   # the session is over. What points at the person comes after, with none of their rows held: an erasure holds the person first and then wants this row
    try:
        from .routes_security import event
        u = db.get(M.User, uid, populate_existing=True)
        if not u or (u.settings or {}).get("deletedAt"): raise bad
        event(db, u, "refresh_token_reuse", f"session {sid[-6:]} ended", ip)
        db.add(M.Notice(user_id=u.id, kind="system", title="We signed out a device to protect you",
                    body="A sign-in token was used twice, which can mean it was copied. That device was signed out. If this wasn't you, change your password."))
        db.commit()
    except HTTPException: raise
    except Exception: db.rollback(); logging.getLogger("vibeloop").exception("a copied sign-in was ended, the person could not be told")
    raise bad
