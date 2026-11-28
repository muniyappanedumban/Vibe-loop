"""Installs & devices for admins (owner 29 Nov: "installation details"). Measured only, from data the server already has:
signed-in devices (auth sessions), push-registered devices by platform, and accounts. App version isn't stored per device,
so it isn't shown (never estimated).  GET /admin/installs (analytics.read)."""
import datetime as dt
from fastapi import APIRouter, Depends
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .perms import perm

router = APIRouter(tags=["installs"])
IST = dt.timezone(dt.timedelta(hours=5, minutes=30)); DAY = 86_400_000

@router.get("/admin/installs")
def installs(a: M.User = Depends(perm("analytics.read")), db: Session = Depends(get_db)):
    now = M.now_ms(); S = M.AuthSession
    active = {d: db.scalar(select(func.count(func.distinct(S.device_id))).where(S.revoked_at.is_(None), S.last_seen >= now - d * DAY, S.device_id != "")) or 0 for d in (1, 7, 30)}
    plat = dict(db.execute(select(M.PushToken.platform, func.count(func.distinct(M.PushToken.token))).group_by(M.PushToken.platform)).all())
    since = now - 14 * DAY; per: dict[str, int] = {}
    for (t,) in db.execute(select(func.min(S.created_at)).where(S.device_id != "").group_by(S.device_id).having(func.min(S.created_at) >= since)).all():
        k = dt.datetime.fromtimestamp(t / 1000, IST).strftime("%Y-%m-%d"); per[k] = per.get(k, 0) + 1
    days = [(dt.datetime.now(IST) - dt.timedelta(days=i)).strftime("%Y-%m-%d") for i in range(13, -1, -1)]
    U = M.User
    return {"activeDevices": {"day": active[1], "week": active[7], "month": active[30]},
            "pushDevices": {"android": int(plat.get("android", 0)), "ios": int(plat.get("ios", 0)), "web": int(plat.get("web", 0))},
            "newDevicesByDay": [{"day": d, "count": per.get(d, 0)} for d in days],
            "accounts": {"total": db.scalar(select(func.count()).select_from(U)) or 0, "new7d": db.scalar(select(func.count()).select_from(U).where(U.created_at >= now - 7 * DAY)) or 0},
            "note": "Devices = distinct signed-in device ids. Push devices = phones that registered for notifications. App version is not collected per device."}
