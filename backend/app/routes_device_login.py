"""Sign in on a new device using a device that is already signed in (owner request via vibeloop1; server side task EA).

A. Device code (works with no SMS/email provider):
   POST /me/device-code                  signed-in device → {code, expiresIn: 60}. Shown in Settings → Security; tap again for a new one.
   POST /auth/device-code {handle, code} new device → same result as /auth/login (token, or 2FA ticket when 2FA is on).
B. Approve by push:
   POST /auth/device-approve {handle}               new device → {requestId, secret, expiresIn: 120, pollAfter: 3}
   GET  /me/device-approvals                        signed-in device → pending requests (device name, masked IP, time)
   POST /me/device-approvals/{id} {approve: bool}   signed-in device approves or denies
   POST /auth/device-approve/poll {requestId, secret} new device → {status: pending|denied|expired} or the sign-in result
Rules: codes are 6 digits, single use, HMAC-hashed at rest (otp_requests, channel "device"/"push"); 5 wrong device codes in
15 min lock device-code sign-in for that account for 15 min; unknown handles get the same responses (no enumeration); every
step is audited; a code or an approval counts only while the sign-in that showed or gave it lives (target "by:<session>:<token version>", asked when
it is used): sign out everywhere, a recovery, a change of address end it, also one written while they ran. The sign-in goes through start_session, so the new-device alert (#201) fires as usual.
"""
import hmac, secrets
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_sid, current_user, audit
from .ratelimit import enforce, client_ip
from .v2common import bare_handle

router = APIRouter()
CODE_TTL_MS = 60_000
APPROVE_TTL_MS = 120_000
LOCK_WINDOW_MS = 15 * 60_000
MAX_BAD = 5
BAD = "Invalid or expired code"


def _user_by_handle(db: Session, handle: str) -> M.User | None:
    from .v2common import find_by_handle
    u = find_by_handle(db, handle.strip())
    return u if u and not u.suspended and not (u.settings or {}).get("deletedAt") else None

def _bad_recent(db: Session, uid: str) -> int:
    return db.scalar(select(func.coalesce(func.sum(M.OtpRequest.attempts), 0)).where(
        M.OtpRequest.user_id == uid, M.OtpRequest.channel == "device", M.OtpRequest.at > M.now_ms() - LOCK_WINDOW_MS - CODE_TTL_MS)) or 0

def _mark(sid: str | None, version: int) -> str: return f"by:{sid or ''}:{version}"

def _held(db: Session, *where) -> tuple[M.OtpRequest | None, M.User | None]:
    """The row this is about, locked, so that it is used once. Its person first (KEY SHARE: an erasure takes the person and then the rows; a sign-out, which takes the sessions and then
    the person, isn't in the way), then the row, then (in _lives) the session: as strip and change_confirm take them."""
    r = db.scalar(select(M.OtpRequest).where(*where).order_by(M.OtpRequest.at.desc(), M.OtpRequest.id.desc()).limit(1))
    if r is None: return None, None
    u = db.scalar(select(M.User).where(M.User.id == r.user_id).with_for_update(read=True, key_share=True).execution_options(populate_existing=True)) if r.user_id else None
    return db.scalar(select(M.OtpRequest).where(M.OtpRequest.id == r.id).with_for_update().execution_options(populate_existing=True)), u

def _lives(db: Session, r: M.OtpRequest, u: M.User) -> bool:
    """Whoever showed the code or gave the approval is still signed in there. The session's row is locked: a sign-out under way is waited for, and the person is read after that."""
    p = (r.target or "").split(":")
    if len(p) != 3 or p[0] != "by" or not p[2].isdigit(): return False      # nobody's, or from before this rule (two minutes)
    s = db.scalar(select(M.AuthSession).where(M.AuthSession.id == p[1]).with_for_update().execution_options(populate_existing=True)) if p[1] else None
    db.refresh(u)
    if u.suspended or (u.settings or {}).get("deletedAt") or int(p[2]) != (u.token_version or 0): return False
    return not p[1] or (s is not None and s.user_id == u.id and not s.revoked_at)      # a token without a session (old): the version alone

