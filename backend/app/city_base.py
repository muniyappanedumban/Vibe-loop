"""Small shared helpers of the city parts (vibeloop15, 27 Dec, booking list): a switch with its place in the list, the fields of a desk, dates of India. Nothing is decided here."""
from datetime import date, datetime, timedelta
from fastapi import HTTPException
from sqlalchemy.orm import Session
from . import models as M, shop_base as B
from .config_resolver import BASE
from .feature_registry import META

MIN, HOUR, DAY = 60_000, 3_600_000, 86_400_000; DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
def part(key: str, needs: list[str], level: str = "normal") -> None: BASE["features"].setdefault(key, False); META.setdefault(key, ("core", "vibeloop15", level, needs))
def on(db: Session, key: str, u: M.User | None = None) -> bool:
    """The switch with its place and person rules; without a person: the switch itself."""
    if u is not None:
        from .feature_center import may
        return may(db, u, key) is True
    from .realtime import feature
    return feature(db, None, key) is True
def busy(key: str):
    """A desk is there while its own switch is on, also before the shop opens."""
    return lambda db: on(db, key)
def field(key, name, kind="text", must=False, note="", value=None, **kw) -> dict: return {"key": key, "name": name, "kind": kind, "must": must, "note": note, "value": value, **kw}
def kv(db: Session, ns: str, key: str) -> dict: r = db.get(M.KV, (ns, key)); return r.value if r and isinstance(r.value, dict) else {}

def ist(ms: int) -> datetime: return datetime.fromtimestamp(ms / 1000, B.IST)
def day_of(ms: int) -> str: return ist(ms).date().isoformat()
def minute(t: str) -> int | None: return B._minute(t) if isinstance(t, str) else None
def at_of(d: str, t: str = "", end: bool = False) -> int | None:
    """A date and a time as typed in the admin, in the time of India. Only a date: its first minute, or with end=True its last."""
    if not str(d or "").strip(): return None
    try: x = date.fromisoformat(str(d).strip())
    except ValueError: raise HTTPException(422, "A date looks like 2027-01-26") from None
    m = minute(str(t).strip()) if str(t or "").strip() else (24 * 60 if end else 0)
    if m is None: raise HTTPException(422, "A time looks like 18:30")
    return int((datetime(x.year, x.month, x.day, tzinfo=B.IST) + timedelta(minutes=m)).timestamp() * 1000)
def in_hours(h: list | None, ms: int) -> bool:
    """Is it inside these hours of the day? They may go over midnight. No hours: always."""
    if not h or len(h) != 2: return True
    a, b, t = minute(h[0]), minute(h[1]), ist(ms); n = t.hour * 60 + t.minute
    return True if a is None or b is None or a == b else a <= n < b if a < b else n >= a or n < b
def hours(a: str, b: str) -> list | None:
    a, b = str(a or "").strip(), str(b or "").strip()
    if not a and not b: return None
    if minute(a) is None or minute(b) is None or a == b: raise HTTPException(422, "Hours need a start and an end, like 08:00 and 22:00")
    return [a, b]
def whole(v, name: str, lo: int, hi: int) -> int | None:
    """A whole number from a form; empty stays empty."""
    if v in (None, ""): return None
    if isinstance(v, bool) or not (isinstance(v, int) or isinstance(v, str) and v.strip().isdigit()) or not lo <= int(v) <= hi: raise HTTPException(422, f"{name}: a whole number from {lo} to {hi}")
    return int(v)
