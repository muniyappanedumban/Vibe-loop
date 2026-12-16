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
import functools, hashlib, hmac, os
from fastapi import APIRouter, Depends, HTTPException, Header, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from . import models as M
from .kvutil import kv_lock
from .security import current_user, proved_within

router = APIRouter()
BASE["features"].setdefault("duressPin", False)
BASE["features"].setdefault("quickHide", False); META.setdefault("quickHide", ("both", "vibeloop8", "privacy", []))      # two fingers, three quick taps: the app covers itself and locks (all in the app, lib/quickHide)
NS, NS_S, FRESH_S, SIGN_OUT_EVERY_MS = "duress", "duressS", 600, 3_600_000
def sid_of(db: Session) -> str | None: return db.info.get("vl_sid")   # set by security._auth on the request's DB session
_DUMMY_SALT = os.urandom(16)


def _hash(pin: str, salt: bytes) -> bytes: return hashlib.scrypt(pin.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)

def _new_key() -> str:
    """A random key for one PIN, encrypted like every stored secret: while MASTER_KEY changes the previous one is still accepted, and
    the re-encrypt job (key_rotation) rewrites it, so a PIN never stops working without a word."""
    from .crypto_store import encrypt
    return encrypt(os.urandom(32).hex())

_dummy_key = functools.lru_cache(_new_key)

def _keyed(h: bytes, key: str) -> bytes:
    """4 to 8 digits can be tried one by one by whoever has the stored row alone, however slow the hash is: so a key of the server is needed too."""
    from .crypto_store import decrypt
    return hmac.new(bytes.fromhex(decrypt(key) or os.urandom(32).hex()), h, hashlib.sha256).digest()      # unreadable: nothing matches


def is_decoy_session(db: Session, sid: str | None) -> bool:
    if not sid: return False
    try: return db.get(M.KV, (NS_S, sid)) is not None
    except Exception: return True   # fails closed (the transaction is aborted after a DB error: the request fails anyway; vibeloop5 #9)


def forget_session(db: Session, sid: str):
    """A session that ends takes its decoy mark with it (vibeloop5 #8)."""
    if sid and (r := db.get(M.KV, (NS_S, sid))): db.delete(r)


def relock(db: Session, uid: str):
    """A chat was locked or unlocked: the open sockets of this person's decoy sessions get the new hidden set (vibeloop5 #5)."""
    from .realtime import hub
    for sid in decoy_sids(db, uid): hub.rehide(uid, sid)


def decoy(db: Session) -> bool:
    """Is the calling request's session a decoy one?"""
    return is_decoy_session(db, sid_of(db))


def conv_of(d: dict) -> str | None:
    """The chat a frame, notice or push is about, whatever key it uses (vibeloop5 #6)."""
    if not isinstance(d, dict): return None
    if d.get("convId"): return str(d["convId"])
    if isinstance(d.get("message"), dict) and d["message"].get("convId"): return str(d["message"]["convId"])
    n = d.get("notice") if isinstance(d.get("notice"), dict) else d
    if n.get("route") in ("ChatRoom", "ChatThread", "Chat") and isinstance(n.get("params"), dict): return str(n["params"].get("id") or n["params"].get("convId") or "") or None
    return None


def decoy_sids(db: Session, uid: str) -> set[str]:
    ids = db.scalars(select(M.AuthSession.id).where(M.AuthSession.user_id == uid, M.AuthSession.revoked_at.is_(None))).all()
    return {s for s in ids if is_decoy_session(db, s)}


def push_tokens(db: Session, uid: str, toks: list, data: dict) -> list:
    """A push about a hidden chat never reaches the phone of a decoy session (vibeloop5 #1). Other phones get it as before."""
    cid = conv_of(data or {})
    if not cid: return toks
    c = db.get(M.Conv, cid)
    from .routes_chat import my_state
    if not c or not my_state(c, uid).get("locked"): return toks
    any_decoy = None
    def hide(t):
        nonlocal any_decoy
        sid = getattr(t, "session_id", None)
        if sid: return is_decoy_session(db, sid)
        if any_decoy is None: any_decoy = bool(decoy_sids(db, uid))
        return any_decoy           # a token from before sessions were recorded: hidden too while the person has a decoy session (vibeloop5 LOW a)
    return [t for t in toks if not hide(t)]


def visible_notices(db: Session, uid: str, rows: list) -> list:
    """Notices about hidden chats are left out for a decoy session; they're not deleted (vibeloop5 #2)."""
    if not decoy(db): return rows
    h = hidden_convs(db, uid)
    return [n for n in rows if conv_of({"route": n.route, "params": dict(n.params or {})}) not in h]   # params only read here to find the chat, never sent


def log(db: Session, uid: str, what: str):
    """Duress events never go to the admin audit list (vibeloop5 #3): a per-person KV log only the owner role may read."""
    row = kv_lock(db, "duressL", uid); row.value = {"events": [*(row.value.get("events") or [])[-49:], {"at": M.now_ms(), "what": what}]}


def hidden_convs(db: Session, uid: str, sid: str | None = None) -> set[str]:
    """The chats this session must not see: the person's locked chats, only in a decoy session."""
    if not (is_decoy_session(db, sid) if sid is not None else decoy(db)): return set()
    from .routes_chat import my_convs_all, my_state
    u = db.get(M.User, uid)
    return {c.id for c in my_convs_all(db, u) if my_state(c, uid).get("locked")} if u else set()


