"""Sign in on a new device using a device that is already signed in (owner request via vibeloop1; server side dendo-ea).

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
step is audited; the sign-in goes through start_session, so the new-device alert (#201) fires as usual.
"""
import hmac, secrets
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit
from .ratelimit import enforce, client_ip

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

def _finish(db: Session, u: M.User, req: Request, how: str) -> dict:
    from .routes_security import sign_in_or_challenge
    from .main import user_admin_json
    audit(db, u.handle, "auth.login", how)
    return sign_in_or_challenge(db, u, req, how, {"user": user_admin_json(u)})


# ---------- A. device code ----------
@router.post("/me/device-code")
def my_device_code(req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_identity import otp_hash
    enforce("device_code", "devcode:" + u.id)  # per user: the screen refreshes every 60 s
    now = M.now_ms()
    for old in db.scalars(select(M.OtpRequest).where(M.OtpRequest.user_id == u.id, M.OtpRequest.channel == "device", M.OtpRequest.used_at == None)):  # noqa: E711
        old.used_at = now
    code = f"{secrets.randbelow(10**6):06d}"
    r = M.OtpRequest(user_id=u.id, identifier=u.handle, ip=client_ip(req), expires_at=now + CODE_TTL_MS, channel="device", purpose="device_login")
    db.add(r); db.flush(); r.code_hash = otp_hash(r.id, code)
    audit(db, u.handle, "auth.device_code.shown"); db.commit()
    return {"code": code, "expiresIn": CODE_TTL_MS // 1000, "handle": u.handle}

class DeviceCodeIn(BaseModel):
    handle: str = Field(min_length=2, max_length=60); code: str = Field(pattern=r"^\d{6}$")

@router.post("/auth/device-code")
def device_code_login(b: DeviceCodeIn, req: Request, db: Session = Depends(get_db)):
    ip = client_ip(req); enforce("login", "devcode:" + b.handle.strip().lower(), ip)
    u = _user_by_handle(db, b.handle)
    if not u: raise HTTPException(400, BAD)
    if _bad_recent(db, u.id) >= MAX_BAD:
        audit(db, u.handle, "auth.device_code.locked"); db.commit()
        raise HTTPException(429, "Too many wrong codes — try again in 15 minutes")
    from .auth_otp import check
    try: check(db, u, purpose="device_login", channel="device", code=b.code, ip=ip)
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
    ip = client_ip(req); enforce("otp_request", "devapprove:" + b.handle.strip().lower(), ip)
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
def decide(rid: str, b: DecideIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(M.OtpRequest, rid, with_for_update=True)
    if not r or r.user_id != u.id or r.channel != "push" or r.used_at or r.verified or r.expires_at < M.now_ms(): raise HTTPException(404, "Request not found or expired")
    if b.approve: r.verified = True
    else: r.used_at = M.now_ms()
    from .routes_security import event
    event(db, u, "device_approved" if b.approve else "device_denied", r.target or "", client_ip(req))
    audit(db, u.handle, "auth.device_approve." + ("approved" if b.approve else "denied"), (r.target or "")[:80]); db.commit()
    return {"id": rid, "status": "approved" if b.approve else "denied"}

class PollIn(BaseModel):
    requestId: str = Field(min_length=3, max_length=40); secret: str = Field(min_length=20, max_length=64)

@router.post("/auth/device-approve/poll")
def poll(b: PollIn, req: Request, db: Session = Depends(get_db)):
    from .routes_identity import otp_hash
    enforce("otp_verify", "devpoll:" + b.requestId, client_ip(req))
    r = db.get(M.OtpRequest, b.requestId, with_for_update=True)
    if not r or r.channel != "push" or r.purpose != "device_approve": return {"status": "expired"}
    if not r.code_hash: return {"status": "pending" if r.expires_at > M.now_ms() else "expired"}  # unknown handle: looks the same, never approves
    if not hmac.compare_digest(r.code_hash, otp_hash(r.id, b.secret)): raise HTTPException(400, "Invalid request")
    if r.used_at and not r.verified: return {"status": "denied"}
    if r.used_at or r.expires_at < M.now_ms(): return {"status": "expired"}
    if not r.verified: return {"status": "pending"}
    r.used_at = M.now_ms()
    u = db.get(M.User, r.user_id)
    if not u or u.suspended: db.commit(); return {"status": "expired"}
    out = _finish(db, u, req, "approved from another device")
    return {"status": "approved", **out}
