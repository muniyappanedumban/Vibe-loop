"""CAT10K M035 Calendar, M036 Tasks, M038 Timers — a personal planner (catalogue entries 03401-03500, 03501-03600, 03701-03800).
Stored per user in kv ns "planner" (no migration). Shared tasks / group events are mirrored into kv ns "planner_in" for invitees.
Reminders and event alerts become Notices (and so pushes, honouring focus modes) from the scheduled-post loop via remind_due().
Every endpoint checks its catalogue entry (area, pattern 1) for Hush or Glow."""
import uuid, time
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException, Body, Query
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M, catalog10k as CAT
from .security import current_user

router = APIRouter()
CAL, TASK, TIMER = 35, 36, 38
A = {"event": (CAL, 1), "group_event": (CAL, 2), "birthday": (CAL, 3), "anniversary": (CAL, 4), "countdown": (CAL, 5), "rsvp": (CAL, 6),
     "location": (CAL, 7), "view": (CAL, 8), "alert": (CAL, 9), "export": (CAL, 10),
     "task": (TASK, 1), "shared": (TASK, 2), "due": (TASK, 3), "priority": (TASK, 4), "recurring": (TASK, 5), "template": (TASK, 6),
     "reminder": (TASK, 7), "completion": (TASK, 8), "search": (TASK, 9), "archive": (TASK, 10),
     "focus": (TIMER, 1), "study": (TIMER, 2), "break": (TIMER, 3), "custom": (TIMER, 4), "history": (TIMER, 5), "focus_reminder": (TIMER, 6),
     "ambient": (TIMER, 7), "shortcut": (TIMER, 8), "goal": (TIMER, 9), "weekly": (TIMER, 10)}
now_ms = lambda: int(time.time() * 1000)

def on(db, key, pat=1) -> bool:
    m, a = A[key]; st = CAT.state(db); i = CAT.item_id(m, a, pat)
    return CAT.enabled(st, i, "hush") or CAT.enabled(st, i, "glow")
def need(db, *keys):
    for k in keys:
        if not on(db, k): m, a = A[k]; raise HTTPException(403, f"Feature {CAT.item_id(m, a, 1)} is turned off")

def doc(db, uid) -> dict:
    r = db.get(M.KV, ("planner", uid)); d = dict(r.value) if r else {}
    for k in ("events", "tasks", "timers", "templates"): d.setdefault(k, [])
    d.setdefault("goal", {"dailyMin": 0}); return d
def put(db, uid, d): db.merge(M.KV(ns="planner", key=uid, value=d))
def inbox(db, uid) -> list: r = db.get(M.KV, ("planner_in", uid)); return list(r.value.get("items", [])) if r else []
def put_inbox(db, uid, items): db.merge(M.KV(ns="planner_in", key=uid, value={"items": items}))
def _id(p): return f"{p}_{uuid.uuid4().hex[:10]}"
def _str(v, n, req=False):
    if v is None and not req: return None
    if not isinstance(v, str) or not v.strip() or len(v) > n: raise HTTPException(400, f"text up to {n} chars")
    return v.strip()
def _ms(v, name):
    if v is None: return None
    if not isinstance(v, int) or v < 0: raise HTTPException(400, f"{name} must be epoch ms")
    return v
def _uids(db, v):
    if not isinstance(v, list) or len(v) > 50: raise HTTPException(400, "up to 50 users")
    v = list(dict.fromkeys(x for x in v if isinstance(x, str)))
    if len(db.scalars(select(M.User.id).where(M.User.id.in_(v))).all()) != len(v): raise HTTPException(400, "unknown user")
    return v

# ---------------- Calendar (M035)
@router.get("/me/planner/events")
def events(frm: int | None = None, to: int | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "event")
    d = doc(db, u.id); mine = d["events"]
    inv = [x for x in inbox(db, u.id) if x["kind"] == "event"]
    got = []
    for ref in inv:
        e = next((e for e in doc(db, ref["owner"])["events"] if e["id"] == ref["id"]), None)
        if e: got.append({**e, "owner": ref["owner"], "myRsvp": (e.get("rsvp") or {}).get(u.id)})
    allv = mine + got
    if frm is not None or to is not None:
        if not on(db, "view"): raise HTTPException(403, "Calendar view is turned off")
        allv = [e for e in allv if (frm is None or e["at"] >= frm) and (to is None or e["at"] <= to)]
    t = now_ms()
    return {"items": sorted([{**e, "countdownMs": max(0, e["at"] - t) if e.get("countdown") and on(db, "countdown") else None} for e in allv], key=lambda e: e["at"])}

