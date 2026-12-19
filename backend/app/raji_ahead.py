"""RAJI looks ahead for staff (owner, 17 Dec, joining fee text A13). features.rajiAhead OFF; needs rji + rjiAdmin.

Shown on the RAJI desk (GET /admin/rji/desk, "ahead"). Read-only: fixed rules over totals, never a person's row, never an amount, and RAJI does nothing
by itself. Every line says why it is there and which page to open:
  renewals  memberships and RAJI plans that end in the next 7 days, next to the 7 days after
  days      yesterday's new accounts and paid orders against the same weekday of the four weeks before: half or less, or double or more
  places    States where at least 5 people joined in the last 28 days and at least half as many again as in the 28 days before
A number below MIN is never compared, and a State below it is never named."""
import datetime as dt
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .activity import day_start_ms, today_date
from .config_resolver import BASE
from .feature_registry import META

BASE["features"].setdefault("rajiAhead", False); META["rajiAhead"] = ("rji", "vibeloop10", "low", ["rji", "rjiAdmin"])
DAY = 86_400_000
MIN = 5

def _n(db: Session, col, a: int, b: int, *where) -> int: return int(db.scalar(select(func.count()).where(col >= a, col < b, *where)) or 0)

def odd(now: int, before: list[int]) -> str | None:
    """"low" or "high" when a day is far from the usual one. Too few to say anything: None."""
    usual = sum(before) / len(before)
    if max(now, usual) < MIN: return None
    return "low" if now * 2 <= usual else "high" if now >= usual * 2 else None

def renewals(db: Session, now: int) -> list[dict]:
    from .rji_plans import RjiSub
    out = []
    for name, page, col, live in (("memberships", "subsdesk", M.Subscription.renews_at, M.Subscription.status == "active"), ("RAJI plans", "rjiai", RjiSub.ends_at, RjiSub.status == "active")):
        a, b = _n(db, col, now, now + 7 * DAY, live), _n(db, col, now + 7 * DAY, now + 14 * DAY, live)
        if a: out.append({"kind": "renewals", "text": f"{name[0].upper() + name[1:]} that end in the next 7 days: {a}.", "why": f"Counted from the end dates. In the 7 days after that: {b}.", "page": page})
    return out

def days(db: Session) -> list[dict]:
    y = today_date() - dt.timedelta(days=1); out = []
    def on(col, d: dt.date, *w) -> int: t = day_start_ms(d.isoformat()); return _n(db, col, t, t + DAY, *w)
    for name, page, col, w in (("New accounts", "users", M.User.created_at, ()), ("Paid orders", "money", M.Order.paid_at, (M.Order.test_mode.is_(False),))):
        n, before = on(col, y, *w), [on(col, y - dt.timedelta(days=7 * i), *w) for i in range(1, 5)]
        if side := odd(n, before):
            out.append({"kind": "days", "text": f"{name} yesterday: {n}, much {'lower' if side == 'low' else 'higher'} than usual.", "why": f"The same weekday in the four weeks before: {', '.join(map(str, before))}.", "page": page})
    return out

def places(db: Session) -> list[dict]:
    end = day_start_ms(today_date().isoformat())
    def by(a: int, b: int) -> dict[str, int]: return {s: n for s, n in db.execute(select(M.User.state, func.count()).where(M.User.created_at >= a, M.User.created_at < b, M.User.state != "").group_by(M.User.state))}
    now, old = by(end - 28 * DAY, end), by(end - 56 * DAY, end - 28 * DAY)
    up = sorted((s for s, n in now.items() if n >= MIN and n * 2 >= old.get(s, 0) * 3), key=lambda s: (old.get(s, 0) - now[s], s))[:3]
    return [{"kind": "places", "text": f"More people are joining in {s}: {now[s]} in 28 days.", "why": f"In the 28 days before: {old[s] if old.get(s, 0) >= MIN or not old.get(s) else f'fewer than {MIN}'}." if old.get(s) else "Nobody in the 28 days before.", "page": "users"} for s in up]

def ahead(db: Session) -> list[dict] | None:
    """None = the part is off."""
    from .realtime import feature
    if feature(db, None, "rajiAhead") is not True: return None
    return renewals(db, M.now_ms()) + days(db) + places(db)
