"""#54 Sealed, step 1: the server key directory for vodozemac / matrix-sdk-crypto (docs/HUSH_SEALED_E2EE_PLAN.md).

The client library (Olm for 1:1, Megolm for groups) does all cryptography on the device. The server only stores and
relays opaque public keys and encrypted payloads, using the same shapes as the Matrix client-server key APIs so the
library's OlmMachine can talk to it directly:
  POST /e2ee/keys/upload      device keys + one-time keys + fallback key for this device
  POST /e2ee/keys/query       device keys of users (only people you share a Hush chat with, or yourself)
  POST /e2ee/keys/claim       take one one-time key per target device (atomic; fallback key if none left)
  PUT  /e2ee/sendToDevice/{type}/{txnId}   relay encrypted to-device messages (room keys, key requests), idempotent
  GET  /e2ee/sync?since=      to-device messages for this device, changed device lists, one-time key counts
A device is one signed-in session (the token's session id). Signatures are verified by the clients, as in Matrix;
the server never sees private keys or plaintext. Admin switch: features.sealed (off by default)."""
import json
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import event, String, Text, BigInteger, Boolean, Integer, ForeignKey, JSON, Index, UniqueConstraint, select, update, func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as M
from .models import now_ms
from .security import current_user, current_sid
from .ratelimit import write_limit, limiter

router = APIRouter(prefix="/e2ee")
CLAIM_LIMIT, CLAIM_WINDOW = 5, 3600   # one-time keys one person may take from one device per hour (review: no draining)
MX_SERVER = "vibeloop"   # Matrix-format ids the library requires: @<user id>:vibeloop (no Matrix server is involved)
def mx(uid: str) -> str: return f"@{uid}:{MX_SERVER}"
def un_mx(m: str) -> str | None:
    if m.startswith("@") and m.endswith(f":{MX_SERVER}"): return m[1:-len(MX_SERVER) - 1]
    return None
MAX_OTK_PER_UPLOAD = 100
MAX_TO_DEVICE_BYTES = 64_000


class SealedDevice(Base):
    __tablename__ = "sealed_devices"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    device_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    keys: Mapped[dict] = mapped_column(JSON)                         # Matrix device_keys object (algorithms, keys, signatures)
    fallback: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)

class SealedOneTimeKey(Base):
    __tablename__ = "sealed_otks"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(40)); device_id: Mapped[str] = mapped_column(String(40))
    key_id: Mapped[str] = mapped_column(String(80)); key: Mapped[dict] = mapped_column(JSON)
    claimed: Mapped[bool] = mapped_column(Boolean, default=False)
    __table_args__ = (UniqueConstraint("user_id", "device_id", "key_id", name="uq_sealed_otks_key"), Index("ix_sealed_otks_free", "user_id", "device_id", "claimed"))

class SealedToDevice(Base):
    __tablename__ = "sealed_to_device"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(40)); device_id: Mapped[str] = mapped_column(String(40))
    sender: Mapped[str] = mapped_column(String(40)); type: Mapped[str] = mapped_column(String(80))
    content: Mapped[dict] = mapped_column(JSON); txn: Mapped[str] = mapped_column(String(120))
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    __table_args__ = (Index("ix_sealed_to_device_inbox", "user_id", "device_id", "id"), UniqueConstraint("sender", "txn", "user_id", "device_id", name="uq_sealed_to_device_txn"))

class SealedDeviceChange(Base):
    __tablename__ = "sealed_device_changes"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(40), index=True)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms)


def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "sealed"): raise HTTPException(403, "Sealed encryption is turned off")

def _device(sid: str | None) -> str:
    if not sid: raise HTTPException(400, "This sign-in has no device id; sign in again")
    return sid

def _live(db: Session, uid: str, dev: str) -> bool:
    """A device is usable only while its sign-in session is live and its owner isn't suspended. Dead ones are
    forgotten the first time we meet them (review #293 MEDIUM: revoke paths that skipped forget_device)."""
    s = db.get(M.AuthSession, dev); owner = db.get(M.User, uid)
    ok = bool(s and s.user_id == uid and s.revoked_at is None and owner and not owner.suspended)
    if not ok and db.get(SealedDevice, (uid, dev)): forget_device(db, uid, dev)
    return ok