def _finish(db: Session, u: M.User, req: Request, how: str) -> dict:
    from .routes_security import sign_in_or_challenge
    from .main import user_admin_json
    audit(db, u.handle, "auth.login", how)
    return sign_in_or_challenge(db, u, req, how, {"user": user_admin_json(u)})


# ---------- A. device code ----------
@router.post("/me/device-code")
def my_device_code(req: Request, u: M.User = Depends(current_user), sid: str | None = Depends(current_sid), db: Session = Depends(get_db)):
    from .routes_identity import otp_hash
    enforce("device_code", "devcode:" + u.id)  # per user: the screen refreshes every 60 s
    now = M.now_ms()
    for old in db.scalars(select(M.OtpRequest).where(M.OtpRequest.user_id == u.id, M.OtpRequest.channel == "device", M.OtpRequest.used_at == None)):  # noqa: E711
        old.used_at = now
    code = f"{secrets.randbelow(10**6):06d}"
    r = M.OtpRequest(user_id=u.id, identifier=u.handle, ip=client_ip(req), expires_at=now + CODE_TTL_MS, channel="device", purpose="device_login", target=_mark(sid, u.token_version or 0))
    db.add(r); db.flush(); r.code_hash = otp_hash(r.id, code)
    audit(db, u.handle, "auth.device_code.shown"); db.commit()
    return {"code": code, "expiresIn": CODE_TTL_MS // 1000, "handle": u.handle}

class DeviceCodeIn(BaseModel):
    handle: str = Field(min_length=2, max_length=60); code: str = Field(pattern=r"^\d{6}$")

@router.post("/auth/device-code")
def device_code_login(b: DeviceCodeIn, req: Request, db: Session = Depends(get_db)):
    ip = client_ip(req); enforce("login", "devcode:" + bare_handle(b.handle), ip=ip)
    u = _user_by_handle(db, b.handle)
    if not u: raise HTTPException(400, BAD)
    if _bad_recent(db, u.id) >= MAX_BAD:
        audit(db, u.handle, "auth.device_code.locked"); db.commit()
        raise HTTPException(429, "Too many wrong codes — try again in 15 minutes")
    from .auth_otp import check
    r, u2 = _held(db, M.OtpRequest.user_id == u.id, M.OtpRequest.purpose == "device_login", M.OtpRequest.channel == "device", M.OtpRequest.code_hash.isnot(None))
    if u2 is None: raise HTTPException(400, BAD)
    try:
        used = check(db, u, purpose="device_login", channel="device", code=b.code, ip=ip)
        if used.id != r.id: db.rollback(); raise HTTPException(400, BAD)      # another one was shown in between: that one isn't held, and it stays unused
        if not _lives(db, used, u): raise HTTPException(400, BAD)
    except HTTPException:
        audit(db, u.handle, "auth.device_code.failed"); db.commit()
        raise HTTPException(400, BAD)
    return _finish(db, u, req, "device code")


# ---------- B. approve by push ----------
class ApproveReqIn(BaseModel): handle: str = Field(min_length=2, max_length=60)

@router.post("/auth/device-approve")
def approve_request(b: ApproveReqIn, req: Request, db: Session = Depends(get_db)):
    from .routes_identity import otp_hash
    from .routes_security import device_of
    ip = client_ip(req); enforce("otp_request", "devapprove:" + bare_handle(b.handle), ip=ip)
    secret = secrets.token_urlsafe(24); u = _user_by_handle(db, b.handle)
    _, name = device_of(req)
    r = M.OtpRequest(user_id=u.id if u else None, identifier=b.handle.strip()[:200], ip=ip, expires_at=M.now_ms() + APPROVE_TTL_MS,
                     channel="push", purpose="device_approve", target=name[:200])
    db.add(r); db.flush()
    if u:
        r.code_hash = otp_hash(r.id, secret)
        db.add(M.Notice(user_id=u.id, kind="system", title="Sign-in request", body=f"{name} wants to sign in. Approve only if this is you.", route="DeviceApprovals"))
        audit(db, u.handle, "auth.device_approve.requested", name[:80])
    db.commit()
    if u:
        try:
            from .push import queue
            queue(u.id, "security", "Is this you signing in?", f"{name} wants to sign in. Tap to approve or deny.", {"route": "DeviceApprovals", "requestId": r.id}, force=True)
        except Exception: pass
    return {"requestId": r.id, "secret": secret, "expiresIn": APPROVE_TTL_MS // 1000, "pollAfter": 3}

@router.get("/me/device-approvals")
def my_approvals(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(M.OtpRequest).where(M.OtpRequest.user_id == u.id, M.OtpRequest.channel == "push", M.OtpRequest.purpose == "device_approve",
                                                 M.OtpRequest.used_at == None, M.OtpRequest.verified == False, M.OtpRequest.expires_at > M.now_ms())  # noqa: E711,E712
                      .order_by(M.OtpRequest.at.desc()).limit(10))
    from .v2common import mask_ip
    return {"items": [{"id": r.id, "device": r.target, "ip": mask_ip(r.ip) if r.ip else "", "at": r.at, "expiresAt": r.expires_at} for r in rows]}

class DecideIn(BaseModel): approve: bool

@router.post("/me/device-approvals/{rid}")
def decide(rid: str, b: DecideIn, req: Request, u: M.User = Depends(current_user), sid: str | None = Depends(current_sid), db: Session = Depends(get_db)):
    came = u.token_version or 0      # with which this request was let in: _held reads the person again, and a sign-out everywhere may have gone by meanwhile
    r, _ = _held(db, M.OtpRequest.id == rid, M.OtpRequest.user_id == u.id)
    if not r or r.user_id != u.id or r.channel != "push" or r.used_at or r.verified or r.expires_at < M.now_ms(): raise HTTPException(404, "Request not found or expired")
    if b.approve: db.refresh(u)      # _held reads the person, then waits for the row: asked again after that wait. (The mark would be the old version in any case.)
    if b.approve and (u.token_version or 0) != came: db.rollback(); raise HTTPException(401, "Session ended — sign in again")
    if b.approve: r.verified = True
    else: r.used_at = M.now_ms()
    from .routes_security import event
    event(db, u, "device_approved" if b.approve else "device_denied", r.target or "", client_ip(req))
    audit(db, u.handle, "auth.device_approve." + ("approved" if b.approve else "denied"), (r.target or "")[:80])
    if b.approve: r.target = _mark(sid, came)      # whose word it is; the phone's name stands in the event above
    db.commit()
    return {"id": rid, "status": "approved" if b.approve else "denied"}

class PollIn(BaseModel):
    requestId: str = Field(min_length=3, max_length=40); secret: str = Field(min_length=20, max_length=64)

@router.post("/auth/device-approve/poll")
def poll(b: PollIn, req: Request, db: Session = Depends(get_db)):
    from .routes_identity import otp_hash
    enforce("otp_verify", "devpoll:" + b.requestId, ip=client_ip(req))
    r, u = _held(db, M.OtpRequest.id == b.requestId)
    if not r or r.channel != "push" or r.purpose != "device_approve": return {"status": "expired"}
    if not r.code_hash: return {"status": "pending" if r.expires_at > M.now_ms() else "expired"}  # unknown handle: looks the same, never approves
    if not hmac.compare_digest(r.code_hash, otp_hash(r.id, b.secret)): raise HTTPException(400, "Invalid request")
    if r.used_at and not r.verified: return {"status": "denied"}
    if r.used_at or r.expires_at < M.now_ms(): return {"status": "expired"}
    if not r.verified: return {"status": "pending"}
    r.used_at = M.now_ms()
    if not u or not _lives(db, r, u): db.commit(); return {"status": "expired"}
    out = _finish(db, u, req, "approved from another device")
    return {"status": "approved", **out}