@router.post("/me/planner/events")
def add_event(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "event"); kind = b.get("kind", "event")
    if kind not in ("event", "birthday", "anniversary"): raise HTTPException(400, "kind: event|birthday|anniversary")
    if kind != "event": need(db, kind)
    e = {"id": _id("ev"), "kind": kind, "title": _str(b.get("title"), 120, True), "at": _ms(b.get("at"), "at"), "yearly": kind != "event",
         "countdown": bool(b.get("countdown")), "alertMin": None, "location": None, "guests": [], "rsvp": {}, "alerted": None}
    if e["at"] is None: raise HTTPException(400, "at required")
    if e["countdown"]: need(db, "countdown")
    if b.get("location") is not None: need(db, "location"); e["location"] = _str(b["location"], 200)
    if b.get("alertMin") is not None:
        need(db, "alert")
        if not isinstance(b["alertMin"], int) or not 0 <= b["alertMin"] <= 10080: raise HTTPException(400, "alertMin 0-10080")
        e["alertMin"] = b["alertMin"]
    if b.get("guests"):
        need(db, "group_event"); e["guests"] = [g for g in _uids(db, b["guests"]) if g != u.id]
        for g in e["guests"]: put_inbox(db, g, inbox(db, g) + [{"kind": "event", "owner": u.id, "id": e["id"]}])
    d = doc(db, u.id); d["events"].append(e); put(db, u.id, d); db.commit(); return e

@router.post("/me/planner/events/{owner}/{eid}/rsvp")
def rsvp(owner: str, eid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "rsvp"); ans = b.get("answer")
    if ans not in ("yes", "no", "maybe"): raise HTTPException(400, "answer yes|no|maybe")
    d = doc(db, owner); e = next((e for e in d["events"] if e["id"] == eid), None)
    if not e or u.id not in e["guests"]: raise HTTPException(404, "Event not found")
    e["rsvp"] = {**e["rsvp"], u.id: ans}; put(db, owner, d); db.commit(); return {"rsvp": e["rsvp"]}

@router.delete("/me/planner/events/{eid}")
def del_event(eid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "event"); d = doc(db, u.id); e = next((e for e in d["events"] if e["id"] == eid), None)
    if not e: raise HTTPException(404, "Event not found")
    for g in e["guests"]: put_inbox(db, g, [x for x in inbox(db, g) if x["id"] != eid])
    d["events"] = [x for x in d["events"] if x["id"] != eid]; put(db, u.id, d); db.commit(); return {"ok": True}

@router.get("/me/planner/events.ics")
def export_ics(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "export")
    f = lambda ms: datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    esc = lambda s: (s or "").replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;").replace("\n", "\\n")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//VibeLoop//Planner//EN"]
    for e in doc(db, u.id)["events"]:
        lines += ["BEGIN:VEVENT", f"UID:{e['id']}@vibeloop", f"DTSTART:{f(e['at'])}", f"SUMMARY:{esc(e['title'])}"]
        if e.get("location"): lines.append(f"LOCATION:{esc(e['location'])}")
        if e.get("yearly"): lines.append("RRULE:FREQ=YEARLY")
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return Response("\r\n".join(lines) + "\r\n", media_type="text/calendar", headers={"Content-Disposition": 'attachment; filename="vibeloop.ics"'})

# ---------------- Tasks (M036)
def _task_view(t): return t
@router.get("/me/planner/tasks")
def tasks(q: str | None = None, archived: bool = False, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "task")
    items = list(doc(db, u.id)["tasks"])
    for ref in (x for x in inbox(db, u.id) if x["kind"] == "task"):
        t = next((t for t in doc(db, ref["owner"])["tasks"] if t["id"] == ref["id"]), None)
        if t: items.append({**t, "owner": ref["owner"]})
    if archived: need(db, "archive")
    items = [t for t in items if bool(t.get("archived")) == archived]
    if q:
        need(db, "search"); ql = q.lower()[:80]
        items = [t for t in items if ql in t["title"].lower() or ql in (t.get("note") or "").lower() or any(ql in c["text"].lower() for c in t.get("checklist", []))]
    pr = {"high": 0, "normal": 1, "low": 2}
    return {"items": sorted(items, key=lambda t: (t.get("done", False), pr.get(t.get("priority"), 1), t.get("due") or 9e15))}

