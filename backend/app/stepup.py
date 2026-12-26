"""Step-up re-authentication + scoped single-use six-digit codes (HGV2-05, vlq #155; owner decision 14: passkeys later).

STEP-UP: confirm it's you right before a sensitive action, even while signed in.
  POST /me/step-up {scope, password? | totp? | code?}  → {stepUpToken, expiresIn: 300}
     code = a 6-digit email/SMS code from POST /me/step-up/code {scope, channel: email|sms} (auth_otp, purpose "step_up")
  Protected routes declare Depends(require_step_up("<scope>")) and read the X-Step-Up header. A sign-in from the last 5
  minutes also counts. Refusal = 401 {"detail": {"code": "step_up_required", "scope": ..., "methods": [...]}}.
  Scopes: payment, export, owner_transfer, admin_change, payout_details. Enforcement is switched by
  security.stepUp (Admin → User app); off until the app and admin show the prompt.
SCOPED CODES: a six-digit code that admits one person to one thing.
  POST /codes {scope: group_admission|sensitive_content, targetId, ttlMin (5–10080), uses (1–100)} → {code, expiresAt}
  POST /codes/redeem {scope, targetId, code} → {ok, grant: {...}}       (5 wrong tries per target per 15 min → 429)
  DELETE /codes/{codeId}  revoke · GET /codes?scope=&targetId=  list (issuer only; codes are hashed, never shown again)
  Who may issue / what a redemption grants is registered per scope by the owning module (register_scope); until a module
  registers a scope, only the target's owner — checked by that module — can issue, so unregistered scopes refuse (409).
"""
import hashlib, hmac, secrets, time
from typing import Callable
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from starlette.requests import HTTPConnection
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .kvutil import kv_by
from .security import current_user, current_user_any, audit, decode_access, proved_within, verify_password
from .ratelimit import enforce, client_ip
from .route_path import route_path

router = APIRouter()
STEP_SCOPES = ("payment", "export", "owner_transfer", "admin_change", "payout_details", "trust_docs", "passkey", "two_factor", "phone_change")
STEP_TTL, FRESH_SIGNIN = 300, 300
STAFF_TTL = 1800      # a staff "payment" proof: 30 minutes for ordinary settings (perms.ROUTINE), its first 5 for everything else
CODE_NS = "scoped_code"


def _key() -> bytes:
    from .hmac_keys import subkey
    return subkey("stepup")

def _legacy_key() -> bytes:
    from .hmac_keys import legacy_secret
    return hashlib.sha256(b"step-up:" + legacy_secret()).digest()

def _token(uid: str, tv: int, scope: str, exp: int) -> str:
    body = f"{uid}.{tv}.{scope}.{exp}"
    return body + "." + hmac.new(_key(), body.encode(), hashlib.sha256).hexdigest()[:40]

def _token_ok(tok: str, u: M.User, scope: str, routine: bool = False) -> bool:
    """A staff proof for "payment" lives longer, but only for ordinary settings (routine); anywhere else it must be from the last five minutes."""
    from .perms import STAFF_ROLES
    left = STAFF_TTL - STEP_TTL if scope == "payment" and not routine and u.role in (*STAFF_ROLES, "owner") else 0
    try: uid, tv, sc, exp, sig = tok.split(".")
    except ValueError: return False
    body = f"{uid}.{tv}.{sc}.{exp}"
    from .hmac_keys import legacy_ok
    good = hmac.compare_digest(sig, hmac.new(_key(), body.encode(), hashlib.sha256).hexdigest()[:40]) or (
        legacy_ok() and hmac.compare_digest(sig, hmac.new(_legacy_key(), body.encode(), hashlib.sha256).hexdigest()[:40]))
    return (good and uid == u.id
            and int(tv) == (u.token_version or 0) and sc == scope and int(exp) >= time.time() + left)

def _on(db: Session) -> bool:
    from .user_app import setting
    return bool(setting(db, "security.stepUp"))

