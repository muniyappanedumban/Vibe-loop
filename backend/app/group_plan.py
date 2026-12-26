"""Plan in one chat (ideas26 #4, features.chatPlan, OFF; needs RAJI). A group calls RAJI with one line, "@RAJI plan Ooty on Saturday, 4 people, 2000 each", and gets one open plan.
  POST /conv/{cid}/plan {text}       only that one line is read, never the chat (which may be sealed)
  GET  /conv/{cid}/plan · DELETE     the plan; whoever began it, or a group admin, ends it
  PUT  /conv/{cid}/plan {v, title?, when?, start?, to?, people?, costs?, tasks?}      anybody in the group; a change asks everybody again
  PUT  /conv/{cid}/plan/tasks/{tid} {mine, done}     take a task, or say it is done (asks nobody again)
  PUT  /conv/{cid}/plan/agree {v, yes, note?}
  PUT  /conv/{cid}/plan/free {start, end}     my own free hours on the day of the plan, in minutes; nothing = take them back (nightOut, OFF; asks nobody again)
Costs are what the people wrote themselves, shown as an estimate; RAJI makes no price up. Nothing is booked or paid here. `ready` is true only when every member said yes to this version;
only then the app offers the route on VibeMap and seats in Lift. KV chatplan {conv id}."""
import re
from datetime import date, timedelta
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import feature_center as FC, models as M, near_base as N
from .db import get_db
from .kvutil import kv_lock
from .ratelimit import write_limit
from .security import current_user

KEY, NS, NIGHT = "chatPlan", "chatplan", "nightOut"
router = APIRouter(tags=["group-plan"])
CALL = re.compile(r"^(?:@? ?raji\b[,:]? ?)?(?:please )?(?:plan|make a plan|திட்டம்|योजना) ?(?:a |an |for |to )*", re.I)
DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"); MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")


def flat(text: str) -> str:
    """Every run of spaces is one space: each pattern below reads only such text."""
    return " ".join(text.split())

def when_of(text: str, now: date) -> tuple[str | None, str]:
    """(day as YYYY-MM-DD, the words that said it)."""
    t = flat(text).lower()
    if m := re.search(r"\b(20\d\d)-(\d\d)-(\d\d)\b", t):
        try: return date(int(m[1]), int(m[2]), int(m[3])).isoformat(), m[0]
        except ValueError: return None, ""
    if m := re.search(r"\b(\d{1,2})(?:st|nd|rd|th)? (" + "|".join(MONTHS) + r")[a-z]*\b", t):
        try: d = date(now.year, MONTHS.index(m[2]) + 1, int(m[1]))
        except ValueError: return None, ""
        return (d if d >= now else date(now.year + 1, d.month, min(d.day, 28) if d.month == 2 else d.day)).isoformat(), m[0]
    if m := re.search(r"\b(day after tomorrow|tomorrow|today|tonight)\b", t): return (now + timedelta(days={"today": 0, "tonight": 0, "tomorrow": 1}.get(m[1], 2))).isoformat(), m[0]
    if m := re.search(r"\b(?:this |next |coming )?(" + "|".join(DAYS) + r")\b", t): return (now + timedelta(days=(DAYS.index(m[1]) - now.weekday()) % 7 or 7)).isoformat(), m[0]
    return None, ""

def read(text: str, now: date) -> dict:
    """Pure: the one line into a first plan. What is not said stays empty; nothing is guessed."""
    rest = CALL.sub("", flat(text), count=1); day, w = when_of(rest, now)
    if w: rest = flat(re.sub(r"\b(?:on |by )?" + re.escape(w), " ", rest, flags=re.I))
    people = each = None
    if m := re.search(r"\b(\d{1,3}) ?(?:people|persons?|friends|of us|members|பேர்|लोग)\b|\bfor (\d{1,3})\b", rest, re.I): people = int(m[1] or m[2]); rest = flat(rest.replace(m[0], " "))
    if m := re.search(r"(?:₹|rs\.? ?)?\b(\d[\d,]{1,7}) ?(?:₹|rs\.?|rupees)? ?(each|per head|per person|total)\b", rest, re.I):
        each = int(m[1].replace(",", "")); each = each // max(people or 1, 1) if m[2].lower() == "total" else each; rest = flat(rest.replace(m[0], " "))
    start = None
    if m := re.search(r"\bfrom ([^\d,.]{2,40}?)(?= to\b|[,.]|$)", rest, re.I): start = m[1].strip(); rest = flat(rest.replace(m[0], " ", 1))
    to = re.split(r"[,.;]", re.sub(r"^(?:to|for|trip to|a trip to) ", "", rest, flags=re.I))
    to = next((x.strip(" -,.") for x in to if re.search(r"\w{2,}", x)), "")[:60]
    return {"title": to[:1].upper() + to[1:], "to": to, "start": start, "when": day, "people": people, "each": each}


