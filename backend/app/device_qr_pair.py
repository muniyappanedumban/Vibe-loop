"""Owner 12 Dec (e), asked by vibeloop1: sign a computer's web app in by scanning a QR with your phone. features.qrPair (OFF):
every route answers 404 while it is off. It is routes_device_login's "approve by push" without typing a handle:

  POST /auth/qr-pair                      the web app (signed out) → {requestId, secret, qr, expiresIn: 120, pollAfter: 2}
  POST /me/qr-pair/{rid}/look {n}         the phone, after scanning → which device, which city (when known), masked IP, when
  POST /me/qr-pair/{rid} {n, approve}     the phone approves or denies
  POST /auth/qr-pair/poll {requestId, secret}  the web app → pending | denied | expired, or the sign-in result

Rules: the QR holds only the request id and a nonce, never the poll secret, so a photo of the screen can't finish the
sign-in. The secret stays in the web tab that asked (bound to it). A request is valid 2 minutes, approved at most once and
used at most once (otp_requests, channel "qr", the nonce and secret HMAC-hashed at rest). Rate limits on asking, looking
and polling. Every step is audited. An approval counts only while the phone's sign-in lives (same _mark/_lives rule as
device login: sign out everywhere ends it). The sign-in goes through sign_in_or_challenge, so 2FA and the new-device
alert apply as usual."""
import hmac, secrets
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .ratelimit import enforce, client_ip
from .routes_device_login import _finish, _held, _lives, _mark
from .security import current_sid, current_user, audit

BASE["features"].setdefault("qrPair", False); META["qrPair"] = ("both", "vibeloop9", "security", [])
# Owner 15 Dec: after the scan the phone shows a random 6-digit code that the computer must type (qrPairCode, OFF).
BASE["features"].setdefault("qrPairCode", False); META["qrPairCode"] = ("both", "vibeloop2", "security", [])
# Owner 15 Dec: LoopVib on a wide browser looks like a desktop chat app (rail + list beside the open chat). App-only look, OFF.
BASE["features"].setdefault("webDesk", False); META["webDesk"] = ("both", "vibeloop2", "normal", [])
CODE_TRIES = 5
router = APIRouter()
TTL_MS = 120_000
GONE = "Request not found or expired"


def _on(db: Session, u: M.User | None = None):
    from .realtime import feature
    if not feature(db, u, "qrPair"): raise HTTPException(404, "Not available")


def _nonce_ok(r: M.OtpRequest, n: str) -> bool:
    from .routes_identity import otp_hash
    want = (r.identifier or "")[3:] if (r.identifier or "").startswith("qr:") else ""
    return bool(want) and hmac.compare_digest(want, otp_hash(r.id + ":n", n))


def _city(req: Request) -> str:
    """Only a city our own edge proxy adds (Cloudflare's cf-ipcity); a header the browser sets is never trusted."""
    return (req.headers.get("cf-ipcity") or "").strip()[:60]


