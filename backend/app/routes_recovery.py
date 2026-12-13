"""Account email change + staff-assisted account recovery (vlq #127, from docs/IDENTITY_AND_ACCOUNT_LIFECYCLE.md gaps).

Email change (signed in):
  POST /me/email/change/start   {newEmail}  → a 6-digit code to the CURRENT email and another to the NEW email
  POST /me/email/change/confirm {currentCode, newCode, totp?}  → email changed
  Rules: both codes needed (proves control of both inboxes); if 2FA is on, a current authenticator code is also needed
  (re-auth); codes live 15 min, 5 wrong tries burn the challenge; at most 3 starts per day; the new email may hold at
  most 5 accounts (same rule as sign-up); afterwards every other session is signed out (token_version bump), the
  caller gets a fresh token, a security event + notice are recorded and payouts pause for 72 h (takeover cool-down).

Account recovery (lost access to the email — public, no sign-in):
  POST /account-recovery {handle, contactEmail, details}  → a Speak Up ticket, category "account_recovery"
       Same response whether or not the handle exists (no account enumeration). 3 per IP per hour, 1 open per account.
  Staff (security.write): POST /admin/users/{id}/recover {newEmail, ticketId, note}
       → sets the email, signs out everywhere, clears push tokens, resets nothing else (2FA reset is the existing
         /admin/users/{id}/2fa-reset), payout cool-down 72 h, audit + ticket history + notice.
Phone numbers: there is no phone column and no SMS provider (MSG91 SMS + DLT is BLOCKED), so phone change is not built.
State: challenges in the server-only KV table (ns "email_change"); cool-down in KV ns "recovery_cooldown".
"""
import hmac, hashlib, secrets
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, current_sid, audit, make_access
from .ratelimit import enforce, client_ip
from .perms import STAFF_ROLES, perm
from .stepup import require_step_up
from .v2common import mask_email

router = APIRouter()
CODE_TTL = 15 * 60_000
MAX_TRIES = 5
STARTS_PER_DAY = 3
COOLDOWN_MS = 72 * 3_600_000
DAY = 86_400_000
EMAIL_RE = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


def _h(uid: str, which: str, code: str) -> str:
    from .config import OTP_SECRET
    return hmac.new(OTP_SECRET, f"emailchg:{uid}:{which}:{code}".encode(), hashlib.sha256).hexdigest()

def _kv(db: Session, ns: str, key: str) -> M.KV | None: return db.get(M.KV, (ns, key))

def _send(db: Session, to: str, name: str, code: str):
    from .auth_otp import deliver      # the same senders as every other code. Was MSG91 only: with just a mail server connected, these codes never came
    deliver(db, "email", to, name, code)

def _event(db: Session, u: M.User, kind: str, detail: str, req: Request | None):
    from .routes_security import event
    event(db, u, kind, detail, client_ip(req) if req else "")

from .config_resolver import BASE as _BASE  # noqa: E402
_BASE["features"].setdefault("emailOldAddress", False)   # owner's 46: off until the owner switches it on and a mail server is set up
def warn_old_address(db: Session, u: M.User, old: str) -> bool:
    """The address that has just stopped being this account's sign-in is told, in fixed words: no new address, no name, no link. After the commit, by the push worker;
    a mail that can't be sent changes nothing. True: handed over."""
    try:      # the email is changed and every old sign-in is over: whatever fails here, the app must still get its new token
        from .providers import smtp
        from .realtime import feature
        if not old or "@" not in old or old.strip().lower() == (u.email or "").strip().lower() or not feature(db, u, "emailOldAddress"): return False
        cfg = smtp.config(db)
        if not cfg: return False
        from . import push
        push._submit(_mail_old, cfg, old); return True
    except Exception as e:
        import logging
        logging.getLogger("vibeloop").warning("old address not warned (%s)", type(e).__name__); db.rollback(); return False
def _mail_old(cfg: dict, to: str) -> None:
    import logging
    from .providers import smtp
    try: r = smtp.send_note(cfg, to=to, subject="Your VibeLoop sign-in email was changed", body="The sign-in email of your VibeLoop account was changed, and this address doesn't open it any more.\n\nIf this was you, there is nothing to do.\nIf it wasn't, open the VibeLoop app, choose \"I can't sign in\", and write to us. Payouts are paused for 72 hours.\n\nVibeLoop")
    except Exception as e: r = {"ok": False, "message": type(e).__name__}
    if not r.get("ok"): logging.getLogger("vibeloop").warning("old address not warned (%s)", r.get("message"))

