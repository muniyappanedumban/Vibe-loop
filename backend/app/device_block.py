"""R132 screen 62: a block can also reach the phones and browsers of that account (features.deviceBlock, OFF): nobody signs in on them, with no other account either, staff aside.
KV device_block/<hash of the device> = {of: [accounts]}. It counts while one of those accounts is blocked: lifting the block opens the device too.
Only devices that send their own number: what we guess from the browser's name ("ua-…") is the same for thousands of people."""
import hashlib
from fastapi import HTTPException
from sqlalchemy import String, cast, func, select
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
    """The devices this account was used on in the last 90 days, the newest 10. The caller commits."""
    S = M.AuthSession; n = 0
    ids = db.scalars(select(S.device_id).where(S.user_id == uid, S.device_id != "", ~S.device_id.startswith("ua-", autoescape=True), S.last_seen > M.now_ms() - RECENT)
                     .group_by(S.device_id).order_by(func.max(S.last_seen).desc()).limit(MOST)).all()
    for k in sorted(_key(d) for d in ids): r = kv_lock(db, NS, k, {"of": []}); r.value = {"of": sorted({*(r.value or {}).get("of", []), uid})}; n += 1
    return n

def refuse(db: Session, u: M.User, did: str) -> None:
    """Asked at every sign-in, before anything is written."""
    from .perms import STAFF_ROLES
    if not did or did.startswith("ua-") or u.role in STAFF_ROLES or u.role == "owner" or not (r := db.get(M.KV, (NS, _key(did)))) or not on(db): return
    of = (r.value or {}).get("of") or []
    if db.scalar(select(M.User.id).join(M.KV, (M.KV.ns == "safety_blocked") & (M.KV.key == M.User.id)).where(M.User.id.in_(of), M.User.suspended == True).limit(1)):  # noqa: E712
        raise HTTPException(403, "You can't sign in on this device. Contact Support if you think this is a mistake.")

def forget(db: Session, uid: str) -> None:
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, cast(M.KV.value, String).contains(uid, autoescape=True))):
        left = [x for x in (r.value or {}).get("of", []) if x != uid]
        if left: r.value = {"of": left}
        else: db.delete(r)