@router.post("/auth/qr-pair")
def ask(req: Request, db: Session = Depends(get_db)):
    from .routes_identity import otp_hash
    from .routes_security import device_of
    _on(db)
    ip = client_ip(req); enforce("otp_request", "qrpair:" + ip, ip=ip)
    _, name = device_of(req); secret = secrets.token_urlsafe(24); nonce = secrets.token_urlsafe(12)
    r = M.OtpRequest(user_id=None, identifier="", ip=ip, expires_at=M.now_ms() + TTL_MS, channel="qr", purpose="qr_pair",
                     target=(name[:140] + ("|" + _city(req) if _city(req) else ""))[:200])
    db.add(r); db.flush()
    r.code_hash = otp_hash(r.id, secret); r.identifier = "qr:" + otp_hash(r.id + ":n", nonce)
    audit(db, "-", "auth.qr_pair.requested", name[:80]); db.commit()
    return {"requestId": r.id, "secret": secret, "qr": f"vibeloop://pair/{r.id}.{nonce}", "expiresIn": TTL_MS // 1000, "pollAfter": 2}


def _pending(db: Session, rid: str, n: str) -> M.OtpRequest:
    r, _ = _held(db, M.OtpRequest.id == rid)
    if (not r or r.channel != "qr" or r.purpose != "qr_pair" or r.user_id or r.used_at or r.verified or r.expires_at < M.now_ms()
            or not _nonce_ok(r, n)):
        raise HTTPException(404, GONE)
    return r


class LookIn(BaseModel):
    n: str = Field(min_length=8, max_length=40)


@router.post("/me/qr-pair/{rid}/look")
def look(rid: str, b: LookIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A POST so the nonce rides in the body, never in a URL that access logs keep."""
    _on(db, u); enforce("device_code", "qrlook:" + u.id)
    r = _pending(db, rid, b.n); db.rollback()
    from .v2common import mask_ip
    name, _, city = (r.target or "").partition("|")
    return {"id": r.id, "device": name, "city": city or None, "ip": mask_ip(r.ip) if r.ip else "", "at": r.at, "expiresAt": r.expires_at}


class DecideIn(BaseModel):
    n: str = Field(min_length=8, max_length=40); approve: bool


@router.post("/me/qr-pair/{rid}")
def decide(rid: str, b: DecideIn, req: Request, u: M.User = Depends(current_user), sid: str | None = Depends(current_sid), db: Session = Depends(get_db)):
    _on(db, u); enforce("device_code", "qrok:" + u.id)
    came = u.token_version or 0
    r = _pending(db, rid, b.n)
    db.refresh(u)
    if b.approve and (u.token_version or 0) != came: db.rollback(); raise HTTPException(401, "Session ended — sign in again")
    name = (r.target or "").partition("|")[0]
    from .routes_security import event
    event(db, u, "device_approved" if b.approve else "device_denied", name, client_ip(req))
    audit(db, u.handle, "auth.qr_pair." + ("approved" if b.approve else "denied"), name[:80])
    code = None
    if b.approve:
        r.user_id = u.id; r.verified = True; r.target = _mark(sid, came)
        from .realtime import feature
        if feature(db, u, "qrPairCode"):
            from .routes_identity import otp_hash
            code = f"{secrets.randbelow(1_000_000):06d}"
            r.identifier = "qc:" + otp_hash(r.id + ":c", code); r.attempts = 0; r.expires_at = M.now_ms() + TTL_MS
    else: r.used_at = M.now_ms()
    db.commit()
    out = {"id": rid, "status": "approved" if b.approve else "denied"}
    if code: out["code"] = code
    return out


class PollIn(BaseModel):
    requestId: str = Field(min_length=3, max_length=40); secret: str = Field(min_length=20, max_length=64)


@router.post("/auth/qr-pair/poll")
def poll(b: PollIn, req: Request, db: Session = Depends(get_db)):
    from .routes_identity import otp_hash
    _on(db)
    enforce("otp_verify", "qrpoll:" + b.requestId, ip=client_ip(req))
    r, u = _held(db, M.OtpRequest.id == b.requestId)
    if not r or r.channel != "qr" or r.purpose != "qr_pair" or not r.code_hash: return {"status": "expired"}
    if not hmac.compare_digest(r.code_hash, otp_hash(r.id, b.secret)): raise HTTPException(400, "Invalid request")
    if r.used_at and not r.verified: return {"status": "denied"}
    if r.used_at or r.expires_at < M.now_ms(): return {"status": "expired"}
    if not r.verified or not u: return {"status": "pending"}
    if (r.identifier or "").startswith("qc:"): return {"status": "code", "tries": CODE_TRIES - (r.attempts or 0)}
    r.used_at = M.now_ms()
    if not _lives(db, r, u): db.commit(); return {"status": "expired"}
    out = _finish(db, u, req, "QR from another device")
    return {"status": "approved", **out}


class CodeIn(PollIn):
    code: str = Field(pattern=r"^[0-9]{6}$")


@router.post("/auth/qr-pair/code")
def enter_code(b: CodeIn, req: Request, db: Session = Depends(get_db)):
    """The computer types the 6 numbers its person's phone shows. Five wrong tries end the request (scan again)."""
    from .routes_identity import otp_hash
    _on(db)
    enforce("otp_verify", "qrcode:" + b.requestId, ip=client_ip(req))
    r, u = _held(db, M.OtpRequest.id == b.requestId)
    if not r or r.channel != "qr" or r.purpose != "qr_pair" or not r.code_hash or not u: raise HTTPException(404, GONE)
    if not hmac.compare_digest(r.code_hash, otp_hash(r.id, b.secret)): raise HTTPException(400, "Invalid request")
    if r.used_at or r.expires_at < M.now_ms() or not r.verified or not (r.identifier or "").startswith("qc:"): raise HTTPException(404, GONE)
    if not hmac.compare_digest(r.identifier[3:], otp_hash(r.id + ":c", b.code)):
        r.attempts = (r.attempts or 0) + 1
        if r.attempts >= CODE_TRIES: r.used_at = M.now_ms(); audit(db, u.handle, "auth.qr_pair.code_locked", "")
        db.commit()
        left = max(0, CODE_TRIES - r.attempts)
        raise HTTPException(400, f"Wrong code. {left} tries left." if left else "Too many wrong codes. Scan the QR code again.")
    r.used_at = M.now_ms()
    if not _lives(db, r, u): db.commit(); raise HTTPException(404, GONE)
    audit(db, u.handle, "auth.qr_pair.code_ok", "")
    out = _finish(db, u, req, "QR and code from another device")
    return {"status": "approved", **out}
