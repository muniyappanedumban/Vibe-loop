"""AUTH-OTP v2 (#137): one "Phone number or email" field, SMS + email codes through MSG91, sign-up that verifies BOTH.

Identifier detection (detect): contains "@" after the first char → email; starts with "@" or has letters → @ID (kept
working); otherwise a phone number → E.164 (default +91; Indian mobiles must be 10 digits starting 6–9).

Codes are always ours: 6 digits, HMAC-hashed with OTP_SECRET per request id (routes_identity.otp_hash), 5-minute expiry,
5 wrong tries, never stored in plain. MSG91 only delivers them. Unknown identifiers get the same "sent" answer and no code.

  POST /auth/register              (routes_identity) + phone → codes to the email AND the phone; account stays inactive
  POST /auth/register/verify       {email, emailCode?, phoneCode?} → verifies what's given; both done → signed in
  POST /auth/otp/resend            {email, channel: email|sms} for a pending sign-up (30 s cooldown per channel)
  POST /me/phone/start             {phone} → SMS code to the NEW number (add or change phone)
  POST /me/phone/confirm           {code} → phone saved + verified
Phone numbers are unique across accounts; an email may hold up to 5 accounts (owner decision, 27 Nov 2026)."""
import hmac, re, secrets
from .log_safe import one_line
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, current_sid, audit
from .ratelimit import enforce, enforce_daily, client_ip
from .stepup import require_step_up

router = APIRouter()
RESEND_SEC, MIN_RESEND_SEC, MAX_RESEND_SEC = 30, 15, 600      # A1 (HARDCODED_AUDIT_7DEC): the admin's limits.otpResendSec when set (> 0), never below 15 s; unset: 30 s as before


def resend_sec(db: Session) -> int:
    """Seconds before a sign-in code can be sent again."""
    from .user_app import setting
    try: v = int(setting(db, "limits.otpResendSec") or 0)
    except (TypeError, ValueError): v = 0
    return min(MAX_RESEND_SEC, max(MIN_RESEND_SEC, v)) if v > 0 else RESEND_SEC      # a typo (86400) can't lock everyone out of codes for a day
PHONE_E164 = re.compile(r"^\+[1-9]\d{7,14}$")
IN_MOBILE = re.compile(r"^[6-9]\d{9}$")


def normalize_phone(raw: str) -> str | None:
    """'+91 98765-43210', '09876543210', '919876543210', '98765 43210' → '+919876543210'. India only (R44 item 11): any other country's number is refused."""
    s = re.sub(r"[\s\-().]", "", raw or "")
    if s.startswith("+"):
        return "+91" + s[3:] if s.startswith("+91") and IN_MOBILE.match(s[3:]) else None
    if s.startswith("00"): return normalize_phone("+" + s[2:])
    if len(s) == 12 and s.startswith("91"): s = s[2:]
    elif len(s) == 11 and s.startswith("0"): s = s[1:]
    return "+91" + s if IN_MOBILE.match(s) else None

def detect(identifier: str) -> tuple[str, str]:
    """→ ('email', lowercased) | ('phone', E.164) | ('handle', as given). Raises 400 for something that is none of them."""
    s = (identifier or "").strip()
    if "@" in s[1:]: return "email", s.lower()
    if s.startswith("@") or re.search(r"[A-Za-z_]", s): return "handle", s
    p = normalize_phone(s)
    if not p: raise HTTPException(400, "Enter a valid mobile number (10 digits) or email")
    return "phone", p

def one_name(identifier: str) -> str:
    """What is counted for a typed identifier: the same for every spelling of one number, address or @ID."""
    from .v2common import bare_handle
    try: kind, v = detect(identifier)
    except HTTPException: return identifier.strip().lower()[:200]
    return "@" + bare_handle(v) if kind == "handle" else v

def mask_phone(p: str | None) -> str:
    if not p: return ""
    return f"{p[:3]} {p[3:5]}•••••{p[-3:]}" if p.startswith("+91") and len(p) == 13 else f"{p[:3]}•••••{p[-3:]}"

def mask_any(kind: str, value: str) -> str:
    from .v2common import mask_email
    return mask_phone(value) if kind == "phone" else mask_email(value) if kind == "email" else value[:2] + "•••"

def phone_taken(db: Session, phone: str, except_uid: str | None = None) -> M.User | None:
    from .pii import phone_is
    u = db.scalar(select(M.User).where(phone_is(db, phone)))
    return u if u and u.id != except_uid else None

