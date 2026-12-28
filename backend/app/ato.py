"""Account-takeover detection on password sign-in (EM-20-018, vlq #216). Complements the per-identifier/IP rate limit:

  * Distributed guessing on ONE account: ≥ ACCOUNT_FAILS wrong passwords in an hour from ≥ ACCOUNT_IPS different networks →
    password sign-in for that account pauses for LOCK_MIN minutes (other sign-in methods keep working: email/SMS code, device
    approval). The owner of the account gets a notice + push and a security event; the right password during the pause is
    refused with the same message, so an attacker learns nothing.
  * Credential stuffing from ONE network: wrong passwords for ≥ STUFF_IDENTS different identifiers in an hour, and for at least
    STUFF_SHARE of all accounts tried there (a mobile network is thousands of people, some of whom mistype) → that IP's
    password sign-ins are refused for LOCK_MIN minutes (429). Logged as an incident signal.
  * After repeated failures, a successful sign-in from a NEW device is flagged (security event "suspicious_sign_in" + notice).
Counters: Redis when configured (shared by all API processes), else this process. Never stores passwords or full IPs in the DB
(security events mask IPs). Switch: security.atoDetection (default on).
"""
import threading, time
from sqlalchemy.orm import Session
from . import models as M
from .server_bridge import bridge

WINDOW = 3600
ACCOUNT_FAILS, ACCOUNT_IPS = 10, 3
STUFF_IDENTS, STUFF_SHARE = 100, 0.8
LOCK_MIN = 15
_mem: dict[str, dict] = {}
_lock = threading.Lock()


def _redis():
    try:
        from .observability import _redis as r
        return r()
    except Exception: return None

def _add(key: str, member: str) -> int:
    """Add member to a set with a 1-hour window; returns the distinct count."""
    now = time.time(); bridge.send("ato.add", key, [[member, now]]); return _add_here(key, {member: now})

def take(kind: str, key: str, x=None):
    """What another server counted (server_bridge): the same account or network is one, wherever it was tried."""
    if kind == "ato.add": _add_here(key, {m: t for m, t in x})
    elif kind == "ato.lock": _lock_here(key, int(x))
    elif kind == "ato.clear": _clear_here(key)

def copy(most: int, each: int):
    """The counts and pauses as they are now, for a server that has just begun."""
    r = _redis(); now = time.time()
    if r:
        for i, k in enumerate(r.scan_iter("vl:ato:*", count=1000)):
            if i >= most: return
            key = k.decode()[len("vl:ato:"):]
            if key.startswith("lock:"):
                if (left := r.ttl(k)) > 0: yield ("ato.lock", key[5:], left)
            elif rows := r.zrange(k, -each, -1, withscores=True): yield ("ato.add", key, [[m.decode(), t] for m, t in rows])
        return
    with _lock: rows = [(k, dict(v)) for k, v in _mem.items()][:most]
    for k, v in rows:
        if k.startswith("lock:"):
            if v["until"] > now: yield ("ato.lock", k[5:], v["until"] - now)
        elif v: yield ("ato.add", k, list(v.items())[-each:])

def _add_here(key: str, members: dict[str, float]) -> int:
    now = time.time(); r = _redis()
    if r:
        try:
            k = "vl:ato:" + key; p = r.pipeline()
            p.zadd(k, members); p.zremrangebyscore(k, 0, now - WINDOW); p.zcard(k); p.expire(k, WINDOW)
            return int(p.execute()[2])
        except Exception: pass
    with _lock:
        s = _mem.setdefault(key, {}); s.update(members)
        for m in [m for m, t in s.items() if t < now - WINDOW]: s.pop(m, None)
        return len(s)

def _count(key: str) -> int:
    now = time.time(); r = _redis()
    if r:
        try: r.zremrangebyscore("vl:ato:" + key, 0, now - WINDOW); return int(r.zcard("vl:ato:" + key))
        except Exception: pass
    with _lock: return sum(1 for t in _mem.get(key, {}).values() if t >= now - WINDOW)

def _lock_set(key: str): bridge.send("ato.lock", key, LOCK_MIN * 60); _lock_here(key, LOCK_MIN * 60)

def _lock_here(key: str, sec: int):
    r = _redis()
    if r:
        try: r.set("vl:ato:lock:" + key, "1", ex=max(1, sec)); return
        except Exception: pass
    with _lock: _mem["lock:" + key] = {"until": time.time() + sec}

