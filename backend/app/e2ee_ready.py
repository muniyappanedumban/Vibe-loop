"""Who can read encrypted 1:1 texts on EVERY phone and browser they are signed in on. Only then a chat is encrypted: an app too old to have a key (1.0.0 never could make one), or a
second phone without one, would show "can't decrypt" instead of the message. A device's key is kept under the x-device-id its sign-in came with.
Not counted: clients without an id of their own (admin, the ads website: no chats there), and a sign-in of the last moments, whose app is still publishing its key."""
from fastapi import HTTPException
from sqlalchemy import and_, select
from sqlalchemy.orm import Session
from . import models as M

MAX_BOXES = 10          # routes_chat.EncIn
STARTING_MS = 120_000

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
    for k in db.scalars(select(M.DeviceKey).where(M.DeviceKey.user_id.in_(uids))) if uids else (): keys.setdefault(k.user_id, {})[k.device_id] = k.public_key
    on, fresh = signed_in_on(db, set(keys)), M.now_ms() - STARTING_MS
    return {u: set(ks.values()) for u, ks in keys.items() if all(d in ks or made > fresh for d, made in on.get(u, {}).items())}

def pair_ready(members: list[str], keys: dict[str, set[str]]) -> bool:
    return len(members) == 2 and all(m in keys for m in members) and len(keys[members[0]] | keys[members[1]]) <= MAX_BOXES

def check(members: list[str], me: str, keys: dict[str, set[str]], enc) -> None:
    """The message has a box for every device that is to open it, or it isn't taken: the app asks for the keys again and seals it anew."""
    if not pair_ready(members, keys): raise HTTPException(409, "This chat isn't encrypted right now, because one of the devices can't read encrypted messages. Nothing was sent.")
    theirs = keys[next(m for m in members if m != me)] if members[0] != members[1] else keys[me]
    if (enc.boxes is None and len(theirs) > 1) or (enc.boxes is not None and (theirs | keys[me]) - set(enc.boxes)): raise HTTPException(409, "A device was added to this chat. Nothing was sent. Please send it again.")

def make_room(db: Session, uid: str, most: int) -> bool:
    """A lost or replaced phone doesn't keep a new one from having a key: keys of devices that aren't signed in any more go, the oldest first."""
    rows = db.scalars(select(M.DeviceKey).where(M.DeviceKey.user_id == uid).order_by(M.DeviceKey.at)).all(); on = signed_in_on(db, {uid}).get(uid, {})
    for k in [k for k in rows if k.device_id not in on][:max(0, len(rows) - most + 1)]: db.delete(k); rows.remove(k)
    return len(rows) < most
