"""A notice before the last day of a key (owner 16 Dec 2026, REST_23 K). The date and the person are typed on All Keys (routes_keys.py).
Told once each: SOON days before, on the last day, and when it is over; to the person who looks after the key and the owner, or to everybody who may change keys when nobody does. Only the key's name, never a value.
Nothing is switched off by a date. Switch: features.keyNotices (OFF). What was told: kv ("ops", "keytold") = {id: "day stage"}; a new date starts again."""
import datetime as dt
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .kvutil import kv_lock
from .perms import STAFF_ROLES, user_perms
from .routes_keys import DAY, SOON, WHO, _staff

BASE["features"].setdefault("keyNotices", False)
ROW = ("ops", "keytold"); IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


def today() -> dt.date: return dt.datetime.now(IST).date()

def stage(day: str, now: dt.date) -> tuple[str, str] | None:
    n = (dt.date.fromisoformat(day) - now).days
    if n > SOON: return None
    return ("over", "its last day has passed") if n < 0 else ("today", "today is its last day") if n == 0 else ("soon", f"ends in {n} day{'' if n == 1 else 's'}")

def tell(db: Session) -> int:
    """From the alert clock, every minute: almost always two small reads. How many keys were told about."""
    from .realtime import feature
    if not feature(db, None, "keyNotices"): return 0
    r = db.get(M.KV, ROW); told = dict(r.value) if r else {}; now = today()
    due = {k.key: (f"{k.value['day']} {s[0]}", s[1]) for k in db.scalars(select(M.KV).where(M.KV.ns == DAY)) if (s := stage(k.value["day"], now)) and told.get(k.key) != f"{k.value['day']} {s[0]}"}
    if not due: return 0
    from .routes_keys import all_keys
    r = kv_lock(db, *ROW); told = dict(r.value); n = 0
    inv = {x["id"]: x for x in all_keys(None, db)["items"] if x["configured"] is not False}      # an empty key has no end
    staff = [u for u in db.scalars(select(M.User).where(M.User.role.in_({"owner", *STAFF_ROLES}), M.User.suspended == False).order_by(M.User.id).limit(500)) if _staff(u)]      # noqa: E712
    for kid, (mark, words) in due.items():
        if kid not in inv or told.get(kid) == mark: continue
        w = db.get(M.KV, (WHO, kid)); own = w.value["by"] if w else None
        if own in {u.id for u in staff}: to = [u for u in staff if u.id == own or u.role == "owner"]
        else: to = [u for u in staff if u.role == "owner" or user_perms(db, u) & {"config", "config.write"}]
        for u in to: db.add(M.Notice(user_id=u.id, kind="system", title=f"{inv[kid]['title']}: {words}", body="Get a new key from the company, put it in, then set the new last day. Open the admin console, All Keys.", route="Notifications"))
        told[kid] = mark; n += 1
    r.value = told; db.commit(); return n