@router.post("/me/planner/tasks")
def add_task(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "task"); d = doc(db, u.id)
    t = {"id": _id("tk"), "title": _str(b.get("title"), 200, True), "done": False, "archived": False, "due": None, "priority": "normal",
         "repeat": None, "checklist": [], "remindAt": None, "reminded": None, "note": None, "shared": [], "at": now_ms()}
    if b.get("templateId"):
        need(db, "template"); tp = next((x for x in d["templates"] if x["id"] == b["templateId"]), None)
        if not tp: raise HTTPException(404, "Template not found")
        t["checklist"] = [{"text": c, "done": False} for c in tp["items"]]
    _apply_task(db, u, t, b); d["tasks"].append(t); put(db, u.id, d); db.commit(); return t

def _apply_task(db, u, t, b):
    if "due" in b: need(db, "due"); t["due"] = _ms(b["due"], "due")
    if "priority" in b:
        need(db, "priority")
        if b["priority"] not in ("high", "normal", "low"): raise HTTPException(400, "priority high|normal|low")
        t["priority"] = b["priority"]
    if "repeat" in b:
        need(db, "recurring")
        if b["repeat"] not in (None, "daily", "weekly", "monthly"): raise HTTPException(400, "repeat daily|weekly|monthly|null")
        t["repeat"] = b["repeat"]
    if "checklist" in b:
        if not isinstance(b["checklist"], list) or len(b["checklist"]) > 50: raise HTTPException(400, "checklist up to 50")
        t["checklist"] = [{"text": _str(c.get("text") if isinstance(c, dict) else c, 120, True), "done": bool(c.get("done")) if isinstance(c, dict) else False} for c in b["checklist"]]
    if "remindAt" in b: need(db, "reminder"); t["remindAt"] = _ms(b["remindAt"], "remindAt"); t["reminded"] = None
    if "note" in b: need(db, "completion"); t["note"] = _str(b["note"], 500)
    if "shared" in b:
        need(db, "shared"); new = [x for x in _uids(db, b["shared"]) if x != u.id]
        for g in set(t["shared"]) - set(new): put_inbox(db, g, [x for x in inbox(db, g) if x["id"] != t["id"]])
        for g in set(new) - set(t["shared"]): put_inbox(db, g, inbox(db, g) + [{"kind": "task", "owner": u.id, "id": t["id"]}])
        t["shared"] = new
    if "title" in b: t["title"] = _str(b["title"], 200, True)
    if "archived" in b: need(db, "archive"); t["archived"] = bool(b["archived"])

@router.patch("/me/planner/tasks/{owner}/{tid}")
def patch_task(owner: str, tid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "task"); d = doc(db, owner); t = next((t for t in d["tasks"] if t["id"] == tid), None)
    if not t or (owner != u.id and u.id not in t["shared"]): raise HTTPException(404, "Task not found")
    if owner != u.id and set(b) - {"done", "checklist", "note"}: raise HTTPException(403, "Only the owner can change that")
    _apply_task(db, u, t, b)
    if "done" in b:
        t["done"] = bool(b["done"]); t["doneAt"] = now_ms() if t["done"] else None
        if t["done"] and t.get("repeat") and t.get("due"):  # recurring: roll the next occurrence
            step = {"daily": 1, "weekly": 7, "monthly": 30}[t["repeat"]] * 86400000
            nxt = {**t, "id": _id("tk"), "done": False, "doneAt": None, "due": t["due"] + step, "reminded": None,
                   "remindAt": t["remindAt"] + step if t.get("remindAt") else None, "checklist": [{**c, "done": False} for c in t["checklist"]], "note": None}
            d["tasks"].append(nxt); t["repeat"] = None
    put(db, owner, d); db.commit(); return t

@router.post("/me/planner/templates")
def add_template(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "template"); items = b.get("items")
    if not isinstance(items, list) or not 1 <= len(items) <= 50: raise HTTPException(400, "items: 1-50 strings")
    d = doc(db, u.id); tp = {"id": _id("tp"), "name": _str(b.get("name"), 60, True), "items": [_str(x, 120, True) for x in items]}
    d["templates"].append(tp); put(db, u.id, d); db.commit(); return tp

@router.get("/me/planner/templates")
def templates(u: M.User = Depends(current_user), db: Session = Depends(get_db)): need(db, "template"); return {"items": doc(db, u.id)["templates"]}

