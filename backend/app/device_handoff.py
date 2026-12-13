"""Owner 12 Dec (e): send text or a file between your own signed-in devices: Android, iPhone, and the web app on a Mac or
Windows computer. Everything goes through our own server only. An item waits at most TTL seconds, and it is deleted the
moment one of your other devices takes it, so nothing is kept after delivery. Only your own uploads can be sent (MediaFile
owner), and blocked files never can. features.deviceHandoff (OFF): every route answers 404 while it is off.
Pairing a computer = signing the web app in to the same account (the existing sign-in, including DeviceSignIn's code)."""
import secrets, time
from fastapi import APIRouter, Depends, HTTPException, Header
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .ratelimit import write_limit
from .security import current_user

BASE["features"].setdefault("deviceHandoff", False); META["deviceHandoff"] = ("both", "vibeloop9", "utility", [])
router = APIRouter()
NS = "handoff"; TTL = 600; MAX_ITEMS = 20; MAX_TEXT = 5000


class SendIn(BaseModel):
    text: str | None = Field(default=None, max_length=MAX_TEXT)
    mediaUrl: str | None = Field(default=None, max_length=500)
    name: str | None = Field(default=None, max_length=120)
    fromDevice: str | None = Field(default=None, max_length=60)


def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "deviceHandoff"): raise HTTPException(404, "Not available")


def _live(v: dict | None) -> list[dict]:
    now = time.time(); return [x for x in (v or {}).get("items", []) if x.get("exp", 0) > now]


@router.post("/me/handoff")
def send(b: SendIn, x_device_id: str | None = Header(default=None), u: M.User = Depends(write_limit("handoff")), db: Session = Depends(get_db)):
    _on(db, u)
    text = (b.text or "").strip() or None
    if not text and not b.mediaUrl: raise HTTPException(400, "Add some text or a file")
    item = {"id": secrets.token_urlsafe(9), "at": int(time.time() * 1000), "exp": time.time() + TTL, "from": (x_device_id or b.fromDevice or "")[:60]}
    if text: item["text"] = text
    if b.mediaUrl:
        mf = db.get(M.MediaFile, b.mediaUrl.split("/")[-1].split(".")[0].split("?")[0])
        if not mf or mf.owner_id != u.id: raise HTTPException(400, "Upload the file first")
        if mf.scan_status == "blocked": raise HTTPException(400, "This file can't be sent")
        item.update(mediaUrl=b.mediaUrl, kind=mf.kind, name=(b.name or "")[:120])
    row = db.get(M.KV, (NS, u.id), populate_existing=True)
    items = (_live(row.value if row else None) + [item])[-MAX_ITEMS:]
    db.merge(M.KV(ns=NS, key=u.id, value={"items": items})); db.commit()
    from .realtime import publish
    publish([u.id], {"type": "handoff", "count": len(items)})
    return {"id": item["id"], "expiresInSec": TTL}


@router.post("/me/handoff/take")
def take(x_device_id: str | None = Header(default=None), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Hands this device every waiting item another device sent, and deletes them (nothing is kept after delivery).
    Items this same device sent (x-device-id) stay waiting for your other devices."""
    _on(db, u)
    me = (x_device_id or "")[:60]
    row = db.get(M.KV, (NS, u.id), populate_existing=True)
    items = _live(row.value if row else None)
    mine = [x for x in items if me and x.get("from") == me]; give = [x for x in items if x not in mine]
    if row:
        if mine: row.value = {"items": mine}
        else: db.delete(row)
        db.commit()
    return {"items": [{k: v for k, v in x.items() if k != "exp"} for x in give]}


def purge(db: Session) -> int:
    """Housekeeping: drop rows whose items have all expired."""
    n = 0
    for row in db.query(M.KV).filter(M.KV.ns == NS).all():
        if not _live(row.value): db.delete(row); n += 1
    db.commit(); return n