PEER_CONVS = 1000          # sweep: the newest-active chats only, never every chat a person was ever in
INBOX_MAX, OTK_MAX, KEY_BYTES, SEND_USERS = 1000, 200, 2000, 100

def _peers(db: Session, u: M.User) -> set[str]:
    """People whose keys this user may read: those they share a (recently active) Hush conversation with, never anyone blocked either way,
    leaving or deactivated (sweep: a blocked person could still read device lists, claim keys and queue messages)."""
    act = func.coalesce(M.Conv.last_at, M.Conv.at)
    rows = db.scalars(select(M.Conv.members).where(__import__("app.conv_members", fromlist=["mine"]).mine(db, u)).order_by(act.desc()).limit(PEER_CONVS)).all()
    peers = {m for members in rows for m in (members or [])}
    from .leaving import Away
    return (peers - Away(db, u).among(peers)) | {u.id}     # blocked either way, leaving, deactivated, pending deletion: asked about these peers only (scale)


class UploadIn(BaseModel):
    device_keys: dict | None = None; one_time_keys: dict[str, dict | str] = Field(default_factory=dict); fallback_keys: dict[str, dict | str] = Field(default_factory=dict)

@router.post("/keys/upload")
def upload(b: UploadIn, u: M.User = Depends(write_limit("sealed_keys")), sid: str | None = Depends(current_sid), db: Session = Depends(get_db)):
    _on(db, u); dev = _device(sid)
    if len(b.one_time_keys) > MAX_OTK_PER_UPLOAD: raise HTTPException(400, f"At most {MAX_OTK_PER_UPLOAD} one-time keys per upload")
    d = db.get(SealedDevice, (u.id, dev))
    if b.device_keys is not None:
        if b.device_keys.get("user_id") != mx(u.id) or b.device_keys.get("device_id") != dev: raise HTTPException(400, "device_keys must name this user and device")
        if len(json.dumps(b.device_keys)) > 8000: raise HTTPException(400, "device_keys too large")
        if d and d.keys.get("keys") != b.device_keys.get("keys"): raise HTTPException(409, "This device already has different identity keys")
        if not d:
            from .user_app import setting       # multi-device: at most limits.maxDevices live keyed devices (R96 admin key, default 5)
            mx_ = int(setting(db, "limits.maxDevices", u) or 5)
            db.execute(select(M.User.id).where(M.User.id == u.id).with_for_update())   # one new device at a time per person (review: cap race)
            live = [x for x in db.scalars(select(SealedDevice.device_id).where(SealedDevice.user_id == u.id)).all() if _live(db, u.id, x)]   # dead ones are forgotten here
            if len(live) >= mx_: raise HTTPException(409, f"At most {mx_} devices — sign out of one first")
            d = SealedDevice(user_id=u.id, device_id=dev, keys=b.device_keys); db.add(d); db.add(SealedDeviceChange(user_id=u.id))
    if (b.one_time_keys or b.fallback_keys) and not d: raise HTTPException(400, "Upload device_keys first")
    if any(len(json.dumps(k)) > KEY_BYTES for k in [*b.one_time_keys.values(), *b.fallback_keys.values()]): raise HTTPException(400, "A key is too large")
    free = db.scalar(select(func.count()).select_from(SealedOneTimeKey).where(SealedOneTimeKey.user_id == u.id, SealedOneTimeKey.device_id == dev, SealedOneTimeKey.claimed == False)) or 0  # noqa: E712
    if free + len(b.one_time_keys) > OTK_MAX: raise HTTPException(409, f"At most {OTK_MAX} unused one-time keys per device")
    for kid, key in b.one_time_keys.items():
        try:
            with db.begin_nested(): db.add(SealedOneTimeKey(user_id=u.id, device_id=dev, key_id=kid[:80], key=key if isinstance(key, dict) else {"key": key})); db.flush()
        except IntegrityError: pass   # re-upload of the same key id is harmless
    if b.fallback_keys: d.fallback = dict(list(b.fallback_keys.items())[:1])
    db.commit()
    return {"one_time_key_counts": _counts(db, u.id, dev)}

