"""R153: up to 5 accounts with one mobile number (features.phoneAccounts, OFF; limits.accountsPerPhone 1-5). Design read by vibeloop5 (PHONE_ACCOUNTS_DESIGN).

One account, the FIRST, has the number in users.phone, as always. Up to 4 more are tied to it and have no users.phone, so the number stays unique in the database.
  KV phone_also     key = first account     {b: short index of the number, ids: [...], asks: {account: asked at}}
  KV phone_also_of  key = the other account {first, at}
A tie counts only while both rows agree AND the first still has that very number: a changed, taken away or deleted number ends its ties by itself. No plain number is stored.
  POST /me/phone/start + /confirm                a number somebody else has: after its code came back the first account is asked (ask)
  GET  /me/phone/accounts                        the accounts of my number, and who asks
  POST /me/phone/accounts/{uid} {yes}            the first account answers
  DELETE /me/phone/accounts/{uid}                the first ends a tie; "me": I leave
  POST /me/phone/key                             a key for this phone and this account (below)
Signing in by SMS to such a number: an SMS alone is not enough, because numbers are given to new people. The right code gives a ticket, never a session and never a list:
  POST /auth/phone/known {ticket, keys}          the accounts this phone has a key of (nothing else is named)
  POST /auth/phone/open  {ticket, key}           one of them, signed in; the key is used up (the app asks for a new one once signed in)
  POST /auth/phone/ask   {ticket, account}       any other phone: the @ID or email is typed; a code goes to its own email. The answer is always the same
  POST /auth/phone/prove {ticket, account, code} that code, or the account's authenticator
A key ends when its session is ended (any sign-out), at a new password or address (token_version), and after 180 days. It is there for a sign-in that ran out by itself."""
import hashlib, hmac, secrets
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import String, cast, select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .ratelimit import client_ip, enforce
from .security import audit, current_sid, current_user
from .stepup import require_step_up

router = APIRouter(tags=["accounts"])
LIST, OF, KEY, TICKET = "phone_also", "phone_also_of", "phone_key", "phone_ticket"
DAY = 86_400_000
TICKET_MS, MAIL_MS, TRIES, ASKS, ASK_DAYS, KEY_DAYS, KEYS = 2 * 60_000, 10 * 60_000, 5, 3, 7, 180, 10
BAD = "That didn't work. Check the account and the code, or start again"
TAKEN = "This number is already used by another account"


def on(db: Session) -> bool:
    """Read past the config cache: turned OFF, an SMS sign-in is at once what it always was (one token), never a choice from a cached ON."""
    from .config_resolver import resolve
    was = db.info.get("cfg_dirty"); db.info["cfg_dirty"] = True                     # resolve() then neither serves nor stores a cached copy
    try: return resolve(db, None)["features"].get("phoneAccounts") is True
    finally:
        if was: db.info["cfg_dirty"] = was
        else: db.info.pop("cfg_dirty", None)

def limit(db: Session) -> int:
    from .config_resolver import resolve
    try: return max(1, min(5, int((resolve(db, None).get("limits") or {}).get("accountsPerPhone", 5))))
    except (TypeError, ValueError): return 1

def _b(phone: str | None) -> str:
    from .pii import bidx
    return (bidx("phone", phone) or "")[:32]

def _h(s: str) -> str: return hashlib.sha256(s.encode()).hexdigest()
def _gone(u: M.User | None) -> bool: return u is None or bool((u.settings or {}).get("deletedAt"))
def _row(db: Session, ns: str, key: str) -> dict:
    r = db.get(M.KV, (ns, key), populate_existing=True); return dict(r.value) if r and isinstance(r.value, dict) else {}
def _put(db: Session, ns: str, key: str, v: dict): db.merge(M.KV(ns=ns, key=key, value=v)); db.flush()
def _drop(db: Session, ns: str, key: str):
    if r := db.get(M.KV, (ns, key)): db.delete(r); db.flush()

def _hold(db: Session, *ids: str):
    """People before anything that hangs on them, always in the same order. Every change of a group starts here."""
    for i in sorted(set(ids)): db.scalar(select(M.User).where(M.User.id == i).with_for_update().execution_options(populate_existing=True))

def others(db: Session, first: M.User | None) -> list[M.User]:
    """The accounts tied to this first account's number, as it is now."""
    if _gone(first) or not first.phone or not first.phone_verified: return []
    v = _row(db, LIST, first.id)
    if not v.get("ids") or v.get("b") != _b(first.phone): return []
    us = [db.get(M.User, i) for i in v["ids"]]
    return [u for u in us if not _gone(u) and not u.phone_verified and _row(db, OF, u.id).get("first") == first.id]

