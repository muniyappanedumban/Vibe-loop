"""Whose account is it? An e-mail address typed into a sign-up proves nothing. Until a code sent to it comes back, the account is UNFINISHED (users.verified false) and
must not stand in the way of whoever really has the address:
  * a sign-in code is for a finished account while there is one (account_for);
  * a code decides by itself which account it belongs to: it is found by the code, never by asking again who is meant (by_code), and a wrong guess counts for the address;
  * an unfinished sign-up is finished only by the phone that began it (begun_here), so nobody finishes a stranger's by typing a code the stranger's sign-up sent to their address;
  * unfinished ones don't use up the accounts of an address;
  * when the address is proved for the first time, whatever was put on the account before that ends: password, two-step, recovery codes, sessions, an unproved phone (proved)."""
import hashlib, hmac, secrets
from fastapi import HTTPException, Request
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from . import models as M
from .security import audit

GIVEN_BACK = "recovered"   # key = user id: staff gave the account this address and no code sent to it has come back yet
LATE = "late_proof"   # key = user id: an account that came to an address by codes (own_email, a change of address) when somebody had proved it already; it stays behind them
NS = "signup_from"   # key = user id: the x-device-id the sign-up came with ("" = none was sent)

def device(req: Request | None) -> str: return (req.headers.get("x-device-id") or "").strip()[:64] if req is not None else ""

def remember(db: Session, u: M.User, req: Request) -> str:
    """Which phone began it, and a ticket for a client that has no id of its own (the ticket is only in the answer to register; here is its hash)."""
    t = secrets.token_urlsafe(24); db.merge(M.KV(ns=NS, key=u.id, value={"d": device(req), "t": hashlib.sha256(t.encode()).hexdigest()})); return t

def begun_here(db: Session, u: M.User, req: Request | None, ticket: str | None = None) -> str | None:
    """"sure": the same phone (an id that isn't empty) or the ticket. "loose": nothing says whose it is (a client without an id, or begun before this rule; its codes live five minutes):
    then one code alone is never enough for a sign-up with a phone, and with one by email only the code itself decides. None: another phone's."""
    k = db.get(M.KV, (NS, u.id)); v = k.value if k and isinstance(k.value, dict) else None
    if v is None: return "loose"
    if ticket and v.get("t") and hmac.compare_digest(hashlib.sha256(ticket.encode()).hexdigest(), v["t"]): return "sure"
    d = device(req)
    if v.get("d"): return "sure" if v["d"] == d else None
    return "loose" if not d else None

def begun_again(db: Session, req: Request | None, handle: str, phone: str | None = None, take: bool = False) -> set[str]:
    """Somebody closed the app before the codes, or went back to change something, and signs up again: what their own unfinished sign-up on this phone holds ("handle", "phone")
    isn't taken. Never one that was signed in to, has a password or is suspended. take=True: the old one lets go of both; the number is proved again by a new code."""
    from .auth_otp import phone_taken
    from .v2common import bare_handle
    h = "@" + bare_handle(handle); out: set[str] = set()
    rows = {a.id: a for a in (db.scalar(select(M.User).where(M.User.handle == h)), phone_taken(db, phone) if phone else None) if a}
    for _, a in sorted(rows.items()):
        if take: db.refresh(a, with_for_update=True)
        if a.verified or a.suspended or not (a.password_hash or "").startswith("!") or (a.settings or {}).get("deletedAt") or not device(req) or begun_here(db, a, req) != "sure": continue
        if db.scalar(select(M.AuthSession.id).where(M.AuthSession.user_id == a.id).limit(1)): continue
        out |= ({"handle"} if a.handle == h else set()) | ({"phone"} if phone and a.phone == phone else set())
        if take:
            audit(db, a.handle, "auth.signup_begun_again", a.id)
            if a.handle == h: a.handle = f"@left_{secrets.token_hex(6)}"
            if phone and a.phone == phone: a.phone, a.phone_verified = None, False
            for r in db.scalars(select(M.OtpRequest).where(M.OtpRequest.user_id == a.id, M.OtpRequest.used_at.is_(None)).order_by(M.OtpRequest.id).with_for_update()): r.used_at = M.now_ms()      # its codes would finish the one left behind
            db.flush()
    return out