def _counts(db: Session, uid: str, dev: str) -> dict:
    rows = db.execute(select(SealedOneTimeKey.key_id, func.count()).where(SealedOneTimeKey.user_id == uid, SealedOneTimeKey.device_id == dev,
                      SealedOneTimeKey.claimed == False).group_by(SealedOneTimeKey.key_id)).all()  # noqa: E712
    out: dict[str, int] = {}
    for kid, n in rows: alg = kid.split(":")[0]; out[alg] = out.get(alg, 0) + n
    return out

class QueryIn(BaseModel): device_keys: dict[str, list[str]] = Field(default_factory=dict)

@router.post("/keys/query")
def query(b: QueryIn, u: M.User = Depends(write_limit("sealed_query")), db: Session = Depends(get_db)):
    _on(db, u); allowed = _peers(db, u); out: dict[str, dict] = {}
    for m, devs in list(b.device_keys.items())[:200]:
        uid = un_mx(m)
        if uid not in allowed: continue        # no key lookups of strangers
        q = select(SealedDevice).where(SealedDevice.user_id == uid)
        if devs: q = q.where(SealedDevice.device_id.in_(devs[:50]))
        out[m] = {d.device_id: d.keys for d in list(db.scalars(q)) if _live(db, uid, d.device_id)}
    db.commit()   # review LOW: keep the forget_device cleanup _live() did
    return {"device_keys": out, "failures": {}}

class ClaimIn(BaseModel): one_time_keys: dict[str, dict[str, str]] = Field(default_factory=dict)

@router.post("/keys/claim")
def claim(b: ClaimIn, u: M.User = Depends(write_limit("sealed_claim")), db: Session = Depends(get_db)):
    _on(db, u); allowed = _peers(db, u); out: dict[str, dict] = {}
    for m, devs in list(b.one_time_keys.items())[:50]:
        uid = un_mx(m)
        if uid not in allowed: continue
        for dev, alg in list(devs.items())[:20]:
            if not _live(db, uid, dev): continue
            if (r := limiter.hit(f"sealed:claim:{u.id}:{uid}:{dev}", CLAIM_LIMIT, CLAIM_WINDOW)): continue   # no draining one person's keys
            k = db.scalar(select(SealedOneTimeKey).where(SealedOneTimeKey.user_id == uid, SealedOneTimeKey.device_id == dev, SealedOneTimeKey.claimed == False,  # noqa: E712
                                                         SealedOneTimeKey.key_id.like(f"{alg}:%")).order_by(SealedOneTimeKey.id).limit(1).with_for_update(skip_locked=True))
            if k: k.claimed = True; out.setdefault(m, {})[dev] = {k.key_id: k.key}; continue
            d = db.get(SealedDevice, (uid, dev))          # none left: the fallback key (reusable by design)
            if d and d.fallback:
                kid, key = next(iter(d.fallback.items()))
                if kid.startswith(f"{alg}:"): out.setdefault(m, {})[dev] = {kid: key if isinstance(key, dict) else {"key": key}}
    db.commit(); return {"one_time_keys": out, "failures": {}}

class ToDeviceIn(BaseModel): messages: dict[str, dict[str, dict]]

@router.put("/sendToDevice/{evtype}/{txn}")
def send_to_device(evtype: str, txn: str, b: ToDeviceIn, u: M.User = Depends(write_limit("sealed_send")), sid: str | None = Depends(current_sid), db: Session = Depends(get_db)):
    _on(db, u); dev = _device(sid); allowed = _peers(db, u)
    if len(evtype) > 80 or len(txn) > 100: raise HTTPException(400, "Bad event type or transaction id")
    if len(json.dumps(b.messages)) > MAX_TO_DEVICE_BYTES: raise HTTPException(413, "Too much in one request")
    n = full = 0
    if len(b.messages) > SEND_USERS: raise HTTPException(400, f"At most {SEND_USERS} people in one request")
    for m, devs in b.messages.items():
        uid = un_mx(m)
        if uid not in allowed: continue
        targets = list(devs.items())
        if "*" in devs: targets = [(d, devs["*"]) for d in db.scalars(select(SealedDevice.device_id).where(SealedDevice.user_id == uid))]
        for d, content in targets[:50]:
            if not _live(db, uid, d): continue
            if (db.scalar(select(func.count()).select_from(SealedToDevice).where(SealedToDevice.user_id == uid, SealedToDevice.device_id == d)) or 0) >= INBOX_MAX:
                full += 1; continue        # a full inbox takes no more (flooding); the sender is told how many were not queued
            try:
                with db.begin_nested(): db.add(SealedToDevice(user_id=uid, device_id=d, sender=u.id, type=evtype, content=content, txn=f"{dev}:{txn}")); db.flush(); n += 1
            except IntegrityError: pass       # same transaction id resent: already queued
    db.commit(); return {"queued": n, **({"inboxFull": full} if full else {})}

