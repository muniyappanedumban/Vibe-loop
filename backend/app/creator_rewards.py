"""Level rewards, milestones and season campaigns for creators (REST_23 section V, 16 Dec). Three switches, OFF: creatorLevels, creatorMilestones, creatorSeasons.

No second engine, wallet, points or badge list: an amount goes to income.count (its budget, dates, limits, checks and second person), a recognition is a row of the existing badges table.
Only income.activity counts, i.e. views and minutes that passed the checks; never raw views and never followers, which can be bought.
Nothing is filled in: no level, goal or amount exists until staff write one. Nothing here pays anybody.

Levels       the level of a person is the highest one that their last finished month (India) reached. One level for one month, also when staff change the list later. income.LEVEL_OF reads it.
Milestones   once for each person, over all the time they take part.
Seasons      a name, two days, a goal, and who may take part (states, levels). The person joins with one button. Counted until SETTLE days after the end, because checks take time.
A person takes part only after their own yes (PUT /me/creator-rewards); a no stops it at once and keeps what they already have.

GET|PUT /me/creator-rewards · POST /me/creator-rewards/seasons/{id}/join|leave · GET|PUT /admin/creator-rewards · POST /admin/creator-rewards/stop {id}
A new or changed item with an amount waits for a second person, always. Stopping one needs one person.
KV "creator_rewards"/"plan"; KV "creator_rewards_me"/<uid> {on, level, months{month: level}, seasons[], got[]}: erased with the person, in their download."""
import logging, threading
from datetime import date, datetime, timedelta, timezone
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import income, makerchecker as MC, models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock, kv_put
from .perms import perm
from .security import audit, current_user

log = logging.getLogger("vibeloop.creator_rewards")
router = APIRouter(tags=["creator-rewards"])
for _k in ("creatorLevels", "creatorMilestones", "creatorSeasons"):
    BASE["features"].setdefault(_k, False); META[_k] = ("money", "vibeloop3", "high", ["earn"])
income.SOURCES["level"] = ("Level rewards", "creatorLevels"); income.SOURCES["milestone"] = ("Milestone rewards", "creatorMilestones"); income.SOURCES["campaign"] = ("Season campaigns", "creatorSeasons")
NS, ME, SETTLE, KEEP, RETRY, IST = "creator_rewards", "creator_rewards_me", 3, 200, 30, timezone(timedelta(hours=5, minutes=30))
EMPTY = {"levels": [], "milestones": [], "seasons": []}
START = "2026-12-01"      # nothing was counted before the engine existed


def _flags(db: Session, u: M.User) -> dict:
    from .adult import is_known_adult
    from .realtime import feature
    ok = is_known_adult(u) and not u.suspended
    return {"levels": ok and feature(db, u, "creatorLevels") is True, "milestones": ok and feature(db, u, "creatorMilestones") is True, "seasons": ok and feature(db, u, "creatorSeasons") is True}

def plan(db: Session) -> dict:
    r = db.get(M.KV, (NS, "plan")); return {**EMPTY, **((r.value if r else None) or {})}

def _today() -> date: return datetime.now(IST).date()
def _month_before(d: date) -> tuple[str, str, str]:
    end = d.replace(day=1) - timedelta(days=1); return end.strftime("%Y-%m"), end.replace(day=1).isoformat(), end.isoformat()
def _ms(day: str) -> int: return int(datetime.fromisoformat(day + "T23:59:59").replace(tzinfo=IST).timestamp() * 1000)

def level_of(db: Session, u: M.User) -> str:
    """income.LEVEL_OF: the id of the person's level now, "" without one."""
    if not _flags(db, u)["levels"]: return ""
    r = db.get(M.KV, (ME, u.id)); v = (r.value if r else None) or {}
    return v.get("level") or "" if v.get("on") is True else ""
income.LEVEL_OF = level_of

def _reached(items: list[dict], a: dict) -> dict | None:
    """The highest level whose every number is reached. The list is in the admin's order, lowest first."""
    return next((x for x in reversed(items) if a["views"] >= x["views"] and a["watch"] >= x["watch"]), None)

def _may(db: Session, u: M.User, s: dict, level: str) -> bool:
    from .gst import state_of_user
    return (not s["states"] or state_of_user(u, "") in s["states"]) and (not s["levels"] or level in s["levels"])


# ---------------------------------------------------------------- counting (the daily job)
def _amount(db: Session, u: M.User, kind: str, x: dict, event: str, at: int) -> dict:
    """A refusal keeps no row in the engine ("no"), so the same event may be asked again; it can still count only once."""
    r = income.count(db, kind, [{"event": event, "creator": u.id, "kind": "reward", "ref": x["id"], "at": at, "paise": x["paise"], "campaign": x["budget"]}])[0]
    return {"paise": 0, "why": r.get("why") or "Not counted"} if r["state"] in ("no", "out") else {"paise": x["paise"], "why": ""}