def not_anothers(db: Session, u: M.User, req: Request | None) -> bool:
    """For Google, which proves the address and nothing else: a sign-up that isn't surely this phone's is never chosen, whoever is older and whatever date it has. Its phone may be a
    stranger's, proved, and would sign in to it afterwards; its @ID, name and date of birth would be the stranger's as well. Nobody is left outside: they sign up, and unfinished ones
    stand in nobody's way."""
    return u.verified or begun_here(db, u, req) == "sure"

# THE LOCK ORDER of everything that gives an address to an account or an account to an address. Each step may be left out, none may be taken after a later one:
#   1. the address (one_at_a_time), ONE to a transaction, before any row of users: hold() takes it, nobody else
#   2. its accounts and the one concerned, by id (hold)
#   3. rows about that one: the KV row of the change or the proof, code rows, a recovery's ticket, sessions, notices
# The doors: register/verify, otp/verify, Google, the second step, recovery by staff, own_email, change_confirm. An erasure takes 2 and 3 and never 1.
# ONE exception: auth_otp.free_phone_from_pending locks the row of a number's holder, an account of ANOTHER address, last (after this address's steps; at /auth/register
# with no address held). Nobody takes an address after it, and an erasure never takes an address, so no circle: keep it the last lock of its transaction.
def address_key(email: str) -> int:
    """A number that fits a bigint and gives nothing away where locks and statements are shown or logged: keyed, so that it can't be found by trying addresses either."""
    from .config import OTP_SECRET
    return int.from_bytes(hmac.new(OTP_SECRET, b"address-lock:" + email.strip().lower().encode(), hashlib.sha256).digest()[:8], "big", signed=True)

def still_in(db: Session, u: M.User, sid: str | None) -> bool:
    """After the wait: this sign-in wasn't ended meanwhile (sign out everywhere, a recovery), the person neither suspended nor erased. u was read again by hold."""
    s = db.get(M.AuthSession, sid, populate_existing=True) if sid else None
    return s is not None and s.user_id == u.id and not s.revoked_at and not u.suspended and not (u.settings or {}).get("deletedAt")

def one_at_a_time(db: Session, email: str) -> None:
    """Rows alone don't do it: an account that is on its way to the address isn't among its rows yet, and an address may have none. Until the commit. Postgres only: SQLite (never
    production) has no such lock, and there this does NOTHING; it writes one at a time anyway, but two that read before they write aren't kept apart."""
    if db.get_bind().dialect.name != "postgresql": return
    db.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": address_key(email)})

def hold(db: Session, email: str, also: str = "") -> None:
    """The accounts of this address, before anything else is held: two finishes at once, and an erasure, wait for each other instead of passing the limit or standing in a circle."""
    one_at_a_time(db, email)
    db.scalars(select(M.User).where(__import__("app.pii", fromlist=["email_is"]).email_is(db, email) | (M.User.id == also)).order_by(M.User.id).with_for_update(key_share=True).execution_options(populate_existing=True)).all()

ADULT = 18      # at the merge with #389: first_release.MIN_AGE, one number
NO_DATE = "This sign-up has no date of birth, so it can't be finished. Please start a new one with another @ID and add it."
def least_age(db: Session) -> int:
    """Settings can only make it more; one that isn't a number changes nothing."""
    from .user_app import setting
    try: return max(ADULT, int(setting(db, "safety.minAge") or 0))
    except (TypeError, ValueError, OverflowError): return ADULT

def too_young(db: Session, u: M.User, least: int | None = None) -> str | None:
    """Why this sign-up may not be finished, or None. Whatever the settings: they can only make the age higher. A date that can't be read is none."""
    from .routes_trust import age_of
    p = u.profile if isinstance(u.profile, dict) else {}; born = p.get("birthDate"); age = age_of(born) if isinstance(born, str) else None
    if age is None: return NO_DATE
    least = least or least_age(db)
    return f"You need to be at least {least} to use LoopVib. This sign-up can't be finished." if age < least else None

