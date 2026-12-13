"""An account finished by its phone alone (signup_proof.by_phone_only) shows that its address is its own. Signed in, in ONE session:
  POST /me/email/own/start                          → a code by SMS to its proved phone and another by e-mail to the address it already has
  POST /me/email/own/confirm {phoneCode, emailCode, totp?}  → the address is proved
The SMS is the fresh step-up, always, whatever security.stepUp says. The codes are no sign-in codes: they are kept here, hashed, and only the session that asked can enter them.
Until both are right nothing of the account changes, and it stays outside the address's accounts. Afterwards it joins them behind everybody who proved the address before (LATE)."""
import hashlib, hmac, secrets
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M, signup_proof as SP
from .security import audit, current_sid, current_user
from .ratelimit import client_ip, enforce

router = APIRouter()
NS, TTL_MS, TRIES, STARTS, DAY = "email_own", 5 * 60_000, 5, 3, 86_400_000
NOT_OPEN = "This isn't needed for your account"
EXPIRED = "These codes expired — start again"

def _h(uid: str, sid: str, which: str, code: str) -> str:
    from .config import OTP_SECRET
    return hmac.new(OTP_SECRET, f"emailown:{uid}:{sid}:{which}:{code}".encode(), hashlib.sha256).hexdigest()

def _held(db: Session, u: M.User) -> M.KV | None:
    """The address's accounts first (as every finish, a change of address and strip do), then the row: of two confirms the second finds it done."""
    SP.hold(db, u.email, u.id)
    if u.suspended or (u.settings or {}).get("deletedAt"): raise HTTPException(403, "Account suspended")   # read again: it may have happened while this waited
    return db.scalar(select(M.KV).where(M.KV.ns == NS, M.KV.key == u.id).with_for_update().execution_options(populate_existing=True))

class StartIn(BaseModel): email: str | None = Field(default=None, min_length=5, max_length=200)

def _new_address(db: Session, u: M.User, b: "StartIn | None") -> str | None:
    """An account made by its number alone has no address (auth_otp.NOMAIL): the one it types now is the one both codes prove. Everybody else: None, the address it has."""
    from .auth_otp import is_nomail
    from .v2common import EMAIL_RE
    if not is_nomail(u.email): return None
    new = ((b.email if b else None) or "").strip().lower()
    if not EMAIL_RE.match(new) or is_nomail(new): raise HTTPException(400, "Enter a valid email")
    return new