def _again(db: Session, u: M.User, v: dict, p: dict, on: dict) -> None:
    """An amount refused in the last RETRY days (budget used up, not approved yet) is asked again, only while staff still offer it."""
    now = {(k, x["id"]): x for k, part in (("level", "levels"), ("milestone", "milestones"), ("campaign", "seasons")) if on[part] for x in p[part] if x["paise"] and not x.get("stopped")}
    v["got"] = [{**g, **_amount(db, u, g["kind"], x, g["event"], g["for"])} if g["why"] and g["at"] > M.now_ms() - RETRY * 86_400_000 and (x := now.get((g["kind"], g["id"]))) else g for g in v["got"]]

def _give(db: Session, u: M.User, v: dict, kind: str, x: dict, event: str, at: int) -> None:
    """Once for each event. An amount is only counted as an estimate by the engine, which may refuse it; the reason is kept for the person."""
    if any(g["event"] == event for g in v["got"]): return
    got = {"event": event, "kind": kind, "id": x["id"], "name": x["name"], "at": M.now_ms(), "paise": 0, "why": "", "for": at}
    if x["paise"]: got |= _amount(db, u, kind, x, event, at)
    from .competitions import _grant
    _grant(db, u.id, f"creator_{kind}", event.split(":", 2)[2][:60] if kind != "campaign" else x["id"], "reward", "server")
    v["got"] = [got, *v["got"]][:KEEP]
    db.add(M.Notice(user_id=u.id, kind="social", title=f"You reached {x['name']}"[:200], body="Open Creator rewards to see it.", route="CreatorRewards", params={}))

def count_for(db: Session, u: M.User, today: date | None = None) -> dict:
    """Everything this person reached and does not have yet. Locked, so two jobs at once give nothing twice; commits nothing."""
    today = today or _today(); row = kv_lock(db, ME, u.id, {"on": False}); v = {"months": {}, "seasons": [], "got": [], **(row.value or {})}; on = _flags(db, u)
    if v.get("on") is not True or not any(on.values()): return v
    p = plan(db); month, a, b = _month_before(today); _again(db, u, v, p, on)
    if on["levels"] and p["levels"] and month not in v["months"] and month >= v["since"][:7]:
        x = _reached(p["levels"], income.activity(db, u.id, max(a, v["since"]), b)); v["months"] = dict(sorted({**v["months"], month: x["id"] if x else ""}.items())[-24:]); v["level"] = x["id"] if x else ""
        if x: _give(db, u, v, "level", x, f"level:{u.id}:{x['id']}:{month}", _ms(b))
    if on["milestones"] and (left := [x for x in p["milestones"] if not any(g["kind"] == "milestone" and g["id"] == x["id"] for g in v["got"])]):
        all_ = income.activity(db, u.id, v["since"], today.isoformat())
        for x in left:
            if all_[x["what"]] >= x["goal"]: _give(db, u, v, "milestone", x, f"milestone:{u.id}:{x['id']}", M.now_ms())
    if on["seasons"]:
        for s in p["seasons"]:
            if s["id"] not in v["seasons"] or s.get("stopped") or s["from"] > today.isoformat() or (today - date.fromisoformat(s["to"])).days > SETTLE or not _may(db, u, s, v.get("level") or ""): continue
            n = income.activity(db, u.id, max(s["from"], v["since"]), min(s["to"], today.isoformat()))
            if n[s["what"]] >= s["goal"]: _give(db, u, v, "campaign", s, f"campaign:{s['id']}:{u.id}:goal", min(M.now_ms(), _ms(s["to"])))
    row.value = v; return v

def run(db: Session, today: date | None = None) -> int:
    """Everybody who said yes, one by one: one person that fails stops nobody else."""
    if not any(plan(db).values()): return 0
    last, n = "", 0
    while ids := list(db.scalars(select(M.KV.key).where(M.KV.ns == ME, M.KV.key > last).order_by(M.KV.key).limit(500))):
        last = ids[-1]
        for i in ids:
            try:
                u = db.get(M.User, i)
                if u: count_for(db, u, today); db.commit(); n += 1
            except Exception: db.rollback(); log.exception("rewards of one creator")
    return n

def loop(stop: threading.Event, every_sec: int = 6 * 3600):
    from .db import SessionLocal
    while not stop.wait(every_sec):
        try:
            with SessionLocal() as db: run(db)
        except Exception: log.exception("creator rewards")


