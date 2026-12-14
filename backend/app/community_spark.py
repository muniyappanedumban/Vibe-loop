"""Community Spark (features.communitySpark, OFF): one question or small activity a day or a week inside a local group, so its people get to know each other.
A member answers in a line or two, then sees what the others said, and can say "I'd join a meet-up" (adults only). The group's owner or an admin picks
how often it comes, may write the group's own next question, and plans the meet-up with the group's own events (hood_plus).
  GET    /towns/{tid}/spark                 members: the question now, my answer, the others' answers once I have answered, and how many would join
  PUT    /towns/{tid}/spark/answer {text, meet}   members, one answer each, changed as often as they like until the question changes
  DELETE /towns/{tid}/spark/answers/{uid}   the person themselves, or who keeps order in the group
  PUT    /towns/{tid}/spark/settings {every: off|day|week, question?}   owner and admins; off until they choose
No job runs: the question follows from the date in India. Storage is KV (no migration): townsparkcfg "<tid>" {every, own: {slot: question}},
townspark "<tid>:<slot>:<uid>" {by, town, slot, q, text, meet, at}. Erased with the person (erase_extra BY_OWNER by), in their download (export_kv)."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from . import models as M
from . import town_common as C
from .ratelimit import write_limit
from .security import audit, current_user

BASE["features"].setdefault("communitySpark", False); META["communitySpark"] = ("hush", "vibeloop3", "normal", [])
router = APIRouter(tags=["towns"])
NS, CFG, DAY, IST = "townspark", "townsparkcfg", 86_400_000, 19_800_000
DEF = {"every": "off", "own": {}}
SHOWN = 100
READY = ("What is one small good thing that happened this week?", "Which shop or food stall near you should everyone try?", "What can you teach someone in ten minutes?",
         "What would you like help with this week?", "Take a short walk today. What did you notice?", "Which song are you playing again and again?",
         "What is your favourite festival memory?", "Which place nearby is best for a quiet evening?", "Say hello to a neighbour today. How did it go?",
         "Which book, film or show should the group try next?", "What did you cook or eat today?", "What one thing would make our area better?")


def _on(db: Session, u: M.User) -> None: C.on(db, u, "communitySpark", "Community Spark")

def slot_of(every: str, now: int) -> tuple[str, int]:
    """The question's slot and when it ends: a day, or a week from Monday, in India time."""
    d = (now + IST) // DAY
    if every == "day": return f"d{d}", (d + 1) * DAY - IST
    w = (d + 3) // 7      # 1 January 1970 was a Thursday
    return f"w{w}", ((w + 1) * 7 - 3) * DAY - IST

def question(c: dict, slot: str) -> str: return (c.get("own") or {}).get(slot) or READY[int(slot[1:]) % len(READY)]

def _view(db: Session, u: M.User, t: M.Town, mem: M.TownMember) -> dict:
    from .adult import is_known_adult
    c = C.cfg(db, CFG, t.id, DEF); out = {"every": c["every"], "canManage": mem.role in C.STAFF, "canMeet": is_known_adult(u)}
    if c["every"] == "off": return {**out, "question": None, "answers": [], "mine": None, "count": 0, "meet": 0}
    slot, ends = slot_of(c["every"], M.now_ms())
    rows = [r.value for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(f"{t.id}:{slot}:", autoescape=True))) if isinstance(r.value, dict)]
    away = C.hidden_from(db, u, mem, {v["by"] for v in rows}); rows = sorted((v for v in rows if v["by"] not in away), key=lambda v: -v["at"])
    people = {p.id: p for p in db.scalars(select(M.User).where(M.User.id.in_({v["by"] for v in rows})))} if rows else {}
    here = set(db.scalars(select(M.TownMember.user_id).where(M.TownMember.town_id == t.id, M.TownMember.user_id.in_(list(people))))) if people else set()
    rows = [v for v in rows if v["by"] in here]      # who left the group takes their answer with them
    mine = next((v for v in rows if v["by"] == u.id), None); see = mine or mem.role in C.MODS
    return {**out, "question": question(c, slot), "endsAt": ends, "mine": {"text": mine["text"], "meet": mine["meet"]} if mine else None, "count": len(rows), "meet": sum(1 for v in rows if v["meet"]),
            "answers": [{"by": {"id": v["by"], "name": people[v["by"]].name, "hue": people[v["by"]].hue}, "text": v["text"], "meet": v["meet"], "at": v["at"]} for v in rows[:SHOWN] if v["by"] != u.id] if see else []}