def fresh(authorization: str) -> bool:
    """Did the person sign in within the last five minutes? A renewed token doesn't count as a sign-in."""
    return proved_within(authorization, FRESH_SIGNIN)

def mail_proved(db: Session, u: M.User) -> bool:
    """A code goes to, and counts from, an address that is the person's: otherwise it is mail to a stranger and shows nothing about who is signed in."""
    from .signup_proof import says_proved
    return bool(u.email) and says_proved(db, u)

def methods(db: Session, u: M.User) -> list[str]:
    m = []
    if u.password_hash and not u.password_hash.startswith("!"): m.append("password")
    if u.totp_secret: m.append("totp")
    if mail_proved(db, u): m.append("email_code")
    if getattr(u, "phone_verified", False): m.append("sms_code")
    return m


def require_step_up(scope: str, always: bool = False) -> Callable:
    """Dependency for a sensitive route. Passes when step-up is off (not with always), the sign-in is < 5 min old, or X-Step-Up is valid."""
    assert scope in STEP_SCOPES
    def dep(authorization: str = Header(default=""), x_step_up: str = Header(default=""), u: M.User = Depends(current_user_any), db: Session = Depends(get_db)) -> M.User:
        if not always and not _on(db): return u
        if fresh(authorization): return u
        if x_step_up and _token_ok(x_step_up, u, scope): return u
        ways = methods(db, u)
        raise HTTPException(401, {"code": "step_up_required", "scope": scope, "methods": ways, "message": "Confirm it's you to continue" if ways else "Sign out and sign in again, then try once more"})
    return dep


def _suspended_only_export(u: M.User, scope: str):
    """A suspended person keeps their right to their own data: they may confirm for that, and for nothing else."""
    if u.suspended and scope != "export": raise HTTPException(403, "Account suspended")

class StepCodeIn(BaseModel):
    scope: str = Field(pattern="^(" + "|".join(STEP_SCOPES) + ")$"); channel: str = Field(default="email", pattern="^(email|sms)$")

@router.post("/me/step-up/code")
def step_code(b: StepCodeIn, req: Request, u: M.User = Depends(current_user_any), db: Session = Depends(get_db)):
    _suspended_only_export(u, b.scope)
    from .auth_otp import issue
    if b.channel == "sms" and not getattr(u, "phone_verified", False): raise HTTPException(400, "Add and verify a mobile number first")
    if b.channel == "email" and not mail_proved(db, u): raise HTTPException(400, "Your email isn't confirmed. Use a code by SMS, or sign in again")
    target = u.phone if b.channel == "sms" else u.email
    return issue(db, u, channel=b.channel, purpose="step_up", target=target, identifier=u.handle, ip=client_ip(req))

class StepIn(BaseModel):
    scope: str = Field(pattern="^(" + "|".join(STEP_SCOPES) + ")$")
    password: str | None = Field(default=None, max_length=200); totp: str | None = Field(default=None, pattern=r"^\d{6}$")
    code: str | None = Field(default=None, pattern=r"^\d{6}$"); channel: str = Field(default="email", pattern="^(email|sms)$")

