import hashlib, hmac, os, time, base64, jwt
from contextvars import ContextVar
from urllib.parse import unquote
from fastapi import Depends, HTTPException, Header
from sqlalchemy.orm import Session
from .config import JWT_SECRET, APPROVAL_SECRET, ACCESS_TTL_MIN, APPROVAL_TTL_SEC, JWT_LEEWAY_SEC
from .db import get_db
from . import models as M

ROUNDS, OLD_ROUNDS = 600_000, 310_000      # 26 Dec 2026: OWASP's number for PBKDF2-SHA256. "pbkdf2$<rounds>$salt$hash"; three parts = an older hash of 310,000 rounds
def hash_password(pw: str) -> str:
    salt = os.urandom(16); dk = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, ROUNDS)
    return f"pbkdf2${ROUNDS}$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(dk).decode()
def old_hash(h: str) -> bool: return h.startswith("pbkdf2$") and h.count("$") == 2      # made again at the next sign-in with the password
def verify_password(pw: str, h: str) -> bool:
    try:
        s, d = h.split("$")[-2:]; old = old_hash(h)
        if not old and h.split("$")[:-2] != ["pbkdf2", str(ROUNDS)]: return False
        dk = hashlib.pbkdf2_hmac("sha256", pw.encode(), base64.b64decode(s), OLD_ROUNDS if old else ROUNDS)
        if old: hashlib.pbkdf2_hmac("sha256", pw.encode(), base64.b64decode(s), ROUNDS - OLD_ROUNDS)      # the same time for both, or it would show who has an older account
        return hmac.compare_digest(dk, base64.b64decode(d))
    except Exception: return False
NO_PASSWORD = f"pbkdf2${ROUNDS}$" + base64.b64encode(bytes(16)).decode() + "$" + base64.b64encode(bytes(32)).decode()      # nothing matches it: checked where there is no password, so the answer takes as long
from .seed_password import RETIRED      # passwords that stood in the repository (hashes): nobody may choose one
def retired(pw: str) -> bool: return hashlib.sha256(pw.encode()).hexdigest() in RETIRED
RETIRED_SIGN_IN = "This password was published, so it no longer works for any account. Sign in with a code instead. No code arrives? Ask the LoopVib team for a new password; the team sets its own on the server (app.set_password)."
def password_ok(pw: str) -> str | None:
    if retired(pw): return "This password was published. Choose another one"
    if len(pw) < 8: return "Password must be at least 8 characters"
    if pw.lower() == pw or not any(c.isdigit() for c in pw): return "Use upper & lower case letters and a number"
    return None

def _time(t) -> bool: return isinstance(t, int) and not isinstance(t, bool) and 0 < t <= time.time() + JWT_LEEWAY_SEC

def make_access(user: M.User, sid: str | None = None, auth: int | None = None) -> str:
    """auth: when the person really proved who they are (seconds). A renewal copies it; nothing but a sign-in makes a new one."""
    claims = {"sub": user.id, "role": user.role, "tv": user.token_version or 0, "exp": int(time.time()) + ACCESS_TTL_MIN * 60, "iat": int(time.time())}
    if sid: claims["sid"] = sid
    if _time(auth): claims["auth"] = auth
    return jwt.encode(claims, JWT_SECRET, "HS256")

def decode_access(token: str) -> dict:
    """Verify an access JWT: HS256 only, exp/iat/sub required, small clock-skew leeway. Raises jwt.PyJWTError."""
    if len(token) > 2048: raise jwt.InvalidTokenError("token too long")
    return jwt.decode(token, JWT_SECRET, ["HS256"], leeway=JWT_LEEWAY_SEC, options={"require": ["exp", "iat", "sub"]})

def auth_of(token: str) -> int | None:
    """The proof time of a valid token. None: not there, not a number, in the future, or the token isn't ours. None is never fresh."""
    try: t = decode_access(token).get("auth")
    except jwt.PyJWTError: return None
    return t if _time(t) else None

def proved_within(authorization: str, seconds: int) -> bool:
    """The ONE place that decides whether a sign-in is recent. iat says when a token was made, and a renewal makes one."""
    t = auth_of(authorization[7:]) if authorization.startswith("Bearer ") else None
    return t is not None and time.time() - t <= seconds