STALE_MS = 7 * 86_400_000      # vibeloop1: an unfinished sign-up keeps a number it proved for 7 days at most
def free_phone_from_pending(db: Session, phone: str, except_uid: str | None = None, take: bool = True, why: str = "proved again elsewhere") -> bool:
    """A number held by an unfinished sign-up can be claimed: one it never proved at once, one it proved only after 7 days unfinished. A finished account's never (asked
    first, on the row read again under its lock). take=False: only whether it could be, nothing changed (before a code is sent). The old sign-up loses only its phone, with an
    audit line, in the caller's transaction. The 7 days count from when that number's code came back (the newest one; the sign-up's creation only if no such row is left: if retention ever deletes old code rows, a number becomes freeable earlier than 7 days after its proof).
    At /auth/register it is taken before the new code comes back (why says so; vibeloop1): somebody can strip a stale number from an abandoned sign-up without owning it.
    The abandoned sign-up loses only the number, and the new one counts only once it proves it. Register's rate limit comes first."""
    u = phone_taken(db, phone, except_uid)
    if not u: return True
    db.refresh(u, with_for_update=True)
    if u.phone != phone: return True      # moved away meanwhile: nobody holds it
    if u.verified: return False
    # 7 days from when THIS number was proved on it (the newest code that came back for it), not from the sign-up: proved today, it stays a week
    from sqlalchemy import func
    proved = db.scalar(select(func.max(M.OtpRequest.used_at)).where(M.OtpRequest.user_id == u.id, M.OtpRequest.channel == "sms", M.OtpRequest.verified.is_(True),
                                                                   M.OtpRequest.purpose.in_(("reg_phone", "change_phone")), M.OtpRequest.target == phone))
    stale = u.phone_verified and (proved or u.created_at or 0) <= M.now_ms() - STALE_MS
    if u.phone_verified and not stale: return False
    if not take: return True
    u.phone, u.phone_verified = None, False
    if stale: audit(db, u.handle, "auth.phone_freed", f"unfinished for 7 days; {why}"[:200])
    db.flush(); return True

def paid_send_ok() -> bool:
    """MSG91 costs money per SMS (and per email): outside production it sends nothing unless SMS_ON_STAGING=1, even with the plug enabled
    (owner rule: no live SMS spending). Staging then signs in with the DEMO_OTP code, or an email through SMTP."""
    import os
    from .config import IS_PROD
    return IS_PROD or os.environ.get("SMS_ON_STAGING", "").strip() == "1"


def warn_no_sms_cap(db: Session) -> None:
    """At start in production: say so when limits.smsPerDayTotal is 0 (no daily total). Never changes it."""
    import logging
    from .config import IS_PROD
    if not IS_PROD: return
    from .user_app import setting
    try: most = int(setting(db, "limits.smsPerDayTotal") or 0)
    except Exception: return
    if not most: logging.getLogger("vibeloop.otp").warning("limits.smsPerDayTotal is 0: no daily cap on sign-in SMS for the whole service (set one in the admin panel)")


def deliver(db: Session, channel: str, target: str, name: str, code: str, kind: str = ""):
    """kind: what the code is for, where the sender can say it (SMTP; a provider's fixed template can't). Send through MSG91 when enabled; with it off (staging), the DEMO_OTP code in the response is the only path."""
    import logging
    from .routes_integrations import get_config
    from .providers import msg91
    from .providers import smtp
    from . import connect
    if channel == "email" and is_nomail(target): return      # an account made by its number alone: there is no address
    attempt = {}   # Vibe Connect: primary → fallback per capability, gated by each plug's policy (enabled, quotas, caps, emergency off)
    if channel == "email" and (scfg := smtp.config(db)): attempt["smtp"] = lambda: smtp.send_email_otp(scfg, to=target, name=name, code=code, **({"kind": kind} if kind else {}))
    cfg = get_config(db, "msg91")
    if cfg and cfg.get("enabled") and not paid_send_ok():
        logging.getLogger("vibeloop.otp").warning("sms skipped (non-prod): %s code not sent through MSG91 (set SMS_ON_STAGING=1 to allow)", one_line(channel)); cfg = None
    if cfg and cfg.get("enabled"):
        attempt["msg91"] = (lambda: msg91.send_sms_otp(cfg, phone=target, code=code)) if channel == "sms" else (lambda: msg91.send_email_otp(cfg, to=target, name=name, code=code))
    if not attempt: return None
    res = connect.run(db, "sms" if channel == "sms" else "email", "auth", attempt)
    if channel == "sms":
        from . import sms_track; sms_track.record(db, OTP_ID.get(), target, res)
    if not res.get("ok"): logging.getLogger("vibeloop.otp").warning("%s delivery failed for %s: %s %s", one_line(channel), one_line(mask_any("phone" if channel == "sms" else "email", target)), one_line(res.get("message")), one_line(res.get("refused") or ""))
    if channel == "sms": _sms_health(bool(res.get("ok")))
    return bool(res.get("ok"))

NOT_ARRIVED = "Didn't get it? Try again, or use email."      # 20 Dec: shown after the wait when MSG91 took the SMS but nothing came
SMS_FAIL = "We couldn't send the SMS just now. Try again in a minute, or sign in with your email code or Google."
SMS_DAY_FULL = "SMS codes are used up for today. Sign in with your email code or Google, or try again tomorrow."
FAIL_ALERT = 5      # failed SMS in ten minutes before staff are told in the error log (once per ten minutes)
def _sms_health(ok: bool) -> None:
    """One sent SMS clears the mark; a failed one sets it for five minutes. While it is set, numbers without an account get the same "couldn't send" answer as numbers with one."""
    import logging
    from .cache import cache
    if ok: cache.put("sms:failing", 0, 300); return
    cache.put("sms:failing", 1, 300); n = int(cache.peek("sms:fails") or 0) + 1; cache.put("sms:fails", n, 600)
    if n >= FAIL_ALERT and not cache.peek("sms:fails:told"):
        cache.put("sms:fails:told", 1, 600); logging.getLogger("vibeloop.otp").error("sign-in SMS is failing: %s failed in ten minutes. Check the SMS plug in Admin > Plugs; people are offered the email code", n)
def sms_failing() -> bool:
    from .cache import cache
    return bool(cache.peek("sms:failing"))