def of_age(db: Session, u: M.User) -> None:
    """Before an UNFINISHED sign-up goes on, and before it gets a sign-in; only after a right code or password, Google's word or the checks of a recovery by staff (nobody else learns anything). Refused: all of this request is taken back, the code's use too, and
    nobody is signed in. A finished account isn't asked."""
    if not u.verified and (why := too_young(db, u)): db.rollback(); raise HTTPException(403, why)

OWN_DETAILS = "Finish your sign-up with your own date of birth, name and @ID, or start a new one."
OWN_USED = "Somebody has already used this sign-up, so it can't become yours. Please start a new sign-up with another @ID."
def used(db: Session, u: M.User) -> str | None:
    """What a sign-up has done by itself before its address was proved (a password sign-up has a session at once): None, or the first kind found. Such content and contacts would be
    under the owner's name after finishing, so it isn't finished for anybody who isn't surely its maker. Nothing is erased or moved. Read only. The list is what others can see or
    what reaches them (content, reactions, requests, contacts, the profile); private traces (saved items, reports, notes, orders, push tokens), settings that aren't defaults and the
    add-on tables aren't asked."""
    from sqlalchemy import exists, or_
    asks = (("posts", exists().where(M.Post.author_id == u.id)), ("comments", exists().where(M.Comment.by == u.id)), ("blinks", exists().where(M.Spark.author_id == u.id)),
            ("vibes", exists().where(M.Status.user_id == u.id)), ("messages", exists().where(M.ChatMsg.sender == u.id)), ("uploads", exists().where(M.MediaFile.owner_id == u.id)),
            ("follows and blocks", exists().where(M.Edge.user_id == u.id)), ("friends", exists().where(or_(M.Friend.user_id == u.id, M.Friend.friend_id == u.id))),
            ("towns", exists().where(M.TownMember.user_id == u.id)), ("chats", exists().where(M.Conv.created_by == u.id)),
            ("reactions", exists().where(M.PostReaction.user_id == u.id)), ("friend requests", exists().where(M.FriendRequest.from_id == u.id)),
            ("follow requests", exists().where(M.FollowRequest.from_id == u.id)))
    for kind, q in asks:
        if db.scalar(select(q)): return kind
    if db.get_bind().dialect.name == "postgresql" and db.scalar(select(exists().where(M.has_member(M.Conv.members, u.id)))): return "chats"
    if u.bio or u.avatar_social or u.avatar_chat or u.cover or u.links or getattr(u, "pronouns", ""): return "profile"
    return None
def own_details(db: Session, u: M.User, req: Request | None, b) -> None:
    """An unfinished sign-up that isn't surely this phone's, finished by a code to the address: what was typed into it (date, name, @ID) may be a stranger's, and that date would pass the
    age check for somebody else. So the one who proves the address gives all three now, after the right code (409 before: nothing is used up), or starts a new sign-up. Caller holds the
    accounts; refused, everything of this request is taken back."""
    if u.verified or begun_here(db, u, req, getattr(b, "ticket", None)) == "sure": return
    if used(db, u): db.rollback(); raise HTTPException(409, {"code": "own_details", "message": OWN_USED, "newSignUp": True})      # D1: nothing used up, nothing said about what
    if not (b.birthDate and b.name and b.name.strip() and b.handle): db.rollback(); raise HTTPException(409, {"code": "own_details", "message": OWN_DETAILS})
    from .routes_trust import check_age, apply_age
    from .v2common import handle_problem, stored_handle
    try:
        age = check_age(db, b.birthDate)
        h = stored_handle(b.handle)
        if h == u.handle:      # its own @ID: format and reserved are asked, "taken" by itself isn't (by kind, not by words)
            from .v2common import HANDLE_RE, RESERVED, bare_handle
            bh = bare_handle(b.handle); kv = db.get(M.KV, ("reserved", bh))
            if not HANDLE_RE.match(bh): raise HTTPException(400, "@ID must be 3–20 characters: a–z, 0–9, dot or underscore")
            if bh in RESERVED or (kv and (kv.value or {}).get("on", True)): raise HTTPException(409, "That @ID is reserved")
        elif err := handle_problem(db, b.handle, u): raise HTTPException(*err)
    except HTTPException: db.rollback(); raise
    from .private_account import fresh; fresh(db, u)   # profile read anew under the lock before it is written (profile_lock)
    p = {k: v for k, v in (u.profile or {}).items() if k not in ("birthDate", "teen")}; u.profile = p
    apply_age(db, u, b.birthDate, age); u.name = b.name.strip()[:60]; u.handle = h
    from .signup_id import mark_new; mark_new(db, u)   # R193
    from sqlalchemy.exc import IntegrityError
    try: db.flush()      # two at once with one free @ID: the unique index decides here, not as a 500 at the commit
    except IntegrityError: db.rollback(); raise HTTPException(409, "That @ID is taken")
    audit(db, u.handle, "auth.own_details")

