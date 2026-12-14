"""EM-16-026/029/031/032 · More targeting for paid campaigns: language, city, app version, and dayparting (IST).

targeting keys (all optional, all AND-ed with the existing country / zone / interests / adultsOnly):
  langs        ["ta", "hi", …]           the viewer's app language (profile.lang), or one they said they read (ad_people.reads); unknown → no match
  cities       ["Coimbatore", …]         the viewer's own city field (self-declared, case-insensitive); unknown → no match
  appVersion   {"min": "2.4", "max": …}  the app version the slot request carries (X-App-Version); missing → no match
  hours        {"days": ["mon"…], "from": "09:00", "to": "21:00"}   India time (IST) delivery window
A viewer we know too little about never matches a narrowed campaign (fail closed), like ZoneLock."""
import datetime as dt
import re
from fastapi import HTTPException
from . import models as M

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
VER = r"^\d{1,4}(\.\d{1,4}){0,3}$"
HHMM = r"^([01]\d|2[0-3]):[0-5]\d$"
KEYS = ("langs", "cities", "appVersion", "hours")


def _v(s: str) -> tuple: return tuple(int(x) for x in s.split("."))

def clean(t: dict) -> dict:
    if "langs" in t:
        if not isinstance(t["langs"], list) or len(t["langs"]) > 13 or any(not re.match(r"^[a-z]{2,3}$", str(x)) for x in t["langs"]): raise HTTPException(400, "langs: up to 13 language codes like ta, hi")
    if "cities" in t:
        if not isinstance(t["cities"], list) or len(t["cities"]) > 50 or any(not isinstance(x, str) or not 2 <= len(x.strip()) <= 60 for x in t["cities"]): raise HTTPException(400, "cities: up to 50 city names")
        t["cities"] = sorted({x.strip().title() for x in t["cities"]})
    if "appVersion" in t:
        v = t["appVersion"]
        if not isinstance(v, dict) or set(v) - {"min", "max"} or not v or any(not re.match(VER, str(x)) for x in v.values()): raise HTTPException(400, "appVersion: {min?, max?} like 2.4")
        if "min" in v and "max" in v and _v(v["min"]) > _v(v["max"]): raise HTTPException(400, "appVersion.min must be ≤ max")
    if "hours" in t:
        h = t["hours"]
        if not isinstance(h, dict) or set(h) - {"days", "from", "to"} or not re.match(HHMM, str(h.get("from", ""))) or not re.match(HHMM, str(h.get("to", ""))) \
                or h["from"] >= h["to"] or any(d not in DAYS for d in h.get("days", DAYS)): raise HTTPException(400, "hours: {days?: [mon…sun], from: HH:MM, to: HH:MM} in IST, from < to")
    return t

def allowed(u: M.User, t: dict, now: int, app_version: str | None, reads: list[str] = ()) -> bool:
    p = u.profile or {}
    if t.get("langs") and str(p.get("lang") or "").lower() not in t["langs"] and not set(reads) & set(t["langs"]): return False
    if t.get("cities") and (u.city or "").strip().title() not in t["cities"]: return False
    v = t.get("appVersion")
    if v:
        if not app_version or not re.match(VER, app_version): return False
        if "min" in v and _v(app_version) < _v(v["min"]): return False
        if "max" in v and _v(app_version) > _v(v["max"]): return False
    h = t.get("hours")
    if h:
        n = dt.datetime.fromtimestamp(now / 1000, IST)
        if DAYS[n.weekday()] not in h.get("days", DAYS) or not h["from"] <= n.strftime("%H:%M") < h["to"]: return False
    return True