def _conv(db: Session, u: M.User, cid: str) -> M.Conv:
    N.need(db, u, KEY)
    from .rji_ai import on_for
    if not on_for(db, u): raise HTTPException(404, "Not available")
    c = db.get(M.Conv, cid)
    if not c or not c.group or u.id not in (c.members or []): raise HTTPException(404, "Conversation not found")
    return c

def _out(db: Session, c: M.Conv, u: M.User, p: dict) -> dict:
    if not p: return {"plan": None}
    yes = [i for i in c.members if (p["agree"].get(i) or {}).get("yes")]; costs = p.get("costs") or []; total = sum(x["amount"] for x in costs); n = p.get("people") or len(c.members)
    return {"plan": {**{k: p.get(k) for k in ("v", "title", "to", "start", "when", "people", "at")}, "by": N.person(db, p["by"]), "costs": costs, "total": total, "each": -(-total // n) if total else p.get("each"), "estimate": True,
                     "tasks": [{**t, "who": N.person(db, t["who"]) if t.get("who") in c.members else None} for t in p.get("tasks") or []],
                     "yes": [N.person(db, i) for i in yes], "waiting": [N.person(db, i) for i in c.members if i not in p["agree"]], "changes": [{"by": N.person(db, i), "note": a.get("note", "")} for i, a in p["agree"].items() if not a.get("yes") and i in c.members],
                     "mine": p["agree"].get(u.id), **({"free": [{"who": N.person(db, i), "start": h[0], "end": h[1], "me": i == u.id} for i, h in (p.get("free") or {}).items() if i in c.members]} if FC.may(db, u, NIGHT) else {}), "ready": len(yes) == len(c.members), "mayEnd": p["by"] == u.id or c.created_by == u.id}}


class PlanNew(BaseModel): text: str = Field(min_length=6, max_length=300)

@router.post("/conv/{cid}/plan")
def begin(cid: str, b: PlanNew, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    c = _conv(db, u, cid)
    if not CALL.match(flat(b.text)): raise HTTPException(422, "Begin with: @RAJI plan")
    x = read(b.text, date.fromisoformat(N.today()))
    if not x["to"]: raise HTTPException(422, "Say where or what: @RAJI plan Ooty on Saturday, 4 people")
    r = kv_lock(db, NS, c.id, {})
    if r.value: db.rollback(); raise HTTPException(409, "This group has an open plan. End it first")
    per = x["each"] or 0; n = x["people"] or len(c.members)
    r.value = {"v": 1, "by": u.id, "at": M.now_ms(), **{k: x[k] for k in ("title", "to", "when", "people", "each")}, "start": x["start"] or u.city or None,
               "costs": [{"what": "Budget", "amount": per * n}] if per else [], "tasks": [{"id": M.nid("pt"), "text": t, "who": None, "done": False} for t in ("Travel", "Food", "Place to stay or tickets")], "agree": {u.id: {"yes": True}}}
    db.commit(); _tell(c, u, r.value, f"{u.name} asked RAJI for a plan"); return _out(db, c, u, r.value)

def _tell(c: M.Conv, u: M.User, p: dict, body: str) -> None:
    for i in c.members:
        if i != u.id: N.tell(i, f"Plan: {p['title']}", body, "GroupPlan", {"convId": c.id})

@router.get("/conv/{cid}/plan")
def show(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): c = _conv(db, u, cid); return _out(db, c, u, N.get(db, NS, c.id))

class Cost(BaseModel): what: str = Field(min_length=1, max_length=40); amount: int = Field(ge=0, le=10_000_000)
class Task(BaseModel): id: str | None = Field(None, max_length=40); text: str = Field(min_length=1, max_length=80)
class PlanPut(BaseModel):
    v: int; title: str | None = Field(None, min_length=1, max_length=60); when: str | None = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$"); start: str | None = Field(None, max_length=60); to: str | None = Field(None, min_length=2, max_length=60)
    people: int | None = Field(None, ge=1, le=1000); costs: list[Cost] | None = Field(None, max_length=20); tasks: list[Task] | None = Field(None, max_length=30)

def _held(db: Session, c: M.Conv, v: int | None) -> M.KV:
    r = kv_lock(db, NS, c.id, {})
    if not r.value: db.rollback(); raise HTTPException(404, "There is no plan")
    if v is not None and r.value["v"] != v: db.rollback(); raise HTTPException(409, "Somebody changed the plan. Look at it again")
    return r

@router.put("/conv/{cid}/plan")
def change(cid: str, b: PlanPut, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    c = _conv(db, u, cid); r = _held(db, c, b.v); p = dict(r.value)
    for k in ("title", "when", "start", "to", "people"):
        if k in b.model_fields_set: p[k] = N.words(x) if isinstance(x := getattr(b, k), str) and x.strip() else x if not isinstance(x, str) else None
    if not p.get("title") or not p.get("to"): db.rollback(); raise HTTPException(422, "A plan needs a name and a place")
    if p.get("when") != r.value.get("when"): p.pop("free", None)      # the free hours were for the other day
    if b.costs is not None: p["costs"] = [{"what": x.what.strip(), "amount": x.amount} for x in b.costs]
    if b.tasks is not None: old = {t["id"]: t for t in p["tasks"]}; p["tasks"] = [{**(old.get(t.id) or {"id": M.nid("pt"), "who": None, "done": False}), "text": t.text.strip()} for t in b.tasks]
    p["v"] += 1; p["agree"] = {u.id: {"yes": True}}; r.value = p; db.commit(); _tell(c, u, p, f"{u.name} changed it. Is it still fine for you?"); return _out(db, c, u, p)

class TaskIn(BaseModel): mine: bool | None = None; done: bool | None = None

@router.put("/conv/{cid}/plan/tasks/{tid}")
def task(cid: str, tid: str, b: TaskIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    c = _conv(db, u, cid); r = _held(db, c, None); t = next((t for t in r.value["tasks"] if t["id"] == tid), None)
    if not t: db.rollback(); raise HTTPException(404, "Task not found")
    if t.get("who") not in (None, u.id) and t["who"] in c.members: db.rollback(); raise HTTPException(409, "Somebody else has this task")
    n = {**t, **({"who": u.id if b.mine else None} if b.mine is not None else {}), **({"done": b.done} if b.done is not None else {})}
    r.value = {**r.value, "tasks": [n if x["id"] == tid else x for x in r.value["tasks"]]}; db.commit(); return _out(db, c, u, r.value)

class AgreeIn(BaseModel): v: int; yes: bool; note: str = Field("", max_length=160)

@router.put("/conv/{cid}/plan/agree")
def agree(cid: str, b: AgreeIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    c = _conv(db, u, cid); r = _held(db, c, b.v); r.value = {**r.value, "agree": {**r.value["agree"], u.id: {"yes": b.yes, **({} if b.yes else {"note": b.note.strip()})}}}; db.commit(); out = _out(db, c, u, r.value)
    if out["plan"]["ready"]: _tell(c, u, r.value, "Everybody agreed")
    elif not b.yes: _tell(c, u, r.value, f"{u.name} wants a change")
    return out

class FreeIn(BaseModel): start: int | None = Field(None, ge=960, le=1530); end: int | None = Field(None, ge=990, le=1560)      # minutes of the day, from 4 pm to 2 am of the next one

@router.put("/conv/{cid}/plan/free")
def free(cid: str, b: FreeIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    N.need(db, u, NIGHT); c = _conv(db, u, cid)
    if (b.start is None) != (b.end is None) or b.start is not None and b.end - b.start < 30: raise HTTPException(422, "At least half an hour")
    r = _held(db, c, None); h = {k: x for k, x in (r.value.get("free") or {}).items() if k != u.id}
    r.value = {**r.value, "free": {**h, **({u.id: [b.start, b.end]} if b.start is not None else {})}}; db.commit(); return _out(db, c, u, r.value)

@router.delete("/conv/{cid}/plan")
def end(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = _conv(db, u, cid); r = _held(db, c, None)
    if u.id not in (r.value["by"], c.created_by): db.rollback(); raise HTTPException(403, "Whoever began the plan ends it")
    db.delete(r); db.commit(); return {"plan": None}


def forget(db: Session, uid: str) -> None:
    """A person leaves LoopVib: their own plans go; in others' plans their yes, their words and their tasks go."""
    from sqlalchemy import String, cast, select
    for r in db.scalars(select(M.KV).where(M.KV.ns == NS, cast(M.KV.value, String).contains(uid, autoescape=True)).with_for_update()):
        if r.value.get("by") == uid: db.delete(r); continue
        r.value = {**r.value, "free": {k: x for k, x in (r.value.get("free") or {}).items() if k != uid}, "agree": {k: x for k, x in r.value["agree"].items() if k != uid}, "tasks": [{**t, "who": None} if t.get("who") == uid else t for t in r.value["tasks"]]}