def first_of(db: Session, u: M.User) -> M.User | None:
    """The first account of the number this account is tied to. None: it isn't, or the tie has ended."""
    f = db.get(M.User, _row(db, OF, u.id).get("first") or "")
    return f if f and any(x.id == u.id for x in others(db, f)) else None

def has_mobile(db: Session, u: M.User) -> bool: return bool(u.phone_verified) or (on(db) and first_of(db, u) is not None)

def provable(db: Session, u: M.User) -> bool:
    """Can it show on a new phone who it is? Otherwise a group would lock it out there."""
    from .routes_security import authenticator_on as mfa_on      # the authenticator only: a fixed PIN never stands in for the email proof (vibeloop5)
    from .signup_proof import says_proved
    return mfa_on(db, u) or (bool(u.email) and says_proved(db, u))

def _tell(db: Session, uid: str, title: str, body: str): db.add(M.Notice(user_id=uid, kind="system", title=title, body=body, route="PhoneAccounts"))


# ---------- tying an account to a number ----------
def ask(db: Session, u: M.User, phone: str, ip: str) -> dict:
    """The code for a number that another account has just came back. That proves the phone, not that the first account agrees: it is asked."""
    from .auth_otp import mask_phone, phone_taken
    from .v2common import blocked_between
    f = phone_taken(db, phone, u.id)
    if not f: raise HTTPException(409, TAKEN)
    _hold(db, f.id, u.id)
    if _gone(f) or f.phone != phone or not f.verified or not f.phone_verified: raise HTTPException(409, TAKEN)
    if u.phone_verified: raise HTTPException(409, "This account already has its own number. Use an account without one")
    if not provable(db, u): raise HTTPException(409, "Confirm your email first, so that you can sign in on a new phone")
    done = {"phone": mask_phone(phone), "phoneVerified": False, "waiting": True}
    if first_of(db, u): raise HTTPException(409, "This account already shares a number. Leave that one first")
    now = M.now_ms(); v = _row(db, LIST, f.id)
    if v.get("b") != _b(phone): v = {"b": _b(phone), "ids": [], "asks": {}}
    asks = {k: t for k, t in (v.get("asks") or {}).items() if now - t < ASK_DAYS * DAY}
    if u.id not in asks and len(asks) < 5 and not blocked_between(db, f.id, u.id):      # the same answer whether or not it is passed on
        asks[u.id] = now; _put(db, LIST, f.id, {**v, "asks": asks})
        _tell(db, f.id, f"Add {u.handle} to your number?", f"{u.handle} proved your mobile number and wants to share it. Say no if you don't know this account.")
    audit(db, u.handle, "account.phone_share_asked", mask_phone(phone)); db.commit()
    return done

ENDED = "Sign in with your email or @ID, or add a number of your own."

def end_all(db: Session, uid: str):
    """The first account's number is gone, or the account is: everybody tied to it is told. Caller commits."""
    for i in _row(db, LIST, uid).get("ids") or []:
        if _row(db, OF, i).get("first") == uid: _drop(db, OF, i); _tell(db, i, "Your shared number has ended", ENDED)
    _drop(db, LIST, uid)

def erased(db: Session, uid: str):
    """Also out of the lists of people who share, or were asked to share, their number with this account. Caller commits."""
    end_all(db, uid)
    for r in db.scalars(select(M.KV).where(M.KV.ns == LIST, cast(M.KV.value, String).contains(uid, autoescape=True)).with_for_update()):
        r.value = {**r.value, "ids": [i for i in r.value.get("ids") or [] if i != uid], "asks": {k: t for k, t in (r.value.get("asks") or {}).items() if k != uid}}

def moved(db: Session, u: M.User):
    """After a change of users.phone: whatever hung on the number before ends, and with a number of its own the account leaves somebody else's. Caller commits."""
    v = _row(db, LIST, u.id)
    if v and v.get("b") != _b(u.phone): end_all(db, u.id)
    if u.phone: _drop(db, OF, u.id)

def stripped(db: Session, u: M.User):
    """Recovery took everything away somebody could come back with: a shared number is such a thing too. Caller commits."""
    end_all(db, u.id); _drop(db, OF, u.id); _drop(db, TICKET, u.id)

def export(db: Session, u: M.User) -> dict:
    """For "download my data": who shares a number with me, never the number."""
    f = first_of(db, u); return {"sharedBy": f.handle if f else None, "sharedWith": [x.handle for x in others(db, u)], "askedBy": len(_row(db, LIST, u.id).get("asks") or {})}