def sms_total(db: Session) -> None:
    """R162: the whole service's SMS for a day (limits.smsPerDayTotal, 0 = none). Reaching it is an error in the log, so somebody looks."""
    import logging
    from .ratelimit import limiter
    from .user_app import setting
    most = int(setting(db, "limits.smsPerDayTotal") or 0)
    if not most: return
    from .cache import cache
    if (retry := limiter.hit("sms:day:all", most, 86_400)):
        logging.getLogger("vibeloop.otp").error("the day's SMS total (%s) is reached: SMS sign-in codes stop until it resets", most)
        raise HTTPException(429, SMS_DAY_FULL, headers={"Retry-After": str(retry)})
    day = f"sms:count:{M.now_ms() // 86_400_000}"; n = int(cache.peek(day) or 0) + 1; cache.put(day, n, 86_400)      # an estimate for the warning only; the limiter above is the real stop
    if n * 5 >= most * 4 and not cache.peek(day + ":told"):
        cache.put(day + ":told", 1, 86_400); logging.getLogger("vibeloop.otp").error("sign-in SMS today: about %s of %s (80%%). Raise limits.smsPerDayTotal in the admin panel or expect SMS codes to stop", n, most)

def review_login(db: Session, phone: str | None) -> str | None:
    """Store reviewers (28 Dec): the admin's auth.reviewPhone gets auth.reviewCode as its code and no SMS; empty = off. Nobody else changes."""
    from .user_app import setting
    try: want, code = normalize_phone(str(setting(db, "auth.reviewPhone") or "")), str(setting(db, "auth.reviewCode") or "").strip()
    except Exception: return None
    return code if want and phone and normalize_phone(phone) == want and len(code) == 6 and code.isdigit() else None