def may_sign_in(db: Session, u: M.User) -> None:
    """The same question before a sign-in that finishes nothing (a password, with or without the second step). Not for somebody who has a staff role now: how the first owner's account was
    made isn't known, and this would lock out the only one who could repair it. FINISHING asks staff too (of_age in done, change_confirm, staff_recover), so a role finishes nobody's sign-up."""
    from .perms import STAFF_ROLES
    if u.role != "owner" and u.role not in STAFF_ROLES: of_age(db, u)

def done(db: Session, u: M.User, by_phone: bool = False) -> None:
    """The sign-up is finished: from here on the phone it began on says nothing. Never without the address proved: a phone proves a phone, and a finished account is the one the
    address's codes go to. Only finishing asks: an account that is finished already (by phone before this rule, given back by staff, seeded) signs in as always, proved address or not."""
    if not u.verified:
        # by_phone (owner, 12 Dec): only while the admin has switched the e-mail step off (access.emailRequiredAtSignup), for a sign-up whose number was proved first and that has
        # no address at all (auth_otp.NOMAIL). It is then what by_phone_only describes, and adds its address later with both codes (own_email).
        if by_phone:
            from .auth_otp import is_nomail
            from .user_app import setting
            by_phone = bool(u.phone and u.phone_verified and is_nomail(u.email) and not setting(db, "access.emailRequiredAtSignup"))
        if not u.email_verified and not by_phone: raise HTTPException(403, "Finish sign-up: confirm your email too")
        of_age(db, u)      # here as well, for every door there is or will be
        u.verified = True
    if k := db.get(M.KV, (NS, u.id)): db.delete(k)

def accounts(db: Session, email: str) -> list[M.User]:
    return [a for a in db.scalars(select(M.User).where(__import__("app.pii", fromlist=["email_is"]).email_is(db, email)).order_by(M.User.created_at, M.User.id)) if not (a.settings or {}).get("deletedAt")]

def by_phone_only(u: M.User) -> bool:
    """Finished with a phone code while nobody had proved the address (possible before this rule). It keeps its phone, its password and its SMS sign-in, but it isn't the address's: it takes
    neither its codes nor a place among its accounts, and stands in front of nobody who proves it. How it is told apart: every account from before the column was given
    email_verified = verified (migration e1a2b3c4d5f6), an e-mail code and an address change set it, a recovery by staff removes the phone. Verified, no proved address, a proved phone: only
    that way (or a seeded demo account that added a phone). Nothing is written to them."""
    from .perms import STAFF_ROLES
    return bool(u.verified and not u.email_verified and u.phone_verified) and u.role not in STAFF_ROLES

def given_back(db: Session, u: M.User) -> bool:
    """Staff typed this address for the account, perhaps wrongly. Until its own code has come back it stands behind every other account of the address and takes no place of theirs."""
    return not u.email_verified and db.get(M.KV, (GIVEN_BACK, u.id)) is not None

def says_proved(db: Session, u: M.User) -> bool:
    """For words on a screen and for the step-up by mail; no sign-in asks this. `verified` stands for accounts from before email_verified, but not
    for an address staff typed (its mark wins), nor for an account finished by its phone alone, which the address's codes don't reach."""
    return bool(u.email_verified or (u.verified and not given_back(db, u) and not by_phone_only(u)))