def _json(u: M.User) -> dict: return {"id": u.id, "handle": u.handle, "name": u.name, "hue": u.hue}

@router.get("/me/phone/accounts")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .auth_otp import mask_phone
    if not on(db): return {"on": False, "limit": 1, "phone": None, "accounts": [], "asks": [], "sharedBy": None}
    f = first_of(db, u); v = _row(db, LIST, u.id); now = M.now_ms(); asks = []
    if u.phone_verified and v.get("b") == _b(u.phone):
        asks = [x for x in (db.get(M.User, i) for i, t in (v.get("asks") or {}).items() if now - t < ASK_DAYS * DAY) if not _gone(x) and not x.suspended]
    return {"on": True, "limit": limit(db), "phone": mask_phone((f or u).phone) if f or u.phone_verified else None, "accounts": [_json(x) for x in others(db, u)],
            "asks": [_json(x) for x in asks], "sharedBy": _json(f) if f else None}

class AnswerIn(BaseModel): yes: bool

@router.post("/me/phone/accounts/{uid}")
def answer(uid: str, b: AnswerIn, u: M.User = Depends(current_user), db: Session = Depends(get_db), _su=Depends(require_step_up("phone_change", always=True))):
    if not on(db): raise HTTPException(403, "Not available right now")
    _hold(db, u.id, uid); v = _row(db, LIST, u.id); x = db.get(M.User, uid)
    if v.get("b") != _b(u.phone) or not u.phone_verified or M.now_ms() - (v.get("asks") or {}).get(uid, 0) >= ASK_DAYS * DAY: raise HTTPException(404, "Nobody asks for that any more")
    asks = {k: t for k, t in v["asks"].items() if k != uid}; now_in = [a.id for a in others(db, u)]
    if b.yes:
        if len(now_in) + 1 >= limit(db): raise HTTPException(409, f"A number can have {limit(db)} accounts")
        if not provable(db, u): raise HTTPException(409, "Confirm your email first, so that you can sign in on a new phone")
        if _gone(x) or x.suspended or x.phone_verified or first_of(db, x): raise HTTPException(409, "That account can't be added any more")
        now_in.append(uid); _put(db, OF, uid, {"first": u.id, "at": M.now_ms()})
        _tell(db, uid, "Your account has a mobile number now", f"{u.handle} said yes. You can sign in by SMS with the shared number.")
        audit(db, u.handle, "account.phone_shared", x.handle)
    _put(db, LIST, u.id, {**v, "ids": now_in, "asks": asks}); db.commit()
    return mine(u, db)

