"""v2 identity: @handle registration, OTP login, multi-account, profile, friends, pings, pulse, identity/OTP admin."""
import hashlib, hmac, os, re, secrets
from datetime import datetime, timezone
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select, func, or_, and_, delete
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import make_access, current_user, current_sid, require, audit
from .ratelimit import enforce, write_limit
from .v2common import (TAKEN, bare_handle, stored_handle, handle_problem, find_by_handle, mask_email, mask_ip, prof, user_json, are_friends,
                       blocked_between, can_message, chat_notice, mood_drop, EMAIL_RE, MAX_ACCOUNTS_PER_EMAIL, DAY, HANDLE_RE)

import logging
log = logging.getLogger("vibeloop.otp")
router = APIRouter()
from .config import OTP_SECRET, DEMO_OTP  # env-only; ENV=prod refuses to start without OTP_SECRET or with DEMO_OTP=1
OTP_TTL_MS = 5 * 60_000
OTP_MAX_ATTEMPTS = 5
FAKE_DOMAINS = ["gmail.com", "outlook.com", "yahoo.com", "icloud.com"]

from .ratelimit import client_ip  # X-Forwarded-For honoured only with TRUST_PROXY=1

def otp_hash(otp_id: str, code: str) -> str: return hmac.new(OTP_SECRET, f"{otp_id}:{code}".encode(), hashlib.sha256).hexdigest()

def resolve(db: Session, identifier: str) -> M.User | None:
    """@handle → that account. email → the oldest finished account, else the newest unfinished sign-up (signup_proof)."""
    ident = identifier.strip()
    from .auth_otp import detect
    try: kind, norm = detect(ident)
    except HTTPException: return None
    if kind == "phone":  # #137: phone login only reaches an account whose phone was verified
        from .pii import phone_is
        u = db.scalar(select(M.User).where(phone_is(db, norm), M.User.phone_verified == True))  # noqa: E712
        return u if u and not (u.settings or {}).get("deletedAt") else None
    if "@" in ident[1:]:
        # suspended accounts can still sign in — every endpoint except appeals / standing / export / delete answers 403
        from .signup_proof import account_for
        return account_for(db, ident)
    u = find_by_handle(db, ident)
    return u if u and not (u.settings or {}).get("deletedAt") else None

