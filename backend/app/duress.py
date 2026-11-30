"""Decoy ("duress") PIN for Hush (ONE LIST 192), designed with vibeloop5. OFF by default (features.duressPin).

A person sets a second PIN. When the app's lock is opened with it, the app calls POST /me/duress, and from then on THIS
session (sid) is a decoy session: the server hides the person's locked chats (Vibe Lock) everywhere this session looks,
in the chat list, a chat by id, message search and realtime frames, as if they didn't exist. Nothing in any answer, header
or count says "decoy". Optionally, chosen at setup while fully signed in, the other sessions are signed out (at most once an
hour). Leaving decoy mode means a full sign-in, which makes a new session; a token refresh keeps the same sid, so it keeps
the decoy too. Never wipes or erases anything.

Storage: KV duress/<uid> = {salt, hash, signOutOthers} (scrypt, per-user salt, compared with hmac.compare_digest; a dummy
hash runs when no PIN is set, so timing doesn't tell). KV duressS/<sid> marks a decoy session. If that row can't be read,
the session is treated as a decoy (fails closed: private chats hidden).
"""
import hashlib, hmac, os
from fastapi import APIRouter, Depends, HTTPException, Header, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from . import models as M
from .security import current_user, audit, proved_within

router = APIRouter()
BASE["features"].setdefault("duressPin", False)
NS, NS_S, FRESH_S, SIGN_OUT_EVERY_MS = "duress", "duressS", 600, 3_600_000
def sid_of(db: Session) -> str | None: return db.info.get("vl_sid")   # set by security._auth on the request's DB session
_DUMMY_SALT = os.urandom(16)


def _hash(pin: str, salt: bytes) -> bytes: return hashlib.scrypt(pin.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)


def is_decoy_session(db: Session, sid: str | None) -> bool:
    if not sid: return False
    try: return db.get(M.KV, (NS_S, sid)) is not None
    except Exception: return True   # fails closed


def decoy(db: Session) -> bool:
    """Is the calling request's session a decoy one?"""
    return is_decoy_session(db, sid_of(db))


def hidden_convs(db: Session, uid: str, sid: str | None = None) -> set[str]:
    """The chats this session must not see: the person's locked chats, only in a decoy session."""
    if not (is_decoy_session(db, sid) if sid is not None else decoy(db)): return set()
    from .routes_chat import my_convs_all, my_state
    u = db.get(M.User, uid)
    return {c.id for c in my_convs_all(db, u) if my_state(c, uid).get("locked")} if u else set()


class PinIn(BaseModel):
    pin: str = Field(pattern=r"^\d{4,8}$"); signOutOthers: bool = False


class TryIn(BaseModel): pin: str = Field(pattern=r"^\d{4,8}$")


def _on(db, u):
    from .realtime import feature
    if not feature(db, u, "duressPin"): raise HTTPException(403, "Not enabled")


@router.put("/me/duress-pin")
def set_pin(b: PinIn, authorization: str = Header(default=""), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    if decoy(db): return {"ok": True}                 # from a decoy session: answered as if done, nothing changes
    if not proved_within(authorization, FRESH_S): raise HTTPException(403, "Sign in again to set this PIN")
    salt = os.urandom(16); v = {"salt": salt.hex(), "hash": _hash(b.pin, salt).hex(), "signOutOthers": b.signOutOthers, "at": M.now_ms()}
    row = db.get(M.KV, (NS, u.id))
    if row: row.value = v
    else: db.add(M.KV(ns=NS, key=u.id, value=v))
    audit(db, u.handle, "duress.set", "sign-out-others" if b.signOutOthers else ""); db.commit(); return {"ok": True}


@router.delete("/me/duress-pin")
def clear_pin(authorization: str = Header(default=""), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    if decoy(db): return {"ok": True}
    if not proved_within(authorization, FRESH_S): raise HTTPException(403, "Sign in again to remove this PIN")
    if row := db.get(M.KV, (NS, u.id)): db.delete(row)
    audit(db, u.handle, "duress.clear"); db.commit(); return {"ok": True}


@router.post("/me/duress")
def enter(b: TryIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Called by the app's lock screen with the PIN that was typed. The answer is the same whatever happens."""
    _on(db, u)
    from .ratelimit import enforce, client_ip
    enforce("mfa_verify", "duress:" + u.id, client_ip(req))
    row = db.get(M.KV, (NS, u.id)); v = (row.value or {}) if row else {}
    salt = bytes.fromhex(v["salt"]) if v.get("salt") else _DUMMY_SALT
    want = bytes.fromhex(v["hash"]) if v.get("hash") else b"\0" * 32
    match = hmac.compare_digest(_hash(b.pin, salt), want) and bool(v.get("hash"))
    sid = sid_of(db)
    if match and sid:
        if not db.get(M.KV, (NS_S, sid)): db.add(M.KV(ns=NS_S, key=sid, value={"at": M.now_ms()}))
        if v.get("signOutOthers") and M.now_ms() - int(v.get("outAt") or 0) >= SIGN_OUT_EVERY_MS:
            now = M.now_ms()
            for s in db.scalars(select(M.AuthSession).where(M.AuthSession.user_id == u.id, M.AuthSession.id != sid, M.AuthSession.revoked_at.is_(None))): s.revoked_at = now
            row.value = {**v, "outAt": now}
        audit(db, u.handle, "duress.enter", "")   # no PIN, no session list in the log
        db.commit()
        from .realtime import hub
        hub.rehide(u.id, sid)
    return {"ok": True}
