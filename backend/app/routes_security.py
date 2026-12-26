"""Login safety: sessions & devices, two-factor (TOTP) with recovery codes, new-device alerts, account activity.

Admin switches (User App Settings → Global):
  security.twoFactor        users may turn on 2FA; when off, sign-in skips the 2FA step and setup is refused
  security.newDeviceAlerts  push + activity entry when an account signs in on a device it hasn't used before
  security.sessionList      users can see and sign out their devices
"""
import base64, hashlib, hmac, re, secrets, struct, time
from urllib.parse import quote
import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Header
from pydantic import BaseModel, Field
from sqlalchemy import select, func, update
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .config import APPROVAL_SECRET, OTP_SECRET
from .crypto_store import encrypt, decrypt
from .ratelimit import enforce, client_ip
from .security import auth_of, make_access, current_user, current_sid, require, audit
from .v2common import mask_ip

router = APIRouter()
from .perms import perm
from .stepup import require_step_up
STAFF = perm("security")
from .config_resolver import BASE as _BASE  # noqa: E402
from .feature_registry import META as _META  # noqa: E402
_BASE["features"].setdefault("activityChanges", False); _META["activityChanges"] = ("core", "vibeloop8", "normal", [])      # 26 Dec UX gap 14: profile and settings changes in My activity
MFA_TICKET_SEC = 300
RECOVERY_COUNT = 10

MFA_WRONG_A_DAY = 20   # audit 12 Dec: wrong second-factor codes per account in a day; the 15-minute limit alone allowed hundreds
MFA_ALERT_AFTER = 3  # wrong second-factor codes within an hour before the owner is alerted (push + notice)

def ua(db: Session, path: str):
    from .user_app import setting
    return setting(db, path)

# ---------- TOTP (RFC 6238, SHA-1, 30 s, 6 digits) ----------
def new_secret() -> str: return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")

def totp_at(secret: str, step: int) -> str:
    key = base64.b32decode(secret + "=" * (-len(secret) % 8))
    h = hmac.new(key, struct.pack(">Q", step), hashlib.sha1).digest()
    o = h[-1] & 0x0F
    return f"{(struct.unpack('>I', h[o:o + 4])[0] & 0x7FFFFFFF) % 1_000_000:06d}"