def joins(db: Session, u: M.User) -> None:
    """It comes to an address now, by codes: behind whoever proved that address before, however old the account is (in_front goes by age). Caller commits."""
    if any(a.id != u.id and a.email_verified for a in theirs(db, u.email)): db.merge(M.KV(ns=LATE, key=u.id, value={"at": M.now_ms()}))
    elif k := db.get(M.KV, (LATE, u.id)): db.delete(k)

def late(db: Session, u: M.User) -> bool: return db.get(M.KV, (LATE, u.id)) is not None

def in_front(u: M.User):
    """Among finished accounts of one address: one that proved it before one that didn't; then the older."""
    return (not u.email_verified, u.created_at or 0, u.id)

def account_for(db: Session, email: str) -> M.User | None:
    """Who a sign-in code for this address is for: the finished account that proved it (the oldest), else the oldest finished; only when there is none, the newest unfinished sign-up."""
    all_ = [a for a in accounts(db, email) if not by_phone_only(a)]; done = [a for a in all_ if a.verified]
    return min(done, key=lambda a: (given_back(db, a), late(db, a), *in_front(a))) if done else all_[-1] if all_ else None

def finished(db: Session, email: str) -> int:
    return len(theirs(db, email))

def theirs(db: Session, email: str) -> list[M.User]:
    """The accounts that are the address's own."""
    return [a for a in accounts(db, email) if a.verified and not by_phone_only(a) and not given_back(db, a)]

def room(db: Session, email: str) -> None:
    from .user_app import setting
    if finished(db, email) >= (mx := setting(db, "limits.maxAccounts")): raise HTTPException(409, f"This email already has {mx} accounts")

ASKED = 5
def by_code(db: Session, users: list[M.User], *, purpose: str, channel: str, code: str) -> tuple[M.OtpRequest, M.User]:
    """The live code row (newest of each account) that this code opens, and its account. Asked are the sign-in code and the five newest sign-ups under way, so a guess is worth at
    most six in a million; a wrong one counts for all of them, whichever was meant, and at five wrong ones that are all shut. The caller holds the accounts (hold)."""
    from .routes_identity import OTP_MAX_ATTEMPTS, otp_hash
    bad = HTTPException(400, "Invalid or expired code"); now = M.now_ms(); rows = []
    from .auth_otp import LIVE_CODES
    late: dict = {}      # 20 Dec (SMS audit cause 2): the code before a resend still opens it until its own end; tries count for both together
    for u in users:
        rs = db.scalars(select(M.OtpRequest).where(M.OtpRequest.user_id == u.id, M.OtpRequest.purpose == purpose, M.OtpRequest.channel == channel, M.OtpRequest.code_hash.isnot(None)).order_by(M.OtpRequest.at.desc(), M.OtpRequest.id.desc()).limit(LIVE_CODES)).all()
        rs = [r for r in rs if not r.used_at and r.expires_at >= now]
        if rs: rows.append((rs[0], u)); late[rs[0].id] = rs[1:]
    rows.sort(key=lambda x: -x[0].at); live = sorted([x for x in rows if x[1].verified][:1] + [x for x in rows if not x[1].verified][:ASKED], key=lambda x: x[0].id)
    if not live: raise bad
    for r, _ in live:
        db.refresh(r, with_for_update=True)   # two guesses at once count as two
        for x in late[r.id]: db.refresh(x, with_for_update=True)
    live = [(r, u) for r, u in live if not r.used_at]
    tries = lambda r: r.attempts + sum(x.attempts for x in late[r.id])
    from .auth_otp import locked
    open_ = [(r, u) for r, u in live if tries(r) < OTP_MAX_ATTEMPTS and not locked(db, u.id)]   # audit 12 Dec: also across the account's earlier codes this hour
    if not open_: db.rollback(); raise (HTTPException(429, "Too many wrong attempts — request a new code") if live else bad)
    code = (code or "").strip()
    if len(code) == 6 and code.isascii() and code.isdigit():
        for r, u in open_:
            for x in [r, *late[r.id]]:
                if hmac.compare_digest(otp_hash(x.id, code), x.code_hash):
                    for y in [r, *late[r.id]]:
                        if y is not x: y.used_at = now      # one code proves it; the other closes with it
                    return x, u
    for r, _ in live: r.attempts += 1
    shut = all(tries(r) >= OTP_MAX_ATTEMPTS for r, _ in live); db.commit()
    raise (HTTPException(429, "Too many wrong attempts — request a new code") if shut else bad)

