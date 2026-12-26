"""Small shared pieces of the town features (ideas26): the switch, the person's town, who may meet whom, and a day count. A town is the name in the profile: no position is
ever read here. Adults only where strangers meet."""
import re
from datetime import datetime, timedelta, timezone
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .kvutil import kv_lock

HOUR, DAY = 3_600_000, 86_400_000
HOMES = re.compile(r"\b(my |our )?(home|house|flat|apartment)\b|வீடு|घर|ఇల్లు|ಮನೆ|വീട്", re.I)


def need(db: Session, u: M.User, key: str) -> None:
    from .feature_center import may
    from .turn_on import note_off
    if not may(db, u, key): note_off(key); raise HTTPException(404, "Not available")

def adult(u: M.User, what: str) -> None:
    from .adult import need_adult
    need_adult(u, f"{what} is for people aged 18 or over")

def norm(s: str | None) -> str: return " ".join((s or "").casefold().split())

def town(u: M.User) -> str:
    """The person's town, for comparing. 409 with what to do when the profile has none."""
    t = norm(u.city)
    if not t: raise HTTPException(409, "Add your town in your profile first")
    return f"{(u.state or '').upper()}|{t}"

def same_town(u: M.User | None, t: str) -> bool:
    return bool(u) and bool(norm(u.city)) and f"{(u.state or '').upper()}|{norm(u.city)}" == t

def words(v: str, least: int = 1) -> str:
    """Free text of a person: trimmed, and never a position."""
    from .serial import no_coords
    v = " ".join((v or "").split())
    if len(v) < least: raise HTTPException(422, "Write something first")
    return no_coords(v)

def place(v: str) -> str:
    v = words(v, 2)
    if HOMES.search(v): raise HTTPException(422, "Write a street or a public place, not a home")
    return v

def meets(db: Session, a: M.User, b: M.User | None) -> bool:
    from .adult import is_known_adult
    from .leaving import blocked_between, gone_for
    return bool(b) and a.id != b.id and is_known_adult(b) and not gone_for(a, b) and not blocked_between(db, a.id, b.id)

def count(db: Session, u: M.User, path: str, default: int, lo: int, hi: int) -> int:
    from .user_app import limit
    return limit(db, path, default, lo, hi, user=u)

def today() -> str: return (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).date().isoformat()      # the day in India

def once_more(db: Session, ns: str, key: str, most: int, why: str) -> None:
    """One more of today's allowance, or 429. The row is locked, so two presses at once count twice."""
    if not one_more(db, ns, key, most): raise HTTPException(429, why)

def one_more(db: Session, ns: str, key: str, most: int) -> bool:
    r = kv_lock(db, ns, key, {}); v = dict(r.value or {}); d = today(); n = v.get("n", 0) if v.get("day") == d else 0
    if n >= most: return False
    r.value = {**v, "day": d, "n": n + 1}; return True

def rows(db: Session, ns: str, field: str | None = None, value: str | None = None, most: int = 500) -> list[M.KV]:
    q = select(M.KV).where(M.KV.ns == ns)
    if field: q = q.where(M.KV.value[field].as_string() == value)
    return list(db.scalars(q.limit(most)))

def many(db: Session, ns: str, prefix: str) -> list[M.KV]:
    return list(db.scalars(select(M.KV).where(M.KV.ns == ns, M.KV.key.startswith(prefix, autoescape=True))))

def how_many(db: Session, ns: str, prefix: str) -> int:
    return db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == ns, M.KV.key.startswith(prefix, autoescape=True))) or 0

def get(db: Session, ns: str, key: str) -> dict:
    r = db.get(M.KV, (ns, key[:80])); return dict(r.value) if r and isinstance(r.value, dict) else {}

GONE = {"id": "", "handle": "", "name": "Someone who left", "hue": 0, "verified": False, "avatar": None, "gone": True}
def person(db: Session, uid: str) -> dict:
    """The card of a person in a list. Somebody who is suspended, erased or leaving is not named any more (leaving.gone_for); nobody is hidden from themselves."""
    from .leaving import gone_for
    from .v2common import VIEWER, user_json
    t = db.get(M.User, uid); return dict(GONE) if gone_for(t if t and (VIEWER.get() or {}).get("id") == t.id else None, t) else user_json(t)

def tell(uid: str, title: str, body: str, route: str, params: dict | None = None) -> None:
    from .routes_addons import push
    push(uid, title[:120], body[:300], route, params)
