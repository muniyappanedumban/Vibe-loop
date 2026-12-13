"""My Day: RAJI plans the next hours and the next day (owner 14 Dec; part "raji" = features.myDay + myDayRaji + rji, all OFF).
Read-only and by fixed rules: it orders what the person already has in RAJI (their own reminders and tasks, and replies waiting for
their OK). No model call, nothing invented, nothing stored; an empty day says so."""
import datetime as dt
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import current_user

router = APIRouter(tags=["raji"])
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
HOUR = 3_600_000


def _items(db: Session, key: str) -> list:
    r = db.get(M.KV, ("rji", key)); v = r.value if r and isinstance(r.value, dict) else {}
    return [x for x in (v.get("items") or []) if isinstance(x, dict)]

def _row(x: dict, now: int) -> dict:
    return {"id": x.get("id"), "at": x["dueAt"], "time": dt.datetime.fromtimestamp(x["dueAt"] / 1000, IST).strftime("%H:%M"),
            "text": str((x.get("payload") or {}).get("text") or x.get("action") or "")[:120], "kind": x.get("action"), "late": x["dueAt"] < now}

def plan(db: Session, u: M.User, hours: int, now: int | None = None) -> dict:
    now = now or M.now_ms(); here = dt.datetime.fromtimestamp(now / 1000, IST)
    day0 = int(here.replace(hour=0, minute=0, second=0, microsecond=0).timestamp() * 1000) + 24 * HOUR      # tomorrow 00:00 in India
    due = sorted((x for x in _items(db, f"tasks:{u.id}") if x.get("status") == "waiting" and isinstance(x.get("dueAt"), int)), key=lambda x: x["dueAt"])
    until = now + hours * HOUR
    soon = [_row(x, now) for x in due if x["dueAt"] <= until]                                       # late ones come first: they are the oldest
    tomorrow = [_row(x, now) for x in due if day0 <= x["dueAt"] < day0 + 24 * HOUR and x["dueAt"] > until]
    replies = sum(1 for x in _items(db, f"inbox:{u.id}") if x.get("status") == "waiting")
    late = sum(1 for r in soon if r["late"]); bits = []
    if late: bits.append(f"{late} late")
    if len(soon) - late: bits.append(f"{len(soon) - late} in the next {hours} hours")
    if replies: bits.append(f"{replies} repl{'ies' if replies != 1 else 'y'} waiting for your OK")
    if tomorrow: bits.append(f"{len(tomorrow)} tomorrow")
    say = ("Your plan: " + ", ".join(bits) + ".") if bits else "Nothing is planned for the next hours or tomorrow. Tell RAJI a reminder to add one."
    return {"label": "RAJI", "now": now, "hours": hours, "say": say, "nextHours": soon[:20], "tomorrow": tomorrow[:20], "repliesWaiting": replies,
            "note": "Made from your own reminders and tasks only."}


@router.get("/raji/day")
def day(hours: int = Query(6, ge=1, le=12), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from . import my_day
    from .rji_ai import on_for
    my_day.need(db, u, "raji")
    if not on_for(db, u): raise HTTPException(404, "Not available")
    st = my_day.part_state(db, u, "raji", my_day.config(db), my_day.plan_of(db, u))
    if st["why"] == "age": raise HTTPException(403, "This part is not for your age yet")
    if st["why"] == "plan": raise HTTPException(402, "This part is in the My Day plan")
    return plan(db, u, hours)