def issue(db: Session, u: M.User | None, *, channel: str, purpose: str, target: str, identifier: str, ip: str) -> dict:
    """Create (and deliver) a code. A new code supersedes older unused ones of the same user + purpose + channel."""
    from .routes_identity import otp_hash, OTP_TTL_MS
    from .config import DEMO_OTP
    who = identifier.lower()[:200]; to = dict.fromkeys((who, target.lower()[:200]))      # the account, and the number or mail address it goes to
    enforce("otp_request", *to, ip=ip); enforce_daily("otp_send", *to); enforce_daily("otp_send_sms" if channel == "sms" else "otp_send_email", *to, ip=ip)
    if channel == "sms": sms_total(db)
    fixed = review_login(db, target) if channel == "sms" else None
    code = fixed or f"{secrets.randbelow(10**6):06d}"
    r: M.OtpRequest | None = None      # set only for an account; CodeQL: never read before it is set
    if u:
        # 20 Dec (SMS audit cause 2): a late SMS must still work after a resend, so the newest earlier code stays live until its own end; only older ones close
        olds = db.scalars(select(M.OtpRequest).where(M.OtpRequest.user_id == u.id, M.OtpRequest.used_at == None,  # noqa: E711
                                                     M.OtpRequest.purpose == purpose, M.OtpRequest.channel == channel).order_by(M.OtpRequest.at.desc())).all()
        for old in olds[LIVE_CODES - 1:]: old.used_at = M.now_ms()
        r = M.OtpRequest(user_id=u.id, identifier=identifier[:200], ip=ip, expires_at=M.now_ms() + OTP_TTL_MS, channel=channel, purpose=purpose, target=target[:200])
        db.add(r); db.flush(); r.code_hash = otp_hash(r.id, code)
        audit(db, u.handle, f"auth.otp_send.{channel}", f"{purpose} → {mask_any('phone' if channel == 'sms' else 'email', target)}")
    else:
        db.add(M.OtpRequest(user_id=None, identifier=identifier[:200], ip=ip, expires_at=M.now_ms() + OTP_TTL_MS, channel=channel, purpose=purpose))  # no code_hash: nothing to verify. With an end, like a real one: the wait between two codes is the same for everybody
    db.commit()
    from .config import DEMO_OTP as _demo
    OTP_ID.set(r.id if r else None)
    sent = (True if fixed else deliver(db, channel, target, u.name, code)) if u else None
    # A failed SMS is said, not hidden (14 Dec: the person read "sent" and waited). The same for a number without an account while SMS is failing.
    if channel == "sms" and not _demo and (sent is False or (u is None and sms_failing())): raise HTTPException(503, SMS_FAIL, headers={"Retry-After": "60"})
    out = {"sent": True, "channel": channel, **({"notArrived": NOT_ARRIVED} if channel == "sms" else {}), "to": mask_any("phone" if channel == "sms" else "email", target), "expiresIn": OTP_TTL_MS // 1000, "resendIn": resend_sec(db)}
    if DEMO_OTP:
        from .demo_codes import shown; out["demoCode"] = shown(db, u, code)
    return out

import contextvars
OTP_ID: contextvars.ContextVar = contextvars.ContextVar("otp_id", default=None)      # the request row a send belongs to, for sms_track (deliver's signature stays as it was)
LIVE_CODES = 2       # 20 Dec: the newest code and the one before it both work until their own end
WRONG_AN_HOUR = 15     # audit 12 Dec: wrong codes per account in an hour, across every code it asked for (a new code used to start the count again)

def locked(db: Session, uid: str) -> bool:
    from sqlalchemy import func
    return (db.scalar(select(func.coalesce(func.sum(M.OtpRequest.attempts), 0)).where(M.OtpRequest.user_id == uid, M.OtpRequest.at > M.now_ms() - 3_600_000)) or 0) >= WRONG_AN_HOUR

def check(db: Session, u: M.User, *, purpose: str, channel: str, code: str, ip: str) -> M.OtpRequest:
    """Verify the newest code for (user, purpose, channel). Wrong → 400; too many → 429; expired/used → 400."""
    from .routes_identity import otp_hash, OTP_MAX_ATTEMPTS
    enforce("otp_verify", f"{u.id}:{purpose}:{channel}", ip=ip)
    bad = HTTPException(400, "Invalid or expired code")
    if locked(db, u.id): raise HTTPException(429, "Too many wrong codes. Try again in an hour.", headers={"Retry-After": "3600"})
    live = db.scalars(select(M.OtpRequest).where(M.OtpRequest.user_id == u.id, M.OtpRequest.purpose == purpose, M.OtpRequest.channel == channel,
                                                 M.OtpRequest.code_hash != None).order_by(M.OtpRequest.at.desc()).limit(LIVE_CODES).with_for_update().execution_options(populate_existing=True)).all()  # noqa: E711   two guesses at once count as two
    live = [x for x in live if not x.used_at and x.expires_at >= M.now_ms()]      # the newest code and the one before it (a late SMS after a resend), each until its own end
    if not live: raise bad
    r = live[0]
    if sum(x.attempts for x in live) >= OTP_MAX_ATTEMPTS: raise HTTPException(429, "Too many wrong attempts — request a new code")      # tries are counted across the live codes together
    code = (code or "").strip()
    hit = next((x for x in live if len(code) == 6 and code.isdigit() and hmac.compare_digest(otp_hash(x.id, code), x.code_hash)), None)
    if not hit:
        r.attempts += 1; db.commit()
        if sum(x.attempts for x in live) >= OTP_MAX_ATTEMPTS: raise HTTPException(429, "Too many wrong attempts — request a new code")
        raise bad
    for x in live:
        if x is not hit: x.used_at = M.now_ms()      # one code signs in; the other closes with it
    r = hit
    r.used_at, r.verified = M.now_ms(), True
    audit(db, u.handle, f"auth.otp_verified.{channel}", purpose)
    return r

def resend_wait(db: Session, u: M.User, purpose: str, channel: str) -> int:
    from .routes_identity import OTP_TTL_MS
    last = db.scalar(select(M.OtpRequest.expires_at).where(M.OtpRequest.user_id == u.id, M.OtpRequest.purpose == purpose, M.OtpRequest.channel == channel,
                                                           M.OtpRequest.expires_at > 0).order_by(M.OtpRequest.at.desc()).limit(1))
    return max(0, (last - OTP_TTL_MS + resend_sec(db) * 1000 - M.now_ms()) // 1000 + 1) if last else 0

def pending_signups(db: Session, email: str, req: Request, ticket: str | None = None) -> list[M.User]:
    """Unfinished sign-ups of this email that were begun on the asking phone, newest first."""
    from .signup_proof import accounts, begun_here
    return [a for a in reversed(accounts(db, email)) if not a.verified and (a.password_hash or "!").startswith("!") and begun_here(db, a, req, ticket)][:5]

def login_extras(db: Session, u: M.User) -> dict:
    from .user_app import setting
    # access.requirePhone: was auth.requirePhone, which the config could never save (no "auth" group). A layer that somehow holds the old key is still honoured.
    try: req = bool(setting(db, "access.requirePhone"))
    except Exception: req = False
    if not req:
        try: req = setting(db, "auth.requirePhone") is True
        except Exception: req = False
    from .phone_accounts import has_mobile
    has = has_mobile(db, u)
    return {"needsPhone": not has, "requirePhone": req and not has, "phone": mask_phone(u.phone) if u.phone_verified else None}


# ---------- sign-up: verify both ----------
class RegVerifyIn(BaseModel):
    ticket: str | None = Field(default=None, max_length=60)   # from register; for a client that sends no x-device-id
    email: str = Field(min_length=5, max_length=200)
    emailCode: str | None = Field(default=None, max_length=10); phoneCode: str | None = Field(default=None, max_length=10)
    birthDate: str | None = Field(default=None, max_length=10); name: str | None = Field(default=None, max_length=60); handle: str | None = Field(default=None, max_length=21)   # SP.own_details

@router.post("/auth/register/verify")
def register_verify(b: RegVerifyIn, req: Request, db: Session = Depends(get_db)):
    ip = client_ip(req); from . import signup_proof as SP
    enforce("otp_verify", f"reg:{b.email.strip().lower()}:{SP.device(req)}", ip=ip)   # per phone: a stranger can't use up the tries of whoever has the address
    SP.hold(db, b.email); mine = pending_signups(db, b.email, req, b.ticket)
    if not mine: raise HTTPException(400, "Invalid or expired code")
    # Each code is looked up by itself and both must belong to the same sign-up; nothing is written before both are right.
    er = pr = u = None
    if b.emailCode and any(not a.email_verified for a in mine): er, u = SP.by_code(db, [a for a in mine if not a.email_verified], purpose="reg_email", channel="email", code=b.emailCode)
    if b.phoneCode:
        of = [a for a in ([u] if u else mine) if a.phone and not a.phone_verified]
        if of:
            pr, v = SP.by_code(db, of, purpose="reg_phone", channel="sms", code=b.phoneCode)
            if not free_phone_from_pending(db, v.phone, v.id): raise HTTPException(409, "This number is already used by another account")
            u = v
    u = u or mine[0]
    # Nothing says whose sign-up it is: then both codes in one request, or nothing. Else typing the code a stranger's sign-up had mailed would prove the address for the stranger's.
    if SP.begun_here(db, u, req, b.ticket) != "sure" and u.phone and not (er and pr): db.rollback(); raise HTTPException(400, "Enter both codes together")
    if er: SP.own_details(db, u, req, b)      # the address proved for a sign-up not surely this phone's (no id, no ticket): its date, name and @ID are the prover's own
    if er or pr: SP.of_age(db, u)
    if er: SP.use(er); SP.proved(db, u, ip); audit(db, u.handle, "auth.otp_verified.email", "reg_email")
    if pr: SP.use(pr); u.phone_verified = True; audit(db, u.handle, "auth.otp_verified.sms", "reg_phone")
    # Nobody is signed in without a code proved now: somebody else's sign-up with the same number takes it off an unfinished one (free_phone_from_pending), and what is left would be "done".
    done = bool(er or pr) and u.email_verified and (u.phone_verified or not u.phone)
    if not done:
        db.commit(); return {"done": False, "emailVerified": u.email_verified, "phoneVerified": u.phone_verified}
    SP.room(db, u.email)
    SP.done(db, u); audit(db, u.handle, "auth.register_verified", "email+phone" if u.phone else "email")
    from .v2common import user_json
    from .routes_security import sign_in_or_challenge
    accounts = SP.theirs(db, u.email) if not SP.by_phone_only(u) and not SP.given_back(db, u) else [u]
    return sign_in_or_challenge(db, u, req, "sign-up codes", {"done": True, "user": {**user_json(u), "role": u.role}, "accounts": [user_json(a) for a in accounts], **login_extras(db, u)}, proved=True)

class ResendIn(BaseModel): ticket: str | None = Field(default=None, max_length=60); email: str = Field(min_length=5, max_length=200); channel: str = Field(pattern=r"^(email|sms)$")

@router.post("/auth/otp/resend")
def resend(b: ResendIn, req: Request, db: Session = Depends(get_db)):
    """Resend one channel's code for a pending sign-up. Unknown email: same answer, nothing sent."""
    ip = client_ip(req)
    enforce("otp_request", f"resend:{b.email.strip().lower()}", ip=ip)      # per address and per IP, before anything is looked up: the same answer for every address
    u = next(iter(pending_signups(db, b.email, req, b.ticket)), None)
    purpose = "reg_phone" if b.channel == "sms" else "reg_email"
    if u and (wait := resend_wait(db, u, purpose, b.channel)) > 0:
        raise HTTPException(429, f"Wait {wait} s before asking for a new code", headers={"Retry-After": str(wait)})
    if u and b.channel == "sms" and not u.phone: raise HTTPException(400, "This sign-up has no phone number")
    target = (u.phone if b.channel == "sms" else u.email) if u else b.email.strip().lower()
    return issue(db, u, channel=b.channel, purpose=purpose, target=target or "", identifier=b.email, ip=ip)


# ---------- add / change phone (signed in) ----------
class PhoneStartIn(BaseModel): phone: str = Field(min_length=6, max_length=24)

@router.post("/me/phone/start")
def phone_start(b: PhoneStartIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db), _su=Depends(require_step_up("phone_change", always=True))):
    """A number signs in by SMS. So a session alone can't put one on the account: it takes a recent sign-in or a confirmation, whatever security.stepUp says.
    Whoever holds the unlocked phone may still get a code on it: that's why the person is told of every new number (confirm)."""
    p = normalize_phone(b.phone)
    if not p: raise HTTPException(400, "Enter a valid mobile number")
    from . import phone_accounts as PA
    if p == u.phone and u.phone_verified: raise HTTPException(400, "That's already your verified number")
    enforce("otp_request", "phone:" + u.id)      # before anybody's number is looked up: the answer below says whether it has an account
    if not free_phone_from_pending(db, p, u.id, take=False) and not PA.on(db): raise HTTPException(409, PA.TAKEN)      # shared numbers on: the same answer whoever holds it. Taken only when its code comes back (confirm)
    if (wait := resend_wait(db, u, "change_phone", "sms")) > 0: raise HTTPException(429, f"Wait {wait} s before asking for a new code", headers={"Retry-After": str(wait)})
    return issue(db, u, channel="sms", purpose="change_phone", target=p, identifier=p, ip=client_ip(req))

class PhoneConfirmIn(BaseModel): code: str = Field(min_length=6, max_length=6)

@router.post("/me/phone/confirm")
def phone_confirm(b: PhoneConfirmIn, req: Request, u: M.User = Depends(current_user), sid: str | None = Depends(current_sid), db: Session = Depends(get_db)):
    db.scalar(select(M.User.id).where(M.User.id == u.id).with_for_update(key_share=True))      # the person first, then the code: as an email change and an erasure take them
    r = check(db, u, purpose="change_phone", channel="sms", code=b.code, ip=client_ip(req))
    from . import phone_accounts as PA
    if not r.target or not free_phone_from_pending(db, r.target, u.id):
        if r.target and PA.on(db): return PA.ask(db, u, r.target, client_ip(req))
        raise HTTPException(409, PA.TAKEN)
    old = u.phone if u.phone_verified else None; u.phone, u.phone_verified = r.target, True; PA.moved(db, u)
    from .routes_security import event
    event(db, u, "phone_changed" if old else "phone_added", mask_phone(r.target), client_ip(req))
    if old and old != r.target:
        from .routes_recovery import start_cooldown
        for x in db.scalars(select(M.OtpRequest).where(M.OtpRequest.user_id == u.id, M.OtpRequest.channel == "sms", M.OtpRequest.used_at.is_(None)).order_by(M.OtpRequest.id).with_for_update()): x.used_at = M.now_ms()   # a code on the old phone opens nothing
        start_cooldown(db, u.id, "phone changed")
        from .session_end import end      # every other device, as after an email change. This one stays: the released app takes no new sign-in from this answer
        from .routes_sealed import forget_device
        for x in end(db, u.id, keep=sid, by=sid): forget_device(db, u.id, x)
        if not sid: u.token_version = (u.token_version or 0) + 1      # a token from before sessions can't be told from the others
    if old != r.target:
        pause = "Every other device was signed out. Payouts pause for 72 hours as a safety check. " if old else ""
        db.add(M.Notice(user_id=u.id, kind="system", title="Your phone number changed" if old else "A phone number was added", body=f"You can now sign in with {mask_phone(r.target)}. {pause}If this wasn't you, open Speak Up → Account recovery now."))
    audit(db, u.handle, "account.phone_changed" if old else "account.phone_added", mask_phone(r.target)); db.commit()
    return {"phone": mask_phone(u.phone), "phoneVerified": True}

@router.get("/me/contact")
def my_contact(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .signup_proof import says_proved
    from .v2common import mask_email
    no = is_nomail(u.email)      # made by its number alone (access.emailRequiredAtSignup OFF): no address yet, the app asks to add one
    # the day after (features.addEmailReminder, OFF): Home shows one card asking for an address, so the account has a second way back in
    from .config_resolver import resolve
    late = no and (M.now_ms() - (u.created_at or 0)) >= REMIND_AFTER_MS and bool(resolve(db, u)["features"].get("addEmailReminder"))
    return {"email": "" if no else mask_email(u.email), "emailVerified": says_proved(db, u), "phone": mask_phone(u.phone) if u.phone else None, "phoneVerified": bool(u.phone_verified),
            **({"noEmail": True} if no else {}), **({"remindEmail": True} if late else {})}


# ---------- phone first (owner, 12 Dec): the number and its SMS code, then the details, the @ID last ----------
# One door for sign-in and sign-up. A number that has an account gets its sign-in code and is signed in. A new number gets a code that proves the number only
# (no account yet); proving it gives a ticket ("phoneProof") that /auth/register takes instead of sending a second SMS. Nothing of the sign-up engine is replaced.
PRE, PROOF_NS, PROOF_TTL_MS = "pre_phone", "signup_phone", 30 * 60_000
PRE_WRONG_PER_HOUR = 10

def idle_number(db: Session, u: M.User | None, req: Request | None) -> bool:
    """A recycled number (vibeloop10, medium): mobile numbers are given to new people after a long time unused, and for an account made by its number alone the SMS code is
    the only key. So such an account (no address, no two-step sign-in, not staff) that nobody used for limits.phoneOnlyIdleDays is not opened from a phone it was never on:
    the number goes the new-number way and, when that sign-up is made, the old account lets the number go (kept; staff can recover it). 0 days = never. A client that sends
    no device id counts as a phone it was never on."""
    if not u or not is_nomail(u.email): return False
    from .user_app import setting
    from .perms import STAFF_ROLES
    from .routes_security import mfa_on
    days = int(setting(db, "limits.phoneOnlyIdleDays") or 0)
    if days <= 0 or u.role in STAFF_ROLES or mfa_on(db, u): return False
    seen = db.scalar(select(func.max(M.AuthSession.last_seen)).where(M.AuthSession.user_id == u.id)) or 0
    if M.now_ms() - max(seen, u.last_seen_at or 0, u.created_at or 0) < days * 86_400_000: return False
    from .signup_proof import device
    d = device(req)
    return not (d and db.scalar(select(M.AuthSession.id).where(M.AuthSession.user_id == u.id, M.AuthSession.device_id == d).limit(1)))

def holds_money(db: Session, u: M.User) -> bool:
    """The old account of an idle number that has money in it (wallet, earnings, a payout on its way, a running paid plan) is never let go of silently: a wrong guess
    costs most there (vibeloop10). The person is sent to support instead."""
    from . import wallet, ledger
    if wallet.balance(db, u.id) > 0: return True
    b = ledger.balances(db, u.id, release=False)
    if any((b.get(k) or 0) > 0 for k in ("available", "pending", "held")): return True
    if db.scalar(select(M.Payout.id).where(M.Payout.creator_id == u.id, M.Payout.status.notin_(("paid", "rejected", "failed", "cancelled"))).limit(1)): return True
    return bool(db.scalar(select(M.Subscription.id).where(M.Subscription.user_id == u.id, M.Subscription.status == "active").limit(1)))
OLDER_MONEY = "This number has an older LoopVib account with money in it. Contact support to continue."
REMIND_AFTER_MS = 24 * 3600_000
NOMAIL = "phone.vibeloop.invalid"      # an account made by its number alone (access.emailRequiredAtSignup OFF) has this in place of an address; nothing is ever mailed to it

def nomail_address() -> str: return f"{secrets.token_hex(10)}@{NOMAIL}"
def is_nomail(email: str | None) -> bool: return (email or "").lower().endswith("@" + NOMAIL)

def phone_first_on(db: Session) -> None:
    from .config_resolver import resolve
    if not resolve(db, None)["features"].get("phoneFirstSignup"): raise HTTPException(404, "Not found")

def _proof_key(t: str) -> str:
    import hashlib; return hashlib.sha256(t.encode()).hexdigest()

def take_proof(db: Session, req: Request, token: str, phone: str | None) -> bool:
    """The ticket from /auth/phone/verify, once: for the number it was given for, on the phone that proved it, within 30 minutes. The phone is told by the client's X-Device-Id header: a client that sends none has no such tie, and the token alone decides (a bearer token). Deleted in the caller's transaction (a refused
    sign-up, say a taken @ID, rolls back and leaves it)."""
    from .signup_proof import device
    bad = HTTPException(400, "Verify your mobile number again")
    phone_first_on(db)
    row = db.scalar(select(M.KV).where(M.KV.ns == PROOF_NS, M.KV.key == _proof_key(token or "")).with_for_update())
    v = row.value if row and isinstance(row.value, dict) else None
    if not v or not phone or v.get("phone") != phone or v.get("exp", 0) < M.now_ms() or v.get("d", "") != device(req): raise bad
    if v.get("detach"):      # the number's old account was unused for long and this phone was never on it (idle_number): it lets the number go, and is kept
        old = db.get(M.User, v["detach"], with_for_update=True, populate_existing=True)
        if old and old.phone == phone and idle_number(db, old, req):
            old.phone, old.phone_verified = None, False; old.token_version = (old.token_version or 0) + 1
            from .session_end import drop_tokens; drop_tokens(db, old.id)      # its sign-ins have just ended: no phone of the old account gets another push
            if holds_money(db, old): raise HTTPException(409, OLDER_MONEY)
            audit(db, old.handle, "account.number_released", "unused number-only account; the number began a new account"); db.flush()
            if req is not None: req.state.older_account = True      # the new account is told once that support can bring the older one back
        elif old and old.phone == phone: raise bad      # it came back in the meantime: the number is its own again
    db.delete(row); return True

def finish_phone_only(db: Session, u: M.User, req: Request) -> dict:
    """access.emailRequiredAtSignup OFF: the proved number alone finishes the sign-up. The account is what signup_proof.by_phone_only describes (no proved address; it is asked to add one
    later). Age is asked as at every finish."""
    from . import signup_proof as SP
    from .v2common import user_json
    from .routes_security import sign_in_or_challenge
    SP.done(db, u, by_phone=True)      # the one place that finishes a sign-up; it asks the age and the switch again
    audit(db, u.handle, "auth.register_verified", "phone")
    return sign_in_or_challenge(db, u, req, "sign-up codes", {"done": True, "user": {**user_json(u), "role": u.role}, "accounts": [user_json(u)], "addEmail": True, **({"olderAccount": True} if getattr(getattr(req, "state", None), "older_account", False) else {}), **login_extras(db, u)}, proved=True)

class PhoneFirstIn(BaseModel):
    phone: str = Field(min_length=6, max_length=24); bot: dict | None = None; website: str | None = Field(default=None, max_length=200)

@router.post("/auth/phone/start")
def phone_first_start(b: PhoneFirstIn, req: Request, db: Session = Depends(get_db)):
    phone_first_on(db)
    from . import routes_identity as RI
    from .user_app import setting
    from .v2common import kill_on
    phone = normalize_phone(b.phone)
    if not phone: raise HTTPException(400, "Enter a valid mobile number (10 digits)")
    from .botcheck import check as bot_check
    from .sign_in_masters import need_way; need_way(db, "sms")      # owner 14 Dec: the SMS code has its own switch; the same answer for every number
    bot_check(db, req, b.bot, b.website, None)      # for every number, before anything depends on whether it has an account (vibeloop10: else the refusal told which numbers are registered)
    acct = RI.resolve(db, phone); idle = idle_number(db, acct, req)
    if acct and not idle: return RI.otp_request(RI.OtpReqIn(identifier=phone), req, db)      # it has an account: its sign-in code, as before
    ip = client_ip(req)
    # Sign-ups shut, or the number is held by a sign-up that proved it this week: the same answer and no SMS, as for any number that can't be told about
    shut = kill_on(db, "signups") or not setting(db, "access.signupOpen")
    open_ = not shut and (idle or free_phone_from_pending(db, phone, take=False))
    if not open_:
        from . import sms_track; sms_track.skipped(db, "signups_shut" if shut else "held")      # 20 Dec (live logs): counted for staff, never per number
        return issue(db, None, channel="sms", purpose=PRE, target=phone, identifier=phone, ip=ip)
    from .routes_identity import otp_hash, OTP_TTL_MS
    from .config import DEMO_OTP
    try: enforce("register", f"tel:{phone}", ip=ip); enforce("otp_request", phone, ip=ip); enforce_daily("otp_send", phone); enforce_daily("otp_send_sms", phone, ip=ip)
    except HTTPException: RI.log_limited(db, phone, ip); raise
    if (wait := _pre_wait(db, phone)) > 0: raise HTTPException(429, f"Wait {wait} s before asking for a new code", headers={"Retry-After": str(wait)})
    sms_total(db)
    for old in db.scalars(select(M.OtpRequest).where(M.OtpRequest.user_id == None, M.OtpRequest.identifier == phone, M.OtpRequest.purpose == PRE, M.OtpRequest.used_at == None)):  # noqa: E711
        old.used_at = M.now_ms()
    fixed = review_login(db, phone)
    code = fixed or f"{secrets.randbelow(10**6):06d}"
    r = M.OtpRequest(user_id=None, identifier=phone, ip=ip, expires_at=M.now_ms() + OTP_TTL_MS, channel="sms", purpose=PRE, target=phone)
    db.add(r); db.flush(); r.code_hash = otp_hash(r.id, code); db.commit()
    sent = True if fixed else deliver(db, "sms", phone, "", code)
    if sent is False and not DEMO_OTP: raise HTTPException(503, SMS_FAIL, headers={"Retry-After": "60"})      # 26 Dec: said here too, as in issue(); it was "sent" even when the SMS was refused
    out = {"sent": True, "channel": "sms", "to": mask_phone(phone), "expiresIn": OTP_TTL_MS // 1000, "resendIn": resend_sec(db)}
    if DEMO_OTP:
        from .demo_codes import number_shown; out["demoCode"] = number_shown(db, acct, code)      # the real code only where there is no account to protect
    return out

def _pre_wait(db: Session, phone: str) -> int:
    from .routes_identity import OTP_TTL_MS
    last = db.scalar(select(M.OtpRequest.expires_at).where(M.OtpRequest.user_id == None, M.OtpRequest.identifier == phone, M.OtpRequest.purpose == PRE,  # noqa: E711
                                                           M.OtpRequest.code_hash != None).order_by(M.OtpRequest.at.desc()).limit(1))  # noqa: E711
    return max(0, (last - OTP_TTL_MS + resend_sec(db) * 1000 - M.now_ms()) // 1000 + 1) if last else 0

class PhoneFirstVerifyIn(BaseModel): phone: str = Field(min_length=6, max_length=24); code: str = Field(min_length=1, max_length=10)

@router.post("/auth/phone/verify")
def phone_first_verify(b: PhoneFirstVerifyIn, req: Request, db: Session = Depends(get_db)):
    phone_first_on(db)
    from . import routes_identity as RI
    from .routes_identity import otp_hash, OTP_MAX_ATTEMPTS
    from .signup_proof import device
    from .user_app import setting
    phone = normalize_phone(b.phone)
    if not phone: raise HTTPException(400, "Enter a valid mobile number (10 digits)")
    acct = RI.resolve(db, phone); idle = idle_number(db, acct, req)
    if acct and not idle: return RI.otp_verify(RI.OtpVerifyIn(identifier=phone, code=b.code), req, db)      # an account: signed in (or its second step), as before
    ip = client_ip(req); enforce("otp_verify", f"pre:{phone}", ip=ip)
    bad = HTTPException(400, "Invalid or expired code")
    # wrong tries are counted per code row, and a new code starts a new row: across this number's rows, ten in an hour and no more (vibeloop10)
    wrong = db.scalar(select(func.coalesce(func.sum(M.OtpRequest.attempts), 0)).where(M.OtpRequest.user_id == None, M.OtpRequest.identifier == phone, M.OtpRequest.purpose == PRE,  # noqa: E711
                                                                                      M.OtpRequest.at > M.now_ms() - 3600_000)) or 0
    if wrong >= PRE_WRONG_PER_HOUR: raise HTTPException(429, "Too many wrong attempts. Try again in an hour.")
    r = db.scalar(select(M.OtpRequest).where(M.OtpRequest.user_id == None, M.OtpRequest.identifier == phone, M.OtpRequest.purpose == PRE, M.OtpRequest.code_hash != None)  # noqa: E711
                  .order_by(M.OtpRequest.at.desc(), M.OtpRequest.id.desc()).limit(1).with_for_update().execution_options(populate_existing=True))
    if not r or r.used_at or r.expires_at < M.now_ms(): raise bad
    if r.attempts >= OTP_MAX_ATTEMPTS: raise HTTPException(429, "Too many wrong attempts — request a new code")
    code = (b.code or "").strip()
    if not (len(code) == 6 and code.isascii() and code.isdigit() and hmac.compare_digest(otp_hash(r.id, code), r.code_hash)):
        r.attempts += 1; db.commit()
        raise (HTTPException(429, "Too many wrong attempts — request a new code") if r.attempts >= OTP_MAX_ATTEMPTS else bad)
    r.used_at, r.verified = M.now_ms(), True
    if acct and idle and holds_money(db, acct):      # told only to whoever proved the number
        audit(db, acct.handle, "account.number_release_refused", "idle number-only account holds money; sent to support"); db.commit()
        raise HTTPException(409, OLDER_MONEY)
    t = secrets.token_urlsafe(32)
    for old in db.scalars(select(M.KV).where(M.KV.ns == PROOF_NS).limit(50)):      # tickets nobody used: the oldest fifty are looked at each time one is made
        if not isinstance(old.value, dict) or old.value.get("exp", 0) < M.now_ms(): db.delete(old)
    db.add(M.KV(ns=PROOF_NS, key=_proof_key(t), value={"phone": phone, "d": device(req), "exp": M.now_ms() + PROOF_TTL_MS, **({"detach": acct.id} if acct and idle else {})}))
    db.commit()
    return {"signup": True, "phoneProof": t, "expiresIn": PROOF_TTL_MS // 1000, "emailRequired": bool(setting(db, "access.emailRequiredAtSignup"))}