@router.delete("/me/phone/accounts/{uid}")
def leave(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always possible, also with the switch off: nobody is kept in a group."""
    me = uid == "me"; f = db.get(M.User, _row(db, OF, u.id).get("first") or "") if me else u; who = u.id if me else uid
    if not f: raise HTTPException(404, "Not on a shared number")
    _hold(db, f.id, who)
    if _row(db, OF, who).get("first") != f.id: raise HTTPException(404, "Not on this number")
    _drop(db, OF, who); v = _row(db, LIST, f.id)
    if v: _put(db, LIST, f.id, {**v, "ids": [i for i in v.get("ids") or [] if i != who]})
    if me: _tell(db, f.id, "An account left your number", f"{u.handle} doesn't use your mobile number any more.")
    else: _tell(db, who, "Your shared number has ended", ENDED)
    audit(db, u.handle, "account.phone_share_ended", who); db.commit(); return mine(u, db)


# ---------- the phone's own key ----------
def _keys(db: Session, u: M.User) -> dict:
    now = M.now_ms(); return {h: k for h, k in (_row(db, KEY, u.id).get("keys") or {}).items() if k.get("tv") == (u.token_version or 0) and now - k.get("at", 0) < KEY_DAYS * DAY}

@router.post("/me/phone/key")
def new_key(u: M.User = Depends(current_user), sid: str | None = Depends(current_sid), db: Session = Depends(get_db)):
    """Only for an account on a shared number, from a running session; a phone keeps one key an account."""
    if not on(db) or not sid or not (others(db, u) or first_of(db, u)): return {"key": None}
    _hold(db, u.id); s = db.get(M.AuthSession, sid, populate_existing=True)
    if not s or s.user_id != u.id or s.revoked_at: raise HTTPException(401, "Session ended — sign in again")
    sec = secrets.token_urlsafe(32); keys = {h: k for h, k in _keys(db, u).items() if k["sid"] != sid}
    for h in sorted(keys, key=lambda h: keys[h]["at"])[: max(0, len(keys) - KEYS + 1)]: del keys[h]
    _put(db, KEY, u.id, {"keys": {**keys, _h(sec): {"sid": sid, "tv": u.token_version or 0, "at": M.now_ms()}}}); db.commit()
    return {"key": f"{u.id}.{sec}"}

def forget_keys(db: Session, uid: str, sids: list[str] | None, stay: str | None = None):
    """From session_end.end: a phone that was signed out isn't a known phone any more. sids None: every phone but `stay`. Caller commits."""
    r = db.get(M.KV, (KEY, uid), with_for_update=True, populate_existing=True)
    if not r: return
    keys = (r.value or {}).get("keys") or {}; left = {h: k for h, k in keys.items() if k.get("sid") == stay or (sids is not None and k.get("sid") not in sids)}
    if len(left) != len(keys): r.value = {"keys": left}

def _opened(db: Session, key: str) -> tuple[M.User, str] | None:
    uid, _, sec = key.partition("."); u = db.get(M.User, uid[:40]); h = _h(sec)
    return (u, h) if not _gone(u) and sec and any(hmac.compare_digest(h, x) for x in _keys(db, u)) else None


# ---------- signing in by SMS ----------
def choice(db: Session, first: M.User, req: Request) -> dict | None:
    """After the right SMS code (the caller has used it up). None: an account with a number of its own, everything as always."""
    if not on(db) or not others(db, first): return None
    from .crypto_store import fernet
    from .signup_proof import device
    t = secrets.token_urlsafe(32); _put(db, TICKET, first.id, {"h": _h(t), "b": _b(first.phone), "d": _h(device(req)), "exp": M.now_ms() + TICKET_MS, "tries": 0, "asks": 0})
    audit(db, first.handle, "auth.phone_ticket"); db.commit()
    return {"chooseAccount": True, "phoneTicket": fernet().encrypt(f"{first.id}.{t}".encode()).decode(), "expiresIn": TICKET_MS // 1000}

def _parts(t: str) -> tuple[str, str]:
    """(first account, secret). The ticket is sealed: the number's new owner learns nothing about who had it before."""
    from .crypto_store import fernet
    try: fid, _, sec = fernet().decrypt(t.encode()).decode().partition(".")
    except Exception: return "", ""
    return fid[:40], sec

def _ticket(db: Session, t: str, req: Request, count: str = "", also: str = "") -> tuple[M.User, dict, list[M.User]]:
    """The first account, the ticket's row (locked by the first account's) and everybody on the number. count: one more try of that kind, kept also when it fails."""
    from .signup_proof import device
    bad = HTTPException(400, "This sign-in has ended. Ask for a new SMS code"); fid, sec = _parts(t)
    enforce("otp_verify", "phone:" + _h(t)[:32], ip=client_ip(req))      # by the ticket, not the account: nobody uses up somebody else's tries
    _hold(db, fid, also); f = db.get(M.User, fid); v = _row(db, TICKET, fid)
    if not on(db) or _gone(f) or not v or not hmac.compare_digest(_h(sec), v["h"]) or v["exp"] < M.now_ms() or v["d"] != _h(device(req)) or v["b"] != _b(f.phone) or v["tries"] >= TRIES: db.rollback(); raise bad
    if count:
        if count == "asks" and v["asks"] >= ASKS: db.rollback(); raise HTTPException(429, "Too many tries. Ask for a new SMS code")
        v[count] += 1; _put(db, TICKET, f.id, v)
    return f, v, [f, *others(db, f)]

def _enter(db: Session, f: M.User, u: M.User, req: Request, how: str) -> dict:
    """The ticket is used up, then the ordinary way in: the second step, age and suspension ask what they always ask."""
    from .auth_otp import login_extras
    from .routes_security import sign_in_or_challenge
    from .v2common import user_json
    _drop(db, TICKET, f.id); audit(db, u.handle, "auth.otp_login", how)
    return sign_in_or_challenge(db, u, req, "phone code", {"user": {**user_json(u), "role": u.role}, "accounts": [user_json(u)], **login_extras(db, u)}, proved=True)

class KnownIn(BaseModel): ticket: str = Field(min_length=20, max_length=400); keys: list[str] = Field(default_factory=list, max_length=10)

@router.post("/auth/phone/known")
def known(b: KnownIn, req: Request, db: Session = Depends(get_db)):
    _, _, group = _ticket(db, b.ticket, req); ids = {u.id for u in group}; out = []
    for k in b.keys:
        if (x := _opened(db, k[:120])) and x[0].id in ids and all(a["id"] != x[0].id for a in out): out.append(_json(x[0]))
    db.rollback(); return {"accounts": out}

class OpenIn(BaseModel): ticket: str = Field(min_length=20, max_length=400); key: str = Field(min_length=20, max_length=120)

@router.post("/auth/phone/open")
def open_known(b: OpenIn, req: Request, db: Session = Depends(get_db)):
    f, _, group = _ticket(db, b.ticket, req, "tries", b.key.partition(".")[0][:40]); x = _opened(db, b.key)
    if not x or x[0].id not in {u.id for u in group}: db.commit(); raise HTTPException(400, BAD)
    u, h = x; r = db.get(M.KV, (KEY, u.id), with_for_update=True, populate_existing=True); keys = dict((r.value or {}).get("keys") or {}) if r else {}
    if h not in keys: db.commit(); raise HTTPException(400, BAD)                      # two phones with one key: the second one is refused
    del keys[h]; r.value = {"keys": keys}; return _enter(db, f, u, req, "shared number, known phone")

def _typed(group: list[M.User], account: str) -> M.User | None:
    """Only among the accounts of this number, so that nothing is learnt about anybody else's."""
    from .auth_otp import one_name
    from .v2common import bare_handle
    n = one_name(account); hit = [u for u in group if (u.email or "").lower() == n or "@" + bare_handle(u.handle) == n]
    return hit[0] if len(hit) == 1 else None                                         # two accounts with one email: the @ID says which

class AskIn(BaseModel): ticket: str = Field(min_length=20, max_length=400); account: str = Field(min_length=3, max_length=200)

@router.post("/auth/phone/ask")
def ask_proof(b: AskIn, req: Request, db: Session = Depends(get_db)):
    """The same answer for an account of this number, of another one, and for none."""
    from .auth_otp import issue
    from .routes_security import authenticator_on as mfa_on      # the authenticator only: a fixed PIN never stands in for the email proof (vibeloop5)
    from .signup_proof import says_proved
    f, v, group = _ticket(db, b.ticket, req, "asks"); v["exp"] = max(v["exp"], M.now_ms() + MAIL_MS); _put(db, TICKET, f.id, v); db.commit()      # a mail takes longer than an SMS
    u = _typed(group, b.account); out = {}
    if u and (mfa_on(db, u) or not u.email or not says_proved(db, u)): u = None      # its authenticator is the proof
    who = f"phone_share:{f.id}"
    try: out = issue(db, u, channel="email", purpose="phone_share", target=u.email if u else who, identifier=who, ip=client_ip(req))
    except HTTPException: db.rollback()                                             # too many codes to that address: said to nobody here
    return {"sent": True, "expiresIn": MAIL_MS // 1000, "message": "If that account uses this number, we sent a code to its email. You can also use its authenticator app.", **({"demoCode": out["demoCode"]} if "demoCode" in out else {})}

class ProveIn(AskIn): code: str = Field(min_length=6, max_length=24)

@router.post("/auth/phone/prove")
def prove(b: ProveIn, req: Request, db: Session = Depends(get_db)):
    from . import routes_security as RS
    from .auth_otp import check
    f, _, group = _ticket(db, b.ticket, req, "tries"); fid = f.id; db.commit()        # counted, whatever comes next
    u = _typed(group, b.account); bad = HTTPException(400, BAD)
    if not u: raise bad
    _hold(db, fid, u.id); t = _row(db, TICKET, fid)                                  # people before code rows; somebody else may have used the ticket meanwhile
    if not t or not hmac.compare_digest(t["h"], _h(_parts(b.ticket)[1])): db.rollback(); raise bad
    try:
        if RS.authenticator_on(db, u):                                                         # asked first: without it the next line would be a session
            t = RS.sign_in_or_challenge(db, u, req, "phone code", proved=True).get("mfaTicket")
            if not t: raise bad
            out = RS.mfa_verify(RS.MfaIn(ticket=t, code=b.code), req, db); _drop(db, TICKET, fid); db.commit(); return {**out, "accounts": [a for a in out["accounts"] if a["id"] == out["user"]["id"]]}
        r = check(db, u, purpose="phone_share", channel="email", code=b.code, ip=client_ip(req))
        if (r.target or "").lower() != (u.email or "").lower(): raise bad            # mailed to the address it had before
    except HTTPException: db.rollback(); raise bad
    return _enter(db, f, u, req, "shared number, email code")
