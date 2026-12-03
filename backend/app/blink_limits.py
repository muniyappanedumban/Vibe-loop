"""A Blink's photo or video that each person can open only 1, 3 or 5 times, and that the app shows for 1 to 10 seconds (owner's screenshot 28 Nov, G/5g; features.blinkLimits, OFF).
The file is a view-once file, as a Zap's: every other way to it answers 404, so no list, chain or highlight can show it. POST /sparks/{id}/open counts and gives a link that works for a minute.
Only the photo or video is limited: the words on it are in the tray. The seconds are the app's to keep; nothing here stops a screenshot, and the app must not promise that.
A reported one: moderators see it while its report is open, each look is written down."""
import hashlib
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock, kv_ms
from .perms import perm
from .security import audit, current_user

BASE["features"].setdefault("blinkLimits", False); META["blinkLimits"] = ("glow", "vibeloop2", "normal", [])
router = APIRouter(tags=["blinks"])
LIMIT, OPENED = "blink_limit", "blink_open"      # key: the Blink's id · a hash of Blink and viewer (who looked unseen isn't named)

def on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return feature(db, u, "blinkLimits") is True

def check(db: Session, u: M.User, b) -> dict | None:
    """A new Blink's limit. Refused when it can't be kept, never dropped."""
    if b.views is None and b.showSec is None: return None
    if not on(db, u): raise HTTPException(403, "View limits aren't available. Nothing was posted.")
    if not b.mediaUrl or b.chainOf or b.chainOpen: raise HTTPException(422, "A view limit needs a photo or video, and can't be part of a chain. Nothing was posted.")
    return {"views": b.views or 5, "sec": b.showSec or 10, "at": M.now_ms()}

def same(db: Session, s: M.Spark, b) -> bool:
    """Posting again with the same id: does the one that is out have the limit this one asks for?"""
    r = db.get(M.KV, (LIMIT, s.id)); asked = None if b.views is None and b.showSec is None else (b.views or 5, b.showSec or 10)
    return asked == ((r.value["views"], r.value["sec"]) if r else None)

def close_file(db: Session, u: M.User, url: str):
    from .routes_chat import make_snap
    from .routes_uploads import media_for
    mf = media_for(db, url)
    if not mf or mf.owner_id != u.id: raise HTTPException(400, "Upload the media first")
    make_snap(db, mf, url)

def put(db: Session, s: M.Spark, v: dict):
    db.add(M.KV(ns=LIMIT, key=s.id, value=v))
    db.execute(delete(M.KV).where(M.KV.ns == OPENED, kv_ms("at") < M.now_ms() - 3 * 86_400_000).execution_options(synchronize_session=False))      # a Blink lives 24 hours at most; its limit stays, the author may look back at it

def _key(sid: str, uid: str) -> str: return hashlib.sha256(f"{sid}:{uid}".encode()).hexdigest()

def tray(db: Session, u: M.User, sparks: list) -> dict[str, dict]:
    """{id: {"limit": {views, sec, left}}} for a list; the author's own come with a link that works."""
    if not sparks: return {}      # no switch here: whoever has it OFF must still be able to open one that is out
    from .routes_media import own_snap_link
    rows = {r.key: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == LIMIT, M.KV.key.in_([s.id for s in sparks])))}
    if not rows: return {}
    used = {r.key: r.value["n"] for r in db.scalars(select(M.KV).where(M.KV.ns == OPENED, M.KV.key.in_([_key(i, u.id) for i in rows])))}
    return {s.id: {"mediaUrl": own_snap_link(s.media_url or "") if s.author_id == u.id else None, "limit": {"views": v["views"], "sec": v["sec"], "left": max(0, v["views"] - used.get(_key(s.id, u.id), 0))}}
            for s in sparks if (v := rows.get(s.id))}


@router.post("/sparks/{sid}/open")
def open_blink(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """One look. Works while the switch is OFF: nothing is trapped."""
    from .routes_media import own_snap_link, snap_link
    from .routes_v6 import live_spark
    s = live_spark(db, sid, u); r = db.get(M.KV, (LIMIT, s.id))
    if not r: raise HTTPException(404, "Blink not found")
    v = r.value
    if s.author_id == u.id: return {"mediaUrl": own_snap_link(s.media_url), "sec": v["sec"], "left": v["views"]}
    f = db.get(M.MediaFile, s.media_url.split("/")[-1].split(".")[0])
    if not f or f.scan_status != "clean": raise HTTPException(409, "This can't be opened right now")      # the link would answer 404: no look is used up
    row = kv_lock(db, OPENED, _key(s.id, u.id), {"n": 0, "at": M.now_ms()}); n = row.value["n"]
    if n >= v["views"]: db.rollback(); raise HTTPException(410, "You've seen this as often as its author allows")
    row.value = {**row.value, "n": n + 1}; db.commit()
    return {"mediaUrl": snap_link(s.media_url, v["sec"]), "sec": v["sec"], "left": v["views"] - n - 1}


@router.get("/admin/blink-limits/{sid}/file")
def reported(sid: str, a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    from .media_cases import _answer, _name
    from .support_desk import OPEN_STATES
    s = db.get(M.Spark, sid[:40]); name = _name(s.media_url) if s else None
    t = db.scalar(select(M.Ticket).where(M.Ticket.target_type == "spark", M.Ticket.target_id == s.id, M.Ticket.status.in_(OPEN_STATES)).limit(1)) if s else None
    f = db.get(M.MediaFile, name.split(".")[0]) if name else None
    if not t or not f or not f.view_once: raise HTTPException(404, "Not found")
    audit(db, a.handle, "media.case_view", f"blink:{s.id} {f.id}"); db.commit(); return _answer(f, name)
