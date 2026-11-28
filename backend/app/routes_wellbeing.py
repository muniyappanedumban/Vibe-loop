"""Wellbeing: daily time limit, break reminders, bedtime, quiet mode and digest preference.

The app reports foreground minutes (POST /me/wellbeing/usage); the server keeps per-day totals and answers
GET /me/wellbeing/status so every device shows the same "time's up" / bedtime state. Nothing here blocks the account —
it's the user's own control. Usage is private to the user (no admin endpoint reads it)."""
import datetime as dt
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, BigInteger, JSON, select, func
from sqlalchemy.orm import Mapped, mapped_column, Session
from sqlalchemy.dialects.postgresql import insert as pg_insert
from .db import Base, get_db
from . import models as M
from .security import current_user

router = APIRouter()
DEFAULTS = {"dailyLimitMin": 0, "breakReminderMin": 0, "bedtime": None, "quietMode": False, "digest": "off", "tzOffset": 330, "mindfulPause": False}


class WellbeingPrefs(Base):
    __tablename__ = "wellbeing_prefs"
    user_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    prefs: Mapped[dict] = mapped_column(JSON, default=dict)
    at: Mapped[int] = mapped_column(BigInteger, default=M.now_ms)

class UsageDay(Base):
    __tablename__ = "usage_days"
    user_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    day: Mapped[str] = mapped_column(String(10), primary_key=True)  # user's local day
    minutes: Mapped[int] = mapped_column(Integer, default=0)


class Bedtime(BaseModel):
    startMin: int = Field(ge=0, le=1439)  # local minutes of day, e.g. 23:00 = 1380
    endMin: int = Field(ge=0, le=1439)

class PrefsIn(BaseModel):
    dailyLimitMin: int | None = Field(default=None, ge=0, le=1440)  # 0 = off
    breakReminderMin: int | None = Field(default=None, ge=0, le=240)
    bedtime: Bedtime | None = None
    clearBedtime: bool = False
    quietMode: bool | None = None
    digest: str | None = Field(default=None, pattern=r"^(off|daily)$")
    tzOffset: int | None = Field(default=None, ge=-720, le=840)  # minutes east of UTC
    mindfulPause: bool | None = None   # CAT10K M086.A07: a short breathing pause when the app opens

class UsageIn(BaseModel):
    minutes: int = Field(ge=1, le=60)  # report in small increments (the app sends every few minutes)


def prefs_of(db: Session, uid: str) -> dict:
    row = db.get(WellbeingPrefs, uid)
    return {**DEFAULTS, **((row.prefs if row else None) or {})}

def local_now(p: dict, ms: int | None = None) -> dt.datetime:
    return dt.datetime.fromtimestamp((ms or M.now_ms()) / 1000, dt.timezone.utc) + dt.timedelta(minutes=p["tzOffset"])

def in_window(minute: int, start: int, end: int) -> bool:
    return start <= minute < end if start <= end else (minute >= start or minute < end)  # wraps past midnight


@router.get("/me/wellbeing")
def get_prefs(u: M.User = Depends(current_user), db: Session = Depends(get_db)): return prefs_of(db, u.id)

@router.put("/me/wellbeing")
def put_prefs(b: PrefsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = prefs_of(db, u.id)
    if b.mindfulPause is not None:
        from . import catalog10k as K
        K.require_on(db, K.item_id(86, 7, 2), "glow")
    for k in ("dailyLimitMin", "breakReminderMin", "quietMode", "digest", "tzOffset", "mindfulPause"):
        if (v := getattr(b, k)) is not None: p[k] = v
    if b.bedtime is not None: p["bedtime"] = b.bedtime.model_dump()
    if b.clearBedtime: p["bedtime"] = None
    row = db.get(WellbeingPrefs, u.id)
    if row: row.prefs, row.at = p, M.now_ms()
    else: db.add(WellbeingPrefs(user_id=u.id, prefs=p))
    db.commit(); return p

@router.post("/me/wellbeing/usage")
def report_usage(b: UsageIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = prefs_of(db, u.id); day = local_now(p).strftime("%Y-%m-%d")
    db.execute(pg_insert(UsageDay).values(user_id=u.id, day=day, minutes=b.minutes)
               .on_conflict_do_update(index_elements=["user_id", "day"], set_={"minutes": func.least(UsageDay.minutes + b.minutes, 1440)}))
    db.commit()
    return status(days=7, u=u, db=db)

@router.get("/me/wellbeing/status")
def status(days: int = Query(7, ge=1, le=30), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = prefs_of(db, u.id); now = local_now(p); today = now.strftime("%Y-%m-%d")
    first = (now - dt.timedelta(days=days - 1)).strftime("%Y-%m-%d")
    used = dict(db.execute(select(UsageDay.day, UsageDay.minutes).where(UsageDay.user_id == u.id, UsageDay.day >= first)).all())
    t = used.get(today, 0); limit = p["dailyLimitMin"]
    minute = now.hour * 60 + now.minute
    bed = bool(p["bedtime"]) and in_window(minute, p["bedtime"]["startMin"], p["bedtime"]["endMin"])
    nudges = []
    if limit and t >= limit: nudges.append(f"You've reached your {limit}-minute limit for today.")
    elif limit and t >= limit * 0.9: nudges.append(f"{limit - t} minutes left of today's limit.")
    if bed: nudges.append("It's your bedtime. Notifications are quiet until morning.")
    week = [{"day": (d := (now - dt.timedelta(days=i)).strftime("%Y-%m-%d")), "minutes": used.get(d, 0)} for i in range(days - 1, -1, -1)]
    extra = _streak_and_balance(db, u, p, now)
    return {"today": today, "minutesToday": t, "dailyLimitMin": limit, "limitReached": bool(limit) and t >= limit,
            "bedtimeNow": bed, "quietNow": bool(p["quietMode"]) or bed, "breakReminderMin": p["breakReminderMin"],
            "digest": p["digest"], "days": week, "averageMin": round(sum(x["minutes"] for x in week) / len(week)), "nudges": nudges,
            "mindfulPause": bool(p.get("mindfulPause")), **extra}


def _streak_and_balance(db: Session, u: M.User, p: dict, now: dt.datetime) -> dict:
    """CAT10K M086.A04 focus streak: days in a row (before today) the person used the app and stayed within their own daily
    limit; only counts when a limit is set. M086.A08 balance report: this week vs last week, in minutes."""
    from . import catalog10k as K
    st = K.state(db); out = {}
    since = (now - dt.timedelta(days=60)).strftime("%Y-%m-%d")
    used = dict(db.execute(select(UsageDay.day, UsageDay.minutes).where(UsageDay.user_id == u.id, UsageDay.day >= since)).all())
    if K.enabled(st, K.item_id(86, 4, 1), "glow"):
        limit, n = p["dailyLimitMin"], 0
        if limit:
            for i in range(1, 61):
                m = used.get((now - dt.timedelta(days=i)).strftime("%Y-%m-%d"))
                if m is None or m > limit: break
                n += 1
        out["focusStreak"] = {"days": n, "needsLimit": not limit}
    if K.enabled(st, K.item_id(86, 8, 1), "glow"):
        tw = sum(used.get((now - dt.timedelta(days=i)).strftime("%Y-%m-%d"), 0) for i in range(0, 7))
        lw = sum(used.get((now - dt.timedelta(days=i)).strftime("%Y-%m-%d"), 0) for i in range(7, 14))
        out["balance"] = {"thisWeekMin": tw, "lastWeekMin": lw, "changePct": round((tw - lw) * 100 / lw) if lw else None}
    return out
