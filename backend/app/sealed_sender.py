"""L1514 sealed sender (features.sealedSender, OFF): the server delivers a sealed Hush message without learning who sent it.

  certificate  A signed-in person asks for a short-lived sender certificate: {sender, key, exp} signed with the server's Ed25519 key
               (its seed is a sub-key of HMAC_ROOT_KEY: no new secret). Their app puts it INSIDE the envelope.
  access key   Each person sets a random 16-byte access key and shares it only inside sealed chats; the server keeps its SHA-256.
               Knowing it is what lets someone deliver to them without signing in (so strangers can't fill a mailbox).
  deliver      POST /sealed-sender/deliver/{uid} with NO sign-in, the access key in a header, and an envelope sealed to the recipient
               with a one-time key. The server stores only {envelope, time} for the recipient: no sender, no chat.
  inbox        The recipient's app opens the envelope, checks the certificate against the server's public key and that the key in it
               sealed the message, then files it under the sender's chat on the phone. A blocked sender is dropped on the phone.
The server still sees the network address a delivery comes from; that is outside what this hides (the note in the admin says so).
"""
import base64, hashlib, hmac, json, time
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from . import models as M
from .db import get_db
from .hmac_keys import subkey
from .security import current_user

router = APIRouter()
BOX, ACCESS, SHARE = "ssbox", "ssaccess", "ssshare"
CERT_SECS, KEEP_MS, MAX_BOXES = 24 * 3600, 30 * 86400 * 1000, 500
B64 = r"^[A-Za-z0-9+/]+={0,2}$"

def _sk() -> Ed25519PrivateKey: return Ed25519PrivateKey.from_private_bytes(subkey("hush.sealedsender")[:32])
def server_key() -> str: return base64.b64encode(_sk().public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)).decode()

def _on(db: Session, u: M.User | None):
    from .realtime import feature
    if not feature(db, u, "sealedSender"): raise HTTPException(403, "Sealed sender is switched off")

@router.get("/sealed-sender/key")
def key():
    """The public key apps check certificates with (public: it proves nothing about anyone)."""
    return {"publicKey": server_key()}

class CertIn(BaseModel): senderKey: str = Field(pattern=B64, min_length=44, max_length=44)
@router.post("/sealed-sender/certificate")
def certificate(b: CertIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    if not db.execute(select(M.DeviceKey).where(M.DeviceKey.user_id == u.id, M.DeviceKey.public_key == b.senderKey)).first(): raise HTTPException(400, "That key isn't one of your devices")
    cert = json.dumps({"sender": u.id, "key": b.senderKey, "exp": int(time.time()) + CERT_SECS}, separators=(",", ":"), sort_keys=True).encode()
    return {"cert": base64.b64encode(cert).decode(), "sig": base64.b64encode(_sk().sign(cert)).decode()}

class AccessIn(BaseModel): accessKey: str = Field(pattern=r"^[A-Za-z0-9+/]{22}==$")
@router.put("/sealed-sender/access")
def set_access(b: AccessIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """My access key (16 bytes): kept only as its SHA-256. A new one makes the old one stop working at once."""
    _on(db, u); h = hashlib.sha256(base64.b64decode(b.accessKey)).hexdigest()
    row = db.get(M.KV, (ACCESS, u.id))
    if row: row.value = {"h": h}
    else: db.add(M.KV(ns=ACCESS, key=u.id, value={"h": h}))
    db.commit(); return {"ok": True}

class DeliverIn(BaseModel): envelope: str = Field(pattern=B64, min_length=100, max_length=24_000)
@router.post("/sealed-sender/deliver/{uid}")
def deliver(uid: str, b: DeliverIn, req: Request, x_access_key: str = Header(default="", max_length=64), db: Session = Depends(get_db)):
    """No sign-in. The same answer for "no such person", "wrong key" and "switched off for them", so nobody can probe who exists."""
    from .ratelimit import enforce_write, client_ip
    from .leaving import gone_for
    enforce_write("message", "", client_ip(req))
    t = db.get(M.User, uid); row = db.get(M.KV, (ACCESS, uid)) if t else None
    try: given = hashlib.sha256(base64.b64decode(x_access_key, validate=True)).hexdigest()
    except Exception: given = ""
    from .realtime import feature
    if not t or gone_for(None, t) or not row or not given or not hmac.compare_digest(given, row.value.get("h", "")) or not feature(db, t, "sealedSender"):
        raise HTTPException(401, "Can't deliver")
    n = db.execute(select(func.count()).select_from(M.KV).where(M.KV.ns == BOX, M.KV.key.like(f"{uid}:%"))).scalar() or 0
    if n >= MAX_BOXES: raise HTTPException(429, "Their mailbox is full; try again later")
    from .models import nid
    mid = nid("ss"); db.add(M.KV(ns=BOX, key=f"{uid}:{mid}", value={"e": b.envelope, "at": M.now_ms()})); db.commit()
    return {"id": mid}

class ShareIn(BaseModel): enc: dict
@router.post("/sealed-sender/share/{uid}")
def share(uid: str, b: ShareIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Give a person my access key, sealed to their devices (the server can't read it). Not to someone blocked either way."""
    from .leaving import gone_for, blocked_between
    _on(db, u); t = db.get(M.User, uid)
    if not t or t.id == u.id or gone_for(u, t) or blocked_between(db, u.id, t.id): raise HTTPException(404, "Person not found")
    from .routes_chat import EncIn
    try: enc = EncIn(**b.enc).model_dump(exclude_none=True)      # the same shape check as a sealed message
    except Exception: raise HTTPException(400, "That isn't a sealed key")
    row = db.get(M.KV, (SHARE, f"{uid}:{u.id}"))
    if row: row.value = {"enc": enc, "at": M.now_ms()}
    else: db.add(M.KV(ns=SHARE, key=f"{uid}:{u.id}", value={"enc": enc, "at": M.now_ms()}))
    db.commit(); return {"ok": True}

@router.get("/sealed-sender/shared")
def shared(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Access keys people shared with me (still sealed): {from, enc}."""
    _on(db, u)
    return {"items": [{"from": r.key.split(":", 1)[1], "enc": r.value["enc"]} for r in db.execute(select(M.KV).where(M.KV.ns == SHARE, M.KV.key.like(f"{u.id}:%"))).scalars()]}

@router.get("/sealed-sender/inbox")
def inbox(limit: int = Query(100, ge=1, le=200), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """My waiting envelopes, oldest first; anything older than 30 days is dropped here."""
    _on(db, u); cut = M.now_ms() - KEEP_MS; out = []
    for r in db.execute(select(M.KV).where(M.KV.ns == BOX, M.KV.key.like(f"{u.id}:%"))).scalars():
        if r.value.get("at", 0) < cut: db.delete(r)
        else: out.append({"id": r.key.split(":", 1)[1], "envelope": r.value["e"], "at": r.value["at"]})
    db.commit(); return {"items": sorted(out, key=lambda x: x["at"])[:limit]}

@router.delete("/sealed-sender/inbox/{mid}")
def ack(mid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Filed on my phone: the server forgets it."""
    row = db.get(M.KV, (BOX, f"{u.id}:{mid}"))
    if row: db.delete(row); db.commit()
    return {"ok": True}