def current_user(authorization: str = Header(default=""), db: Session = Depends(get_db)) -> M.User:
    return _auth(authorization, db, allow_suspended=False)

def current_user_any(authorization: str = Header(default=""), db: Session = Depends(get_db)) -> M.User:
    """Like current_user but lets a suspended account through — only for appeals, account standing, export and deletion."""
    return _auth(authorization, db, allow_suspended=True)

from .reqcache import get_user, memo as _memo

def _ses(db: Session, sid: str):
    """(user_id, revoked_at, last_seen) of an auth session; read once per request (reqcache)."""
    m = _memo(); k = ("ses", sid)
    if m is not None and k in m: return m[k]
    s = db.get(M.AuthSession, sid); v = (s.user_id, s.revoked_at, s.last_seen) if s else None
    if m is not None: m[k] = v
    return v

def _company_ok(db: Session, u: M.User, sid: str) -> bool:
    """A sign-in that a company's own system proved (enterprise_sso) opens the Ads website's pages of that company and nothing of the person's own."""
    if not sid.startswith("sesco_"): return True
    from .enterprise_sso import may
    from .v2common import METHOD, PATH
    return may(db, u, sid, METHOD.get(), PATH.get())

def signed_in(db: Session, authorization: str) -> M.User | None:
    """For routes that also answer people who aren't signed in: the person, by the same rules as _auth, or None. Writes nothing."""
    if not authorization.startswith("Bearer "): return None
    try: data = decode_access(authorization[7:])
    except jwt.PyJWTError: return None
    u = get_user(db, str(data.get("sub") or ""))
    if not u or u.suspended or data.get("tv", 0) != (u.token_version or 0) or (u.settings or {}).get("deletedAt"): return None
    if sid := data.get("sid"):
        ses = _ses(db, str(sid))
        if not ses or ses[0] != u.id or ses[1] or not _company_ok(db, u, str(sid)): return None
    from . import join_fee
    from .v2common import PATH
    if join_fee.closed(db, u, PATH.get()): return None      # a waiting account reads like somebody without one
    db.info["vl_sid"] = str(data.get("sid") or "") or None   # decoy PIN: every way of signing a request in tells which session it is
    return u

def _auth(authorization: str, db: Session, allow_suspended: bool) -> M.User:
    """Every authenticated request: valid signature + expiry, user exists, token version current (logout-all / suspension
    revoke), and the account is not suspended — checked against the DB on each request, not from token claims."""
    if not authorization.startswith("Bearer "): raise HTTPException(401, "Sign in required")
    try: data = decode_access(authorization[7:])
    except jwt.PyJWTError: raise HTTPException(401, "Session expired — sign in again")
    u = get_user(db, str(data["sub"]))
    if not u: raise HTTPException(401, "Unknown user")
    if data.get("tv", 0) != (u.token_version or 0): raise HTTPException(401, "Session ended — sign in again")
    if (u.settings or {}).get("deletedAt"): raise HTTPException(401, "Account deleted")
    if u.suspended and not allow_suspended: raise HTTPException(403, "Account suspended")
    from . import join_fee
    from .v2common import PATH
    if not u.suspended and join_fee.closed(db, u, PATH.get()): raise join_fee.shut()      # the joining fee: the one list of what stays open is there
    if u.role != "creator":
        from .review_account import NO, marked
        if marked(db, u.id): raise HTTPException(403, NO)      # a review account that was made staff by hand reads nothing as staff either
    db.info["vl_sid"] = str(data.get("sid") or "") or None   # which session asks (decoy PIN, ONE LIST 192); on the request's session, shared with the route
    if sid := data.get("sid"):
        ses = _ses(db, str(sid))
        if not ses or ses[0] != u.id or ses[1]: raise HTTPException(401, "Session ended — sign in again")
        if not _company_ok(db, u, str(sid)): raise HTTPException(403, "You signed in with your company. That opens the company's part of the Ads website only")
        now = M.now_ms()
        if now - (ses[2] or 0) > 60_000 and (row := db.get(M.AuthSession, str(sid))): row.last_seen = now; db.commit()  # throttled: one write per minute per session
    from .activity import touch; touch(db, u.id)  # analytics: at most one write per user per day per process
    return u

