"""How many phones use VibeLoop, for admins (R114 port of f97ae83db; owner, 29 Nov: "installation details").   GET /admin/installs (analytics.read)

Counted from what the server has: signed-in devices, phones registered for notifications, accounts. Numbers only, no person. An install that never signed in isn't known here;
the app stores know it. The app version of a phone isn't stored, so it isn't shown."""
import datetime as dt
from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased
from . import models as M
from .db import get_db
from .perms import perm

router = APIRouter(tags=["admin"])
DAY, IST_MS, DAYS = 86_400_000, 19_800_000, 14

@router.get("/admin/installs")
def installs(a: M.User = Depends(perm("analytics.read")), db: Session = Depends(get_db)):
    from .cache import cache
    return cache.get_or_set("admin:installs", 600, lambda: _installs(db))      # last_seen has no index: not on every page open

def _installs(db: Session) -> dict:
    now, S, U = M.now_ms(), M.AuthSession, M.User; today = (now + IST_MS) // DAY; start = (today - DAYS + 1) * DAY - IST_MS      # midnight in India
    n = lambda q: db.scalar(q) or 0  # noqa: E731
    active = {k: n(select(func.count(func.distinct(S.device_id))).where(S.device_id != "", S.revoked_at.is_(None), S.last_seen >= now - d * DAY)) for k, d in (("day", 1), ("week", 7), ("month", 30))}
    push = dict(db.execute(select(M.PushToken.platform, func.count()).group_by(M.PushToken.platform)).all())
    E = aliased(S)      # new = no sign-in on that device before these days: asked by the index on device_id, not by reading every sign-in there ever was
    first = (select(func.min(S.created_at).label("at")).where(S.device_id != "", S.created_at >= start, ~select(E.id).where(E.device_id == S.device_id, E.created_at < start).exists())
             .group_by(S.device_id).subquery())
    day = (first.c.at + IST_MS) // DAY; new = {int(d): c for d, c in db.execute(select(day, func.count()).group_by(day)).all()}
    return {"activeDevices": active, "pushDevices": {p: int(push.get(p, 0)) for p in ("android", "ios", "web")},
            "newDevicesByDay": [{"day": (dt.date(1970, 1, 1) + dt.timedelta(days=d)).isoformat(), "count": new.get(d, 0)} for d in range(today - DAYS + 1, today + 1)],
            "accounts": {"total": n(select(func.count()).select_from(U)), "new7d": n(select(func.count()).select_from(U).where(U.created_at >= now - 7 * DAY))},
            "note": "Devices that signed in. Installs that never signed in are only known to the app stores."}
