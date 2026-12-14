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


def _door(db: Session, u: M.User) -> None:
    from . import my_day
    from .rji_ai import on_for
    my_day.need(db, u, "raji")
    if not on_for(db, u): raise HTTPException(404, "Not available")
    st = my_day.part_state(db, u, "raji", my_day.config(db), my_day.plan_of(db, u))
    if st["why"] == "age": raise HTTPException(403, "This part is not for your age yet")
    if st["why"] == "plan": raise HTTPException(402, "This part is in the My Day plan")

@router.get("/raji/day")
def day(hours: int = Query(6, ge=1, le=12), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _door(db, u); return plan(db, u, hours)


# ---------------- "plan tomorrow", "what next?", "I have 20 minutes", "swap dinner" (DAILY_LIFE_14DEC X and Y) ----------------
# Fixed rules, no model. The phone sends the words and only what the person chose to include; this answers and keeps NOTHING:
# the plan itself lives on the phone (My Day contract, section 1). It never plans a call, a message or a payment.
import re
from pydantic import BaseModel, Field
WANTS = ("walk", "workout", "yoga", "meals", "water", "focus", "sleep")
MEALS = ("breakfast", "lunch", "dinner")
HHMM = r"^([01]\d|2[0-3]):[0-5]\d$"
NOTE = "A plan, not medical advice. Pain, pregnancy or illness: ask a doctor first."

class Slot(BaseModel): time: str = Field(pattern=HHMM); text: str = Field(min_length=1, max_length=120); kind: str = Field(default="own", max_length=12)
class Include(BaseModel):
    wake: str | None = Field(default=None, pattern=HHMM); sleep: str | None = Field(default=None, pattern=HHMM)
    want: list[str] = Field(default_factory=list, max_length=len(WANTS)); fixed: list[Slot] = Field(default_factory=list, max_length=20)
    today: list[Slot] = Field(default_factory=list, max_length=40); now: str | None = Field(default=None, pattern=HHMM)
    missed: int = Field(default=0, ge=0, le=30); diet: str | None = Field(default=None, max_length=8)
class PlanIn(BaseModel): text: str = Field(min_length=2, max_length=200); include: Include = Field(default_factory=Include)

_mins = lambda t: int(t[:2]) * 60 + int(t[3:])
_hhmm = lambda m: f"{(m // 60) % 24:02d}:{m % 60:02d}"

def intent(text: str) -> tuple[str, dict]:
    q = " ".join(text.lower().split())
    if m := re.search(r"\bswap (?:my |the )?(breakfast|lunch|dinner)\b", q): return "swap", {"meal": m.group(1)}
    if m := re.search(r"\b(\d{1,3}) ?(?:min|mins|minutes)\b", q): return "minutes", {"minutes": int(m.group(1))}
    if re.search(r"\bhalf an hour\b", q): return "minutes", {"minutes": 30}
    if re.search(r"\b(what(?:'?s| is)? next|what now|now what|next thing)\b", q): return "next", {}
    if re.search(r"\b(tomorrow|plan (?:my|the|a) day|next day)\b", q): return "tomorrow", {}
    return "unknown", {}

def tomorrow_plan(inc: Include, own: list[dict]) -> dict:
    """The next day from what the person included. Fewer and shorter things after missed ones: lighter, no blame."""
    assumed = not (inc.wake and inc.sleep); wake, sleep = _mins(inc.wake or "06:30"), _mins(inc.sleep or "22:30")
    if sleep <= wake: sleep += 24 * 60
    want = [w for w in (inc.want or ["water", "walk", "meals", "focus", "sleep"]) if w in WANTS]; light = inc.missed >= 2; very = inc.missed >= 4
    fixed = [{"time": f.time, "text": f.text, "kind": "own", "fixed": True} for f in inc.fixed] + [{"time": r["time"], "text": r["text"], "kind": "reminder", "fixed": True} for r in own]
    made = [(wake, "Wake up", "wake")]
    if "walk" in want: made.append((wake + 30, f"Walk, {10 if light else 20} minutes", "walk"))
    if "workout" in want and not very: made.append((wake + 60, f"Workout, {10 if light else 20} minutes", "workout"))
    if "yoga" in want and not very: made.append((wake + (85 if "workout" in want else 60), f"Yoga, {10 if light else 15} minutes", "yoga"))
    if "meals" in want: made += [(wake + 120, "Breakfast", "meal"), (max(wake + 360, min(13 * 60, sleep - 480)), "Lunch", "meal"), (min(20 * 60, sleep - 150), "Dinner", "meal")]
    if "water" in want:
        n = 2 if light else 4; step = (sleep - wake - 120) // (n + 1)
        made += [(wake + 60 + step * (i + 1), "Drink water", "water") for i in range(n)]
    if "focus" in want: made.append((max(wake + 180, 10 * 60), f"Focus, {25 if light else 45} minutes", "focus"))
    if "sleep" in want: made += [(sleep - 30, "Wind down: phone away", "sleep"), (sleep, "Sleep", "sleep")]
    busy = {_mins(f["time"]) for f in fixed}; slots = list(fixed)
    for at, text, kind in sorted(made):
        while any(abs(at - b) < 15 for b in busy): at += 30      # the person's own things keep their time; a made one moves
        busy.add(at); slots.append({"time": _hhmm(at), "text": text, "kind": kind, "fixed": False})
    slots.sort(key=lambda x: (x["time"] < _hhmm(wake % (24 * 60)) and x["kind"] == "sleep", x["time"]))
    say = f"Plan for tomorrow: {len(slots)} things, {len(fixed)} of them your own." + (" I made it lighter after the missed ones. That happens; no blame." if light else "")
    if assumed: say += " I assumed waking at 06:30 and sleeping at 22:30: change them if that is wrong."
    return {"kind": "plan", "say": say, "slots": slots, "assumed": assumed, "lighter": light, "note": NOTE}

def next_thing(inc: Include) -> dict:
    if not inc.today or not inc.now: return {"kind": "next", "say": "I can't see your plan from here. Open it on this phone, or ask me to plan tomorrow.", "slots": []}
    left = sorted((x for x in inc.today if x.time >= inc.now), key=lambda x: x.time)
    if not left: return {"kind": "next", "say": "Nothing more is planned for today.", "slots": []}
    x = left[0]; return {"kind": "next", "say": f"Next at {x.time}: {x.text}." + (f" Then {len(left) - 1} more today." if len(left) > 1 else ""), "slots": [{"time": x.time, "text": x.text, "kind": x.kind, "fixed": True}]}

def fits(inc: Include, minutes: int) -> dict:
    if minutes < 3: return {"kind": "fits", "say": "That is a short moment: drink some water and breathe slowly.", "slots": []}
    want = set(inc.want or ["water", "walk", "focus"])
    pick = (("Drink water and stretch", "water", 5) if minutes < 10 else ("Walk outside", "walk", min(minutes, 20)) if minutes <= 25 and "walk" in want
            else ("Yoga and breathing", "yoga", min(minutes, 20)) if minutes <= 25 and "yoga" in want else ("Stretch and drink water", "water", min(minutes, 10)) if minutes <= 25
            else ("Workout", "workout", min(minutes - 5, 30)) if "workout" in want and minutes <= 50 else ("Focus on one thing, phone away", "focus", min(minutes, 45)))
    return {"kind": "fits", "say": f"With {minutes} minutes: {pick[0].lower()}, {pick[2]} minutes.", "note": NOTE,
            "slots": [{"time": inc.now or "", "text": f"{pick[0]}, {pick[2]} minutes", "kind": pick[1], "fixed": False}]}

def swap(db: Session, u: M.User, inc: Include, meal: str) -> dict:
    """Other dishes for one meal, from the checked recipes only. No recipes to offer is said plainly."""
    from . import my_day
    try: my_day.need(db, u, "recipes")
    except HTTPException: return {"kind": "swap", "meal": meal, "recipes": [], "say": f"I have no checked recipes to offer for {meal} right now."}
    e = my_day.may_see_energy(db, u)
    items = [x for x in my_day.checked_only(my_day._all(db)) if not inc.diet or x["diet"] == inc.diet]
    items.sort(key=lambda x: (meal not in " ".join([str(x.get("meal") or ""), *map(str, x.get("goals") or []), str(x.get("title") or "")]).lower(), x["minutes"]))
    got = [my_day.shown(x, e, full=False) for x in items[:3]]
    return {"kind": "swap", "meal": meal, "recipes": got, "open": "MyDayRecipes" if got else None,
            "say": f"For {meal}, {len(got)} checked recipe{'s' if len(got) != 1 else ''} you could make instead." if got else f"I have no checked recipes to offer for {meal} right now."}

@router.post("/raji/day/plan")
def plan_day(b: PlanIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _door(db, u); what, got = intent(b.text); out = {"label": "RAJI", "kept": False}
    if what == "tomorrow":
        now = M.now_ms(); here = dt.datetime.fromtimestamp(now / 1000, IST)
        day0 = int(here.replace(hour=0, minute=0, second=0, microsecond=0).timestamp() * 1000) + 24 * HOUR
        own = [_row(x, now) for x in _items(db, f"tasks:{u.id}") if x.get("status") == "waiting" and isinstance(x.get("dueAt"), int) and day0 <= x["dueAt"] < day0 + 24 * HOUR]
        return {**out, **tomorrow_plan(b.include, own), "day": (here + dt.timedelta(days=1)).strftime("%Y-%m-%d")}
    if what == "next": return {**out, **next_thing(b.include)}
    if what == "minutes": return {**out, **fits(b.include, got["minutes"])}
    if what == "swap": return {**out, **swap(db, u, b.include, got["meal"])}
    return {**out, "kind": "unknown", "slots": [], "say": "I can plan tomorrow, tell you what is next, fit something into the minutes you have, or swap a meal. Try: plan tomorrow."}
