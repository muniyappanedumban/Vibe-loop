"""R132 screen 62: a suspension for 7 or 30 days that ends by itself (features.suspendDays, OFF: staff can only suspend until somebody lifts it).
KV suspend_until/<person> = {until, since}. since is the settings.suspendedAt it belongs to: a later suspension or a block is another one, and this end no longer counts for it.
With the switch turned off again, suspensions that were given an end still end: the person was told the date."""
import logging, threading
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .feature_registry import META
from .kvutil import kv_ms
from .security import audit

NS, DAY, CHOICES = "suspend_until", 86_400_000, (7, 30)
BASE["features"].setdefault("suspendDays", False); META["suspendDays"] = ("core", "vibeloop5", "normal", [])

def on(db: Session) -> bool:
    from .config_resolver import resolve
    return resolve(db, None)["features"].get("suspendDays") is True

def end_after(db: Session, u: M.User, days: int) -> int:
    """Called right after the suspension. The caller commits."""
    until = M.now_ms() + days * DAY
    db.merge(M.KV(ns=NS, key=u.id, value={"until": until, "since": u.settings["suspendedAt"]})); return until

def lift_due(db: Session) -> int:
    """Each person under their own lock, one at a time: one that fails doesn't stop the others."""
    n = 0
    for uid in db.scalars(select(M.KV.key).where(M.KV.ns == NS, kv_ms("until") <= M.now_ms()).limit(500)).all():
        try: n += _lift(db, uid)
        except Exception: db.rollback(); logging.getLogger("vibeloop").exception("a suspension that should end")
    return n

def _lift(db: Session, uid: str) -> bool:
    from .privacy_act import after_suspension, told_later
    from .private_account import fresh_settings
    u = db.get(M.User, uid); r = db.get(M.KV, (NS, uid)); v = (r.value if r else None) or {}; back = moved = False
    if u and not (u.settings or {}).get("deletedAt"):
        fresh_settings(db, u, staff=True); s = dict(u.settings or {}); r = db.get(M.KV, (NS, uid), populate_existing=True); v = (r.value if r else None) or {}
        if r and v["until"] > M.now_ms(): db.commit(); return False      # extended meanwhile
        if r and s.get("suspendedAt") == v["since"]:
            s.pop("suspendedAt"); u.settings = s; u.suspended = False; back = True; moved = after_suspension(db, u)
            db.add(M.Notice(user_id=uid, kind="system", title="Your account is open again", body="The suspension is over. Please keep to the House Rules."))
            audit(db, "system", "safety.suspension_over", uid)
    if r: db.delete(r)
    db.commit(); told_later(moved, uid); return back

def loop(stop: threading.Event, every_sec: int = 300):
    from .db import SessionLocal
    while not stop.wait(every_sec):
        try:
            with SessionLocal() as db: lift_due(db)
        except Exception: logging.getLogger("vibeloop").exception("suspensions that should end")