def sent_shape(to: str, code: str | None) -> dict:
    d = {"sent": True, "channel": "email", "to": to, "expiresIn": OTP_TTL_MS // 1000}
    if DEMO_OTP: d["demoCode"] = code
    return d

def issue_otp(db: Session, u: M.User | None, identifier: str, ip: str) -> dict:
    from .ratelimit import enforce_daily
    enforce_daily("otp_send", u.id if u else identifier.strip().lower()[:200])   # audit 12 Dec: per account, whichever of its names was typed
    code = f"{secrets.randbelow(10**6):06d}"; mail = ""
    if u:
        for old in db.scalars(select(M.OtpRequest).where(M.OtpRequest.user_id == u.id, M.OtpRequest.used_at == None, M.OtpRequest.purpose == "login")):  # noqa: E711
            old.used_at = M.now_ms()  # a new code supersedes older unused ones
        r = M.OtpRequest(user_id=u.id, identifier=identifier[:200], ip=ip, expires_at=M.now_ms() + OTP_TTL_MS, target=u.email[:200])
        db.add(r); db.flush(); r.code_hash = otp_hash(r.id, code); mail = u.email; to = mask_email(mail)
    else:
        # No account: identical response shape, nothing verifiable stored (code_hash stays NULL).
        db.add(M.OtpRequest(user_id=None, identifier=identifier[:200], ip=ip, expires_at=M.now_ms() + OTP_TTL_MS))
        if "@" in identifier[1:]: to = mask_email(identifier.lower())
        else:
            hsh = hashlib.sha256(OTP_SECRET + identifier.lower().encode()).digest()
            to = f"{bare_handle(identifier)[:1] or 'x'}***@{FAKE_DOMAINS[hsh[0] % len(FAKE_DOMAINS)]}"
    db.commit()
    if u: deliver(db, u, code, mail)
    from .demo_codes import shown
    return sent_shape(to, shown(db, u, code))

def deliver(db: Session, u: M.User, code: str, to: str | None = None):
    """The same senders as every other code (the mail server or MSG91, as the admin set them up). Was MSG91 only: with just a mail server connected, no sign-in code was ever mailed."""
    from . import auth_otp
    auth_otp.deliver(db, "email", to or u.email, u.name, code)

def log_limited(db: Session, identifier: str, ip: str):
    db.add(M.OtpRequest(identifier=identifier[:200], ip=ip, rate_limited=True)); db.commit()

# ---------- auth ----------
class RegisterIn(BaseModel):
    handle: str = Field(min_length=1, max_length=21); name: str = Field(min_length=1, max_length=60); email: str | None = Field(default=None, min_length=5, max_length=200)
    phoneProof: str | None = Field(default=None, max_length=80)   # phone first (auth_otp /auth/phone/verify): the number is proved before the details are asked for
    birthDate: str | None = Field(default=None, max_length=10)
    phone: str | None = Field(default=None, max_length=24)  # #137: with a phone, both email and phone must be verified before the account is active
    bot: dict | None = None; website: str | None = Field(default=None, max_length=200)   # sign-up bot check (botcheck.py)
@router.post("/auth/register")
def register(b: RegisterIn, req: Request, db: Session = Depends(get_db)):
    from .botcheck import check as bot_check
    bot_check(db, req, b.bot, b.website, b.email)
    from .v2common import kill_on
    if kill_on(db, "signups"): raise HTTPException(503, "Sign-ups are paused by the platform (kill switch)")
    from .user_app import setting as ua_setting
    if not ua_setting(db, "access.signupOpen"): raise HTTPException(403, "Sign-ups are closed right now")
    from . import auth_otp as AO
    no_mail = not b.email
    if no_mail and (not b.phoneProof or ua_setting(db, "access.emailRequiredAtSignup")): raise HTTPException(400, "Enter a valid email")
    email = AO.nomail_address() if no_mail else b.email.strip().lower()
    if not EMAIL_RE.match(email) or (not no_mail and AO.is_nomail(email)): raise HTTPException(400, "Enter a valid email")
    from . import signup_proof as SP
    err = handle_problem(db, b.handle)
    if err and not (err[1] == TAKEN and "handle" in SP.begun_again(db, req, b.handle)): raise HTTPException(*err)
    phone = None
    if b.phone:
        from .auth_otp import normalize_phone, free_phone_from_pending
        phone = normalize_phone(b.phone)
        if not phone: raise HTTPException(400, "Enter a valid mobile number (10 digits)")
        # whether it has an account is asked below, after the rate limit: else numbers could be tried without end
    SP.room(db, email)
    from .routes_trust import check_age, apply_age
    age = check_age(db, b.birthDate)
    ip = client_ip(req)
    try: enforce("register", email, f"tel:{phone}" if phone else "", ip=ip)      # the number too: else numbers could be tried without end from a shared network
    except HTTPException: log_limited(db, email, ip); raise
    proof = AO.take_proof(db, req, b.phoneProof, phone) if b.phoneProof else False      # 400 if it isn't this phone's, this number's, or is used up
    SP.begun_again(db, req, b.handle, phone, take=True)
    if phone and not free_phone_from_pending(db, phone, why="freed at a new sign-up, not yet proved"): raise HTTPException(409, "This number is already used by another account")
    u = M.User(email=email, handle=stored_handle(b.handle), name=b.name.strip(), password_hash="!otp-only", role="creator", verified=False,
               hue=secrets.randbelow(360), profile={}, settings={})
    apply_age(db, u, b.birthDate, age)
    from .signup_id import mark_new; mark_new(db, u)   # R193
    from .new_accounts import apply_defaults
    apply_defaults(db, u)
    if phone: u.phone = phone
    db.add(u); db.flush(); ticket = SP.remember(db, u, req); audit(db, u.handle, "auth.register")
    from . import join_fee; join_fee.mark_new(db, u, join_fee.channel_of(req))      # only here: sign-ups that were begun before the switch went on finish as old accounts
    from . import ai_signup; ai_signup.assess(db, u)   # R71: staff review list only (features.ai_signup OFF); never blocks
    if not phone: return {**issue_otp(db, u, email, ip), "signupTicket": ticket}  # older apps: email-only sign-up, unchanged
    if proof:
        u.phone_verified = True; audit(db, u.handle, "auth.otp_verified.sms", "pre_phone")
        if no_mail: return AO.finish_phone_only(db, u, req)      # the admin switched the e-mail step off: the proved number opens the account
        e = AO.issue(db, u, channel="email", purpose="reg_email", target=email, identifier=email, ip=ip)
        return {"sent": True, "signupTicket": ticket, "channel": "email", "to": e["to"], "expiresIn": e["expiresIn"], "email": e, "phoneVerified": True,
                **({"demoCode": e["demoCode"]} if "demoCode" in e else {})}
    from .auth_otp import issue
    e = issue(db, u, channel="email", purpose="reg_email", target=email, identifier=email, ip=ip)
    ph = issue(db, u, channel="sms", purpose="reg_phone", target=phone, identifier=phone, ip=ip)
    return {"sent": True, "signupTicket": ticket, "channel": "both", "to": e["to"], "expiresIn": e["expiresIn"], "email": e, "phone": ph,
            **({"demoCode": e["demoCode"]} if "demoCode" in e else {})}

class OtpReqIn(BaseModel): identifier: str = Field(min_length=3, max_length=200)
@router.post("/auth/otp/request")
def otp_request(b: OtpReqIn, req: Request, db: Session = Depends(get_db)):
    ident, ip = b.identifier.strip(), client_ip(req)
    from .sign_in_masters import code_off
    if code_off(db, resolve(db, ident)): raise HTTPException(403, "Code sign-in is switched off right now")      # R185 item 2
    from .auth_otp import detect, issue
    kind, norm = detect(ident)  # 400 for something that's neither a phone, an email nor an @ID
    if kind in ("phone", "email"):
        from .sign_in_masters import need_way; need_way(db, "sms" if kind == "phone" else "email")      # owner 14 Dec: each way has its own switch; the same answer for every number or address
    if kind == "phone":  # #137: SMS code; unknown or unverified numbers get the same answer and nothing is sent
        from .user_app import setting as ua_setting
        if (cd := ua_setting(db, "limits.otpResendSec")) > 0:
            last = db.scalar(select(func.max(M.OtpRequest.expires_at)).where(M.OtpRequest.identifier == norm, M.OtpRequest.expires_at > 0))
            if last and (wait := last - OTP_TTL_MS + cd * 1000 - M.now_ms()) > 0:
                raise HTTPException(429, f"Wait {wait // 1000 + 1} s before asking for a new code", headers={"Retry-After": str(wait // 1000 + 1)})
        try: return issue(db, resolve(db, norm), channel="sms", purpose="login", target=norm, identifier=norm, ip=ip)
        except HTTPException as e:
            if e.status_code == 429: log_limited(db, norm, ip)
            raise
    from .auth_otp import one_name
    try: enforce("otp_request", one_name(ident), ip=ip)
    except HTTPException: log_limited(db, ident, ip); raise
    from .user_app import setting as ua_setting
    if (cd := ua_setting(db, "limits.otpResendSec")) > 0:
        last = db.scalar(select(func.max(M.OtpRequest.expires_at)).where(M.OtpRequest.identifier == ident[:200], M.OtpRequest.expires_at > 0))
        if last and (wait := last - OTP_TTL_MS + cd * 1000 - M.now_ms()) > 0:
            raise HTTPException(429, f"Wait {wait // 1000 + 1} s before asking for a new code", headers={"Retry-After": str(wait // 1000 + 1)})
    u = resolve(db, ident)
    from .signup_proof import by_phone_only
    return issue_otp(db, None if u and by_phone_only(u) else u, ident, ip)   # also by its @ID: a code mailed to an address it never proved would make it the address's. The same answer, no code

class OtpVerifyIn(BaseModel):
    identifier: str = Field(min_length=3, max_length=200); code: str = Field(min_length=1, max_length=10); ticket: str | None = Field(default=None, max_length=60)
    # Only for a sign-up that wasn't surely begun on this phone: whoever proves the address gives their own (SP.own_details)
    birthDate: str | None = Field(default=None, max_length=10); name: str | None = Field(default=None, max_length=60); handle: str | None = Field(default=None, max_length=21)
def _otp_candidates(db: Session, req: Request, b: OtpVerifyIn, ident: str, channel: str) -> list:
    """The accounts this code may open, before the code is looked at (moved as it was from otp_verify: same holds, same order)."""
    from . import signup_proof as SP
    if channel == "email" and "@" in ident[1:]: SP.hold(db, ident); users = SP.accounts(db, ident)
    else:
        u = resolve(db, ident); users = [u] if u else []
        if u:
            asked = u.email; SP.hold(db, asked, u.id); users = [u] if u.email == asked and not (u.settings or {}).get("deletedAt") else []   # by its id as well; moved to another address meanwhile: as a wrong code
    # An unfinished sign-up by email only: the code decides. One of another phone: not. An account made with a password has no phone to ask for; the first proof cleans it (proved).
    users = [a for a in users if (a.verified and (channel != "email" or not SP.by_phone_only(a))) or not a.verified and (not (a.password_hash or "!").startswith("!") or SP.begun_here(db, a, req, b.ticket))]
    # A phone proved earlier on a sign-up that isn't surely this one's may be a stranger's: the address's code alone doesn't finish it, or that phone could sign in to it.
    if channel == "email": users = [a for a in users if a.verified or not a.phone_verified or not (a.password_hash or "!").startswith("!") or SP.begun_here(db, a, req, b.ticket) == "sure"]
    return users


def _otp_finish(db: Session, req: Request, b: OtpVerifyIn, u, channel: str, ip: str):
    """After a right code: the sign-up checks, then the session or the second step (moved as it was from otp_verify: same order, same answers)."""
    from . import signup_proof as SP
    if channel == "email": SP.own_details(db, u, req, b)      # begun elsewhere: date, name and @ID of whoever proves the address, never the stranger's
    SP.of_age(db, u)      # before a ticket for the second step, too
    if not u.verified and u.phone and not u.phone_verified and (u.password_hash or "!").startswith("!"):
        db.commit(); raise HTTPException(403, "Finish sign-up: verify your phone number too")  # a phone sign-up is active only when both are verified
    if not u.verified: SP.room(db, u.email)
    if not u.verified and channel != "email" and not u.email_verified: db.rollback(); raise HTTPException(403, "Finish sign-up: confirm your email too")      # no session, the code is left as it was
    if channel == "email" and SP.waits_for_second_step(db, u):
        from .routes_security import sign_in_or_challenge
        audit(db, u.handle, "auth.otp_login", channel); return sign_in_or_challenge(db, u, req, "email code", proved=True)   # a ticket for the second step, never a token
    if channel == "email": SP.proved(db, u, ip)
    SP.done(db, u); audit(db, u.handle, "auth.otp_login", channel)
    accounts = SP.theirs(db, u.email) if not SP.by_phone_only(u) and not SP.given_back(db, u) else [u]
    from .routes_security import sign_in_or_challenge
    from .auth_otp import login_extras
    return sign_in_or_challenge(db, u, req, "phone code" if channel == "sms" else "email code",
                                {"user": {**user_json(u), "role": u.role}, "accounts": [user_json(a) for a in accounts], **login_extras(db, u)}, proved=True)


@router.post("/auth/otp/verify")
def otp_verify(b: OtpVerifyIn, req: Request, db: Session = Depends(get_db)):
    ident, ip = b.identifier.strip(), client_ip(req)
    from .auth_otp import one_name
    enforce("otp_verify", one_name(ident), ip=ip)
    from .sign_in_masters import code_off
    if code_off(db, resolve(db, ident)): raise HTTPException(403, "Code sign-in is switched off right now")      # R185 item 2
    bad = HTTPException(400, "Invalid or expired code")
    from . import signup_proof as SP
    from .auth_otp import detect
    channel = "sms" if detect(ident)[0] == "phone" else "email"
    users = _otp_candidates(db, req, b, ident, channel)
    if not users: raise bad
    r, u = SP.by_code(db, users, purpose="login", channel=channel, code=b.code); SP.use(r)
    if channel == "sms":
        from .phone_accounts import choice
        if pick := choice(db, u, req): return pick      # several accounts with this number: the SMS alone opens none of them
    if channel == "email" and r.target and r.target.lower() != u.email.lower(): db.rollback(); raise bad   # mailed to the address the account had; asked for while a change was on its way it isn't among the ones that change used up
    return _otp_finish(db, req, b, u, channel, ip)

@router.post("/auth/logout-all")
def logout_all(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .session_end import end
    end(db, u.id)   # the asking phone is told too: a copied sign-in shares its session
    # every phone is signed out; each registers again when it signs in
    u.token_version = (u.token_version or 0) + 1; audit(db, u.handle, "auth.logout_all"); db.commit(); return {"ok": True}

# ---------- identity ----------
@router.get("/users/lookup")
def lookup(handle: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if len(handle) > 30: raise HTTPException(400, "Invalid @ID")
    t = find_by_handle(db, handle) or __import__("app.v2common", fromlist=["moved_to"]).moved_to(db, handle)      # an @ID changed in the last 30 days still finds its person
    if not t or t.suspended or not (t.verified or t.id == u.id): raise HTTPException(404, "No one with that @ID")
    if t.id != u.id and t.id in __import__("app.v2common", fromlist=["pending"]).pending(db): raise HTTPException(404, "No one with that @ID")   # deletion waiting: as if gone
    friends = are_friends(db, u.id, t.id)
    from .leaving import hidden_from
    if hidden_from(u, t) and not friends: raise HTTPException(404, "No one with that @ID")
    if t.id != u.id and ((prof(t)["hidden"] and not friends) or db.get(M.Edge, (t.id, "block", u.id))): raise HTTPException(404, "No one with that @ID")
    pending = db.scalar(select(M.FriendRequest).where(M.FriendRequest.status == "pending", or_(and_(M.FriendRequest.from_id == u.id, M.FriendRequest.to_id == t.id), and_(M.FriendRequest.from_id == t.id, M.FriendRequest.to_id == u.id))))
    from .trust import add_seals
    return {**add_seals(db, [user_json(t)], "hush")[0], "friend": friends, "pending": bool(pending), "me": t.id == u.id}

def handle_cooldown_ms(db: Session) -> int:
    from .user_app import setting as ua_setting
    try: return max(0, int(ua_setting(db, "limits.handleChangeCooldownDays") or 0)) * DAY
    except Exception: return 0

def profile_json(u: M.User) -> dict:
    from sqlalchemy.orm import object_session
    p = prof(u); db = object_session(u); cool = handle_cooldown_ms(db) if db is not None else 0
    nxt = (u.handle_changed_at + cool) if u.handle_changed_at and cool else None      # None: it can be changed now
    return {"id": u.id, "handle": u.handle, "name": u.name, "email": mask_email(u.email), "verified": bool(u.verified), "hue": u.hue, "social_bio": u.bio,
            **p, "handleChangedAt": u.handle_changed_at, "nextHandleChangeAt": nxt,
            "avatar_social": u.avatar_social, "avatar_chat": u.avatar_chat, "cover": u.cover, "state": u.state or "", "pronouns": u.pronouns or "",
            "links": u.links or [], "last_seen_visible": u.last_seen_visible is not False, "last_seen_at": u.last_seen_at, "moodDrop": mood_drop(u), "moving_face": __import__("app.moving_face", fromlist=["x"]).shown(db, u)}
@router.get("/me/profile")
def get_profile(u: M.User = Depends(current_user)): return profile_json(u)

class GhostAt(BaseModel):
    start: int = Field(ge=0, le=23); end: int = Field(ge=0, le=23); tz: int = Field(default=330, ge=-720, le=840)
    @model_validator(mode="after")
    def _some(self):
        if self.start == self.end: raise ValueError("Choose two different hours")
        return self

from .moving_face import MovingFace
class ProfilePatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=60); social_bio: str | None = Field(default=None, max_length=300)
    chat_bio: str | None = Field(default=None, max_length=140); hidden: bool | None = None
    who_can_message: Literal["everyone", "friends", "nobody"] | None = None; ghost_hours: bool | None = None; ghost_at: GhostAt | None = None; focus_social_muted: bool | None = None
    sound_clips: bool | None = None      # my own switch for cropping sounds (Soundlab)
    social_private: bool | None = None; chat_read_receipts: bool | None = None; mood: int | None = Field(default=None, ge=0, le=10000)
    country: str | None = Field(default=None, pattern=r"^[A-Za-z]{2}$"); lang: str | None = Field(default=None, pattern=r"^[a-z]{2,3}$")
    # v4
    avatar_social: str | None = Field(default=None, max_length=200); avatar_chat: str | None = Field(default=None, max_length=200); cover: str | None = Field(default=None, max_length=200)
    profile_video: str | None = Field(default=None, max_length=200)  # V7: own ≤30 s clip on the Glow profile
    state: str | None = Field(default=None, pattern=r"^[A-Za-z]{0,3}$"); pronouns: str | None = Field(default=None, max_length=30)
    links: list[str] | None = Field(default=None, max_length=3); last_seen_visible: bool | None = None
    moving_face: MovingFace | None = None      # my drawn Glow photo moves on my profile (avatarMoods, OFF); null: it stands still
    tagline: str | None = Field(default=None, max_length=40)  # owner device test #330: Digital Creator / Content Writer / custom
@router.patch("/me/profile")
def patch_profile(b: ProfilePatch, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .private_account import fresh; fresh(db, u)
    d = b.model_dump(exclude_unset=True)
    before = {**(u.profile or {}), "name": u.name, "social_bio": u.bio, "last_seen_visible": getattr(u, "last_seen_visible", None)}      # My activity: what really changed
    if b.ghost_at is not None:      # taking one's own hours back always works
        from .realtime import feature
        if not feature(db, u, "ghostSchedule"): raise HTTPException(403, "Not enabled")
        d["ghost_at"] = b.ghost_at.model_dump()
    from .v2common import ghost_now
    hid = ghost_now(u)
    from .user_app import setting
    for k, key in (("name", "limits.nameMax"), ("social_bio", "limits.bioMax"), ("chat_bio", "limits.chatBioMax")):   # R96: admin may lower (model = ceiling)
        mx = setting(db, key, u)
        if isinstance(d.get(k), str) and mx is not None and len(d[k].strip()) > int(mx): raise HTTPException(422, f"{k.replace('_', ' ')}: at most {int(mx)} characters")
    from .adult import keep_teen_safe
    keep_teen_safe(db, u, d)
    if "name" in d and d["name"] is not None: u.name = d.pop("name").strip()
    else: d.pop("name", None)
    if "social_bio" in d: u.bio = d.pop("social_bio") or ""
    if d.get("country"): d["country"] = d["country"].upper()
    if "tagline" in d:
        t = " ".join((d["tagline"] or "").split())
        if re.search(r"https?:|www\.|@|\.(com|in|net|org)\b", t, re.I): raise HTTPException(400, "Taglines can't contain links or @IDs — add links under Links")
        d["tagline"] = t
    from .settings_registry import check_write
    check_write(db, u, {**{f"profile.{k}": v for k, v in d.items() if k != "social_private"}, **({"profile.social_private": d["social_private"]} if d.get("social_private") is not None else {}),
                        **({"user.last_seen_visible": d["last_seen_visible"]} if d.get("last_seen_visible") is not None else {})})      # VibeControl
    from .routes_profile import apply_v4_profile
    from .moving_face import put as moving
    photo = u.avatar_social; apply_v4_profile(db, u, d); moving(db, u, d, photo)
    private = d.pop("social_private", None)   # null is no answer: it must not make anybody public
    u.profile = {**(u.profile or {}), **d}
    if private is not None:
        from .private_account import set_private
        set_private(u, private)
    from .routes_security import changed; changed(db, u, "profile_change", [k for k, v in b.model_dump(exclude_unset=True).items() if k != "ghost_at" and before.get(k) != (v.strip() if isinstance(v, str) else v)])      # My activity (activityChanges, OFF)
    db.commit(); out, uid, now = profile_json(u), u.id, ghost_now(u)
    if now != hid or "ghost_at" in d:      # friends see it at once, not at the next connection
        from .realtime import hub
        hub.hidden(uid, now)
    return out

class HandleIn(BaseModel): handle: str = Field(min_length=1, max_length=21)
@router.post("/me/handle")
def change_handle(b: HandleIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    cool = handle_cooldown_ms(db)      # admin: limits.handleChangeCooldownDays, 0 = any time (owner, 12 Dec)
    if cool and u.handle_changed_at and M.now_ms() < u.handle_changed_at + cool:
        when = datetime.fromtimestamp((u.handle_changed_at + cool) / 1000, tz=timezone.utc).strftime("%d %b %Y")
        raise HTTPException(429, f"You can change your @ID again on {when}")
    if stored_handle(b.handle) == u.handle: raise HTTPException(400, "That's already your @ID")
    if err := handle_problem(db, b.handle, for_user=u): raise HTTPException(*err)
    old = u.handle; u.handle = stored_handle(b.handle); u.handle_changed_at = M.now_ms()
    db.add(M.HandleChange(user_id=u.id, old=old, new=u.handle)); audit(db, u.handle, "identity.handle_change", f"{old} → {u.handle}"); db.commit()
    return profile_json(u)

@router.get("/me/accounts-for-email")
def accounts_for_email(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .signup_proof import theirs
    accts = theirs(db, u.email)
    if u.id not in {a.id for a in accts}: accts = [u]   # it carries the address but never proved it: who else is there, and how many, is nothing to it
    from .user_app import setting
    return {"email": mask_email(u.email), "count": len(accts), "max": int(setting(db, "limits.maxAccounts", u) or MAX_ACCOUNTS_PER_EMAIL), "accounts": [user_json(a) for a in accts]}   # R96: the number signup enforces

# ---------- friends ----------
@router.get("/friends")
def friends(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .v2common import _not_blocked, friends_of
    rows = db.execute(select(M.Friend, M.User).join(M.User, M.User.id == M.Friend.friend_id).where(M.Friend.user_id == u.id, M.Friend.friend_id.in_(friends_of(db, u.id))).order_by(M.Friend.since.desc())).all()
    inc = db.execute(select(M.FriendRequest, M.User).join(M.User, M.User.id == M.FriendRequest.from_id).where(M.FriendRequest.to_id == u.id, _not_blocked(M.FriendRequest.from_id, u.id), M.FriendRequest.status == "pending").order_by(M.FriendRequest.at.desc())).all()
    out = db.execute(select(M.FriendRequest, M.User).join(M.User, M.User.id == M.FriendRequest.to_id).where(M.FriendRequest.from_id == u.id, _not_blocked(M.FriendRequest.to_id, u.id), M.FriendRequest.status == "pending").order_by(M.FriendRequest.at.desc())).all()
    from .leaving import gone_for, hidden_from
    from .routes_micro import flame_of
    from .profile_parts import words_for
    said = words_for(db, [r for r, _ in inc])
    from .realtime import feature
    wrote = dict(db.execute(select(M.Friend.user_id, M.Friend.last_msg_day).where(M.Friend.friend_id == u.id)).all()) if feature(db, u, "friendRings") else None      # the day they last wrote to me: friend rings
    return {"friends": [{**user_json(x), "close": f.close, "bestie": f.bestie, "since": f.since, "flame": flame_of(f), **({"wrote": [f.last_msg_day, wrote.get(x.id)]} if wrote is not None else {})} for f, x in rows if not hidden_from(u, x)],      # leaving: hidden from friends too; back if they cancel
            "incoming": [{"id": r.id, "from": user_json(x), "at": r.at, "text": said.get(r.id, "")} for r, x in inc if not gone_for(u, x)], "outgoing": [{"id": r.id, "to": user_json(x), "at": r.at} for r, x in out if not gone_for(u, x)]}

class FriendReqIn(BaseModel): handle: str = Field(min_length=3, max_length=30); text: str | None = Field(default=None, max_length=200)
@router.post("/friends/request")
def friend_request(b: FriendReqIn, u: M.User = Depends(write_limit("friend_request")), db: Session = Depends(get_db)):
    t = find_by_handle(db, b.handle)
    if not t or t.suspended or not t.verified or (prof(t)["hidden"] and not are_friends(db, u.id, t.id)): raise HTTPException(404, "No one with that @ID")
    if t.id == u.id: raise HTTPException(400, "That's you")
    from .leaving import leaving
    if leaving(t): raise HTTPException(404, "No one with that @ID")
    can_message(db, u, t)
    if are_friends(db, u.id, t.id): raise HTTPException(409, "You're already friends")
    if db.scalar(select(M.FriendRequest).where(M.FriendRequest.status == "pending", or_(and_(M.FriendRequest.from_id == u.id, M.FriendRequest.to_id == t.id), and_(M.FriendRequest.from_id == t.id, M.FriendRequest.to_id == u.id)))):
        raise HTTPException(409, "A friend request is already pending")
    from .profile_parts import ask_words, keep_words
    words = ask_words(db, u, b.text)
    r = M.FriendRequest(from_id=u.id, to_id=t.id); db.add(r); db.flush(); keep_words(db, r, words)
    chat_notice(db, t.id, "friend", f"{u.name} sent you a friend request", u.handle, "Friends", {"requestId": r.id})
    db.commit(); return {"id": r.id, "to": user_json(t), "at": r.at}

def make_friends(db: Session, a: str, b: str):
    for x, y in ((a, b), (b, a)):
        if not db.get(M.Friend, (x, y)): db.add(M.Friend(user_id=x, friend_id=y))
    for c in db.scalars(select(M.Conv).where(M.Conv.group == False, M.has_member(M.Conv.members, a), M.has_member(M.Conv.members, b))):  # noqa: E712  clear any Request Gate between them
        if set(c.members) == {a, b}:
            st = {k: dict(v) for k, v in (c.state or {}).items()}
            for k in st: st[k]["request"] = False
            c.state = st

@router.post("/friends/requests/{rid}/{action}")
def friend_decide(rid: str, action: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if action not in ("accept", "decline"): raise HTTPException(404, "Not found")
    r = db.get(M.FriendRequest, rid)
    if not r or r.to_id != u.id: raise HTTPException(404, "Request not found")
    if r.status != "pending": raise HTTPException(409, "Request already handled")
    r.status = "accepted" if action == "accept" else "declined"
    from .profile_parts import drop_words; drop_words(db, r)
    if action == "accept":
        if blocked_between(db, u.id, r.from_id): raise HTTPException(403, "Unblock first")
        from .leaving import gone_for
        # asked without the person's row: a deletion begun in this very moment can slip between; friends keep each other, so it costs one friend
        if gone_for(u, db.get(M.User, r.from_id)): db.rollback(); raise HTTPException(404, "Request not found")
        make_friends(db, u.id, r.from_id); chat_notice(db, r.from_id, "friend", f"{u.name} accepted your friend request", u.handle, "Friends")
    db.commit(); return {"ok": True, "status": r.status}

@router.delete("/friends/{uid}")
def unfriend(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    n = db.execute(delete(M.Friend).where(or_(and_(M.Friend.user_id == u.id, M.Friend.friend_id == uid), and_(M.Friend.user_id == uid, M.Friend.friend_id == u.id)))).rowcount
    if not n: raise HTTPException(404, "Not friends")
    db.commit(); return {"ok": True}

class FriendPatch(BaseModel): close: bool | None = None; bestie: bool | None = None
@router.patch("/friends/{uid}")
def patch_friend(uid: str, b: FriendPatch, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    f = db.get(M.Friend, (u.id, uid))
    if not f or blocked_between(db, u.id, uid): raise HTTPException(404, "Not friends")
    if b.close is not None: f.close = b.close
    if b.bestie is not None: f.bestie = b.bestie
    db.commit(); t = db.get(M.User, uid); return {**user_json(t), "close": f.close, "bestie": f.bestie, "since": f.since}

PING_TITLES = {"wave": "Wave", "heart": "Heart Ping", "ping": "Vibe Ping", "thanks": "Thank You Tap", "celebrate": "Celebrate Tap"}
class PingIn(BaseModel): to: str = Field(min_length=1, max_length=40); moji: int = Field(ge=0, le=10000); kind: Literal["wave", "heart", "ping", "thanks", "celebrate"] = "ping"
@router.post("/pings")
def ping(b: PingIn, u: M.User = Depends(write_limit("ping")), db: Session = Depends(get_db)):
    t = db.get(M.User, b.to)
    if not t or t.id == u.id: raise HTTPException(404, "Not found")
    if not are_friends(db, u.id, t.id) or blocked_between(db, u.id, t.id): raise HTTPException(403, "Pings are for friends")
    chat_notice(db, t.id, "ping", f"{u.name} sent you a {PING_TITLES[b.kind]}", u.handle, "Friends", {"from": u.id, "moji": b.moji, "kind": b.kind})
    db.commit(); return {"ok": True}

# ---------- pulse ----------
@router.get("/pulse")
def pulse(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_chat import my_convs, my_state, prefetch_convs
    social = db.scalar(select(func.count()).select_from(M.Notice).where(M.Notice.user_id == u.id, M.Notice.read == False, M.Notice.module == "social"))  # noqa: E712
    chat_n = db.scalar(select(func.count()).select_from(M.Notice).where(M.Notice.user_id == u.id, M.Notice.read == False, M.Notice.module == "chat",  # noqa: E712
                                                                        M.Notice.kind.not_in(("message", "mention"))))   # the chat itself already counts these
    reqs = db.scalar(select(func.count()).select_from(M.FriendRequest).where(M.FriendRequest.to_id == u.id, M.FriendRequest.status == "pending"))
    convs = [c for c in my_convs(db, u) if not any(my_state(c, u.id).get(k) for k in ("muted", "archived", "request"))]
    un = prefetch_convs(db, convs, u)["unread"]; msgs = sum(un.values())   # one query for all chats
    glow = sum(un.get(c.id, 0) for c in convs if c.module == "glow")   # of these, in Glow's own inbox: until the chats are loaded the app takes them off the Hush number
    return {"social": social, "chat": msgs + reqs + chat_n, "detail": {"messages": msgs, "glow": glow, "requests": reqs, "notices": chat_n}}

# ---------- admin additions (owner) ----------
from .perms import perm
STAFF = perm("security")
@router.get("/admin/otp")
def admin_otp(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    out = []
    for r in db.scalars(select(M.OtpRequest).order_by(M.OtpRequest.at.desc()).limit(100)):
        i = r.identifier
        masked = mask_email(i) if "@" in i[1:] else (i[:2] + "***" if len(i) > 2 else "***")
        out.append({"id": r.id, "identifier": masked, "at": r.at, "ip": mask_ip(r.ip), "verified": r.verified, "attempts": r.attempts, "rateLimited": r.rate_limited})
    return out

@router.get("/admin/identity")
def admin_identity(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from .pii import on as _pii_on
    key = M.User.email_bidx if _pii_on(db) else M.User.email     # R113: grouped by the blind index once encrypted
    z = db.info.get("staff_zones"); per = db.execute(select(func.min(M.User.email), func.count()).where(M.User.state.in_(z) if z else M.User.id.is_not(None)).group_by(key).order_by(func.count().desc()).limit(100)).all()
    hc = db.scalars(select(M.HandleChange).order_by(M.HandleChange.at.desc()).limit(100)).all()
    return {"accountsPerEmail": [{"email": mask_email(e), "count": n} for e, n in per],
            "handleChanges": [{"id": h.id, "userId": h.user_id, "old": h.old, "new": h.new, "at": h.at} for h in hc],
            "reserved": sorted([k.key for k in db.scalars(select(M.KV).where(M.KV.ns == "reserved")) if (k.value or {}).get("on", True)])}

from . import community_desk as _CMD  # noqa: E402  EM-02-020 Hood management (detail, rules, remove, transfer)
router.include_router(_CMD.router)

@router.get("/admin/towns")
def admin_towns(limit: int = 100, offset: int = 0, q: str = Query("", max_length=80), suspended: bool | None = None, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    out = []; s = select(M.Town)
    if q := q.strip(): s = s.where(M.Town.name.icontains(q, autoescape=True) | (M.Town.id == q) | M.Town.owner_id.in_(select(M.User.id).where(M.User.handle.icontains(q.lstrip("@"), autoescape=True))))
    if suspended is not None: s = s.where(M.Town.suspended.is_(suspended))
    towns = db.scalars(s.order_by(M.Town.at, M.Town.id).offset(max(0, offset)).limit(max(1, min(limit, 100)))).all()
    ids = [t.id for t in towns]
    counts = dict(db.execute(select(M.TownMember.town_id, func.count()).where(M.TownMember.town_id.in_(ids)).group_by(M.TownMember.town_id)).all()) if ids else {}
    _people = db.scalars(select(M.User).where(M.User.id.in_({t.owner_id for t in towns}))).all() if towns else []      # held in a name: SQLAlchemy forgets rows nobody holds, and then asks for each one again
    for t in towns:
        n = counts.get(t.id, 0)
        owner = db.get(M.User, t.owner_id)
        out.append({"id": t.id, "name": t.name, "open": t.open, "members": n, "owner": owner.handle if owner else None, "suspended": t.suspended, "at": t.at})
    return out

class TownAdminPatch(BaseModel): suspended: bool
@router.patch("/admin/towns/{tid}")
def admin_town(tid: str, b: TownAdminPatch, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    t = db.get(M.Town, tid)
    if not t: raise HTTPException(404, "Not found")
    t.suspended = b.suspended; audit(db, a.handle, "town.suspend" if b.suspended else "town.unsuspend", t.id); db.commit(); return {"ok": True, "suspended": t.suspended}

@router.get("/admin/chat-stats")
def chat_stats(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    c = lambda m, *w: db.scalar(select(func.count()).select_from(m).where(*w))
    reqs = sum(1 for (st,) in db.execute(select(M.Conv.state).execution_options(yield_per=1000)) if any((s or {}).get("request") for s in (st or {}).values()))
    return {"convs": c(M.Conv), "messages": c(M.ChatMsg), "requestsPending": c(M.FriendRequest, M.FriendRequest.status == "pending") + reqs,
            "statuses24h": c(M.Status, M.Status.at > M.now_ms() - DAY), "towns": c(M.Town), "townsSuspended": c(M.Town, M.Town.suspended.is_(True))}
