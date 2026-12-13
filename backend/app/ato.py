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
    now = time.time(); r = _redis()
    if r:
        try:
            k = "vl:ato:" + key; p = r.pipeline()
            p.zadd(k, {member: now}); p.zremrangebyscore(k, 0, now - WINDOW); p.zcard(k); p.expire(k, WINDOW)
            return int(p.execute()[2])
        except Exception: pass
    with _lock:
        s = _mem.setdefault(key, {}); s[member] = now
        for m in [m for m, t in s.items() if t < now - WINDOW]: s.pop(m, None)
        return len(s)

def _count(key: str) -> int:
    now = time.time(); r = _redis()
    if r:
        try: r.zremrangebyscore("vl:ato:" + key, 0, now - WINDOW); return int(r.zcard("vl:ato:" + key))
        except Exception: pass
    with _lock: return sum(1 for t in _mem.get(key, {}).values() if t >= now - WINDOW)

def _lock_set(key: str):
    r = _redis()
    if r:
        try: r.set("vl:ato:lock:" + key, "1", ex=LOCK_MIN * 60); return
        except Exception: pass
    with _lock: _mem["lock:" + key] = {"until": time.time() + LOCK_MIN * 60}

def _locked(key: str) -> bool:
    r = _redis()
    if r:
        try: return bool(r.exists("vl:ato:lock:" + key))
        except Exception: pass
    with _lock: return _mem.get("lock:" + key, {}).get("until", 0) > time.time()

def unlock(ident: str) -> None:
    """After the person proves who they are (forgot-password code): lift the password-guessing pause on that identifier."""
    r = _redis()
    if r:
        try: r.delete("vl:ato:lock:acct:" + ident, "vl:ato:f:" + ident, "vl:ato:n:" + ident)
        except Exception: pass
    with _lock:
        for k in ("lock:acct:" + ident, "f:" + ident, "n:" + ident): _mem.pop(k, None)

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

def failed(db: Session, ident: str, ip: str, users: list[M.User]):
    """Record a wrong password for `ident` (users = accounts behind that identifier, possibly none)."""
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
def _clear(key: str):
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
    from .security import audit
    audit(db, a.id, "ato.unlock", f"{ident[:60]} · {b.reason[:200]}")
    for u in db.scalars(select(M.User).where(or_(M.User.email == ident, M.User.handle == ident)).limit(2)):
        db.add(M.Notice(user_id=u.id, kind="system", title="Password sign-in is open again",
                        body="Our security team ended the pause on password sign-in for your account. If you did not ask for this, change your password and turn on 2-step sign-in."))
    db.commit()
    return {"ok": True, "identifier": ident, "locked": False}