@router.post("/me/step-up")
def step_up(b: StepIn, req: Request, u: M.User = Depends(current_user_any), db: Session = Depends(get_db)):
    _suspended_only_export(u, b.scope)
    enforce("mfa_verify", "stepup:" + u.id, ip=client_ip(req))
    ok, how = False, ""
    from .security import retired
    if b.password and retired(b.password): raise HTTPException(403, "This password was published, so it confirms nothing. Use a code instead, and choose a new password.")
    if b.password and u.password_hash: ok, how = verify_password(b.password, u.password_hash), "password"
    elif b.totp and u.totp_secret:
        from .routes_security import use_totp
        ok, how = use_totp(db, u, b.totp), "totp"
    elif b.code and (b.channel == "sms" or mail_proved(db, u)):
        from .auth_otp import check
        db.scalar(select(M.User.id).where(M.User.id == u.id).with_for_update(key_share=True))      # the person first, then the code
        try: check(db, u, purpose="step_up", channel=b.channel, code=b.code, ip=client_ip(req)); ok, how = True, b.channel + "_code"
        except HTTPException as e:
            if e.status_code == 429: raise
    from .routes_security import event
    event(db, u, "step_up" if ok else "step_up_failed", f"{b.scope} · {how or 'none'}", client_ip(req))
    audit(db, u.handle, "auth.step_up" + ("" if ok else "_failed"), b.scope); db.commit()
    if not ok:
        from .routes_security import ONCE
        from fastapi.responses import JSONResponse   # the words stay a plain "detail" (app 206 shows them); the code beside it tells it from an expired token
        return JSONResponse({"detail": "That didn't match — try again" + (f". {ONCE}" if b.totp and not b.password else ""), "code": "step_up_wrong"}, status_code=401)
    from .perms import STAFF_ROLES
    ttl = STAFF_TTL if b.scope == "payment" and u.role in (*STAFF_ROLES, "owner") else STEP_TTL; exp = int(time.time()) + ttl
    return {"stepUpToken": _token(u.id, u.token_version or 0, b.scope, exp), "scope": b.scope, "expiresIn": ttl}


# ---------------- scoped single-use codes ----------------
# scope → (can_issue(db, user, target_id) -> bool, on_redeem(db, user, target_id) -> dict grant)
_SCOPES: dict[str, tuple[Callable, Callable]] = {}

def register_scope(scope: str, can_issue: Callable, on_redeem: Callable):
    """Owning modules call this at import (e.g. groups registers "group_admission")."""
    _SCOPES[scope] = (can_issue, on_redeem)

def _h(scope: str, target: str, code: str) -> str:
    return hmac.new(_key(), f"code:{scope}:{target}:{code}".encode(), hashlib.sha256).hexdigest()

class CodeIn(BaseModel):
    scope: str = Field(pattern="^(group_admission|sensitive_content)$"); targetId: str = Field(min_length=1, max_length=80)
    ttlMin: int = Field(default=1440, ge=5, le=10080); uses: int = Field(default=1, ge=1, le=100)