class PinIn(BaseModel):
    """Without a pin: only the choice is kept (the app's PINs stay on the phone)."""
    pin: str | None = Field(default=None, pattern=r"^\d{4,8}$"); signOutOthers: bool = False


class TryIn(BaseModel):
    """here: the phone checked the PIN itself (the app keeps its PINs on the phone and never sends them)."""
    pin: str | None = Field(default=None, pattern=r"^\d{4,8}$"); here: bool = False


def _on(db, u):
    from .realtime import feature
    if not feature(db, u, "duressPin"): raise HTTPException(403, "Not enabled")


@router.put("/me/duress-pin")
def set_pin(b: PinIn, authorization: str = Header(default=""), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    off = b.pin is None and not b.signOutOthers       # taking the choice back needs no fresh sign-in and works while the feature is OFF
    if not off: _on(db, u)
    if decoy(db): return {"ok": True}                 # from a decoy session: answered as if done, nothing changes
    if not off and not proved_within(authorization, FRESH_S): raise HTTPException(403, "Sign in again to set this PIN")
    if b.pin is None:
        row = kv_lock(db, NS, u.id); row.value = {**row.value, "signOutOthers": b.signOutOthers}
        log(db, u.id, "sign-out-others " + ("on" if b.signOutOthers else "off")); db.commit(); return {"ok": True}
    salt = os.urandom(16); key = _new_key(); v = {"salt": salt.hex(), "hash": _keyed(_hash(b.pin, salt), key).hex(), "key": key, "signOutOthers": b.signOutOthers, "at": M.now_ms()}
    row = db.get(M.KV, (NS, u.id))
    if row: row.value = v
    else: db.add(M.KV(ns=NS, key=u.id, value=v))
    log(db, u.id, "set" + (" +sign-out-others" if b.signOutOthers else "")); db.commit(); return {"ok": True}


@router.delete("/me/duress-pin")
def clear_pin(authorization: str = Header(default=""), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    if decoy(db): return {"ok": True}
    if not proved_within(authorization, FRESH_S): raise HTTPException(403, "Sign in again to remove this PIN")
    if row := db.get(M.KV, (NS, u.id)): db.delete(row)
    log(db, u.id, "clear"); db.commit(); return {"ok": True}


def _here(db: Session, u: M.User) -> dict:
    """This session asks to be a decoy one. It can only lose sight of chats by it, so no PIN is needed. The others are signed out only if the person
    chose that beforehand, with a fresh sign-in (PUT /me/duress-pin): a copied sign-in must not be able to do it."""
    sid = sid_of(db)
    if not sid: raise HTTPException(409, "Sign in again")      # never "ok" when nothing is hidden
    if (r := db.get(M.KV, (NS, u.id))) and (r.value or {}).get("signOutOthers"): _sign_out(db, u.id, sid)
    kv_lock(db, NS_S, sid, {"at": M.now_ms()})                 # two requests at once: both fine
    log(db, u.id, "enter"); db.commit()
    from .realtime import hub
    hub.rehide(u.id, sid); return {"ok": True}


def _sign_out(db: Session, uid: str, sid: str):
    """The other sessions end, at most once an hour. The one revoke path; never this session, never the password."""
    row = kv_lock(db, NS, uid); now = M.now_ms()
    if now - int(row.value.get("outAt") or 0) < SIGN_OUT_EVERY_MS: return
    from .session_end import end
    from .routes_sealed import forget_device
    for x in end(db, uid, keep=sid, tell=False): forget_device(db, uid, x)
    row.value = {**row.value, "outAt": now}


@router.post("/me/duress")
def enter(b: TryIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Called by the app's lock screen with the PIN that was typed. The answer is the same whatever happens."""
    if b.here: return _here(db, u)      # also while the feature is OFF: it only takes away, and the phone waits for it
    _on(db, u)
    if not b.pin: raise HTTPException(422, "Type a PIN")
    from .ratelimit import enforce, client_ip
    enforce("mfa_verify", "duress:" + u.id, ip=client_ip(req))
    row = db.get(M.KV, (NS, u.id)); v = (row.value or {}) if row else {}
    salt = bytes.fromhex(v["salt"]) if v.get("salt") else _DUMMY_SALT
    want = bytes.fromhex(v["hash"]) if v.get("hash") else b"\0" * 32
    plain = _hash(b.pin, salt); keyed = _keyed(plain, v.get("key") or _dummy_key())
    match = hmac.compare_digest(keyed if v.get("key") or not row else plain, want) and bool(v.get("hash"))
    if match and not v.get("key"): key = _new_key(); v = {**v, "hash": _keyed(plain, key).hex(), "key": key}; row.value = v      # set before 4 Dec 2026: the same PIN, stored with a key from now on
    sid = sid_of(db)
    if match and sid:
        if not db.get(M.KV, (NS_S, sid)): db.add(M.KV(ns=NS_S, key=sid, value={"at": M.now_ms()}))
        if v.get("signOutOthers"): _sign_out(db, u.id, sid)
        log(db, u.id, "enter")   # no PIN, no session list; owner-only log (not the admin audit list)
        db.commit()
        from .realtime import hub
        hub.rehide(u.id, sid)
    else:
        db.get(M.KV, (NS_S, sid or "-")); db.flush()      # the same reads on a miss, so the answer takes about as long (vibeloop5 #7)
    return {"ok": True}
