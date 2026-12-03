"""CAT10K M035 Calendar, M036 Tasks, M038 Timers — a personal planner (catalogue entries 03401-03500, 03501-03600, 03701-03800).
Stored per user in kv ns "planner" (no migration). Shared tasks / group events are mirrored into kv ns "planner_in" for invitees.
Reminders and event alerts become Notices (and so pushes, honouring focus modes) from the scheduled-post loop via remind_due().
Every endpoint checks its catalogue entry (area, pattern 1) for Hush or Glow."""
import uuid, time
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException, Body, Query, Request
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M, catalog10k as CAT
from .security import current_user
from . import shared_items as SI
from .leaving import gone_for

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
    r = db.get(M.KV, ("planner", uid)); return full(dict(r.value) if r else {})
def full(d: dict) -> dict:
    for k in ("events", "tasks", "timers", "templates"): d.setdefault(k, [])
    d.setdefault("goal", {"dailyMin": 0}); return d
def held(db, uid, new=True) -> SI.Held: h = SI.Held(db, "planner", uid, new); full(h.d); return h
def opened(db, u, owner, kind, iid, *new) -> SI.Held:
    k = "guests" if kind == "event" else "shared"
    h = SI.opened(db, u, "planner", owner, lambda d: [g for x in d.get(kind + "s") or [] if isinstance(x, dict) and x.get("id") == iid for g in x.get(k) or []], *new); full(h.d); return h
IN = "planner_in"
def got(db, u, kind):
    """What others shared with me and I accepted: (owner, item), only while both are there, unblocked and I'm still in it."""
    for x in SI.refs(db, IN, u.id):
        if x.get("kind") != kind or SI.waiting(x) or not SI.between(db, x["owner"], u.id): continue
        e = next((e for e in doc(db, x["owner"])[kind + "s"] if e["id"] == x["id"]), None)
        if e and u.id in (e.get("guests" if kind == "event" else "shared") or []): yield x["owner"], e
def for_guest(e, u, owner):
    """Without the others who are in it and what they answered."""
    o = {k: v for k, v in e.items() if k not in ("guests", "shared", "rsvp")}
    return {**o, "owner": owner, **({"guests": [u.id], "rsvp": {k: v for k, v in (e.get("rsvp") or {}).items() if k == u.id}} if "guests" in e else {"shared": [u.id]})}
def _id(p): return f"{p}_{uuid.uuid4().hex[:10]}"
def _str(v, n, req=False):
    if v is None and not req: return None
    if not isinstance(v, str) or not v.strip() or len(v) > n: raise HTTPException(400, f"Text can be up to {n} chars")
    return v.strip()
def _ms(v, name):
    if v is None: return None
    if not isinstance(v, int) or v < 0: raise HTTPException(400, f"{name} must be epoch ms")
    return v
# ---------------- Calendar (M035)
@router.get("/me/planner/events")
def events(frm: int | None = None, to: int | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "event")
    d = doc(db, u.id); mine = d["events"]
    allv = mine + [{**for_guest(e, u, o), "myRsvp": (e.get("rsvp") or {}).get(u.id)} for o, e in got(db, u, "event")]
    if frm is not None or to is not None:
        if not on(db, "view"): raise HTTPException(403, "Calendar view is turned off")
        allv = [e for e in allv if (frm is None or e["at"] >= frm) and (to is None or e["at"] <= to)]
    t = now_ms()
    return {"items": sorted([{**e, "countdownMs": max(0, e["at"] - t) if e.get("countdown") and on(db, "countdown") else None} for e in allv], key=lambda e: e["at"])}

@router.post("/me/planner/events")
def add_event(b: dict = Body(...), req: Request = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "event"); kind = b.get("kind", "event")
    if kind not in ("event", "birthday", "anniversary"): raise HTTPException(400, "kind: event|birthday|anniversary")
    if kind != "event": need(db, kind)
    e = {"id": _id("ev"), "kind": kind, "title": _str(b.get("title"), 120, True), "at": _ms(b.get("at"), "at"), "yearly": kind != "event",
         "countdown": bool(b.get("countdown")), "alertMin": None, "location": None, "guests": [], "rsvp": {}, "alerted": None}
    if e["at"] is None: raise HTTPException(400, "Choose a date and time")
    if e["countdown"]: need(db, "countdown")
    if b.get("location") is not None: need(db, "location"); e["location"] = _str(b["location"], 200)
    if b.get("alertMin") is not None:
        need(db, "alert")
        if not isinstance(b["alertMin"], int) or not 0 <= b["alertMin"] <= 10080: raise HTTPException(400, "An alert can be at most 7 days before")
        e["alertMin"] = b["alertMin"]
    if b.get("guests"):
        need(db, "group_event"); e["guests"] = SI.names(b["guests"], u.id); SI.limit(u, req)
    SI.writer(db, u, *e["guests"]); h = held(db, u.id)
    if len(h.d["events"]) >= 2000: raise HTTPException(400, "Event limit reached")
    SI.change(db, u, IN, [], e["guests"], {"kind": "event", "id": e["id"]}); h.d["events"].append(e); h.save(); db.commit(); return e