def current_sid(authorization: str = Header(default="")) -> str | None:
    """Session id of the calling token (already verified by current_user in the same request)."""
    try: return decode_access(authorization[7:]).get("sid") if authorization.startswith("Bearer ") else None
    except jwt.PyJWTError: return None

def require(*roles: str):
    def dep(u: M.User = Depends(current_user)) -> M.User:
        if u.role not in roles: raise HTTPException(403, f"Requires role: {', '.join(roles)}")
        return u
    return dep

def payload_hash(action: str, payload: str) -> str: return hashlib.sha256(f"{action}:{payload}".encode()).hexdigest()

def issue_approval(db: Session, user: M.User, action: str, payload: str) -> tuple[str, M.ApprovalToken]:
    """One-time approval token: signed JWT bound to actor, action, payload hash and expiry; jti recorded for single use."""
    jti = M.nid("apr"); exp = int(time.time()) + APPROVAL_TTL_SEC
    tok = M.ApprovalToken(jti=jti, actor_id=user.id, action=action, payload_hash=payload_hash(action, payload), expires_at=exp * 1000)
    db.add(tok)
    signed = jwt.encode({"jti": jti, "sub": user.id, "act": action, "ph": tok.payload_hash, "exp": exp}, APPROVAL_SECRET, "HS256")
    return signed, tok

def consume_approval(db: Session, user: M.User, signed: str, action: str, payload: str) -> M.ApprovalToken:
    try: data = jwt.decode(signed, APPROVAL_SECRET, ["HS256"], leeway=JWT_LEEWAY_SEC)
    except jwt.ExpiredSignatureError: raise HTTPException(403, "Approval token expired")
    except jwt.PyJWTError: raise HTTPException(403, "Invalid approval token")
    from .locks import took
    db.flush(); took(db, "token", str(data.get("jti"))); tok = db.get(M.ApprovalToken, data.get("jti"), with_for_update=True, populate_existing=True)   # two uses at once: the second sees the first
    if not tok: raise HTTPException(403, "Unknown approval token")
    if tok.used_at: raise HTTPException(403, "Approval token already used")
    if tok.actor_id != user.id or data["sub"] != user.id: raise HTTPException(403, "Token belongs to another user")
    if tok.action != action or tok.payload_hash != payload_hash(action, payload): raise HTTPException(403, "Token does not match this action")
    tok.used_at = M.now_ms()
    return tok

WHY: ContextVar[str] = ContextVar("vl_admin_why", default="")      # why a member of staff makes the change being answered (header X-Reason, set in middleware.py)
SOURCE: ContextVar[str] = ContextVar("vl_admin_source", default="")      # "PUT /admin/… 3f2a…" of the staff request being answered (middleware.py)
APPROVAL: ContextVar[str] = ContextVar("vl_admin_approval", default="")      # the approval request being carried out (makerchecker.py)
def why_of(raw: str) -> str:
    """X-Reason arrives percent-encoded (a header holds no Hindi or Tamil): one plain line of at most 300 characters."""
    return " ".join("".join(c if c.isprintable() else " " for c in unquote(raw)).split())[:300]
def audit(db: Session, actor: str, action: str, detail: str = "", ref: str = "", before=None, after=None):
    """The typed reason stands at the end of the line. A line that is only an id stays exact, because it is looked up by that id: there the reason is a line of its own.
    ref, before, after: only where audit_fields.py can't see them by itself."""
    from . import audit_fields as AF
    more = AF.of(db, actor, detail, ref, before, after); why = WHY.get(); why = "" if why and why in detail else why
    db.add(M.Audit(actor=actor, action=action, detail=f"{detail} · Why: {why}" if why and " " in detail else detail, more=more))
    if why and " " not in detail: db.add(M.Audit(actor=actor, action="admin.reason", detail=f"{action} {detail}: {why}".replace(" :", ":"), more=more))
