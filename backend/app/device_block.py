"""R132 screen 62: a block can also reach the phones and browsers of that account (features.deviceBlock, OFF): nobody signs in on them, with no other account either, staff aside.
KV device_block/<hash of the device> = {of: {account: its suspendedAt}}. It counts while that suspension lasts: lifting the block opens the device too, and a later suspension is another one.
On purpose: suspending a blocked account once more gives it a new suspendedAt, so its devices open. Better a shared phone open too early than closed too late; the account stays suspended.
The blocked person still gets in on it, as limited as anywhere: to appeal, for their data and to delete the account.
Only devices that send their own number: what we guess from the browser's name ("ua-…") is the same for thousands of people."""
import hashlib
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .feature_registry import META
from .kvutil import kv_lock

NS, RECENT, MOST = "device_block", 90 * 86_400_000, 10
BASE["features"].setdefault("deviceBlock", False); META["deviceBlock"] = ("core", "vibeloop5", "normal", [])

def on(db: Session) -> bool:
    from .config_resolver import resolve
    return resolve(db, None)["features"].get("deviceBlock") is True

def _key(did: str) -> str: return hashlib.sha256(f"device:{did}".encode()).hexdigest()[:40]

def block(db: Session, uid: str) -> int:
    """The devices this account was used on in the last 90 days, the newest 10. Called right after the suspension. The caller commits."""
    S = M.AuthSession; n = 0; since = (db.get(M.User, uid).settings or {}).get("suspendedAt")
    ids = db.scalars(select(S.device_id).where(S.user_id == uid, S.device_id != "", ~S.device_id.startswith("ua-", autoescape=True), S.last_seen > M.now_ms() - RECENT)
                     .group_by(S.device_id).order_by(func.max(S.last_seen).desc()).limit(MOST)).all()
    ks = sorted(_key(d) for d in ids); w = kv_lock(db, NS, "by:" + uid, {"of": {}}); w.value = {"of": {}, "keys": sorted({*(w.value or {}).get("keys", []), *ks})}      # forget() finds them by this
    for k in ks: r = kv_lock(db, NS, k, {"of": {}}); r.value = {"of": {**(r.value or {}).get("of", {}), uid: since}}; n += 1
    return n

def refuse(db: Session, u: M.User, did: str) -> None:
    """Asked at every sign-in, before anything is written."""
    from .perms import STAFF_ROLES
    if not did or did.startswith("ua-") or u.role in STAFF_ROLES or u.role == "owner" or not (r := db.get(M.KV, (NS, _key(did)))) or not on(db): return
    of = (r.value or {}).get("of") or {}
    if u.id in of: return
    if any(x.suspended and (x.settings or {}).get("suspendedAt") == of[x.id] for x in db.scalars(select(M.User).where(M.User.id.in_(of)))):
        raise HTTPException(403, "You can't sign in on this device. Contact Support if you think this is a mistake.")

def forget(db: Session, uid: str) -> None:
    w = db.get(M.KV, (NS, "by:" + uid), with_for_update=True, populate_existing=True)
    if not w: return
    ks = (w.value or {}).get("keys", []); db.delete(w)
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_(ks)).order_by(M.KV.key).with_for_update().execution_options(populate_existing=True)):
        left = {k: v for k, v in (r.value or {}).get("of", {}).items() if k != uid}
        if left: r.value = {"of": left}
        else: db.delete(r)