@router.post("/me/planner/events/{owner}/{eid}/rsvp")
def rsvp(owner: str, eid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "rsvp"); ans = b.get("answer")
    if ans not in ("yes", "no", "maybe"): raise HTTPException(400, "answer yes|no|maybe")
    SI.writer(db, u, owner); h = held(db, owner, new=False); e = next((e for e in h.d["events"] if e["id"] == eid), None)
    if not e or u.id not in e["guests"] or owner == u.id or not SI.between(db, owner, u.id): raise HTTPException(404, "Event not found")
    if ans != "no" or SI.accepted(db, IN, u.id, owner, eid): SI.answer(db, IN, u.id, owner, eid, True)      # yes and maybe take it into the list
    else: SI.answer(db, IN, u.id, owner, eid, False)
    e["rsvp"] = {**e["rsvp"], u.id: ans}; h.save(); db.commit(); return {"rsvp": {u.id: ans}}

# ---- invitations: nothing stands in somebody's list before they said yes
@router.get("/me/planner/invites")
def invites(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    out = []
    for x in SI.refs(db, IN, u.id):
        kind = x.get("kind")
        if kind not in ("event", "task") or not on(db, "group_event" if kind == "event" else "shared") or not SI.waiting(x) or not SI.between(db, x["owner"], u.id): continue
        e = next((e for e in doc(db, x["owner"])[kind + "s"] if e["id"] == x["id"]), None); o = db.get(M.User, x["owner"])
        if gone_for(u, o): continue
        if e and u.id in (e.get("guests" if kind == "event" else "shared") or []): out.append({"kind": kind, "id": e["id"], "title": e["title"], "at": e.get("at") if kind == "event" else e.get("due"), "owner": o.id, "ownerName": o.name, "ownerHandle": o.handle})
    return {"items": out}

@router.post("/me/planner/invites/{owner}/{iid}")
def answer_invite(owner: str, iid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """{accept: true|false}. No also takes something out that was accepted; it works whatever happened between the two."""
    if not isinstance(b.get("accept"), bool): raise HTTPException(400, "accept: true|false")
    SI.writer(db, u, owner)
    if b["accept"] and not SI.between(db, owner, u.id): raise HTTPException(404, "This invitation isn't there any more")
    h = held(db, owner, new=False); found = False
    for items, k in ((h.d["events"], "guests"), (h.d["tasks"], "shared")):
        for e in items:
            if e["id"] == iid and u.id in (e.get(k) or []):
                if b["accept"]: need(db, "group_event" if k == "guests" else "shared")      # a no works also when the area is off
                found = True
                if not b["accept"]: e[k] = [x for x in e[k] if x != u.id]; e["rsvp"] = {x: v for x, v in (e.get("rsvp") or {}).items() if x != u.id}; h.save()
    had = SI.answer(db, IN, u.id, owner, iid, b["accept"] and found)      # an entry without its item is taken out in any case
    if found or had: db.commit()
    else: db.rollback()
    if (b["accept"] and not (found and had)) or not (found or had): raise HTTPException(404, "This invitation isn't there any more")
    return {"ok": True}

@router.delete("/me/planner/events/{eid}")
def del_event(eid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "event"); h = opened(db, u, u.id, "event", eid); e = next((e for e in h.d["events"] if e["id"] == eid), None)
    if not e: raise HTTPException(404, "Event not found")
    SI.change(db, u, IN, e["guests"], [], {"kind": "event", "id": eid})
    h.d["events"] = [x for x in h.d["events"] if x["id"] != eid]; h.save(); db.commit(); return {"ok": True}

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
    items += [for_guest(t, u, o) for o, t in got(db, u, "task")]
    if archived: need(db, "archive")
    items = [t for t in items if bool(t.get("archived")) == archived]
    if q:
        need(db, "search"); ql = q.lower()[:80]
        items = [t for t in items if ql in t["title"].lower() or ql in (t.get("note") or "").lower() or any(ql in c["text"].lower() for c in t.get("checklist", []))]
    pr = {"high": 0, "normal": 1, "low": 2}
    return {"items": sorted(items, key=lambda t: (t.get("done", False), pr.get(t.get("priority"), 1), t.get("due") or 9e15))}

@router.post("/me/planner/tasks")
def add_task(b: dict = Body(...), req: Request = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "task"); new = SI.names(b["shared"], u.id) if "shared" in b else []
    if new: SI.limit(u, req)
    SI.writer(db, u, *new); h = held(db, u.id); d = h.d
    if len(d["tasks"]) >= 5000: raise HTTPException(400, "Task limit reached")
    t = {"id": _id("tk"), "title": _str(b.get("title"), 200, True), "done": False, "archived": False, "due": None, "priority": "normal",
         "repeat": None, "checklist": [], "remindAt": None, "reminded": None, "note": None, "shared": [], "at": now_ms()}
    if b.get("templateId"):
        need(db, "template"); tp = next((x for x in d["templates"] if x["id"] == b["templateId"]), None)
        if not tp: raise HTTPException(404, "Template not found")
        t["checklist"] = [{"text": c, "done": False} for c in tp["items"]]
    _apply_task(db, u, t, b); d["tasks"].append(t); h.save(); db.commit(); return t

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
        if not isinstance(b["checklist"], list) or len(b["checklist"]) > 50: raise HTTPException(400, "A checklist can have up to 50 items")
        t["checklist"] = [{"text": _str(c.get("text") if isinstance(c, dict) else c, 120, True), "done": bool(c.get("done")) if isinstance(c, dict) else False} for c in b["checklist"]]
    if "remindAt" in b: need(db, "reminder"); t["remindAt"] = _ms(b["remindAt"], "remindAt"); t["reminded"] = None
    if "note" in b: need(db, "completion"); t["note"] = _str(b["note"], 500)
    if "shared" in b:
        need(db, "shared"); t["shared"] = SI.change(db, u, IN, t["shared"], SI.names(b["shared"], u.id), {"kind": "task", "id": t["id"]})
    if "title" in b: t["title"] = _str(b["title"], 200, True)
    if "archived" in b: need(db, "archive"); t["archived"] = bool(b["archived"])

@router.patch("/me/planner/tasks/{owner}/{tid}")
def patch_task(owner: str, tid: str, b: dict = Body(...), req: Request = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "task"); new = SI.names(b["shared"], u.id) if "shared" in b else []
    if new: SI.limit(u, req)
    h = opened(db, u, owner, "task", tid, *new); d = h.d; t = next((t for t in d["tasks"] if t["id"] == tid), None)
    if not t or (owner != u.id and (u.id not in t["shared"] or not SI.between(db, owner, u.id) or not SI.accepted(db, IN, u.id, owner, tid))): raise HTTPException(404, "Task not found")
    if owner != u.id and set(b) - {"done", "checklist", "note"}: raise HTTPException(403, "Only the owner can change that")
    if "shared" in b or ("done" in b and t.get("repeat")): SI.inboxes(db, IN, t["shared"], new)
    _apply_task(db, u, t, b)
    if "done" in b:
        t["done"] = bool(b["done"]); t["doneAt"] = now_ms() if t["done"] else None
        if t["done"] and t.get("repeat") and t.get("due"):  # recurring: roll the next occurrence
            step = {"daily": 1, "weekly": 7, "monthly": 30}[t["repeat"]] * 86400000
            nxt = {**t, "id": _id("tk"), "done": False, "doneAt": None, "due": t["due"] + step, "reminded": None,
                   "remindAt": t["remindAt"] + step if t.get("remindAt") else None, "checklist": [{**c, "done": False} for c in t["checklist"]], "note": None}
            d["tasks"].append(nxt); t["repeat"] = None
            for g in sorted(x for x in t["shared"] if isinstance(x, str)):      # who had accepted this one has the next one in its place; who hadn't is asked by the one that waits
                i = SI.Held(db, IN, g, new=False); items = [x for x in i.d.get("items") or [] if isinstance(x, dict)]
                old = next((x for x in items if x.get("owner") == owner and x.get("id") == tid), None)
                if old and not SI.waiting(old): i.d["items"] = [*(x for x in items if x is not old), {"kind": "task", "owner": owner, "id": nxt["id"], "ok": True}]; i.save()
                else: nxt["shared"] = [x for x in nxt["shared"] if x != g]
    h.save(); db.commit(); return t if owner == u.id else for_guest(t, u, owner)

@router.delete("/me/planner/tasks/{tid}")
def del_task(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "task"); h = opened(db, u, u.id, "task", tid); t = next((t for t in h.d["tasks"] if t["id"] == tid), None)
    if not t: raise HTTPException(404, "Task not found")
    SI.change(db, u, IN, t["shared"], [], {"kind": "task", "id": tid})
    h.d["tasks"] = [x for x in h.d["tasks"] if x["id"] != tid]; h.save(); db.commit(); return {"ok": True}

@router.post("/me/planner/templates")
def add_template(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "template"); items = b.get("items")
    if not isinstance(items, list) or not 1 <= len(items) <= 50: raise HTTPException(400, "Add 1 to 50 items")
    SI.writer(db, u); h = held(db, u.id); d = h.d
    if len(d["templates"]) >= 200: raise HTTPException(400, "Template limit reached")
    tp = {"id": _id("tp"), "name": _str(b.get("name"), 60, True), "items": [_str(x, 120, True) for x in items]}
    d["templates"].append(tp); h.save(); db.commit(); return tp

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
    if not isinstance(mins, int) or not 1 <= mins <= 600: raise HTTPException(400, "Choose 1 to 600 minutes")
    if b.get("sound") is not None:
        need(db, "ambient")
        if b["sound"] not in ("rain", "cafe", "waves", "forest", "white"): raise HTTPException(400, "sound rain|cafe|waves|forest|white")
    SI.writer(db, u); h = held(db, u.id); d = h.d; s = {"id": _id("tm"), "kind": kind, "minutes": mins, "startedAt": _ms(b.get("startedAt"), "startedAt") or now_ms(), "sound": b.get("sound")}
    d["timers"] = (d["timers"] + [s])[-500:]; h.save(); db.commit(); return s

@router.get("/me/planner/timers")
def timer_history(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "history"); d = doc(db, u.id)
    return {"items": list(reversed(d["timers"]))[:100], "defaults": {k: v for k, v in KINDS.items() if on(db, k)}, "goal": d["goal"] if on(db, "goal") else None}

@router.put("/me/planner/goal")
def set_goal(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, "goal"); g = b.get("dailyMin")
    if not isinstance(g, int) or not 0 <= g <= 720: raise HTTPException(400, "Choose 0 to 720 minutes a day")
    rem = b.get("reminderHour")
    if rem is not None:
        need(db, "focus_reminder")
        if not isinstance(rem, int) or not 0 <= rem <= 23: raise HTTPException(400, "Choose an hour from 0 to 23")
    SI.writer(db, u); h = held(db, u.id); d = h.d; d["goal"] = {"dailyMin": g, "reminderHour": rem, "tzOffsetMin": int(b.get("tzOffsetMin", 330))}; h.save(); db.commit(); return d["goal"]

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
def _due(db, d: dict, t: int, sw: tuple | None = None) -> list[tuple[dict, str, list, str, str, dict]]:
    """(item, mark, with whom, title, body, params) of what is due now."""
    out = []; reminder, alert = sw or (on(db, "reminder"), on(db, "alert"))
    if reminder:
        for tk in d.get("tasks") or []:
            if tk.get("remindAt") and not tk.get("reminded") and not tk.get("done") and tk["remindAt"] <= t: out.append((tk, "reminded", tk.get("shared") or [], "Task reminder", tk["title"], {"taskId": tk["id"]}))
    if alert:
        for e in d.get("events") or []:
            if e.get("alertMin") is None: continue
            at = e["at"]
            if e.get("yearly"):  # next yearly occurrence
                dt = datetime.fromtimestamp(at / 1000, timezone.utc); now = datetime.fromtimestamp(t / 1000, timezone.utc)
                def in_year(y):
                    try: return dt.replace(year=y)
                    except ValueError: return dt.replace(year=y, day=28)      # 29 February
                at = int(in_year(now.year if in_year(now.year) >= now - timedelta(days=1) else now.year + 1).timestamp() * 1000)
            fire = at - e["alertMin"] * 60000
            if fire <= t < at + 3600000 and (e.get("alerted") or 0) < fire: out.append((e, "alerted", e.get("guests") or [], e["title"], "Starts soon", {"eventId": e["id"]}))
    return out

def remind_due(db: Session) -> int:
    """Each person in a transaction of their own: one that can't be read stops nobody else. Guests only if they accepted, are there and aren't blocked."""
    import logging
    from .v2common import chat_notice
    n = 0; sw = (on(db, "reminder"), on(db, "alert"))      # asked once a run
    for uid in SI.with_due(db, "planner", lambda v: _due(db, v, now_ms(), sw)):
        try:
            t = now_ms(); r = db.get(M.KV, ("planner", uid), populate_existing=True); due = _due(db, r.value, t, sw) if r else []
            if not due: continue
            ok = {uid, *(g for x in due for g in x[2])}; SI.people(db, *ok); owner = db.get(M.User, uid); h = SI.Held(db, "planner", uid)
            if not SI.here(owner): db.rollback(); continue
            for item, mark, guests, title, body, params in _due(db, h.d, t, sw):
                for who in [uid, *(g for g in guests if g in ok and SI.accepted(db, IN, g, uid, item["id"]) and SI.between(db, uid, g) and SI.here(db.get(M.User, g)))]: chat_notice(db, who, "reminder", title, body, "Planner", params)
                item[mark] = t; n += 1
            h.save(); db.commit()
        except Exception: db.rollback(); logging.getLogger("vibeloop.planner").exception("a planner's reminders failed")
    db.commit(); return n
