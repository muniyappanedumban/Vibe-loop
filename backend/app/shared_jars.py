"""My Day: a savings jar two friends fill together (features.myDayJars + jarTogether, OFF; owner's yes 16 Dec, part 5).
A jar is a NOTE of money each person put aside somewhere else: no money is held, moved or asked for here, and nothing is read by ads or RAJI's learning.
One's own jars never come here: they stay on the phone. KV "jarshare" / "{owner}:{id}:{friend}" = {name, goal, by, ok, moves: [{who, amount, at}]}.
  GET  /me/jars                 the shared jars of this person, and those they are asked to join (name and who asks only)
  POST /me/jars                 {name, goal, by?, friendId}: the friend is asked; nothing of the jar is shown before their yes
  POST /me/jars/{id}/answer     {yes}; no and leaving always work, also while the part is off. Leaving takes the jar away for both
  POST /me/jars/{id}/move       {amount}: whole rupees, minus to correct; never below zero for what one person put in
  DELETE /me/jars/{id}          the owner; always open"""
import uuid
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from . import models as M, my_day, shared_items as SI
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .leaving import gone_for
from .ratelimit import write_limit
from .security import current_user

router = APIRouter(tags=["my-day"])
NS, MOST, MAX_MOVES, TOP = "jarshare", 10, 400, 100_000_000
BASE["features"].setdefault("jarTogether", False); META["jarTogether"] = ("core", "vibeloop-myday", "medium", ["myDay", "myDayJars"])


def on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return my_day.on(db, u, "jars") and feature(db, u, "jarTogether") and my_day.part_state(db, u, "jars", my_day.config(db), my_day.plan_of(db, u))["why"] not in ("age", "plan")

def need(db: Session, u: M.User) -> None:
    if not on(db, u): raise HTTPException(404, "Not available")

def _rows(db: Session, uid: str) -> list[M.KV]:
    mine = db.scalars(select(M.KV).where(M.KV.ns == NS, or_(M.KV.key.startswith(f"{uid}:", autoescape=True), M.KV.key.endswith(f":{uid}", autoescape=True))).order_by(M.KV.key)).all()
    return list(mine)

def _both(db: Session, r: M.KV) -> tuple[M.User | None, M.User | None]:
    return db.get(M.User, r.key.split(":")[0]), db.get(M.User, r.key.split(":")[2])

def _open(db: Session, jid: str, u: M.User, lock: bool = False) -> M.KV:
    r = next((x for x in _rows(db, u.id) if x.key.split(":")[1] == jid), None)
    if not r: raise HTTPException(404, "This jar isn't there any more")
    return db.get(M.KV, (NS, r.key), with_for_update=True, populate_existing=True) if lock else r

def _have(v: dict, who: str) -> int: return sum(int(m["amount"]) for m in v.get("moves") or [] if m.get("who") == who)

def _view(db: Session, r: M.KV, u: M.User) -> dict | None:
    """None: a block or a person who left closes the jar for both, without saying why."""
    o, w = _both(db, r); v = r.value or {}; jid = r.key.split(":")[1]
    if gone_for(None, o) or gone_for(None, w) or not SI.between(db, o.id, w.id): return None
    mine = o.id == u.id; other = w if mine else o
    if not v.get("ok"): return {"id": jid, "name": v["name"], "asked": not mine, "waiting": mine, "mine": mine, "with": {"id": other.id, "name": other.name}}
    return {"id": jid, "name": v["name"], "goal": v["goal"], "by": v.get("by"), "asked": False, "waiting": False, "mine": mine, "with": {"id": other.id, "name": other.name},
            "have": _have(v, u.id) + _have(v, other.id), "you": _have(v, u.id), "they": _have(v, other.id), "moves": (v.get("moves") or [])[:-21:-1]}


@router.get("/me/jars")
def jars(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u); return {"items": [x for r in _rows(db, u.id) if (x := _view(db, r, u))], "note": "LoopVib never holds your money. A jar is your own note."}

class JarIn(BaseModel):
    name: str = Field(min_length=1, max_length=40); goal: int = Field(gt=0, le=TOP); by: str | None = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$"); friendId: str = Field(min_length=1, max_length=40)
@router.post("/me/jars")
def make(b: JarIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    from .v2common import are_friends, chat_notice
    need(db, u); kv_lock(db, "jarlock", u.id); t = db.get(M.User, b.friendId); name = b.name.strip()
    if not name: raise HTTPException(422, "Give the jar a name")
    if not SI.may_invite(db, u, t) or not are_friends(db, u.id, t.id) or not on(db, t): raise HTTPException(400, "This person can't be asked")
    if len([r for r in _rows(db, u.id) if r.key.startswith(f"{u.id}:")]) >= MOST: raise HTTPException(422, f"Up to {MOST} shared jars")
    r = M.KV(ns=NS, key=f"{u.id}:{uuid.uuid4().hex[:12]}:{t.id}", value={"name": name, "goal": b.goal, "by": b.by, "ok": False, "moves": []}); db.add(r)
    chat_notice(db, t.id, "reminder", f"{u.name} asks you to fill a savings jar together", "Open to say yes or no", "MyDayJars", {}); db.commit(); return _view(db, r, u)

class YesIn(BaseModel): yes: bool
@router.post("/me/jars/{jid}/answer")
def answer(jid: str, b: YesIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = _open(db, jid, u, True)
    if r.key.split(":")[2] != u.id: raise HTTPException(403, "Only the person who was asked can answer")
    if b.yes:
        need(db, u)
        if _view(db, r, u) is None: raise HTTPException(404, "This jar isn't there any more")
        r.value = {**r.value, "ok": True}
    else: db.delete(r)
    db.commit(); return {"ok": b.yes}

class MoveIn(BaseModel): amount: int = Field(ge=-TOP, le=TOP)
@router.post("/me/jars/{jid}/move")
def move(jid: str, b: MoveIn, u: M.User = Depends(write_limit("assistant")), db: Session = Depends(get_db)):
    need(db, u); r = _open(db, jid, u, True); v = dict(r.value or {}); x = _view(db, r, u)
    if x is None or not v.get("ok"): raise HTTPException(404, "This jar isn't there any more")
    if not b.amount: raise HTTPException(422, "Write an amount")
    if x["you"] + b.amount < 0: raise HTTPException(422, "You can't take out more than you noted")
    if x["have"] + b.amount > TOP: raise HTTPException(422, "That is more than a jar can note")
    if len(v["moves"]) >= MAX_MOVES:      # the oldest of one person are added up, so nothing is lost
        head = {}
        for m in v["moves"][:MAX_MOVES // 2]: head[m["who"]] = {"who": m["who"], "amount": head.get(m["who"], {"amount": 0})["amount"] + m["amount"], "at": m["at"]}
        v["moves"] = [*head.values(), *v["moves"][MAX_MOVES // 2:]]
    v["moves"] = [*v["moves"], {"who": u.id, "amount": b.amount, "at": M.now_ms()}]; r.value = v; db.commit(); return _view(db, r, u)

@router.delete("/me/jars/{jid}")
def remove(jid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = _open(db, jid, u, True)
    if not r.key.startswith(f"{u.id}:"): raise HTTPException(403, "Only the person who made the jar can delete it")
    db.delete(r); db.commit(); return {"ok": True}