@router.post("/codes")
def create_code(b: CodeIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    reg = _SCOPES.get(b.scope)
    if not reg: raise HTTPException(409, f"{b.scope} codes aren't available yet")
    if not reg[0](db, u, b.targetId): raise HTTPException(403, "You can't issue codes for this")
    live = [r for r in db.scalars(select(M.KV).where(*kv_by(CODE_NS, "issuer", u.id))) if (r.value or {}).get("exp", 0) > M.now_ms()]
    if len(live) >= 200: raise HTTPException(429, "Too many live codes — revoke some first")
    for _ in range(20):   # the row key IS the code's HMAC, so a redemption is one indexed lookup (no scan, no table lock)
        code = f"{secrets.randbelow(10**6):06d}"; cid = _h(b.scope, b.targetId, code)[:64]
        if not db.get(M.KV, (CODE_NS, cid)): break
    else: raise HTTPException(409, "Too many live codes for this target — revoke some first")
    exp = M.now_ms() + b.ttlMin * 60_000
    db.add(M.KV(ns=CODE_NS, key=cid, value={"scope": b.scope, "target": b.targetId, "issuer": u.id,
                                            "exp": exp, "uses": b.uses, "used": 0, "redeemedBy": [], "at": M.now_ms()}))
    audit(db, u.handle, "code.create", f"{b.scope} {b.targetId} uses={b.uses} ttl={b.ttlMin}m"); db.commit()
    return {"id": cid, "code": code, "scope": b.scope, "targetId": b.targetId, "expiresAt": exp, "uses": b.uses}

@router.get("/codes")
def list_codes(scope: str, targetId: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    rows = [r for r in db.scalars(select(M.KV).where(*kv_by(CODE_NS, "issuer", u.id))) if r.value.get("scope") == scope and r.value.get("target") == targetId]
    return {"items": [{"id": r.key, "expiresAt": r.value["exp"], "uses": r.value["uses"], "used": r.value["used"], "revoked": r.value.get("revoked", False)} for r in rows]}

@router.delete("/codes/{cid}")
def revoke_code(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(M.KV, (CODE_NS, cid))
    if not r or (r.value or {}).get("issuer") != u.id: raise HTTPException(404, "Code not found")
    r.value = {**r.value, "revoked": True}; audit(db, u.handle, "code.revoke", cid); db.commit()
    return {"id": cid, "revoked": True}

class RedeemIn(BaseModel):
    scope: str = Field(pattern="^(group_admission|sensitive_content)$"); targetId: str = Field(min_length=1, max_length=80)
    code: str = Field(pattern=r"^\d{6}$")

@router.post("/codes/redeem")
def redeem(b: RedeemIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    reg = _SCOPES.get(b.scope)
    if not reg: raise HTTPException(409, f"{b.scope} codes aren't available yet")
    lock = f"codefail:{b.scope}:{b.targetId}"
    fails = db.get(M.KV, ("code_fail", lock[:80]))
    recent = [t for t in ((fails.value or {}).get("at", []) if fails else []) if t > M.now_ms() - 15 * 60_000]
    if len(recent) >= 5: raise HTTPException(429, "Too many wrong codes — try again in 15 minutes")
    r = db.get(M.KV, (CODE_NS, _h(b.scope, b.targetId, b.code)[:64]), with_for_update=True)   # row lock: two redeemers can't both take the last use
    v = (r.value or {}) if r else {}
    if not r or v.get("revoked") or v.get("exp", 0) < M.now_ms() or v.get("used", 0) >= v.get("uses", 1) or u.id in v.get("redeemedBy", []):
        val = {"at": [*recent, M.now_ms()]}
        if fails: fails.value = val
        else: db.add(M.KV(ns="code_fail", key=lock[:80], value=val))
        audit(db, u.handle, "code.redeem_failed", f"{b.scope} {b.targetId}"); db.commit()
        raise HTTPException(400, "That code isn't valid")
    grant = reg[1](db, u, b.targetId)
    r.value = {**v, "used": v.get("used", 0) + 1, "redeemedBy": [*v.get("redeemedBy", []), u.id]}
    audit(db, u.handle, "code.redeem", f"{b.scope} {b.targetId} {r.key}"); db.commit()
    return {"ok": True, "scope": b.scope, "targetId": b.targetId, "grant": grant}


def admin_delete_guard(request: HTTPConnection, authorization: str = Header(default=""), x_step_up: str = Header(default=""), db: Session = Depends(get_db)):
    """EM-02-032: every permanent delete in the admin API needs a fresh confirmation (scope admin_change), app-wide.
    Same rules and 401 shape as require_step_up, so the admin's step-up sheet (#283) handles it with no page changes.
    No-op for other requests, and while security.stepUp is off."""
    # HTTPConnection, not Request: as an app-wide dependency this also runs for WebSocket routes, which have no method
    if request.scope.get("type") != "http" or request.scope.get("method") != "DELETE" or not route_path(request.scope).startswith("/admin/") or not _on(db): return
    from .security import decode_access
    try: claims = decode_access(authorization.split(" ", 1)[1])
    except Exception: return  # unauthenticated: the route's own auth answers 401/403
    if fresh(authorization): return
    u = db.get(M.User, claims.get("sub"))
    if u and x_step_up and _token_ok(x_step_up, u, "admin_change"): return
    raise HTTPException(401, {"code": "step_up_required", "scope": "admin_change", "methods": methods(db, u) if u else ["password"],
                              "message": "Confirm it's you before deleting"})
