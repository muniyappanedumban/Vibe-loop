"""A 12-week content plan for a business (owner, 27 Dec 2026, from the inbound guide: teach, prove, invite). features.contentPlan, OFF; Feature Center
adds per person and per state.
Three posts a week: weeks 1-4 teach (no selling), weeks 5-8 prove (customers, the work, before and after), weeks 9-12 invite (offers, festivals,
friends, the chat). The plan is made the first time from the business's own name, then it is the owner's: every title and text can change.
  GET  /me/content-plan                          the plan, and which week it is now
  PUT  /me/content-plan/{week}/{slot}            {title?, text?, state?: planned | drafted | posted | skipped}
  POST /me/content-plan/{week}/{slot}/draft      RAJI writes the words when RAJI is on (rji_models, with only the business's own public facts), else the
                                                 plain template; the answer says which. The owner edits it and posts it in Glow as always
  POST /me/content-plan/{week}/{slot}/remind {at}  a reminder to post it, as an ordinary RAJI task (rji_auto.plan_reminder), when rjiScheduling is on
  DELETE /me/content-plan                        start again from the first week
Nothing is posted by itself. KV ("contentPlan", <owner>) {start, weeks: [{n, phase, slots: [{id, format, title, text, state, by, at}]}], at}."""
import copy, logging
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .ratelimit import write_limit
from .security import current_user

log = logging.getLogger("vibeloop.content_plan")
router = APIRouter(tags=["content-plan"])
PART, NS, DAY, WEEKS, SLOTS = "contentPlan", "contentPlan", 86_400_000, 12, 3
BASE["features"].setdefault(PART, False); META.setdefault(PART, ("leads", "vibeloop-shop", "normal", []))
PHASE = {"teach": "Teach: no selling, show what you know", "prove": "Prove: customers, the work, before and after", "invite": "Invite: offers, friends and the chat"}
FORMATS = ("reel", "photo", "carousel")
IDEAS = {
    "teach": ["3 ways to choose a good one", "How we make or pick what we sell", "A mistake people make, and the fix", "How to care for it so it lasts",
              "What a fair price looks like", "Behind the counter at {name}", "The question customers ask most", "Words people mix up, explained",
              "A 30-second guide for beginners", "What is new this season", "How to tell good quality", "Our own favourite, and why"],
    "prove": ["A customer's story, shared with their yes", "Before and after", "A day of orders at {name}", "How we pack an order",
              "What customers said this month", "Meet the people of {name}", "The most loved item", "A delivery that made us smile",
              "Questions from the chat, answered", "From our workroom", "Why people come back", "Our week in honest numbers"],
    "invite": ["This week's offer, with its code", "A pick for the festival", "Bring a friend: you both get points", "Comment a word and get the list in Hush",
               "New arrivals: order in our chat", "Last pieces of a favourite", "Book a time with us", "Our hours and how to reach us",
               "A small thank-you with orders this week", "Thank you to our customers", "What to order for the weekend", "What's coming next month"]}
STATE = Literal["planned", "drafted", "posted", "skipped"]


def _may(db: Session, u: M.User, key: str) -> bool:
    from .feature_center import may
    return may(db, u, key)

def _name(db: Session, u: M.User) -> str:
    from .shop_hush import store_of
    s = store_of(db, u.id)
    return (s.name if s else None) or u.name or u.handle or "our shop"