# ---------------------------------------------------------------- the person
def _need(db: Session, u: M.User) -> dict:
    on = _flags(db, u)
    if not any(on.values()): raise HTTPException(404, "Not available")
    return on

def _view(db: Session, u: M.User, on: dict) -> dict:
    r = db.get(M.KV, (ME, u.id)); v = {"on": False, "level": "", "seasons": [], "got": [], **((r.value if r else None) or {})}; p = plan(db); today = _today(); t = today.isoformat()
    show = lambda x: {k: x[k] for k in ("id", "name", "paise")}      # never the budget
    out = {"on": v["on"] is True, "got": [{k: g[k] for k in ("kind", "id", "name", "at", "paise", "why")} for g in v["got"]], "levels": None, "milestones": None, "seasons": None}
    act = lambda a, b: income.activity(db, u.id, max(a, v["since"]), b) if out["on"] and max(a, v["since"]) <= b else {"views": 0, "watch": 0}
    if on["levels"]: out["levels"] = {"now": v["level"], "month": act(today.replace(day=1).isoformat(), t), "items": [{**show(x), "views": x["views"], "watch": x["watch"]} for x in p["levels"]]}
    if on["milestones"]: a = act(START, t) if p["milestones"] else {}; out["milestones"] = [{**show(x), "what": x["what"], "goal": x["goal"], "have": a[x["what"]], "done": any(g["kind"] == "milestone" and g["id"] == x["id"] for g in v["got"])} for x in p["milestones"]]
    if on["seasons"]:
        out["seasons"] = [{**show(s), "what": s["what"], "goal": s["goal"], "from": s["from"], "to": s["to"], "rules": s["rules"], "joined": s["id"] in v["seasons"], "have": act(s["from"], min(t, s["to"]))[s["what"]] if s["id"] in v["seasons"] else 0,
                           "done": any(g["kind"] == "campaign" and g["id"] == s["id"] for g in v["got"])} for s in p["seasons"] if not s.get("stopped") and s["to"] >= t and (s["id"] in v["seasons"] or _may(db, u, s, v["level"]))]
    return out

@router.get("/me/creator-rewards")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _view(db, u, _need(db, u))

class OnIn(BaseModel): on: bool

