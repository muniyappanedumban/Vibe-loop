"""Who can read encrypted 1:1 texts on EVERY phone and browser they are signed in on. Only then a chat is encrypted: an app too old to have a key (1.0.0 never could make one), or a
second phone without one, would show "can't decrypt" instead of the message. A device's key is kept under the x-device-id its sign-in came with.
Not counted: clients without an id of their own (admin, the ads website: no chats there), and a sign-in of the last moments, whose app is still publishing its key."""
from fastapi import HTTPException
from sqlalchemy import and_, delete, select
from sqlalchemy.orm import Session
from . import models as M

MAX_BOXES = 10          # routes_chat.EncIn
STARTING_MS = 120_000
OUT = "out-"            # a phone its owner signed out from another one: nothing is sealed to its key any more, but what it sent before can still be checked

def signed_in_on(db: Session, uids) -> dict[str, dict[str, int]]:
    """person -> device id -> when the (first) sign-in there was made. One query."""
    from .session_end import runs
    S, now = M.AuthSession, M.now_ms(); out: dict[str, dict[str, int]] = {}
    if not uids: return out
    for uid, dev, made, tv, fam in db.execute(select(S.user_id, S.device_id, S.created_at, M.User.token_version, M.KV.value).join(M.User, M.User.id == S.user_id)
                                              .outerjoin(M.KV, and_(M.KV.ns == "refresh", M.KV.key == S.id)).where(S.user_id.in_(uids), S.revoked_at.is_(None))):
        if dev and not dev.startswith("ua-") and runs(tv, made, fam, now): d = out.setdefault(uid, {}); d[dev] = min(made, d.get(dev, made))
    return out

def ready(db: Session, uids) -> dict[str, set[str]]:
    """person -> their public keys; only people who can read everywhere."""
    keys: dict[str, dict[str, str]] = {}
    for k in db.scalars(select(M.DeviceKey).where(M.DeviceKey.user_id.in_(uids), ~M.DeviceKey.device_id.startswith(OUT))) if uids else (): keys.setdefault(k.user_id, {})[k.device_id] = k.public_key
    on, fresh = signed_in_on(db, set(keys)), M.now_ms() - STARTING_MS
    from . import e2ee_devices as ED
    if ED.on(db):      # R164: only confirmed devices read; one waiting for its confirmation neither gets boxes nor keeps the chat from being encrypted
        t = ED.trusted(db, set(keys)); keys = {u: {d: k for d, k in ks.items() if d in t.get(u, set())} for u, ks in keys.items()}
        on = {u: {d: m for d, m in ds.items() if d in t.get(u, set())} for u, ds in on.items()}
        keys = {u: ks for u, ks in keys.items() if ks}
    return {u: set(ks.values()) for u, ks in keys.items() if all(d in ks or made > fresh for d, made in on.get(u, {}).items())}

def pair_ready(members: list[str], keys: dict[str, set[str]]) -> bool:
    return len(members) == 2 and all(m in keys for m in members) and len(keys[members[0]] | keys[members[1]]) <= MAX_BOXES

def check(members: list[str], me: str, keys: dict[str, set[str]], enc, strict: bool = False) -> None:
    """The message has a box for every device that is to open it, or it isn't taken: the app asks for the keys again and seals it anew."""
    if not pair_ready(members, keys): raise HTTPException(409, "This chat isn't encrypted right now, because one of the devices can't read encrypted messages. Nothing was sent.")
    theirs = keys[next(m for m in members if m != me)] if members[0] != members[1] else keys[me]
    if strict and enc.boxes is not None and set(enc.boxes) - (theirs | keys[me]): raise HTTPException(409, "One of the devices in this chat isn't confirmed. If this phone is new, open Security on your other phone and confirm it. Nothing was sent.")      # R164 (e2ee_devices): nothing is sealed to an unconfirmed device
    if (enc.boxes is None and (len(theirs) > 1 or len(keys[me]) > 1)) or (enc.boxes is not None and (theirs | keys[me]) - set(enc.boxes)): raise HTTPException(409, "A device was added to this chat. Nothing was sent. Please send it again.")

def name_of(db: Session, uid: str, sid: str | None, said: str) -> str:
    """The id this phone's sign-in has: the app's own copy can be lost (reinstalled) while the sign-in lives on."""
    s = db.get(M.AuthSession, sid) if sid else None
    return s.device_id if s and s.user_id == uid and s.device_id and not s.device_id.startswith("ua-") else said

def signed_out(db: Session, uid: str, sids: list[str]) -> None:
    """After session_end.end() of other phones (a lost one). Signed in again, the phone publishes its key anew; what came meanwhile it can't open."""
    if not sids: return
    devs = set(db.scalars(select(M.AuthSession.device_id).where(M.AuthSession.id.in_(sids), M.AuthSession.user_id == uid))) - set(signed_in_on(db, {uid}).get(uid, {}))
    for k in db.scalars(select(M.DeviceKey).where(M.DeviceKey.user_id == uid, M.DeviceKey.device_id.in_(devs))).all():
        new = (OUT + k.device_id)[:64]; pk, at = k.public_key, k.at; db.delete(k); db.execute(delete(M.DeviceKey).where(M.DeviceKey.user_id == uid, M.DeviceKey.device_id == new)); db.flush()
        db.add(M.DeviceKey(user_id=uid, device_id=new, public_key=pk, at=at))

def make_room(db: Session, uid: str, most: int) -> bool:
    """A lost or replaced phone doesn't keep a new one from having a key: keys of devices that aren't signed in any more go, the oldest first."""
    rows = db.scalars(select(M.DeviceKey).where(M.DeviceKey.user_id == uid).order_by(M.DeviceKey.at)).all(); on = signed_in_on(db, {uid}).get(uid, {})
    for k in [k for k in rows if k.device_id not in on][:max(0, len(rows) - most + 1)]: db.delete(k); rows.remove(k)
    return len(rows) < most
