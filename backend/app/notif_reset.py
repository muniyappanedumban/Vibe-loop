"""Two small tools of the notification and privacy settings (R114 port of 2f4307d9b, the parts nothing else does; both OFF).
POST /me/notifications/reset (notifReset): categories, types, the hourly limit, quiet hours and a pause go back to the start. Rules per person or chat (/me/notif-rules), Hush's own switches and muted chats stay.
GET/PUT /me/backup-reminder (backupReminder): a notice every month or quarter that it's time to download your data. KV ns "backup_reminder", key = the person: {every, next}."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock, kv_ms
from .realtime import feature
from .security import current_user

router = APIRouter(tags=["notifications"])
for _f in ("notifReset", "backupReminder"): BASE["features"].setdefault(_f, False); META[_f] = ("core", "vibeloop2", "normal", [])
NS, DAYS, DAY = "backup_reminder", {"monthly": 30, "quarterly": 91}, 86_400_000

def need(db: Session, u: M.User, flag: str) -> None:
    if not feature(db, u, flag): raise HTTPException(404, "Not available")

@router.post("/me/notifications/reset")
def reset(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "notifReset")
    from .private_account import fresh_settings
    from .push import get_push_prefs
    fresh_settings(db, u)
    u.settings = {k: v for k, v in (u.settings or {}).items() if k not in ("push", "activity", "quietHours", "pushPausedUntil")}
    db.commit(); return get_push_prefs(u, db)

class ReminderIn(BaseModel): every: Literal["off", "monthly", "quarterly"]

@router.get("/me/backup-reminder")
def get_reminder(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "backupReminder"); r = db.get(M.KV, (NS, u.id))
    return {"every": r.value["every"], "next": r.value["next"]} if r and r.value else {"every": "off", "next": None}

@router.put("/me/backup-reminder")
def put_reminder(b: ReminderIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Saying the same again changes nothing: the next one doesn't move away each time the screen is saved."""
    need(db, u, "backupReminder"); r = kv_lock(db, NS, u.id)
    if b.every == "off": db.delete(r)
    elif (r.value or {}).get("every") != b.every: r.value = {"every": b.every, "next": M.now_ms() + DAYS[b.every] * DAY}
    db.commit(); return get_reminder(u, db)

def remind_due(db: Session) -> int:
    """Everybody whose time has come, 200 at a time (each commit lets go of its rows); at most 50 rounds, so that the other reminders get their turn."""
    n = 0
    for _ in range(50):
        sent, rows = _round(db); n += sent
        if rows < 200: break
    return n

def _round(db: Session) -> tuple[int, int]:
    """From the schedule loop. Two workers: each row is one's. Switched off or the account is leaving: this one is left out, not kept for later."""
    now = M.now_ms(); n = 0
    rows = db.scalars(select(M.KV).where(M.KV.ns == NS, kv_ms("next") <= now).order_by(M.KV.key).limit(200).with_for_update(skip_locked=True)).all()
    for r in rows:
        u = db.get(M.User, r.key); r.value = {**r.value, "next": now + DAYS.get(r.value.get("every"), 91) * DAY}
        if not u or u.suspended or (u.settings or {}).get("deletedAt") or not feature(db, u, "backupReminder"): continue
        db.add(M.Notice(user_id=u.id, kind="system", title="Time to download your data", body="You asked to be reminded.", route="MyData", params={})); n += 1
    db.commit(); return n, len(rows)