def _locked(key: str) -> bool:
    r = _redis()
    if r:
        try: return bool(r.exists("vl:ato:lock:" + key))
        except Exception: pass
    with _lock: return _mem.get("lock:" + key, {}).get("until", 0) > time.time()

def reset():  # tests
    with _lock: _mem.clear()

def _on(db: Session) -> bool:
    from .user_app import setting
    try: return bool(setting(db, "security.atoDetection"))
    except Exception: return True


def blocked(db: Session, ident: str, ip: str) -> str | None:
    """Checked before the password is even compared."""
    # Locks first (memory/Redis only): the switch is read only when a lock exists, so ordinary sign-ins don't resolve config.
    why = "ip" if _locked("ip:" + ip) else "account" if _locked("acct:" + ident) else None
    return why if why and _on(db) else None

KEEP_AN_HOUR = 20      # wrong passwords written down per account and hour: a flood of guesses never floods the records

def _note(db: Session, ident: str, ip: str, users: list[M.User]) -> None:
    """Kept for the staff page of sign-in problems: never the password, and without an account only a number for the day (the typed name could be anybody's).
    Both ways write once, so how long "wrong" takes doesn't say whether there is an account."""
    if users:
        if _add("kept:" + ident, f"{time.time():.6f}") > KEEP_AN_HOUR: return
        from .routes_security import event
        for u in users: event(db, u, "password_wrong", "", ip)
    else:
        from .kvutil import kv_lock
        from .observability import _ist_day
        r = kv_lock(db, "signin_unknown", _ist_day()); r.value = {"n": int((r.value or {}).get("n", 0)) + 1}
    db.commit()

def failed(db: Session, ident: str, ip: str, users: list[M.User]):
    """Record a wrong password for `ident` (users = accounts behind that identifier, possibly none)."""
    _note(db, ident, ip, users)
    if not _on(db): return
    fails = _add("f:" + ident, f"{time.time():.6f}")
    nets = _add("n:" + ident, ip)
    if fails >= ACCOUNT_FAILS and nets >= ACCOUNT_IPS and not _locked("acct:" + ident):
        _lock_set("acct:" + ident)
        from .routes_security import event
        for u in users:
            event(db, u, "password_guessing", f"{fails} wrong passwords from {nets} networks in 1 h — password sign-in paused {LOCK_MIN} min", ip)
            db.add(M.Notice(user_id=u.id, kind="system", title="Someone is trying to guess your password",
                            body=f"We paused password sign-in for {LOCK_MIN} minutes. You can still sign in with a code. Consider changing your password and turning on 2-step sign-in."))
            try:
                from .push import queue
                queue(u.id, "security", "Someone is trying to guess your password", "Password sign-in is paused for a while. Open Settings → Security.", {"route": "SecurityCenter"}, force=True)
            except Exception: pass
        db.commit()
    bad = _add("s:" + ip, ident)
    if bad >= STUFF_IDENTS and bad >= STUFF_SHARE * (bad + _count("g:" + ip)) and not _locked("ip:" + ip):
        _lock_set("ip:" + ip)
        import logging
        logging.getLogger("vibeloop.security").warning("sign-in stuffing suspected: one network tried %s identifiers in 1 h (no identifier, IP or secret is logged)", STUFF_IDENTS)

def succeeded(db: Session, u: M.User, ident: str, req) -> None:
    """After a correct password: flag a new-device sign-in that follows recent failures."""
    from .ratelimit import client_ip
    _add("g:" + client_ip(req), u.id)      # accounts, not sign-ins: one account signing in again and again hides nothing
    if _count("f:" + ident) < 3 or not _on(db): return
    from .routes_security import device_of, event
    from sqlalchemy import select, func
    did, name = device_of(req)
    known = db.scalar(select(func.count()).select_from(M.AuthSession).where(M.AuthSession.user_id == u.id, M.AuthSession.device_id == did))
    if not known:
        event(db, u, "suspicious_sign_in", f"{name} after {_count('f:' + ident)} wrong passwords", client_ip(req))
        db.add(M.Notice(user_id=u.id, kind="system", title="Sign-in after several wrong passwords",
                        body=f"{name} signed in after repeated wrong passwords. If this wasn't you, change your password and sign out other devices."))


# ---------------------------------------------------------------- staff unlock (audit row 41, 13 Dec). features.atoAdminUnlock OFF.
# A locked account opens by itself after LOCK_MIN minutes. This lets a security admin end the pause sooner for a person who asked support,
# after re-confirming their own identity (step-up), with a reason, audited, and with a notice to the account's owner. It clears only the
# account's pause and its wrong-password counters; it never clears a network (IP) pause, sets no password and signs nobody in.
def _clear(key: str): bridge.send("ato.clear", key); _clear_here(key)

