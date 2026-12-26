"""Teen quiet hours (owner 21 Dec "all ok", Safety ideas; features.teenQuiet OFF). At night (India time, limits.teenQuietFrom..teenQuietTo,
default 22-6) a person under 18 gets no new 1:1 message from somebody who isn't their mutual follower. Friends, family and groups they
are in are not touched. Checked in the one send path (routes_chat.send_into)."""
import datetime as dt
from fastapi import HTTPException
from sqlalchemy import select
from . import models as M
from .config_resolver import BASE as _BASE
from .feature_registry import META as _META

_BASE["features"].setdefault("teenQuiet", False); _META["teenQuiet"] = ("hush", "vibeloop3", "safety", [])
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


def night(now: dt.datetime, a: int, b: int) -> bool:
    h = now.astimezone(IST).hour
    return (a <= h or h < b) if a > b else a <= h < b


def check(db, c, u, now: dt.datetime | None = None) -> None:
    if c.group or len(c.members or []) != 2: return
    other = next((m for m in c.members if m != u.id), None); t = db.get(M.User, other) if other else None
    if not t: return
    from .realtime import feature
    if feature(db, t, "teenQuiet") is not True: return
    from .adult import is_minor
    if not is_minor(t): return
    from .user_app import setting
    a, b = int(setting(db, "limits.teenQuietFrom", t) or 22), int(setting(db, "limits.teenQuietTo", t) or 6)
    if not night(now or dt.datetime.now(dt.timezone.utc), a, b): return
    e = set(db.execute(select(M.Edge.user_id, M.Edge.target).where(M.Edge.kind == "follow", ((M.Edge.user_id == u.id) & (M.Edge.target == t.id)) | ((M.Edge.user_id == t.id) & (M.Edge.target == u.id)))).all())
    if (u.id, t.id) in e and (t.id, u.id) in e: return
    raise HTTPException(403, "This person is in quiet hours. Your message can be sent in the morning.")
