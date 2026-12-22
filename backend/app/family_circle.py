"""Next phase (owner yes 21 Dec), vibeloop6: Family circle (next_phase.IDEAS 13, switch familyCircle, OFF).

A Hush group that its members mark as their family gets a check-in board: "I'm home", "Reached school", a short note and the time.
No place is sent here: sharing a place stays in live_location.py (idea 29 "vanishing location" is that module's 15 min to 8 h choice).
Pets come from Pet Corner as they are. Hush stays ad-free. Per-person and per-state rollout: the Feature Center.
KV ns "family_circle" (key = conv id: {on, by, at}) and ns "family_checkin" (key = "<conv>:<user>": {at, note}).
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models as M
from .db import get_db
from .kvutil import kv_put
from .security import current_user

router = APIRouter(tags=["family-circle"]); NS, CHECK = "family_circle", "family_checkin"
QUICK = ("home", "school", "work", "safe", "late")


def _group(db: Session, u: M.User, cid: str) -> M.Conv:
    from . import realtime
    if realtime.feature(db, u, "familyCircle") is not True: raise HTTPException(404, "Not found")
    c = db.get(M.Conv, cid)
    if not c or not c.group or u.id not in (c.members or []): raise HTTPException(404, "Conversation not found")
    return c


class On(BaseModel):
    on: bool


@router.put("/conv/{cid}/family")
def mark(cid: str, b: On, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = _group(db, u, cid); kv_put(db, NS, c.id, {"on": b.on, "by": u.id, "at": M.now_ms()}); db.commit(); return {"on": b.on}


class Check(BaseModel):
    kind: str = Field("safe"); note: str = Field("", max_length=80)


@router.post("/conv/{cid}/family/checkin")
def check_in(cid: str, b: Check, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = _group(db, u, cid)
    if not (db.get(M.KV, (NS, c.id)) or M.KV(value={})).value.get("on"): raise HTTPException(409, "This group is not marked as family")
    if b.kind not in QUICK: raise HTTPException(422, "Unknown check-in")
    v = {"at": M.now_ms(), "kind": b.kind, "note": b.note.strip()}; kv_put(db, CHECK, f"{c.id}:{u.id}", v); db.commit(); return v


@router.get("/conv/{cid}/family")
def board(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = _group(db, u, cid); on = bool((db.get(M.KV, (NS, c.id)) or M.KV(value={})).value.get("on"))
    if not on: return {"on": False, "people": []}
    rows = {r.key.split(":", 1)[1]: r.value for r in db.scalars(select(M.KV).where(M.KV.ns == CHECK, M.KV.key.startswith(f"{c.id}:", autoescape=True)))}
    return {"on": True, "quick": list(QUICK), "people": [{"id": m, **rows[m]} for m in c.members if m in rows]}