@router.put("/me/creator-rewards")
def choose(b: OnIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Counting starts on the day of the yes. A no works also when the parts are switched off."""
    on = _need(db, u) if b.on else _flags(db, u)
    row = kv_lock(db, ME, u.id, {"on": False}); v = row.value or {}
    if b.on and v.get("on") is not True: v = {**v, "since": max(START, _today().isoformat())} if not v.get("since") or v.get("stoppedAt") else v
    row.value = {k: x for k, x in {**v, "on": b.on, **({} if b.on else {"stoppedAt": M.now_ms(), "level": ""})}.items() if not (b.on and k == "stoppedAt")}
    db.commit(); return _view(db, u, on)

@router.post("/me/creator-rewards/seasons/{sid}/{what}")
def season(sid: str, what: Literal["join", "leave"], u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    on = _need(db, u); row = kv_lock(db, ME, u.id, {"on": False}); v = {"seasons": [], **(row.value or {})}
    if what == "leave": v["seasons"] = [x for x in v["seasons"] if x != sid]
    else:
        s = next((x for x in plan(db)["seasons"] if x["id"] == sid and not x.get("stopped") and x["to"] >= _today().isoformat()), None)
        if not on["seasons"] or not s or not _may(db, u, s, v.get("level") or ""): raise HTTPException(404, "This season is not open to you")
        if v.get("on") is not True: raise HTTPException(409, "Switch Creator rewards on first")
        if sid not in v["seasons"]: v["seasons"] = [sid, *v["seasons"]][:100]
    row.value = v; db.commit(); return _view(db, u, on)


# ---------------------------------------------------------------- the admin
Id = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,30}$")
class Item(BaseModel):
    id: str = Id; name: str = Field(min_length=2, max_length=60); paise: int = Field(default=0, ge=0, le=100_000_000); budget: str = Field(default="", max_length=40)
    @model_validator(mode="after")
    def _b(self):
        if self.paise and not self.budget.strip(): raise ValueError("An amount needs the name of a budget")
        return self
class Level(Item): views: int = Field(default=0, ge=0); watch: int = Field(default=0, ge=0)
class Milestone(Item): what: Literal["views", "watch"] = "views"; goal: int = Field(ge=1)
class Season(Milestone):
    from_: date = Field(alias="from"); to: date; states: list[str] = Field(default_factory=list, max_length=40); levels: list[str] = Field(default_factory=list, max_length=20); rules: str = Field(default="", max_length=600); stopped: bool = False
class PlanIn(BaseModel):
    levels: list[Level] = Field(default_factory=list, max_length=10); milestones: list[Milestone] = Field(default_factory=list, max_length=50); seasons: list[Season] = Field(default_factory=list, max_length=100); reason: str = Field(min_length=5, max_length=300)

def _clean(b: PlanIn) -> dict:
    p = b.model_dump(mode="json", by_alias=True, exclude={"reason"}); ids = [x["id"] for k in EMPTY for x in p[k]]
    if len(ids) != len(set(ids)): raise HTTPException(400, "Two items have the same short name")
    if any(not (x["views"] or x["watch"]) for x in p["levels"]): raise HTTPException(400, "Each level needs a number of views or minutes")
    if any(b2[k] < a[k] for a, b2 in zip(p["levels"], p["levels"][1:]) for k in ("views", "watch")): raise HTTPException(400, "Write the levels from the lowest to the highest")
    for s in p["seasons"]:
        if s["to"] < s["from"]: raise HTTPException(400, "A season ends on or after its first day")
        if set(s["levels"]) - {x["id"] for x in p["levels"]}: raise HTTPException(400, "A season names a level that isn't there")
    return p

def _paid_changes(old: dict, new: dict) -> list[dict]:
    """Items with an amount that are new or not exactly as before. Taking one away or stopping it needs nobody else."""
    had = {(k, x["id"]): {**x, "stopped": False} for k in EMPTY for x in old[k] if not x.get("stopped")}
    return [x for k in EMPTY for x in new[k] if x["paise"] and not x.get("stopped") and had.get((k, x["id"])) != {**x, "stopped": False}]

def _admin(db: Session) -> dict:
    from .config_resolver import resolve
    f = resolve(db)["features"]; return {**plan(db), "on": {"levels": f.get("creatorLevels") is True, "milestones": f.get("creatorMilestones") is True, "seasons": f.get("creatorSeasons") is True}}

@router.get("/admin/creator-rewards")
def admin_get(a: M.User = Depends(perm("income_rules")), db: Session = Depends(get_db)): return _admin(db)

def _save(db: Session, by: str, p: dict, reason: str) -> dict:
    kv_put(db, NS, "plan", p); audit(db, by, "creator_rewards.plan", f"{len(p['levels'])} levels, {len(p['milestones'])} milestones, {len(p['seasons'])} seasons: {reason}"[:500]); db.commit(); return _admin(db)

@router.put("/admin/creator-rewards")
def admin_put(b: PlanIn, a: M.User = Depends(perm("income_rules")), db: Session = Depends(get_db)):
    p = _clean(b); paid = _paid_changes(plan(db), p)
    if paid and (g := MC.gate(db, a, "adjustment", "creator_rewards.plan", {"plan": p, "was": plan(db), "reason": b.reason}, max(x["paise"] for x in paid), "Creator rewards: " + ", ".join(f"{x['name']} ₹{x['paise'] / 100:g}" for x in paid)[:260], always=True)): return g
    return _save(db, a.handle, p, b.reason)

def _approved(db: Session, payload: dict, approver: M.User):
    if plan(db) != {**EMPTY, **payload["was"]}: raise HTTPException(409, "The rewards were changed since this was asked. Please ask again.")      # an old request never brings back what was stopped
    return _save(db, approver.handle, payload["plan"], payload["reason"])
MC.EXECUTORS["creator_rewards.plan"] = _approved

class StopIn(BaseModel): id: str = Id; reason: str = Field(min_length=5, max_length=300)

@router.post("/admin/creator-rewards/stop")
def stop(b: StopIn, a: M.User = Depends(perm("income_rules")), db: Session = Depends(get_db)):
    """At once, by one person: a season stops counting, a level or milestone is taken off the list. What people already have stays.
    A season that was only for this level stops too: it must never open to everybody."""
    row = kv_lock(db, NS, "plan", EMPTY); p = {**EMPTY, **(row.value or {})}
    if not any(x["id"] == b.id for k in EMPTY for x in p[k]): raise HTTPException(404, "Not found")
    row.value = {"levels": [x for x in p["levels"] if x["id"] != b.id], "milestones": [x for x in p["milestones"] if x["id"] != b.id], "seasons": [{**x, "stopped": True} if x["id"] == b.id or x["levels"] == [b.id] else {**x, "levels": [l for l in x["levels"] if l != b.id]} for x in p["seasons"]]}
    audit(db, a.handle, "creator_rewards.stop", f"{b.id}: {b.reason}"[:400]); db.commit(); return _admin(db)