@router.post("/me/email/own/start")
def start(req: Request, b: StartIn | None = None, u: M.User = Depends(current_user), sid: str | None = Depends(current_sid), db: Session = Depends(get_db)):
    from .auth_otp import deliver, mask_phone
    from .config import DEMO_OTP
    from .v2common import mask_email
    enforce("otp_request", u.id, ip=client_ip(req))
    row = _held(db, u); now = M.now_ms(); st = dict(row.value) if row and isinstance(row.value, dict) else {}
    if not SP.by_phone_only(u) or not u.phone or not u.email: raise HTTPException(409, NOT_OPEN)
    if not sid: raise HTTPException(401, "Sign in again first")
    starts = [t for t in st.get("starts", []) if t > now - DAY]
    if len(starts) >= STARTS: raise HTTPException(429, "Too many tries today — try again tomorrow")
    p, e = (f"{secrets.randbelow(10**6):06d}" for _ in range(2))
    new = _new_address(db, u, b)
    if new:      # a typed address: capped per address too, so a signed-in account can't have codes mailed to somebody without end (vibeloop10)
        from .ratelimit import enforce_daily
        enforce_daily("otp_send", new)
    v = {"sid": sid, "email": u.email, "phone": u.phone, "p": _h(u.id, sid, "p", p), "e": _h(u.id, sid, "e", e), "exp": now + TTL_MS, "tries": 0, "starts": [*starts, now], **({"new": new} if new else {})}
    if row: row.value = v
    else: db.add(M.KV(ns=NS, key=u.id, value=v))
    audit(db, u.handle, "account.own_email_start", (new or u.email).split("@")[-1]); to, mail, name = u.phone, new or u.email, u.name; db.commit()
    deliver(db, "sms", to, name, p); deliver(db, "email", mail, name, e, kind="own_email")
    out = {"sent": True, "phone": mask_phone(to), "email": mask_email(mail), "expiresIn": TTL_MS // 1000, "needsTotp": bool(u.totp_secret)}
    if DEMO_OTP:
        from .demo_codes import shown; out["demoCodes"] = {"phone": shown(db, u, p), "email": shown(db, u, e)}   # R114 port: never a staff account's real code
    return out

class ConfirmIn(BaseModel):
    phoneCode: str = Field(pattern=r"^[0-9]{6}$"); emailCode: str = Field(pattern=r"^[0-9]{6}$"); totp: str | None = Field(default=None, pattern=r"^[0-9]{6}$")

@router.post("/me/email/own/confirm")
def confirm(b: ConfirmIn, req: Request, u: M.User = Depends(current_user), sid: str | None = Depends(current_sid), db: Session = Depends(get_db)):
    ip = client_ip(req); enforce("otp_verify", u.id, ip=ip)
    row = _held(db, u); st = dict(row.value) if row and isinstance(row.value, dict) else {}
    if not SP.by_phone_only(u): raise HTTPException(409, NOT_OPEN)
    # another session (a copied sign-in has the same one, and needs both codes as well), another address or phone than the codes went to: as if there were none. It costs the asker no try
    if sid and not SP.still_in(db, u, sid): raise HTTPException(401, "Session ended — sign in again")
    if not sid or not isinstance(st.get("e"), str) or not isinstance(st.get("p"), str) or st.get("sid") != sid or (st.get("email"), st.get("phone")) != (u.email, u.phone): raise HTTPException(400, EXPIRED)
    if M.now_ms() > st.get("exp", 0) or st.get("tries", 0) >= TRIES:
        row.value = {"starts": st.get("starts", [])}; db.commit()   # address and phone needn't stay
        raise HTTPException(400, EXPIRED)
    ok = hmac.compare_digest(st["p"], _h(u.id, sid, "p", b.phoneCode)) & hmac.compare_digest(st["e"], _h(u.id, sid, "e", b.emailCode))
    if ok and u.totp_secret:
        from .routes_security import use_totp
        ok = bool(b.totp and use_totp(db, u, b.totp))
    if not ok:
        row.value = {**st, "tries": st.get("tries", 0) + 1}; audit(db, u.handle, "account.own_email_failed", ""); db.commit()
        raise HTTPException(400, "Wrong code")
    if st.get("new"):      # the address it typed, proved by its own code: only now does the account get it
        from .auth_otp import is_nomail
        if not is_nomail(u.email): raise HTTPException(400, EXPIRED)
        SP.hold(db, st["new"], u.id); u.email = st["new"]
    SP.room(db, u.email)                                            # only now: before, it would tell somebody else's phone how many accounts the address has
    SP.joins(db, u)
    SP.proved(db, u, ip); row.value = {"starts": st.get("starts", [])}
    from .routes_recovery import _signout_others, start_cooldown, payout_cooldown
    from .routes_security import event, start_session
    from .refresh_tokens import issue, sid_of
    from .session_end import move_phones, phones_of
    mine = phones_of(db, u.id, sid)
    _signout_others(db, u, sid); start_cooldown(db, u.id, "email confirmed")
    event(db, u, "own_email_confirmed", "", ip); audit(db, u.handle, "account.own_email_confirmed", u.email.split("@")[-1])
    db.add(M.Notice(user_id=u.id, kind="system", title="Your email is confirmed", body="You can now sign in with it. Every other device was signed out, and payouts pause for 72 hours as a safety check.", route="SecurityCenter"))
    for a in SP.theirs(db, u.email):
        if a.id != u.id: db.add(M.Notice(user_id=a.id, kind="system", title="Another account was added to your email", body="It confirmed this email with a code sent to it. You see it in the list when you sign in by email. If that wasn't you, open Speak Up.", route="SecurityCenter"))
    db.flush(); tok = start_session(db, u, req, "own email", stay=True); move_phones(db, mine, sid_of(tok)); rt = issue(db, u, sid_of(tok)); db.commit()
    from .refresh_tokens import end_code
    return {"emailVerified": True, "token": tok, "refreshToken": rt, "endCode": end_code(db, sid_of(tok)), "payoutsPausedUntil": payout_cooldown(db, u.id)}