def start_cooldown(db: Session, uid: str, why: str):
    from .kvutil import kv_put
    kv_put(db, "recovery_cooldown", uid, {"until": M.now_ms() + COOLDOWN_MS, "why": why})   # race-safe

def payout_cooldown(db: Session, uid: str) -> int | None:
    """Epoch ms until which payouts are paused after an email change / recovery, else None. Used by payout routes."""
    r = _kv(db, "recovery_cooldown", uid)
    return r.value["until"] if r and r.value.get("until", 0) > M.now_ms() else None

def _signout_others(db: Session, u: M.User, by: str | None = None, words: str = "out"):
    u.token_version = (u.token_version or 0) + 1
    from .session_end import end; end(db, u.id, by=by, words=words)


class StartIn(BaseModel): newEmail: str = Field(min_length=5, max_length=200, pattern=EMAIL_RE)

@router.post("/me/email/change/start")
def change_start(b: StartIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .config import DEMO_OTP
    enforce("otp_request", u.id, ip=client_ip(req))
    from .auth_otp import is_nomail
    if is_nomail(u.email): raise HTTPException(400, "Your account has no email yet. Add one first: Settings, Sign-in email.")      # no current address to send the first code to; own_email adds one with a phone code and an e-mail code
    new = b.newEmail.strip().lower(); now = M.now_ms()
    if new == (u.email or "").lower() or is_nomail(new): raise HTTPException(400, "That's already your email" if not is_nomail(new) else "Enter a valid email")
    from .signup_proof import room
    room(db, new)      # counted as at sign-up, and again when the codes come back: others may have moved there meanwhile
    from .kvutil import kv_lock
    row = kv_lock(db, "email_change", u.id); st = dict(row.value or {})   # locked: parallel starts can't dodge the daily cap or collide
    starts = [t for t in st.get("starts", []) if t > now - DAY]
    if len(starts) >= STARTS_PER_DAY: raise HTTPException(429, "Too many email changes today — try again tomorrow")
    c1, c2 = f"{secrets.randbelow(10**6):06d}", f"{secrets.randbelow(10**6):06d}"
    st = {"newEmail": new, "cur": _h(u.id, "cur", c1), "new": _h(u.id, "new", c2), "exp": now + CODE_TTL, "tries": 0, "starts": [*starts, now]}
    row.value = st
    _event(db, u, "email_change_started", f"to {new.split('@')[-1]}", req); audit(db, u.handle, "account.email_change_start", new.split("@")[-1]); db.commit()
    _send(db, u.email, u.name, c1); _send(db, new, u.name, c2)
    from .v2common import mask_email
    out = {"sent": True, "current": mask_email(u.email), "new": mask_email(new), "expiresIn": CODE_TTL // 1000, "needsTotp": bool(u.totp_secret)}
    if DEMO_OTP:
        from .demo_codes import shown; out["demoCodes"] = {"current": shown(db, u, c1), "new": shown(db, u, c2)}
    return out

class ConfirmIn(BaseModel):
    currentCode: str = Field(pattern=r"^\d{6}$"); newCode: str = Field(pattern=r"^\d{6}$"); totp: str | None = Field(default=None, pattern=r"^\d{6}$")

@router.post("/me/email/change/confirm")
def change_confirm(b: ConfirmIn, req: Request, u: M.User = Depends(current_user), sid: str | None = Depends(current_sid), db: Session = Depends(get_db)):
    enforce("otp_verify", u.id, ip=client_ip(req))
    # the new address and this person first (as strip, the sign-up and own_email do), then the row: of two confirms with the same codes the second finds the change already made
    from .signup_proof import hold
    first = _kv(db, "email_change", u.id); to = first.value.get("newEmail") if first and isinstance(first.value, dict) else None
    if not to: raise HTTPException(400, "Start an email change first")
    hold(db, to, u.id)
    from .signup_proof import still_in
    if u.suspended or (u.settings or {}).get("deletedAt"): raise HTTPException(403, "Account suspended")
    if sid and not still_in(db, u, sid): raise HTTPException(401, "Session ended — sign in again")
    row = db.scalar(select(M.KV).where(M.KV.ns == "email_change", M.KV.key == u.id).with_for_update().execution_options(populate_existing=True)); st = dict(row.value) if row and isinstance(row.value, dict) else {}
    if st.get("newEmail") != to: raise HTTPException(400, "Start an email change first")   # another one was begun meanwhile
    if M.now_ms() > st.get("exp", 0) or st.get("tries", 0) >= MAX_TRIES: raise HTTPException(400, "These codes expired — start again")
    ok = hmac.compare_digest(st["cur"], _h(u.id, "cur", b.currentCode)) and hmac.compare_digest(st["new"], _h(u.id, "new", b.newCode))
    if ok and u.totp_secret:
        from .routes_security import use_totp
        ok = bool(b.totp and use_totp(db, u, b.totp))
    if not ok:
        st["tries"] = st.get("tries", 0) + 1; row.value = st
        _event(db, u, "email_change_failed", f"try {st['tries']}", req); db.commit()
        from .routes_security import ONCE
        raise HTTPException(400, "Wrong code" + (f" or authenticator code. {ONCE}" if u.totp_secret else ""))
    from .signup_proof import of_age, room
    if to != (u.email or "").lower(): room(db, to)   # one at a time (hold, above); refused, nothing is used up
    of_age(db, u)   # this finishes an unfinished one; refused, the codes and the authenticator code stay unused
    old = u.email; u.email = st["newEmail"]; u.verified = True; u.email_verified = True
    from .signup_proof import joins
    joins(db, u)   # behind whoever proved the new address before; a mark about the address it leaves goes
    for r in db.scalars(select(M.OtpRequest).where(M.OtpRequest.user_id == u.id, M.OtpRequest.used_at.is_(None)).order_by(M.OtpRequest.id).with_for_update()): r.used_at = M.now_ms()   # a code mailed to the address it left opens nothing
    row.value = {"starts": st.get("starts", [])}
    from .session_end import phones_of, move_phones
    mine = phones_of(db, u.id, sid)   # this phone gets a new sign-in below and keeps its push messages
    _signout_others(db, u, sid); start_cooldown(db, u.id, "email changed")
    _event(db, u, "email_changed", f"{old.split('@')[-1]} → {u.email.split('@')[-1]}", req)
    db.add(M.Notice(user_id=u.id, kind="system", title="Your sign-in email changed", body="Every other device was signed out. Payouts pause for 72 hours as a safety check. If this wasn't you, open Speak Up → Account recovery now."))
    audit(db, u.handle, "account.email_changed", f"{old.split('@')[-1]} → {u.email.split('@')[-1]}"); db.flush()   # one commit, below: the change, the sign-outs and this phone's new sign-in belong together
    from .routes_security import start_session
    from .refresh_tokens import end_code, issue, sid_of
    tok = start_session(db, u, req, "email change", stay=True)              # a real session (listed in Devices) + refresh token, like every sign-in
    move_phones(db, mine, sid_of(tok)); rt = issue(db, u, sid_of(tok)); db.commit()
    out = {"email": u.email, "token": tok, "refreshToken": rt, "endCode": end_code(db, sid_of(tok)), "payoutsPausedUntil": payout_cooldown(db, u.id)}
    warn_old_address(db, u, old)   # after the one commit; it never raises
    return out


class RecoveryIn(BaseModel):
    handle: str = Field(min_length=2, max_length=60); contactEmail: str = Field(min_length=5, max_length=200, pattern=EMAIL_RE)
    details: str = Field(min_length=20, max_length=2000)  # what the person can tell us to prove ownership

@router.post("/account-recovery")
def recovery_request(b: RecoveryIn, req: Request, db: Session = Depends(get_db)):
    enforce("recovery", ip=client_ip(req))
    from .v2common import find_by_handle
    from .routes_speakup import new_code
    u = find_by_handle(db, b.handle)
    generic = {"received": True, "message": "If that account exists, our team will review your request and reply to the contact email. We never ask for your password."}
    if not u or (u.settings or {}).get("deletedAt"): return generic
    if db.scalar(select(M.Ticket.id).where(M.Ticket.reporter_id == u.id, M.Ticket.category == "account_recovery", M.Ticket.status.in_(("open", "reviewing")))): return generic
    now = M.now_ms()
    t = M.Ticket(code=new_code(db), reporter_id=u.id, category="account_recovery", target_type="user", target_id=u.id,
                 details=f"[contact: {b.contactEmail.strip().lower()} · ip {client_ip(req)}] {b.details.strip()}"[:2000], evidence=[], priority="high",
                 status="open", at=now, updated_at=now, history=[{"at": now, "by": "public", "status": "open", "public": "Recovery request received."}])
    db.add(t); audit(db, "public", "account.recovery_request", f"{u.handle} {t.code}"); db.commit()
    return generic

class RecoverIn(BaseModel):
    newEmail: str = Field(min_length=5, max_length=200, pattern=EMAIL_RE); ticketId: str = Field(min_length=3, max_length=40)
    note: str = Field(min_length=10, max_length=500)  # how identity was verified

@router.post("/admin/users/{uid}/recover")
def staff_recover(uid: str, b: RecoverIn, req: Request, a: M.User = Depends(perm("security")), db: Session = Depends(get_db), _s=Depends(require_step_up("admin_change", always=True))):
    from . import signup_proof as SP
    SP.hold(db, b.newEmail, uid)   # this account and those of the new address, together and by id: two recoveries to one address wait for each other
    u = db.get(M.User, uid, with_for_update={"key_share": True}, populate_existing=True); t = db.get(M.Ticket, b.ticketId, with_for_update=True, populate_existing=True)   # the person first
    if not u or (u.settings or {}).get("deletedAt"): raise HTTPException(404, "User not found")
    if not t or t.category != "account_recovery" or t.target_id != uid: raise HTTPException(400, "Link an account_recovery ticket for this user")
    if t.status not in ("open", "reviewing"): raise HTTPException(409, "That request has been decided already")   # one ticket, one recovery
    if u.role in STAFF_ROLES and a.role != "owner": raise HTTPException(403, "Only the owner can recover an admin account")
    if u.id == a.id: raise HTTPException(403, "Nobody recovers their own account here")
    new = b.newEmail.strip().lower()
    from .auth_otp import is_nomail
    if is_nomail(new) or new.endswith(".invalid"): raise HTTPException(400, "Enter a valid email")      # nobody is given the no-address placeholder, staff included
    if new != (u.email or "").lower(): SP.room(db, new)
    SP.of_age(db, u)   # a recovery finishes an unfinished one; refused, the ticket stays open
    old = u.email; u.email = new; u.verified = True; u.email_verified = False   # finished, but the new address is proved only when a code sent to it comes back
    db.merge(M.KV(ns=SP.GIVEN_BACK, key=uid, value={"at": M.now_ms(), "by": a.id}))
    SP.strip(db, u, words="account_recovered", tell=True)   # whoever held the account (that may be why it had to be recovered) keeps nothing to come back with
    start_cooldown(db, uid, f"staff recovery {t.code}")
    now = M.now_ms()
    t.history = [*(t.history or []), {"at": now, "by": a.handle, "status": "actioned", "note": b.note, "public": f"Your account was recovered for {mask_email(new)}. Sign in with your @ID and the code sent there. Is that not your address? Answer here at once."}]
    t.status, t.updated_at = "actioned", now
    _event(db, u, "account_recovered", f"by staff · {t.code}", req)
    db.add(M.Notice(user_id=uid, kind="system", title="Account recovered", body="Your sign-in email was changed by the VibeLoop team after identity checks. The old password, two-step sign-in, recovery codes and phone number were removed and every device was signed out: from now on you sign in with a code to the new email. Payouts pause for 72 hours."))
    audit(db, a.handle, "account.recovered", f"{u.handle} {old.split('@')[-1]} → {new.split('@')[-1]} {t.code} · {b.note[:120]}"); db.commit()
    warn_old_address(db, u, old)
    return {"userId": uid, "email": mask_email(new), "ticket": t.code, "payoutsPausedUntil": payout_cooldown(db, uid)}