@router.get("/towns/{tid}/spark")
def get_spark(tid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); t, mem = C.member(db, tid, u); return _view(db, u, t, mem)


class AnswerIn(BaseModel): text: str = Field(min_length=1, max_length=280); meet: bool = False

@router.put("/towns/{tid}/spark/answer")
def answer(tid: str, b: AnswerIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .adult import is_known_adult
    from .job_board import _clean
    from .kvutil import kv_lock
    _on(db, u); t, mem = C.member(db, tid, u); c = C.cfg(db, CFG, t.id, DEF); text = " ".join(b.text.split())
    if c["every"] == "off": raise HTTPException(409, "There is no question right now")
    if not text: raise HTTPException(400, "Write a short answer")
    if b.meet and not is_known_adult(u): raise HTTPException(403, "Meet-ups are for people 18 and over")
    _clean(text); slot, _ = slot_of(c["every"], M.now_ms())
    r = kv_lock(db, NS, f"{t.id}:{slot}:{u.id}")
    r.value = {"by": u.id, "town": t.id, "slot": slot, "q": question(c, slot), "text": text, "meet": b.meet, "at": M.now_ms()}
    if t.open and not t.approval:      # a public group: looked at as a channel message is (routes_chat.channel_send)
        from . import safety_words; safety_words.look(db, u, "hush", text, f"hood:{t.id}:{slot}")
    db.commit(); return _view(db, u, t, mem)


@router.delete("/towns/{tid}/spark/answers/{uid}")
def take_down(tid: str, uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); t, mem = C.member(db, tid, u)
    if uid != u.id and mem.role not in C.MODS: raise HTTPException(403, "Only who wrote it, or who keeps order in the group, can remove it")
    c = C.cfg(db, CFG, t.id, DEF); r = db.get(M.KV, (NS, f"{t.id}:{slot_of(c['every'], M.now_ms())[0]}:{uid[:40]}")) if c["every"] != "off" else None
    if not r: raise HTTPException(404, "Answer not found")
    db.delete(r); audit(db, u.handle, "town.spark_remove", f"{t.id} {uid[:40]}"); db.commit(); return _view(db, u, t, mem)


class SettingsIn(BaseModel): every: Literal["off", "day", "week"]; question: str | None = Field(default=None, max_length=160)

@router.put("/towns/{tid}/spark/settings")
def settings(tid: str, b: SettingsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """A question of the group's own is for now when nobody has answered yet, else for the next day or week: nobody's answer ends up under another question."""
    from .job_board import _clean
    from .kvutil import kv_lock
    _on(db, u); t, mem = C.staff(db, tid, u); q = " ".join((b.question or "").split()); r = kv_lock(db, CFG, t.id); v = {**DEF, **(r.value or {})}; own = dict(v["own"]); now = M.now_ms()
    if q and b.every == "off": raise HTTPException(400, "Choose every day or every week first")
    nxt = False
    if q:
        _clean(q); slot, ends = slot_of(b.every, now)
        if db.scalar(select(M.KV.key).where(M.KV.ns == NS, M.KV.key.startswith(f"{t.id}:{slot}:", autoescape=True)).limit(1)): slot, nxt = slot_of(b.every, ends)[0], True
        own[slot] = q
    r.value = {"every": b.every, "own": dict(list(own.items())[-8:])}      # old ones go by themselves
    audit(db, u.handle, "town.spark_settings", f"{t.id} every={b.every}"); db.commit(); return {**_view(db, u, t, mem), "saidFor": ("next" if nxt else "now") if q else None}