def use(r: M.OtpRequest): r.used_at, r.verified = M.now_ms(), True

def unproved_with_password(u: M.User) -> bool:
    from .perms import STAFF_ROLES
    return not (u.email_verified or u.verified) and u.role not in STAFF_ROLES and not (u.password_hash or "!").startswith("!")

def waits_for_second_step(db: Session, u: M.User) -> bool:
    """An unproved account with a password AND a second factor: the code alone takes nothing away (somebody who can read the mailbox would pass both). It asks for the second step first;
    who can answer it keeps everything (confirmed). Whoever can't, because a stranger had set it, isn't locked out: they sign up, unfinished accounts stand in nobody's way, and from then
    on the code is for THEIR account."""
    from .routes_security import mfa_on
    return unproved_with_password(u) and mfa_on(db, u)

def confirmed(db: Session, u: M.User, how: str) -> None:
    """After the second step of a sign-in by a code to the address or by Google: both were shown, so it is the owner's own account, password and all."""
    if how in ("email code", "google") and not u.verified: room(db, u.email); u.email_verified = True; done(db, u)

def strip(db: Session, u: M.User, *, words: str = "out", tell: bool = False) -> None:
    """Everything somebody could come back with, whoever set it: password, second step and its recovery codes, the phone (also a proved one), every code under way (sign-in, phone change,
    device sign-in), an address change under way, every session with its push messages and approved devices. The ONE list: for a first proof and for a recovery by staff. Caller commits."""
    from .session_end import end
    from .private_account import fresh_settings; fresh_settings(db, u)   # the settings are written below: read anew under the row lock first (settings_lock)
    u.password_hash = "!otp-only"; u.totp_secret = None; u.mfa_required = False; u.token_version = (u.token_version or 0) + 1; u.phone, u.phone_verified = None, False
    st = {k: v for k, v in (u.settings or {}).items() if k not in ("totpPending", "totpLastStep")}
    if st != (u.settings or {}): u.settings = st
    for r in db.scalars(select(M.OtpRequest).where(M.OtpRequest.user_id == u.id, M.OtpRequest.used_at.is_(None)).order_by(M.OtpRequest.id).with_for_update()): r.used_at = M.now_ms()
    for ns in ("email_change", "email_own", "totpUsed", LATE):
        if k := db.get(M.KV, (ns, u.id)): db.delete(k)
    db.query(M.RecoveryCode).filter(M.RecoveryCode.user_id == u.id).delete(); end(db, u.id, tell=tell, words=words)
    from .phone_accounts import stripped; stripped(db, u)

def proved(db: Session, u: M.User, ip: str = "") -> None:
    """The address was proved just now. If it never was before and somebody had already put a password on the account (POST /auth/signup), that wasn't the owner's doing as far as we can
    know: everything a stranger could come back with ends (strip). Caller commits. (Not asked when waits_for_second_step.)"""
    strange, u.email_verified = unproved_with_password(u), True
    if k := db.get(M.KV, (GIVEN_BACK, u.id)): db.delete(k)
    if not strange: return
    from .routes_security import event
    strip(db, u)
    event(db, u, "password_reset", "the email was confirmed for the first time", ip); audit(db, u.handle, "auth.first_proof")
    db.add(M.Notice(user_id=u.id, kind="system", title="Your email is confirmed", body="A password had been set on this account before your email was confirmed. It was removed and every other device was signed out. From now on you sign in with a code.", route="SecurityCenter"))