def totp_match(secret: str, code: str, now: float | None = None) -> int | None:
    """Matching time step (±1 step drift) or None."""
    if not (len(code) == 6 and code.isdigit()): return None
    step = int((now or time.time()) // 30)
    for s in (step, step - 1, step + 1):
        if hmac.compare_digest(totp_at(secret, s), code): return s
    return None

def rc_hash(code: str) -> str:
    return hmac.new(OTP_SECRET, ("rc:" + code.replace("-", "").lower()).encode(), hashlib.sha256).hexdigest()

def new_recovery_codes(db: Session, u: M.User) -> list[str]:
    db.query(M.RecoveryCode).filter(M.RecoveryCode.user_id == u.id).delete()
    out = []
    for _ in range(RECOVERY_COUNT):
        raw = secrets.token_hex(4) + secrets.token_hex(4)
        code = f"{raw[:4]}-{raw[4:8]}-{raw[8:12]}-{raw[12:]}"
        db.add(M.RecoveryCode(user_id=u.id, code_hash=rc_hash(code))); out.append(code)
    return out

TOTP_NS = "totpUsed"
ONCE = "Each authenticator code works once: if you have just used one, wait for the next."   # said for every refusal, so it doesn't tell whether the code was right

def use_totp(db: Session, u: M.User, code: str) -> bool:
    """The one check for an authenticator code. It uses the code up: that step and every older one are refused from then on, in every place and for
    every request, also for two at the same moment (one statement; the second waits for the first). Kept in its own row, because u.settings is
    written as a whole by many requests and an older copy would bring the code back. The caller commits."""
    from sqlalchemy import BigInteger, case, cast
    from sqlalchemy.dialects.postgresql import insert
    secret = decrypt(u.totp_secret) if u.totp_secret else None
    step = totp_match(secret, (code or "").strip()) if secret else None
    if step is None or (u.settings or {}).get("totpLastStep", -1) >= step: return False      # read for codes used before this row existed; not written any more
    had = M.KV.value["step"].as_string()
    q = insert(M.KV).values(ns=TOTP_NS, key=u.id, value={"step": step})
    q = q.on_conflict_do_update(index_elements=[M.KV.ns, M.KV.key], set_={"value": {"step": step}}, where=case((had.regexp_match("^[0-9]{1,15}$"), cast(had, BigInteger) < step), else_=False))   # a damaged row refuses
    return db.scalar(q.returning(M.KV.key)) is not None      # a row comes back only if it was written; the driver gives no rowcount for this statement

def clear_second_factor(db: Session, u: M.User):
    """Staff reset: off, and the used-step row goes too, so a damaged one can't lock the person out."""
    from .private_account import fresh_settings
    fresh_settings(db, u, staff=True)      # the row is ours and the settings read anew before the PIN is taken out of them
    u.totp_secret = None; u.mfa_required = False
    if "totpPin" in (u.settings or {}): u.settings = {k: v for k, v in u.settings.items() if k != "totpPin"}      # the two-step PIN too
    if row := db.get(M.KV, (TOTP_NS, u.id)): db.delete(row)

def check_second_factor(db: Session, u: M.User, code: str) -> str | None:
    """'totp' | 'recovery' when the code is valid (and consumes it), else None. A TOTP step is accepted once."""
    code = (code or "").strip()
    if use_totp(db, u, code): return "totp"
    if len(code.replace("-", "")) == 16:
        r = db.scalar(select(M.RecoveryCode).where(M.RecoveryCode.user_id == u.id, M.RecoveryCode.code_hash == rc_hash(code), M.RecoveryCode.used_at == None))  # noqa: E711
        if r and db.execute(update(M.RecoveryCode).where(M.RecoveryCode.id == r.id, M.RecoveryCode.used_at == None).values(used_at=M.now_ms())).rowcount == 1: return "recovery"  # noqa: E711
    return None

def authenticator_on(db: Session, u: M.User) -> bool:
    """An authenticator app is this person's second step. Where only a rotating code may prove an account (a new phone, phone_accounts), ask this, not mfa_on."""
    from .perms import STAFF_ROLES
    return bool(u.totp_secret) and (u.role in STAFF_ROLES or bool(ua(db, "security.twoFactor")))

def mfa_on(db: Session, u: M.User) -> bool:
    """A second step is asked at sign-in: the authenticator, or the two-step PIN."""
    return authenticator_on(db, u) or pin_on(db, u)      # no setting turns off the second step of staff and the owner

# R163 (owner, 4 Dec): a two-step PIN for everybody, beside the authenticator (features.twoStepPin, OFF). Six digits, asked after the password (or a sign-in
# code) on the same ticket as the authenticator code, with its limits and its "somebody is guessing" alert. Kept as a password hash in settings.totpPin
# ("totp…" keys are server-only: never echoed, never exported). Switched off: not asked; what was set stays, so switching on again brings it back.
from .config_resolver import BASE as _BASE  # noqa: E402
from .feature_registry import META as _META  # noqa: E402
_BASE["features"].setdefault("twoStepPin", False); _META["twoStepPin"] = ("core", "vibeloop2", "normal", [])

def pin_on(db: Session, u: M.User) -> bool:
    """A PIN the person set is asked whatever the switch says now (R152: no OFF takes away a lock somebody chose); the switch decides only whether
    new ones can be set. Never instead of an authenticator, and never for staff: they keep the rotating code."""
    from .perms import STAFF_ROLES
    return isinstance((u.settings or {}).get("totpPin"), str) and not u.totp_secret and u.role not in STAFF_ROLES

def pin_ok(db: Session, u: M.User, code: str) -> bool:
    """The PIN as the second step of a sign-in only (/auth/mfa/verify): never at step-up, a reset or anything else that asks check_second_factor."""
    from .private_account import fresh_settings
    fresh_settings(db, u)      # the row is ours and the settings read anew BEFORE the PIN is read (test_settings_lock): a re-store below can't overwrite a newer save
    code = (code or "").strip()
    if not (pin_on(db, u) and code.isdigit() and len(code) == 6): return False
    from .security import hash_password, verify_password
    from .hmac_keys import macs, verify_rotating
    ok, again = verify_rotating("two-step-pin", code.encode(), lambda m: verify_password(m, u.settings["totpPin"]))
    if ok and again: u.settings = {**u.settings, "totpPin": hash_password(macs("two-step-pin", code.encode())[0])}      # matched under HMAC_ROOT_KEY_PREVIOUS: stored again with the current root
    return ok

def _peppered(pin: str) -> str:
    """Six digits are a million tries: a copy of the database alone mustn't be enough to find them, so the hash is over a keyed MAC (vibeloop2 bg).
    During a root rotation the previous root still matches (hmac_keys.verify_rotating)."""
    from .hmac_keys import macs
    return macs("two-step-pin", pin.encode())[0]

# ---------- sessions & events ----------
def event(db: Session, u: M.User, kind: str, detail: str = "", ip: str = ""):
    db.add(M.SecurityEvent(user_id=u.id, kind=kind, detail=detail[:300], ip=mask_ip(ip) if ip else ""))

ANDROID = {21: "5", 22: "5.1", 23: "6", 24: "7", 25: "7.1", 26: "8", 27: "8.1", 28: "9", 29: "10", 30: "11", 31: "12", 32: "12", 33: "13", 34: "14", 35: "15", 36: "16", 37: "17"}
def plain_device(name: str | None) -> str:
    """Apps up to Dec 2026 send the number programmers use ("V2058 (Android 33)"), and older rows keep it: the owner knows the phone as Android 13."""
    return re.sub(r"\(Android (\d\d)\)", lambda m: f"(Android {ANDROID.get(int(m[1]), m[1])})", name or "")

# What a change is called in My activity: words only, never the value. The app says each word in the person's language.
_PROFILE_WORDS = {"name": "name", "social_bio": "bio", "chat_bio": "bio", "avatar_social": "photo", "avatar_chat": "photo", "cover": "cover", "profile_video": "photo",
                  "links": "links", "tagline": "bio", "pronouns": "bio", "state": "place", "country": "place", "city": "place",
                  "social_private": "privacy", "last_seen_visible": "privacy", "who_can_message": "privacy", "chat_read_receipts": "privacy", "hidden": "privacy"}
CHANGE_MERGE_MS = 10 * 60_000      # several saves close together are one line

def change_word(kind: str, key: str) -> str:
    k = str(key)
    if kind == "profile_change": return _PROFILE_WORDS.get(k, "other")
    low = k.lower()
    return "bio" if low == "bio" else "privacy" if "privacy" in low or "private" in low else "notifications" if "notif" in low or "push" in low or "quiet" in low else "language" if low.startswith("lang") else "other"

def changed(db: Session, u: M.User, kind: str, keys) -> None:
    """A profile or settings save, for My activity beside the sign-ins (features.activityChanges, OFF). No new table: one security_events row;
    saves within CHANGE_MERGE_MS join the line before. The caller commits."""
    from .realtime import feature
    if kind not in ("profile_change", "settings_change") or not feature(db, u, "activityChanges"): return
    words = {change_word(kind, k) for k in keys or ()}
    if not words: return
    last = db.scalar(select(M.SecurityEvent).where(M.SecurityEvent.user_id == u.id).order_by(M.SecurityEvent.at.desc(), M.SecurityEvent.id.desc()).limit(1))
    if last and last.kind == kind and M.now_ms() - (last.at or 0) < CHANGE_MERGE_MS:
        last.detail = ",".join(sorted(set(filter(None, (last.detail or "").split(","))) | words))[:300]; last.at = M.now_ms(); return
    event(db, u, kind, ",".join(sorted(words)))

def device_of(req: Request) -> tuple[str, str]:
    did = (req.headers.get("x-device-id") or "").strip()[:64]
    name = (req.headers.get("x-device-name") or req.headers.get("user-agent") or "Unknown device").strip()[:120]
    if not did: did = "ua-" + hashlib.sha256(name.encode()).hexdigest()[:24]
    return did, plain_device(name)

def start_session(db: Session, u: M.User, req: Request, how: str, proved: bool = False, stay: bool = False) -> str:
    """Create the session row, log the sign-in, alert on a new device. Returns the access token. Caller commits.
    proved: the person just proved who they are (password, code, Google, second step). Not: an e-mail change, a device that vouches.
    stay: they were signed in on this device already (an e-mail change), so a blocked device doesn't stop it."""
    if not stay: from .device_block import refuse; refuse(db, u, device_of(req)[0])
    from .routes_deactivate import reactivate
    reactivate(db, u, how)   # a self-deactivated account becomes visible again on its next full sign-in (as the deactivate branch wrote and tested it)
    did, name = device_of(req); ip = client_ip(req)
    seen = db.scalar(select(func.count()).select_from(M.AuthSession).where(M.AuthSession.user_id == u.id, M.AuthSession.device_id == did))
    first_ever = not db.scalar(select(func.count()).select_from(M.AuthSession).where(M.AuthSession.user_id == u.id))
    s = M.AuthSession(user_id=u.id, device_id=did, device_name=name, ip=mask_ip(ip))
    if how.startswith("company"): from .enterprise_sso import new_sid; s.id = new_sid(db, u)      # opens the company's part of the Ads website only
    db.add(s); db.flush()
    event(db, u, "sign_in", f"{name} · {how}", ip)
    if not seen and not first_ever and ua(db, "security.newDeviceAlerts"):
        event(db, u, "new_device", name, ip)
        db.add(M.Notice(user_id=u.id, kind="system", title="New sign-in to your account", body=f"{name}. Not you? Open Settings → Devices and sign it out.", route="Devices"))
        try:
            from .push import queue
            from .session_end import after_commit
            after_commit(db, queue, u.id, "security", "New sign-in to your account", f"{name}. Not you? Open Settings → Devices and sign it out.", {"route": "Devices"}, force=True)
        except Exception: pass
    return make_access(u, s.id, int(time.time()) if proved else None)

def sign_in_or_challenge(db: Session, u: M.User, req: Request, how: str, extra: dict | None = None, proved: bool = False) -> dict:
    """Shared by every sign-in path. With 2FA on, returns a short-lived ticket instead of a token. An unfinished account without a date of birth and 18 gets neither, a password doesn't help (staff: see may_sign_in)."""
    from .review_account import sign_in as _review; _review(db, u, how)
    from .signup_proof import may_sign_in
    may_sign_in(db, u)
    if mfa_on(db, u):
        exp = int(time.time()) + MFA_TICKET_SEC
        ticket = jwt.encode({"sub": u.id, "act": "mfa", "how": how, "tv": u.token_version or 0, "exp": exp}, APPROVAL_SECRET, "HS256")
        db.commit()
        return {"mfaRequired": True, "mfaTicket": ticket, "expiresIn": MFA_TICKET_SEC, "method": "totp" if u.totp_secret else "pin"}
    tok = start_session(db, u, req, how, proved)
    from .refresh_tokens import end_code, issue, sid_of
    rt = issue(db, u, sid_of(tok), auth_of(tok)); db.commit()
    return {"token": tok, "refreshToken": rt, "endCode": end_code(db, sid_of(tok)), **(extra or {})}

# ---------- 2FA endpoints ----------
class MfaIn(BaseModel): ticket: str = Field(min_length=10, max_length=2000); code: str = Field(min_length=6, max_length=24)
@router.post("/auth/mfa/verify")
def mfa_verify(b: MfaIn, req: Request, db: Session = Depends(get_db)):
    try: data = jwt.decode(b.ticket, APPROVAL_SECRET, ["HS256"])
    except jwt.PyJWTError: raise HTTPException(401, "Sign-in expired — start again")
    if data.get("act") != "mfa": raise HTTPException(401, "Sign-in expired — start again")
    u = db.get(M.User, str(data["sub"]))
    from .routes_deactivate import refused
    code = data.get("how") in ("email code", "phone code")      # a suspended person signs in with a code (routes_identity.resolve): that session opens appeals, standing, export and deletion only
    if not u or refused(u) and not code or data.get("tv", 0) != (u.token_version or 0): raise HTTPException(401, "Sign-in expired — start again")
    enforce("mfa_verify", u.id, ip=client_ip(req))
    from .review_account import sign_in as _review; _review(db, u, str(data.get("how") or ""), data.get("tv", 0))      # this door makes its own session; the ticket's version is compared after the wait
    from . import signup_proof as SP
    if not u.verified:
        asked = u.email; SP.hold(db, asked, u.id)   # the accounts first, then the code rows; read again: a first proof may have ended what this ticket was made for
        if (u.settings or {}).get("deletedAt") or u.suspended or u.email != asked or data.get("tv", 0) != (u.token_version or 0): raise HTTPException(401, "Sign-in expired — start again")
    if (db.scalar(select(func.count()).select_from(M.SecurityEvent).where(M.SecurityEvent.user_id == u.id, M.SecurityEvent.kind == "mfa_failed", M.SecurityEvent.at > M.now_ms() - 86_400_000)) or 0) >= MFA_WRONG_A_DAY:
        raise HTTPException(429, "Too many wrong codes today. Try again tomorrow, or use account recovery.", headers={"Retry-After": "3600"})   # audit 12 Dec
    how = check_second_factor(db, u, b.code) or ("pin" if pin_ok(db, u, b.code) else None)
    if not how:
        event(db, u, "mfa_failed", "", client_ip(req)); db.flush()
        recent = db.scalar(select(func.count()).select_from(M.SecurityEvent).where(M.SecurityEvent.user_id == u.id, M.SecurityEvent.kind == "mfa_failed",
                                                                            M.SecurityEvent.at > M.now_ms() - 3_600_000)) or 0
        if recent == MFA_ALERT_AFTER:  # once per burst: someone has the password and is guessing the second factor
            db.add(M.Notice(user_id=u.id, kind="system", title="Someone is trying to sign in to your account",
                            body="Your password was right but the second-factor code was wrong several times. If this wasn't you, change your password and sign out other devices."
                            , route="Devices"))
            try:
                from .push import queue
                queue(u.id, "security", "Failed sign-in attempts", "Several wrong 2-step codes. Not you? Open Settings → Devices.", {"route": "Devices"}, force=True)
            except Exception: pass
        db.commit()
        raise HTTPException(400, f"Wrong code. {ONCE}")
    if how == "recovery": event(db, u, "recovery_code_used", "", client_ip(req))
    SP.may_sign_in(db, u)      # also for a ticket from a password, which finishes nothing (or one given before this rule); refused, the code stays unused
    SP.confirmed(db, u, str(data.get("how")))
    tok = start_session(db, u, req, f"{data.get('how', 'code')} + {how}", proved=True); audit(db, u.handle, "auth.mfa_login")
    from .refresh_tokens import end_code, issue, sid_of
    rt = issue(db, u, sid_of(tok), auth_of(tok)); db.commit()
    from .v2common import user_json
    accounts = SP.theirs(db, u.email) if not SP.by_phone_only(u) and not SP.given_back(db, u) else [u]
    left = db.scalar(select(func.count()).select_from(M.RecoveryCode).where(M.RecoveryCode.user_id == u.id, M.RecoveryCode.used_at == None))  # noqa: E711
    return {"token": tok, "refreshToken": rt, "endCode": end_code(db, sid_of(tok)), "user": {**user_json(u), "role": u.role}, "accounts": [user_json(a) for a in accounts], "recoveryCodesLeft": left}

@router.get("/me/2fa")
def mfa_status(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    left = db.scalar(select(func.count()).select_from(M.RecoveryCode).where(M.RecoveryCode.user_id == u.id, M.RecoveryCode.used_at == None))  # noqa: E711
    return {"available": bool(ua(db, "security.twoFactor")), "enabled": bool(u.totp_secret), "recoveryCodesLeft": left}

@router.post("/me/2fa/setup")
def mfa_setup(authorization: str = Header(default=""), x_step_up: str = Header(default=""), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A session alone (a phone left open) can't turn it on: the person would be locked out of their own account. Whatever security.stepUp says."""
    if not ua(db, "security.twoFactor"): raise HTTPException(403, "Two-factor sign-in is not available right now")
    from . import stepup
    if not u.totp_secret and not stepup.fresh(authorization) and not (x_step_up and stepup._token_ok(x_step_up, u, "two_factor")):
        raise HTTPException(401, {"code": "step_up_required", "scope": "two_factor", "methods": stepup.methods(db, u), "message": "Confirm it's you to continue"})
    db.refresh(u, attribute_names=["settings", "totp_secret"], with_for_update=True)
    if (u.settings or {}).get("deletedAt"): db.rollback(); raise HTTPException(401, "This account has been deleted")   # erased while this waited
    if u.totp_secret: raise HTTPException(409, "Two-factor is already on")
    secret = new_secret(); st = dict(u.settings or {}); st["totpPending"] = encrypt(secret); u.settings = st; db.commit()
    label = quote(f"LoopVib:{u.handle}")
    return {"secret": secret, "otpauth": f"otpauth://totp/{label}?secret={secret}&issuer=LoopVib&digits=6&period=30"}

class CodeIn(BaseModel): code: str = Field(min_length=6, max_length=24)
@router.post("/me/2fa/enable")
def mfa_enable(b: CodeIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    enforce("mfa_verify", u.id, ip=client_ip(req))
    db.refresh(u, attribute_names=["settings", "totp_secret"], with_for_update=True)      # settings are written whole below: from the newest copy, and nobody else meanwhile
    if (u.settings or {}).get("deletedAt"): db.rollback(); raise HTTPException(401, "This account has been deleted")   # erased while this waited
    if u.totp_secret: raise HTTPException(409, "Two-factor is already on")      # a setup begun before must not replace a working secret
    st = dict(u.settings or {}); pending = decrypt(st.get("totpPending"))
    if not pending: raise HTTPException(400, "Start setup first")
    step = totp_match(pending, b.code.strip())
    if step is None: raise HTTPException(400, "Wrong code — check your authenticator app's time")
    st.pop("totpPending", None); st["totpLastStep"] = step; u.settings = st
    from .kvutil import kv_put; kv_put(db, TOTP_NS, u.id, {"step": step})   # the code that switched it on can't sign in. It may lower the step: only for a NEW secret (409 above, under the lock, while one is on)
    u.totp_secret = encrypt(pending); u.mfa_required = True
    codes = new_recovery_codes(db, u)
    event(db, u, "2fa_on", "", client_ip(req)); audit(db, u.handle, "security.2fa_on"); db.commit()
    return {"enabled": True, "recoveryCodes": codes}

@router.post("/me/2fa/disable")
def mfa_disable(b: CodeIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    enforce("mfa_verify", u.id, ip=client_ip(req))
    if not u.totp_secret: return {"enabled": False}
    if not check_second_factor(db, u, b.code): raise HTTPException(400, f"Wrong code. {ONCE}")
    u.totp_secret = None; u.mfa_required = False
    db.query(M.RecoveryCode).filter(M.RecoveryCode.user_id == u.id).delete()
    event(db, u, "2fa_off", "", client_ip(req)); audit(db, u.handle, "security.2fa_off"); db.commit()
    return {"enabled": False}

@router.post("/me/2fa/recovery-codes")
def mfa_new_codes(b: CodeIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    enforce("mfa_verify", u.id, ip=client_ip(req))
    if not u.totp_secret: raise HTTPException(400, "Two-factor is off")
    if not check_second_factor(db, u, b.code): raise HTTPException(400, f"Wrong code. {ONCE}")
    codes = new_recovery_codes(db, u); event(db, u, "recovery_codes_new", "", client_ip(req)); db.commit()
    return {"recoveryCodes": codes}

# ---------- sessions ----------
def session_json(s: M.AuthSession, cur: str | None) -> dict:
    return {"id": s.id, "device": plain_device(s.device_name), "ip": s.ip, "createdAt": s.created_at, "lastSeen": s.last_seen, "current": s.id == cur}

@router.get("/me/sessions")
def my_sessions(u: M.User = Depends(current_user), sid: str | None = Depends(current_sid), db: Session = Depends(get_db)):
    if not ua(db, "security.sessionList"): raise HTTPException(403, "Device list is turned off")
    rows = db.scalars(select(M.AuthSession).where(M.AuthSession.user_id == u.id, M.AuthSession.revoked_at == None).order_by(M.AuthSession.last_seen.desc()).limit(50)).all()  # noqa: E711
    from .trusted_devices import TRUSTED, on as offered, trusted
    keep = set(trusted(u)) if offered(db, TRUSTED) else None      # only while trusting a device is offered, and only for a device that can be told apart
    return {"items": [{**session_json(s, sid), **({"trusted": s.device_id in keep} if keep is not None and s.device_id else {})} for s in rows]}

@router.delete("/me/sessions/{ses_id}")
def revoke_session(ses_id: str, req: Request, u: M.User = Depends(current_user), sid: str | None = Depends(current_sid), db: Session = Depends(get_db)):
    s = db.get(M.AuthSession, ses_id)
    if not s or s.user_id != u.id or s.revoked_at: raise HTTPException(404, "No such device")
    from .session_end import end; end(db, u.id, [s.id]); event(db, u, "session_revoked", s.device_name, client_ip(req))
    from .routes_sealed import forget_device; forget_device(db, u.id, s.id)   # #54: a revoked device's encryption keys go too
    if s.id != sid: from .e2ee_ready import signed_out; signed_out(db, u.id, [s.id])
    db.commit()
    return {"ok": True, "signedOutSelf": ses_id == sid}

@router.post("/me/sessions/revoke-others")
def revoke_others(req: Request, u: M.User = Depends(current_user), sid: str | None = Depends(current_sid), db: Session = Depends(get_db)):
    from .session_end import end
    from .routes_sealed import forget_device
    ended = end(db, u.id, keep=sid, by=sid); n = len(ended)
    for x in ended: forget_device(db, u.id, x)
    from .e2ee_ready import signed_out; signed_out(db, u.id, ended)
    if not sid: u.token_version = (u.token_version or 0) + 1  # legacy token without a session: fall back to logout-all
    event(db, u, "sessions_revoked", f"{n} device(s)", client_ip(req)); db.commit()
    return {"ok": True, "revoked": n}

class LogoutIn(BaseModel): pushToken: str | None = Field(default=None, max_length=300)
@router.post("/auth/logout")
def logout(b: LogoutIn | None = None, u: M.User = Depends(current_user), sid: str | None = Depends(current_sid), db: Session = Depends(get_db)):
    """Ends this session. With the phone's push token, that phone also stops getting this account's push messages."""
    from .session_end import end; end(db, u.id, [sid] if sid else [], tell=False)
    if b and b.pushToken:
        from sqlalchemy import delete as _del
        db.execute(_del(M.PushToken).where(M.PushToken.token == b.pushToken, M.PushToken.user_id == u.id))
    db.commit()
    return {"ok": True}

# ---------- activity ----------
@router.get("/me/security-events")
def my_events(limit: int = 50, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(M.SecurityEvent).where(M.SecurityEvent.user_id == u.id).order_by(M.SecurityEvent.at.desc()).limit(max(1, min(limit, 200)))).all()
    return {"items": [{"id": e.id, "at": e.at, "kind": "Wrong password" if e.kind == "password_wrong" else e.kind, "detail": plain_device(e.detail), "ip": e.ip} for e in rows]}

# ---------- admin ----------
def looked(db: Session, a: M.User, what: str, uid: str) -> None:
    """A staff person opened somebody's data: written to the history, once an hour for the same person and page (a reload doesn't flood it)."""
    last = db.scalar(select(M.Audit.at).where(M.Audit.actor == a.handle, M.Audit.action == what, M.Audit.detail == uid).order_by(M.Audit.at.desc()).limit(1))
    if not last or M.now_ms() - last > 3_600_000: audit(db, a.handle, what, uid); db.commit()

@router.get("/admin/users/{uid}/security")
def admin_user_security(uid: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    u = db.get(M.User, uid)
    if not u: raise HTTPException(404, "No such user")
    ses = db.scalars(select(M.AuthSession).where(M.AuthSession.user_id == uid, M.AuthSession.revoked_at == None).order_by(M.AuthSession.last_seen.desc()).limit(50)).all()  # noqa: E711
    looked(db, a, "users.security.view", uid)
    ev = db.scalars(select(M.SecurityEvent).where(M.SecurityEvent.user_id == uid).order_by(M.SecurityEvent.at.desc()).limit(50)).all()
    from . import activity as A
    from .staff_news import failed_tries
    S = M.AuthSession; t = A.today()
    past = db.scalars(select(S).where(S.user_id == uid).order_by(S.created_at.desc()).limit(50)).all()      # every sign-in we still keep, ended ones too
    return {"history": [{**session_json(s, None), "endedAt": s.revoked_at} for s in past], "failed30": failed_tries(db, [uid], M.now_ms() - 30 * 86_400_000).get(uid, 0),
            "activeDays30": db.scalar(select(func.count()).select_from(A.ActiveDay).where(A.ActiveDay.user_id == uid, A.ActiveDay.day >= A.day_add(t, -29))) or 0,
            "twoFactor": bool(u.totp_secret), "sessions": [session_json(s, None) for s in ses],
            "events": [{"at": e.at, "kind": e.kind, "detail": e.detail, "ip": e.ip} for e in ev]}

def _may_touch(a: M.User, u: M.User) -> None:
    """As on the Users page: other staff, and the owner, only by the owner."""
    from .perms import STAFF_ROLES
    if u.role in STAFF_ROLES and a.role != "owner" and u.id != a.id: raise HTTPException(403, "Only the owner can change staff accounts")

@router.post("/admin/users/{uid}/2fa-reset")
def admin_reset_2fa(uid: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db), _s=Depends(require_step_up("admin_change", always=True))):
    """Support path for a user who lost both their authenticator and recovery codes (after identity checks offline)."""
    u = db.get(M.User, uid)
    if not u: raise HTTPException(404, "No such user")
    _may_touch(a, u)
    if u.id == a.id: raise HTTPException(403, "Turn off your own two-factor sign-in in Settings, with a code")
    if u.role == "owner": raise HTTPException(403, "An owner's two-factor sign-in is never reset here")
    clear_second_factor(db, u); u.token_version = (u.token_version or 0) + 1
    db.query(M.RecoveryCode).filter(M.RecoveryCode.user_id == uid).delete()
    from .session_end import drop_tokens; drop_tokens(db, uid, tell=True, words="2fa_reset_by_staff")   # every token of this person has just ended
    event(db, u, "2fa_reset_by_staff", a.handle); audit(db, a.handle, "security.2fa_reset", uid); db.commit()
    return {"ok": True}

@router.post("/admin/users/{uid}/sessions/revoke")
def admin_revoke_all(uid: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db), _s=Depends(require_step_up("admin_change", always=True))):
    u = db.get(M.User, uid)
    if not u: raise HTTPException(404, "No such user")
    _may_touch(a, u)
    from .session_end import end; end(db, uid)
    u.token_version = (u.token_version or 0) + 1
    event(db, u, "sessions_revoked", f"by staff {a.handle}"); audit(db, a.handle, "security.sessions_revoke", uid); db.commit()
    return {"ok": True}

class EndOne(BaseModel): reason: str = Field(min_length=5, max_length=300)
@router.post("/admin/users/{uid}/sessions/{ses_id}/end")
def admin_end_one(uid: str, ses_id: str, b: EndOne, a: M.User = Depends(STAFF), db: Session = Depends(get_db), _s=Depends(require_step_up("admin_change", always=True))):
    """One device only; the others stay signed in. The person sees it in their own list of events."""
    u = db.get(M.User, uid)
    if not u: raise HTTPException(404, "No such user")
    _may_touch(a, u)
    from .session_end import end
    if not end(db, uid, [ses_id]): raise HTTPException(404, "This device is signed out already")
    event(db, u, "session_revoked", f"by staff {a.handle}"); audit(db, a.handle, "security.session_end", f"{uid}: {b.reason.strip()}"); db.commit()
    return {"ok": True}

@router.get("/admin/staff/sign-ins")
def staff_sign_ins(a: M.User = Depends(perm("security.read")), db: Session = Depends(get_db)):
    """Everybody with a staff role: the second step, the devices that are signed in, the last sign-in and failed tries. Only the owner sees the owner's devices."""
    from .perms import STAFF_ROLES
    from .user_app import setting
    from .staff_news import failed_tries
    from .staff_security import _owner_or_security
    _owner_or_security(a); S = M.AuthSession; most = 300
    people = list(db.scalars(select(M.User).where(M.User.role.in_(STAFF_ROLES)).order_by(M.User.name, M.User.id).limit(most + 1))); more = len(people) > most; people = people[:most]; ids = [p.id for p in people]
    last = dict(db.execute(select(S.user_id, func.max(S.created_at)).where(S.user_id.in_(ids)).group_by(S.user_id)).all()); bad = failed_tries(db, ids, M.now_ms() - 30 * 86_400_000); open_: dict[str, list] = {}
    for s in db.scalars(select(S).where(S.user_id.in_(ids), S.revoked_at.is_(None)).order_by(S.last_seen.desc()).limit(3000)): open_.setdefault(s.user_id, []).append(session_json(s, None))
    from .security import audit as kept
    kept(db, a.handle, "staff.signins.view", f"{len(ids)} people"); db.commit()
    return {"stepNeeded": bool(setting(db, "security.staffMfaRequired", a)), "more": more, "items": [{"id": p.id, "name": p.name, "handle": p.handle, "role": p.role, "suspended": bool(p.suspended), "twoFactor": bool(p.totp_secret), "last": last.get(p.id), "failed30": bad.get(p.id, 0),
             "hidden": (hide := p.role == "owner" and a.role != "owner"), "devices": [] if hide else open_.get(p.id, [])[:20], "canEnd": a.role == "owner"} for p in people]}


class PinIn(BaseModel): pin: str = Field(pattern=r"^\d{6}$"); password: str = Field(min_length=1, max_length=200)
class PinOffIn(BaseModel): password: str = Field(min_length=1, max_length=200)

def _pw(db: Session, u: M.User, req: Request, password: str):
    from .security import verify_password
    enforce("mfa_verify", u.id, ip=client_ip(req))
    if not verify_password(password, u.password_hash or ""): raise HTTPException(403, "Wrong password")

@router.get("/me/two-step-pin")
def pin_state(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    return {"available": bool(feature(db, u, "twoStepPin")), "on": isinstance((u.settings or {}).get("totpPin"), str)}

@router.put("/me/two-step-pin")
def pin_set(b: PinIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import section_on; section_on(db, u, "twoStepPin")
    from .perms import STAFF_ROLES
    if u.role in STAFF_ROLES or u.totp_secret: raise HTTPException(409, "You already sign in with an authenticator code")
    if len(set(b.pin)) == 1 or b.pin in "0123456789" or b.pin in "9876543210": raise HTTPException(400, "Choose a PIN that is harder to guess")
    _pw(db, u, req, b.password)
    from .private_account import fresh_settings; fresh_settings(db, u)
    from .security import hash_password
    u.settings = {**(u.settings or {}), "totpPin": hash_password(_peppered(b.pin))}; event(db, u, "two_step_pin_on", "", client_ip(req))
    codes = new_recovery_codes(db, u) if not db.scalar(select(func.count()).select_from(M.RecoveryCode).where(M.RecoveryCode.user_id == u.id, M.RecoveryCode.used_at == None)) else None  # noqa: E711
    db.commit()      # recovery codes: a forgotten PIN isn't a locked account (check_second_factor takes them on the same ticket); shown once
    return {"available": True, "on": True, **({"recoveryCodes": codes} if codes else {})}

@router.delete("/me/two-step-pin")
def pin_off(b: PinOffIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always possible, also with the switch off; the password proves it is them."""
    _pw(db, u, req, b.password)
    from .private_account import fresh_settings; fresh_settings(db, u)
    u.settings = {k: v for k, v in (u.settings or {}).items() if k != "totpPin"}; event(db, u, "two_step_pin_off", "", client_ip(req)); db.commit()
    from .realtime import feature
    return {"available": bool(feature(db, u, "twoStepPin")), "on": False}