# ---------------- Timers (M038)
KINDS = {"focus": 25, "study": 50, "break": 5, "custom": None}
@router.post("/me/planner/timers")
def log_timer(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A finished (or stopped) timer session reported by the app: {kind, minutes, startedAt, sound?}."""
    kind = b.get("kind")
    if kind not in KINDS: raise HTTPException(400, "kind focus|study|break|custom")
    need(db, kind, "history"); mins = b.get("minutes")
    if not isinstance(mins, int) or not 1 <= mins <= 600: raise HTTPException(400, "minutes 1-600")
    if b.get("sound") is not None:
        need(db, "ambient")
        if b["sound"] not in ("rain", "cafe", "waves", "forest", "white"): raise HTTPException(400, "sound rain|cafe|waves|forest|white")
    d = doc(db, u.id); s = {"id": _id("tm"), "kind": kind, "minutes": mins, "startedAt": _ms(b.get("startedAt"), "startedAt") or now_ms(), "sound": b.get("sound")}
    d["timers"] = (d["timers"] + [s])[-500:]; put(db, u.id, d); db.commit(); return s

@router.get("/me/planner/timers")
def timer_history(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "history"); d = doc(db, u.id)
    return {"items": list(reversed(d["timers"]))[:100], "defaults": {k: v for k, v in KINDS.items() if on(db, k)}, "goal": d["goal"] if on(db, "goal") else None}

@router.put("/me/planner/goal")
def set_goal(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "goal"); g = b.get("dailyMin")
    if not isinstance(g, int) or not 0 <= g <= 720: raise HTTPException(400, "dailyMin 0-720")
    rem = b.get("reminderHour")
    if rem is not None:
        need(db, "focus_reminder")
        if not isinstance(rem, int) or not 0 <= rem <= 23: raise HTTPException(400, "reminderHour 0-23")
    d = doc(db, u.id); d["goal"] = {"dailyMin": g, "reminderHour": rem, "tzOffsetMin": int(b.get("tzOffsetMin", 330))}; put(db, u.id, d); db.commit(); return d["goal"]

@router.get("/me/planner/weekly")
def weekly(tzOffsetMin: int = Query(330, ge=-720, le=840), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "weekly"); d = doc(db, u.id); off = timedelta(minutes=tzOffsetMin)
    today = (datetime.now(timezone.utc) + off).date(); days = {(today - timedelta(days=i)).isoformat(): 0 for i in range(6, -1, -1)}
    for s in d["timers"]:
        if s["kind"] == "break": continue
        k = (datetime.fromtimestamp(s["startedAt"] / 1000, timezone.utc) + off).date().isoformat()
        if k in days: days[k] += s["minutes"]
    goal = d["goal"].get("dailyMin") or 0
    return {"days": days, "totalMin": sum(days.values()), "goalMin": goal, "daysMetGoal": sum(v >= goal > 0 for v in days.values())}

# ---------------- reminders (called from routes_schedule.schedule_loop)
def remind_due(db: Session) -> int:
    from .v2common import chat_notice
    t = now_ms(); n = 0
    for r in db.scalars(select(M.KV).where(M.KV.ns == "planner")).all():
        d = dict(r.value); changed = False
        if on(db, "reminder"):
            for tk in d.get("tasks", []):
                if tk.get("remindAt") and not tk.get("reminded") and not tk.get("done") and tk["remindAt"] <= t:
                    for who in [r.key] + tk.get("shared", []): chat_notice(db, who, "reminder", "Task reminder", tk["title"], "Planner", {"taskId": tk["id"]})
                    tk["reminded"] = t; changed = True; n += 1
        if on(db, "alert"):
            for e in d.get("events", []):
                if e.get("alertMin") is None: continue
                at = e["at"]
                if e.get("yearly"):  # next yearly occurrence
                    dt = datetime.fromtimestamp(at / 1000, timezone.utc); now = datetime.fromtimestamp(t / 1000, timezone.utc)
                    y = now.year if dt.replace(year=now.year) >= now - timedelta(days=1) else now.year + 1
                    try: at = int(dt.replace(year=y).timestamp() * 1000)
                    except ValueError: at = int(dt.replace(year=y, day=28).timestamp() * 1000)
                fire = at - e["alertMin"] * 60000
                if fire <= t < at + 3600000 and (e.get("alerted") or 0) < fire:
                    for who in [r.key] + e.get("guests", []): chat_notice(db, who, "reminder", e["title"], "Starts soon", "Planner", {"eventId": e["id"]})
                    e["alerted"] = t; changed = True; n += 1
        if changed: db.merge(M.KV(ns="planner", key=r.key, value=d))
    if n: db.commit()
    return n