def _clear_here(key: str):
    r = _redis()
    if r:
        try: r.delete("vl:ato:" + key, "vl:ato:lock:" + key)
        except Exception: pass
    with _lock: _mem.pop(key, None); _mem.pop("lock:" + key, None)

def ident_of(raw: str) -> str:
    """The same spelling sign-in counts under."""
    ident = raw.strip().lower()[:200]
    if ident.startswith("@"):
        from .v2common import bare_handle
        ident = "@" + bare_handle(ident)
    return ident

def account_locked(ident: str) -> bool: return _locked("acct:" + ident)

def unlock(ident: str) -> bool:
    """Lift the password-guessing pause on that identifier: an admin did it, or the person proved who they are (forgot-password code). True when it was locked."""
    was = _locked("acct:" + ident)
    for k in ("acct:" + ident, "f:" + ident, "n:" + ident): _clear(k)
    return was


from fastapi import APIRouter, Depends, HTTPException, Query   # noqa: E402
from pydantic import BaseModel, Field                          # noqa: E402
from .config_resolver import BASE                              # noqa: E402
from .db import get_db                                         # noqa: E402
from .feature_registry import META                             # noqa: E402
from .perms import perm                                        # noqa: E402
from .stepup import require_step_up as _stepup                 # noqa: E402

BASE["features"].setdefault("atoAdminUnlock", False); META["atoAdminUnlock"] = ("security", "vibeloop10", "high", [])
router = APIRouter(tags=["security"])
SEC = perm("security")

def _unlock_on(db: Session, a: M.User):
    from .realtime import feature
    if feature(db, a, "atoAdminUnlock") is not True: raise HTTPException(404, "Not available")

@router.get("/admin/security/account-locks")
def lock_state(identifier: str = Query(..., min_length=1, max_length=200), _: M.User = Depends(SEC), db: Session = Depends(get_db)):
    _unlock_on(db, _); ident = ident_of(identifier)
    return {"identifier": ident, "locked": account_locked(ident), "opensByItselfAfterMinutes": LOCK_MIN, "wrongPasswordsLastHour": _count("f:" + ident), "networksLastHour": _count("n:" + ident)}

class UnlockIn(BaseModel): identifier: str = Field(min_length=1, max_length=200); reason: str = Field(min_length=5, max_length=300)

@router.post("/admin/security/account-locks/unlock")
def staff_unlock(b: UnlockIn, a: M.User = Depends(SEC), db: Session = Depends(get_db), _su=Depends(_stepup("admin_change", always=True))):
    _unlock_on(db, a); ident = ident_of(b.identifier)
    if not unlock(ident): raise HTTPException(404, "That account is not paused")
    from sqlalchemy import or_, select
    from . import pii
    from .security import audit
    audit(db, a.id, "ato.unlock", f"{ident[:60]} · {b.reason[:200]}")
    for u in db.scalars(select(M.User).where(or_(pii.email_is(db, ident), M.User.handle == ident)).limit(2)):
        db.add(M.Notice(user_id=u.id, kind="system", title="Password sign-in is open again",
                        body="Our security team ended the pause on password sign-in for your account. If you did not ask for this, change your password and turn on 2-step sign-in."))
    db.commit()
    return {"ok": True, "identifier": ident, "locked": False}


# ---------------------------------------------------------------- sign-in problems on one page (owner, 17 Dec): what went wrong, when, for whom (masked), and why
PROBLEMS = {"wrong": ("Wrong password", ("password_wrong",)), "code": ("Wrong code", ("mfa_failed",)), "locked": ("Paused or locked", ("password_guessing",)),
            "ended": ("Session ended", ("session_revoked", "sessions_revoked")), "reset": ("Password reset", ("password_forgot_code", "password_reset", "password_reset_issued")),
            "unusual": ("Unusual sign-in", ("suspicious_sign_in", "refresh_token_reuse"))}
WHY = {"password_wrong": "The password was wrong", "mfa_failed": "The password was right, the second code was wrong", "password_guessing": "Many wrong passwords: password sign-in was paused",
       "session_revoked": "One device was signed out", "sessions_revoked": "All other devices were signed out", "password_forgot_code": "A code for a new password was asked for",
       "password_reset": "The password was changed with a code", "password_reset_issued": "Staff gave a new password", "suspicious_sign_in": "Signed in on a new device after wrong passwords",
       "refresh_token_reuse": "An old sign-in was used again: the device was signed out"}