@router.get("/sync")
def sync(since: str = Query("", max_length=40), u: M.User = Depends(current_user), sid: str | None = Depends(current_sid), db: Session = Depends(get_db)):
    """Messages for this device after `since`, an opaque cursor "<to-device id>.<device-change id>" (review #293 HIGH:
    one number can't track two id sequences, so device-list changes were missed). A bare number from an older app is
    read as the to-device id with device changes from the start (safe: only repeats a refresh)."""
    _on(db, u); dev = _device(sid)
    try:
        td, dc = (since.split(".", 1) + ["0"])[:2] if since else ("0", "0"); since, dc_since = int(td or 0), int(dc or 0)
        if not (0 <= since < 2**62 and 0 <= dc_since < 2**62): raise ValueError
    except ValueError: raise HTTPException(400, "Bad sync cursor")
    if since:
        db.execute(SealedToDevice.__table__.delete().where(SealedToDevice.user_id == u.id, SealedToDevice.device_id == dev, SealedToDevice.id <= since))
    rows = db.scalars(select(SealedToDevice).where(SealedToDevice.user_id == u.id, SealedToDevice.device_id == dev, SealedToDevice.id > since).order_by(SealedToDevice.id).limit(100)).all()
    peers = _peers(db, u)
    chg = db.execute(select(SealedDeviceChange.id, SealedDeviceChange.user_id).where(SealedDeviceChange.user_id.in_(peers), SealedDeviceChange.id > dc_since)
                     .order_by(SealedDeviceChange.id).limit(500)).all()   # scale: at most 500 changes per poll; dc_next moves on from the last one
    changed = sorted({x for _, x in chg}); dc_next = max([i for i, _ in chg], default=dc_since)
    db.commit()
    return {"next": f"{rows[-1].id if rows else since}.{dc_next}",
            "to_device": [{"type": r.type, "sender": mx(r.sender), "content": r.content} for r in rows],
            "device_lists": {"changed": [mx(x) for x in changed]}, "one_time_key_counts": _counts(db, u.id, dev)}

def forget_device(db: Session, uid: str, dev: str):
    """Called when a session is revoked: its keys disappear and peers see the device list change."""
    for t in (SealedOneTimeKey, SealedToDevice):
        db.execute(t.__table__.delete().where(t.user_id == uid, t.device_id == dev))
    d = db.get(SealedDevice, (uid, dev))
    if d: db.delete(d); db.add(SealedDeviceChange(user_id=uid))


MEMBER_CHANGE_FANOUT = 2000   # R23 (a): one device-list change row per member still in the group, at most this many per removal

@event.listens_for(Session, "before_flush")
def _member_left(session: Session, ctx, instances):
    """R23 (a), per vibeloop4's design: when someone leaves or is removed from a group, every member who stays (and the one who went) sees a device-list
    change at their next /sync, so their apps start a new group session that the one who went never receives. Only while features.sealed is ON."""
    from sqlalchemy import inspect as sa_inspect
    gone_by_conv = []
    for c in list(session.dirty):
        if not isinstance(c, M.Conv): continue
        h = sa_inspect(c).attrs.members.history
        if not h.has_changes(): continue
        before = set(h.deleted[0] if h.deleted else []) if h.deleted else set(); now = set(c.members or [])
        if gone := before - now: gone_by_conv.append((now, gone))
    if not gone_by_conv: return
    from .realtime import feature
    with session.no_autoflush:
        if not feature(session, None, "sealed"): return
        for now, gone in gone_by_conv:
            for uid in sorted(now | gone)[:MEMBER_CHANGE_FANOUT]: session.add(SealedDeviceChange(user_id=uid))
