"""Whose account is it? An e-mail address typed into a sign-up proves nothing. Until a code sent to it comes back, the account is UNFINISHED (users.verified false) and
must not stand in the way of whoever really has the address:
  * a sign-in code is for a finished account while there is one (account_for);
  * a code decides by itself which account it belongs to: it is found by the code, never by asking again who is meant (by_code), and a wrong guess counts for the address;
  * an unfinished sign-up is finished only by the phone that began it (begun_here), so nobody finishes a stranger's by typing a code the stranger's sign-up sent to their address;
  * unfinished ones don't use up the accounts of an address;
  * when the address is proved for the first time, whatever was put on the account before that ends: password, two-step, recovery codes, sessions, an unproved phone (proved)."""
import hmac
from fastapi import HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .security import audit

NS = "signup_from"   # key = user id: the x-device-id the sign-up came with ("" = none was sent)

def device(req: Request | None) -> str: return (req.headers.get("x-device-id") or "").strip()[:64] if req is not None else ""

def remember(db: Session, u: M.User, req: Request): db.merge(M.KV(ns=NS, key=u.id, value={"d": device(req)}))

def begun_here(db: Session, u: M.User, req: Request | None) -> bool:
    k = db.get(M.KV, (NS, u.id)); return k is None or not isinstance(k.value, dict) or k.value.get("d") == device(req)   # no row: begun before this rule

def done(db: Session, u: M.User) -> None:
    """The sign-up is finished: from here on the phone it began on says nothing."""
    u.verified = True
    if k := db.get(M.KV, (NS, u.id)): db.delete(k)

def accounts(db: Session, email: str) -> list[M.User]:
    return [a for a in db.scalars(select(M.User).where(M.User.email == email.strip().lower()).order_by(M.User.created_at, M.User.id)) if not (a.settings or {}).get("deletedAt")]

def account_for(db: Session, email: str) -> M.User | None:
    """Who a sign-in code for this address is for: the oldest finished account; only when there is none, the newest unfinished sign-up."""
    all_ = accounts(db, email); done = [a for a in all_ if a.verified]
    return done[0] if done else all_[-1] if all_ else None

def finished(db: Session, email: str) -> int:
    return db.scalar(select(func.count()).select_from(M.User).where(M.User.email == email.strip().lower(), M.User.verified == True)) or 0  # noqa: E712

def room(db: Session, email: str) -> None:
    from .user_app import setting
    if finished(db, email) >= (mx := setting(db, "limits.maxAccounts")): raise HTTPException(409, f"This email already has {mx} accounts")

def by_code(db: Session, users: list[M.User], *, purpose: str, channel: str, code: str) -> tuple[M.OtpRequest, M.User]:
    """The live code row (newest of each account) that this code opens, and its account. At most two accounts are asked (a finished one and a sign-up under way), so a guess is
    never worth more than two; a wrong one counts for both, whichever was meant."""
    from .routes_identity import OTP_MAX_ATTEMPTS, otp_hash
    bad = HTTPException(400, "Invalid or expired code"); now = M.now_ms(); rows = {True: None, False: None}
    for u in users:
        r = db.scalar(select(M.OtpRequest).where(M.OtpRequest.user_id == u.id, M.OtpRequest.purpose == purpose, M.OtpRequest.channel == channel, M.OtpRequest.code_hash.isnot(None)).order_by(M.OtpRequest.at.desc(), M.OtpRequest.id.desc()).limit(1))
        if r and not r.used_at and r.expires_at >= now and (rows[bool(u.verified)] is None or r.at > rows[bool(u.verified)][0].at): rows[bool(u.verified)] = (r, u)
    live = sorted((x for x in rows.values() if x), key=lambda x: x[0].id)
    if not live: raise bad
    for r, _ in live: db.refresh(r, with_for_update=True)   # two guesses at once count as two
    live = [(r, u) for r, u in live if not r.used_at]
    open_ = [(r, u) for r, u in live if r.attempts < OTP_MAX_ATTEMPTS]
    if not open_: db.rollback(); raise HTTPException(429, "Too many wrong attempts — request a new code") if live else bad
    code = (code or "").strip()
    if len(code) == 6 and code.isascii() and code.isdigit():
        for r, u in open_:
            if hmac.compare_digest(otp_hash(r.id, code), r.code_hash): return r, u
    for r, _ in live: r.attempts += 1
    db.commit()
    raise HTTPException(429, "Too many wrong attempts — request a new code") if all(r.attempts >= OTP_MAX_ATTEMPTS for r, _ in live) else bad

def use(r: M.OtpRequest): r.used_at, r.verified = M.now_ms(), True

def proved(db: Session, u: M.User, ip: str = "") -> None:
    """The address was proved just now. If it never was before and somebody had already put a password on the account (POST /auth/signup), that wasn't the owner's doing as far as we can
    know: everything a stranger could come back with ends. Caller commits."""
    from .perms import STAFF_ROLES
    first, u.email_verified = not (u.email_verified or u.verified), True
    if not first or u.role in STAFF_ROLES or (u.password_hash or "!").startswith("!"): return
    from .session_end import end
    from .routes_security import event
    u.password_hash = "!otp-only"; u.totp_secret = None; u.mfa_required = False; u.token_version = (u.token_version or 0) + 1
    if not u.phone_verified: u.phone = None
    db.query(M.RecoveryCode).filter(M.RecoveryCode.user_id == u.id).delete(); end(db, u.id, tell=False)
    event(db, u, "password_reset", "the email was confirmed for the first time", ip); audit(db, u.handle, "auth.first_proof")
    db.add(M.Notice(user_id=u.id, kind="system", title="Your email is confirmed", body="A password had been set on this account before your email was confirmed. It was removed and every other device was signed out. You can set a new one in Login & security.", route="SecurityCenter"))