def _masked(handle: str) -> str: h = (handle or "").lstrip("@"); return "@" + h[:2] + "•••" if h else "•••"

@router.get("/admin/signin-problems")
def problems(kind: str = Query("", max_length=10), day: str = Query("", pattern=r"^(\d{4}-\d{2}-\d{2})?$"), q: str = Query("", max_length=120), before: int | None = Query(None, ge=1),
             limit: int = Query(50, ge=1, le=100), a: M.User = Depends(perm("security.read")), db: Session = Depends(get_db)):
    """Newest first. Accounts and networks are masked; looking for one account is written to the history. Codes by SMS and e-mail come from the codes log, everything else from the sign-in records."""
    import datetime as dt
    from sqlalchemy import or_, select
    from .observability import _ist_day
    from .v2common import mask_email, mask_ip
    from .auth_otp import mask_phone
    from .routes_identity import OTP_MAX_ATTEMPTS
    if kind and kind not in PROBLEMS: raise HTTPException(422, "Unknown kind")
    E, O = M.SecurityEvent, M.OtpRequest; kinds = PROBLEMS[kind][1] if kind else tuple(WHY)
    eq = select(E, M.User.handle).join(M.User, M.User.id == E.user_id).where(E.kind.in_(kinds)); oq = select(O, M.User.handle).outerjoin(M.User, M.User.id == O.user_id).where(or_(O.attempts > 0, O.rate_limited.is_(True)))
    if kind == "code": oq = oq.where(O.attempts > 0, O.attempts < OTP_MAX_ATTEMPTS)
    if kind == "locked": oq = oq.where(or_(O.attempts >= OTP_MAX_ATTEMPTS, O.rate_limited.is_(True)))
    if day:
        try: lo = int(dt.datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=dt.timezone(dt.timedelta(hours=5, minutes=30))).timestamp() * 1000)
        except ValueError: raise HTTPException(422, "No such day")
        eq, oq = eq.where(E.at >= lo, E.at < lo + 86_400_000), oq.where(O.at >= lo, O.at < lo + 86_400_000)
    if before: eq, oq = eq.where(E.at < before), oq.where(O.at < before)
    if q.strip():
        from .pii import email_is
        from .security import audit
        i = ident_of(q); ids = list(db.scalars(select(M.User.id).where(M.User.handle == i if i.startswith("@") else or_(M.User.id == q.strip(), M.User.handle == "@" + i, email_is(db, i))).limit(10)))
        eq, oq = eq.where(E.user_id.in_(ids)), oq.where(O.user_id.in_(ids)); audit(db, a.handle, "signin.look", ", ".join(ids) or "nobody found"); db.commit()
    of = {k: x for x, (_, ks) in PROBLEMS.items() for k in ks}
    out = [{"id": f"e{e.id}", "at": e.at, "kind": of[e.kind], "account": _masked(h), "userId": e.user_id, "why": WHY[e.kind], "more": e.detail or "", "network": e.ip} for e, h in db.execute(eq.order_by(E.at.desc()).limit(limit))]
    if kind in ("", "code", "locked"):
        for o, h in db.execute(oq.order_by(O.at.desc()).limit(limit)):
            full = o.attempts >= OTP_MAX_ATTEMPTS; i = o.identifier or ""
            out.append({"id": o.id, "at": o.at, "kind": "locked" if full or o.rate_limited else "code", "account": _masked(h) if h else mask_email(i) if "@" in i[1:] else mask_phone(i), "userId": o.user_id,
                        "why": "Too many wrong codes: this code was locked" if full else "Asked for codes too often" if o.rate_limited else f"Wrong code, {o.attempts} " + ("try" if o.attempts == 1 else "tries"),
                        "more": {"sms": "by SMS", "email": "by e-mail"}.get(o.channel, ""), "network": mask_ip(o.ip) if o.ip else ""})
    out = sorted(out, key=lambda x: -x["at"])[:limit]; n = db.get(M.KV, ("signin_unknown", day or _ist_day()))
    return {"items": out, "next": out[-1]["at"] if len(out) == limit else None, "kinds": [{"id": k, "name": v[0]} for k, v in PROBLEMS.items()], "unknown": int((n.value or {}).get("n", 0)) if n else 0}
