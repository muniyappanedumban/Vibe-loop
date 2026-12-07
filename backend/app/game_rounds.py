"""R78 §2 knowledge and logic rounds inside games (tab vibeloop4, R75-2). features.gameRounds (OFF) on top of features.chatGames.
At a higher level of a game, the game may ask one short question (general knowledge, maths, reasoning); a right answer gives the
game's bonus, a wrong or late one nothing. Kept apart from the Assessment Centre's items on purpose: a game question is a fun round,
and the assessment bank must not be learnt by playing (its answers would leak).
  POST /games/rounds/draw {game, level}        one question (never its answer), 20 s; one open round per person
  POST /games/rounds/{rid}/answer {pick}       once: {correct, right, bonus}; late = not counted
  Staff (perm "content"): GET /admin/games/rounds, PUT /admin/games/rounds {items: [{id?, kind, level, question, options, answer, active}]}
The bank is kv gameRounds/bank, answers stored encrypted (crypto_store). Open rounds: kv gameRounds/open:<uid>, gone once answered.
Nothing about the person is kept after the answer; no score is stored here (the game keeps its own)."""
import random, secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm
from .security import audit, current_user

BASE["features"].setdefault("gameRounds", False); META["gameRounds"] = ("glow", "vibeloop4", "normal", ["chatGames"])
router = APIRouter(tags=["games"])
NS, SECONDS, KINDS = "gameRounds", 20, ("knowledge", "maths", "logic")


def _on(db: Session, u: M.User) -> None:
    from .feature_center import may
    if not (may(db, u, "chatGames") and may(db, u, "gameRounds")): raise HTTPException(404, "Not available")


def _bank(db: Session) -> list[dict]:
    r = db.get(M.KV, (NS, "bank")); return list((r.value or {}).get("items") or []) if r else []


class DrawIn(BaseModel):
    game: str = Field(min_length=1, max_length=40); level: int = Field(ge=1, le=20)


@router.post("/games/rounds/draw")
def draw(b: DrawIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .ratelimit import enforce_write
    enforce_write("gameRounds", u.id, "")
    open_ = db.get(M.KV, (NS, f"open:{u.id}"))
    if open_ and M.now_ms() <= (open_.value or {}).get("until", 0): raise HTTPException(409, "Answer the open question first")
    lvl = min(5, max(1, (b.level + 1) // 2))      # game levels 1–20 map onto question levels 1–5
    pool = [x for x in _bank(db) if x.get("active") and x.get("level", 1) <= lvl] or []
    if not pool: raise HTTPException(404, "No question right now")
    best = max(x.get("level", 1) for x in pool); pick = random.choice([x for x in pool if x.get("level", 1) == best])
    rid = "gr_" + secrets.token_hex(6); now = M.now_ms()
    db.merge(M.KV(ns=NS, key=f"open:{u.id}", value={"owner": u.id, "rid": rid, "item": pick["id"], "game": b.game[:40], "until": now + SECONDS * 1000})); db.commit()
    return {"roundId": rid, "kind": pick["kind"], "question": pick["question"], "options": pick["options"], "seconds": SECONDS}


class AnswerIn(BaseModel): pick: int = Field(ge=0, le=5)


@router.post("/games/rounds/{rid}/answer")
def answer(rid: str, b: AnswerIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    r = db.get(M.KV, (NS, f"open:{u.id}"), with_for_update=True); v = (r.value or {}) if r else {}
    if not r or v.get("rid") != rid: raise HTTPException(404, "No such round")
    db.delete(r)                                     # one answer only, right or wrong
    item = next((x for x in _bank(db) if x.get("id") == v.get("item")), None)
    from .crypto_store import decrypt
    right = int(decrypt(item["answer"])) if item else -1
    on_time = M.now_ms() <= v.get("until", 0)
    ok = on_time and b.pick == right; db.commit()
    return {"correct": ok, "late": not on_time, "bonus": 1 if ok else 0}


class ItemIn(BaseModel):
    id: str | None = Field(default=None, max_length=20); kind: Literal[KINDS]; level: int = Field(ge=1, le=5)  # type: ignore[valid-type]
    question: str = Field(min_length=3, max_length=300); options: list[str] = Field(min_length=2, max_length=6); answer: int | None = Field(default=None, ge=0, le=5)
    active: bool = False


class BankIn(BaseModel):
    items: list[ItemIn] = Field(max_length=2000); reason: str = Field(min_length=3, max_length=300)


@router.get("/admin/games/rounds")
def admin_list(a: M.User = Depends(perm("content")), db: Session = Depends(get_db)):
    return {"items": [{k: x[k] for k in ("id", "kind", "level", "question", "options", "active")} for x in _bank(db)]}      # never the answer


@router.put("/admin/games/rounds")
def admin_put(b: BankIn, a: M.User = Depends(perm("content")), db: Session = Depends(get_db)):
    from .crypto_store import decrypt, encrypt
    old = {x["id"]: x for x in _bank(db)}; out = []
    for i in b.items:
        opts = [o.strip()[:80] for o in i.options]
        if any(not o for o in opts) or len(set(opts)) != len(opts): raise HTTPException(400, f"{i.question[:40]}: options must be different and not empty")
        iid = i.id if i.id in old else "q_" + secrets.token_hex(4)
        if i.answer is None and iid not in old: raise HTTPException(400, f"{i.question[:40]}: the answer must be one of the options")
        if i.answer is None and opts != old[iid]["options"]: raise HTTPException(400, f"{i.question[:40]}: options changed: give the answer again")
        stored = encrypt(str(i.answer)) if i.answer is not None else old[iid]["answer"]      # a known question keeps its answer unless one is given
        if int(decrypt(stored)) >= len(opts): raise HTTPException(400, f"{i.question[:40]}: the answer must be one of the options")
        out.append({"id": iid, "kind": i.kind, "level": i.level, "question": i.question.strip(), "options": opts, "answer": stored, "active": i.active})
    db.merge(M.KV(ns=NS, key="bank", value={"items": out, "by": a.handle, "at": M.now_ms()}))
    audit(db, a.handle, "games.rounds", f"{len(out)} questions ({sum(1 for x in out if x['active'])} active): {b.reason}"[:500]); db.commit()
    return {"items": len(out), "active": sum(1 for x in out if x["active"])}