def _monday(at: int) -> int:
    from datetime import datetime, timedelta, timezone
    ist = timezone(timedelta(hours=5, minutes=30)); d = datetime.fromtimestamp(at / 1000, ist); d = (d - timedelta(days=d.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    return int(d.timestamp() * 1000)

def fresh_plan(name: str, now: int) -> dict:
    weeks = []
    for n in range(1, WEEKS + 1):
        phase = "teach" if n <= 4 else "prove" if n <= 8 else "invite"; base = ((n - 1) % 4) * SLOTS
        weeks.append({"n": n, "phase": phase, "slots": [{"id": f"w{n}s{k + 1}", "format": FORMATS[k], "title": IDEAS[phase][base + k].format(name=name), "text": "", "state": "planned", "by": None, "at": now} for k in range(SLOTS)]})
    return {"start": _monday(now), "weeks": weeks, "at": now}

def _row(db: Session, u: M.User):
    row = kv_lock(db, NS, u.id, {})
    if not (row.value or {}).get("weeks"): row.value = fresh_plan(_name(db, u), M.now_ms())
    return row

def _slot(plan: dict, week: int, slot: int) -> dict:
    if not 1 <= week <= WEEKS or not 1 <= slot <= SLOTS: raise HTTPException(404, "No such post in the plan")
    return plan["weeks"][week - 1]["slots"][slot - 1]

def _out(plan: dict) -> dict:
    now_week = max(1, min(WEEKS, (M.now_ms() - plan["start"]) // (7 * DAY) + 1)); counts = {k: 0 for k in ("planned", "drafted", "posted", "skipped")}
    for w in plan["weeks"]:
        for x in w["slots"]: counts[x["state"]] = counts.get(x["state"], 0) + 1
    return {**plan, "week": int(now_week), "phases": PHASE, "counts": counts}

def _need(db: Session, u: M.User) -> None:
    if not _may(db, u, PART): raise HTTPException(404, "Not available")


@router.get("/me/content-plan")
def plan(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); row = _row(db, u); out = _out(dict(row.value)); db.commit(); return out

class SlotIn(BaseModel): title: str | None = Field(None, min_length=1, max_length=120); text: str | None = Field(None, max_length=2200); state: STATE | None = None

@router.put("/me/content-plan/{week}/{slot}")
def change(week: int, slot: int, b: SlotIn, u: M.User = Depends(write_limit("pref")), db: Session = Depends(get_db)):
    _need(db, u); row = _row(db, u); p = copy.deepcopy(row.value); x = _slot(p, week, slot)      # a copy: a JSON value changed in place is not saved
    for k in ("title", "text", "state"):
        if (v := getattr(b, k)) is not None: x[k] = v.strip() if isinstance(v, str) and k != "state" else v
    x["at"] = M.now_ms(); row.value = p; db.commit(); return _out(p)

def draft_text(db: Session, u: M.User, name: str, phase: str, fmt: str, title: str) -> tuple[str, str]:
    """(text, "model" | "template"). Only the business's own public facts go to the model; prices, times and promises are never invented."""
    plain = {"teach": f"{title}. Here is what we have learnt at {name}. Save this for later, and ask us anything in the comments.",
             "prove": f"{title}. Real work from {name}, shared with care. Tell us what you would like to see next.",
             "invite": f"{title}. Message {name} in Hush to order or ask. We reply in minutes."}[phase]
    if not _may(db, u, "rji"): return plain, "template"
    try:
        from . import rji_models
        from .rji_auto import business_facts
        from .rji_plans import tier_of
        steer = {"from": "system", "text": f"Write a short {fmt} caption for {name}'s post titled “{title}”. Goal: {PHASE[phase]}. Friendly, simple words, at most 3 short lines "
                 f"and 2 hashtags. Use only these facts, never invent prices, times, offers or promises: {business_facts(db, u) or 'none'}."}
        ans = rji_models.generate(db, u, tier_of(db, u), [steer, {"from": "user", "text": "Write the caption."}], "server")
        if ans and ans.get("text", "").strip(): return ans["text"].strip()[:2200], "model"
    except Exception: log.exception("content plan draft model failed")
    return plain, "template"

@router.post("/me/content-plan/{week}/{slot}/draft")
def draft(week: int, slot: int, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    _need(db, u); row = _row(db, u); p = copy.deepcopy(row.value); w = p["weeks"][max(0, min(WEEKS - 1, week - 1))]; x = _slot(p, week, slot)
    text, by = draft_text(db, u, _name(db, u), w["phase"], x["format"], x["title"])
    x.update({"text": text, "by": by, "state": "drafted" if x["state"] == "planned" else x["state"], "at": M.now_ms()}); row.value = p; db.commit()
    return {"text": text, "by": by, "plan": _out(p)}

class RemindIn(BaseModel): at: int

@router.post("/me/content-plan/{week}/{slot}/remind")
def remind(week: int, slot: int, b: RemindIn, u: M.User = Depends(write_limit("pref")), db: Session = Depends(get_db)):
    _need(db, u)
    if not _may(db, u, "rjiScheduling"): raise HTTPException(404, "Reminders need RAJI scheduling")
    if not M.now_ms() < b.at <= M.now_ms() + 120 * DAY: raise HTTPException(422, "Choose a time in the next 120 days")
    row = _row(db, u); x = _slot(copy.deepcopy(row.value), week, slot)
    from .rji_auto import plan_reminder
    t = plan_reminder(db, u, {"id": f"cp-{u.id}-{x['id']}"[:80], "text": f"Post today: {x['title']}", "dueAt": b.at})
    db.commit(); return {"planned": bool(t), "at": b.at}

@router.delete("/me/content-plan")
def again(u: M.User = Depends(write_limit("pref")), db: Session = Depends(get_db)):
    _need(db, u); row = kv_lock(db, NS, u.id, {}); row.value = fresh_plan(_name(db, u), M.now_ms()); out = _out(dict(row.value)); db.commit(); return out
