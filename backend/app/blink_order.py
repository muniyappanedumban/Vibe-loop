"""The order of the Blink tray, and who is in it unasked (R114 port of stories_recs, 7a0fdc288; features.blinkOrder, OFF).
Yourself, then people you follow or are friends with (not seen yet first), then people you don't know. Who may see a Blink stays blink_rule's answer: this only
orders, and leaves strangers out for whoever asked for that. Under-18s get no strangers, and no stranger gets an under-18's Blink."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .adult import is_minor
from .blink_rule import Viewer, for_some
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .realtime import feature
from .security import current_user

router = APIRouter(tags=["blinks"])
BASE["features"].setdefault("blinkOrder", False); META["blinkOrder"] = ("glow", "vibeloop2", "normal", [])

def strangers_ok(u: M.User) -> bool: return not is_minor(u) and (u.settings or {}).get("blinkStrangers", True) is not False

def tray(db: Session, u: M.User, sparks: list, v: Viewer) -> list:
    """sparks: what blink_rule already let through, newest first."""
    if not sparks or not feature(db, u, "blinkOrder"): return sparks
    known = {u.id} | v.follows | set(db.scalars(select(M.Friend.friend_id).where(M.Friend.user_id == u.id)))
    mine = set(db.scalars(select(M.Spark.id).where(M.Spark.author_id == u.id, M.Spark.id.in_({s.chain_id for s in sparks if s.chain_id}))))      # chains I started: every frame is mine to see
    v.load(s.author_id for s in sparks); ok = strangers_ok(u)
    near = lambda s: s.author_id in known or for_some(s) or s.chain_id in mine      # noqa: E731  for_some: its author chose me
    keep = [s for s in sparks if near(s) or (ok and not is_minor(v.authors.get(s.author_id)))]
    seen = set(db.scalars(select(M.SparkView.spark_id).where(M.SparkView.viewer_id == u.id, M.SparkView.spark_id.in_([s.id for s in keep]))))
    return sorted(keep, key=lambda s: 0 if s.author_id == u.id else (1 if near(s) else 3) + (s.id in seen))      # sorted keeps newest first inside a group

def on(u: M.User = Depends(current_user), db: Session = Depends(get_db)) -> M.User:
    if not feature(db, u, "blinkOrder"): raise HTTPException(404, "Not available")
    return u

class PrefIn(BaseModel): strangers: bool

@router.get("/me/blink-prefs")
def get_prefs(u: M.User = Depends(on)): return {"strangers": strangers_ok(u), "fixed": is_minor(u)}

@router.put("/me/blink-prefs")
def put_prefs(b: PrefIn, u: M.User = Depends(on), db: Session = Depends(get_db)):
    if is_minor(u) and b.strangers: raise HTTPException(403, "This protects people under 18 and can't be switched off.")
    from .private_account import fresh_settings; fresh_settings(db, u)      # settings are one JSON, written whole
    u.settings = {**(u.settings or {}), "blinkStrangers": b.strangers}; db.commit(); return get_prefs(u)
