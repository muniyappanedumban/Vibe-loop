"""Activity analytics: one row per (user, UTC day) the user made an authenticated request.

Privacy: only the fact that an account was active on a day is stored — no content, routes, IPs or devices.
Writes are cheap: a per-process memo means at most one insert per user per day per API process."""
import datetime as dt
import threading
from sqlalchemy import String, Integer, BigInteger, select, func
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base
from .models import now_ms


class ActiveDay(Base):
    __tablename__ = "active_days"
    user_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    day: Mapped[str] = mapped_column(String(10), primary_key=True, index=True)  # YYYY-MM-DD (IST calendar day; UTC before 27 Nov 2026)
    first_at: Mapped[int] = mapped_column(BigInteger, default=now_ms)


_seen: set[tuple[str, str]] = set(); _seen_day = [""]; _lock = threading.Lock()

# VibeLoop is India-only: activity days follow the IST calendar (Asia/Kolkata, UTC+05:30, no daylight saving), so use
# between 00:00 and 05:29 IST counts on the right day. A fixed offset avoids depending on the OS tz database.
IST = dt.timezone(dt.timedelta(hours=5, minutes=30), "IST")

def today(ms: int | None = None) -> str:
    """IST calendar day (YYYY-MM-DD) for epoch ms (default: now)."""
    return dt.datetime.fromtimestamp((ms or now_ms()) / 1000, IST).strftime("%Y-%m-%d")

def today_date(ms: int | None = None) -> dt.date:
    """The IST calendar day as a date (for streaks and week strips that step back day by day)."""
    return dt.datetime.fromtimestamp((ms or now_ms()) / 1000, IST).date()

def day_start_ms(d: str) -> int:
    """Epoch ms of 00:00 IST on day d."""
    return int(dt.datetime.combine(dt.date.fromisoformat(d), dt.time(0), IST).timestamp() * 1000)

def reset_memo():
    with _lock: _seen.clear(); _seen_day[0] = ""

def touch(db: Session, user_id: str):
    """Record that `user_id` is active today. Never raises: analytics must not break a request."""
    d = today(); key = (user_id, d)
    with _lock:
        if _seen_day[0] != d: _seen.clear(); _seen_day[0] = d
        if key in _seen: return
        _seen.add(key)
    try:
        db.execute(pg_insert(ActiveDay).values(user_id=user_id, day=d, first_at=now_ms()).on_conflict_do_nothing())
        db.commit()
    except Exception:  # noqa: BLE001
        db.rollback()
        with _lock: _seen.discard(key)


# ---------- queries ----------
def day_add(d: str, n: int) -> str:
    return (dt.date.fromisoformat(d) + dt.timedelta(days=n)).isoformat()

def distinct_between(db: Session, first: str, last: str) -> int:
    return db.scalar(select(func.count(func.distinct(ActiveDay.user_id))).where(ActiveDay.day >= first, ActiveDay.day <= last)) or 0

def series(db: Session, days: int, end: str | None = None) -> list[dict]:
    end = end or today(); start = day_add(end, -(days - 1))
    counts = dict(db.execute(select(ActiveDay.day, func.count()).where(ActiveDay.day >= start, ActiveDay.day <= end).group_by(ActiveDay.day)).all())
    return [{"day": (d := day_add(start, i)), "dau": counts.get(d, 0)} for i in range(days)]

def first_days(db: Session) -> dict[str, str]:
    """user -> first active day (cohort key)."""
    return dict(db.execute(select(ActiveDay.user_id, func.min(ActiveDay.day)).group_by(ActiveDay.user_id)).all())
