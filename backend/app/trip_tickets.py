"""My tickets (owner 19 Dec evening: travel compared part by part with the travel apps, build only what is missing; OFF).
What the big travel apps give and we did not: one place for every ticket and stay one has booked anywhere (flight, bus, train,
hotel), the next journey first, and a refund tracker for cancelled ones. We book nothing and call no provider: the person
types what their ticket says. Saved travellers keep a name, age and relation only, never an ID number.
Kept in KV "triptix" under the person's id; it goes when they leave (erase_extra BY_PERSON)."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from . import travel as T
from .db import get_db
from .kvutil import kv_lock
from .security import current_user

KEY, NS, MAX_TIX, MAX_PEOPLE = "travelTickets", "triptix", 200, 20
# Registered with the other travel switches in feature_registry (one switch per section, OFF).
router = APIRouter(tags=["travel"])
Mode = Literal["flight", "bus", "train", "hotel", "other"]
Refund = Literal["none", "asked", "waiting", "got", "refused"]


class TicketIn(BaseModel):
    mode: Mode; title: str = Field("", max_length=80); frm: str = Field("", max_length=60); to: str = Field("", max_length=60)
    start: int = Field(ge=0, le=10 ** 14); end: int | None = Field(None, ge=0, le=10 ** 14)
    ref: str = Field("", max_length=40); seat: str = Field("", max_length=40); notes: str = Field("", max_length=300)
    refund: Refund = "none"; refund_paise: int = Field(0, ge=0, le=10 ** 10); refund_by: int | None = Field(None, ge=0, le=10 ** 14)


class Person(BaseModel): name: str = Field(min_length=1, max_length=60); age: int | None = Field(None, ge=0, le=120); relation: str = Field("", max_length=30)
class PeopleIn(BaseModel): people: list[Person] = Field(max_length=MAX_PEOPLE)


def _load(db: Session, uid: str, change: bool = False) -> dict:      # change: the row is held, so two changes at the same moment both stay
    r = kv_lock(db, NS, uid) if change else db.get(M.KV, (NS, uid)); v = r.value if r and isinstance(r.value, dict) else {}
    return {"tickets": [t for t in v.get("tickets", []) if isinstance(t, dict)], "people": [p for p in v.get("people", []) if isinstance(p, dict)]}

def _save(db: Session, uid: str, v: dict): db.merge(M.KV(ns=NS, key=uid, value=v)); db.commit()

def _view(v: dict) -> dict:
    now = M.now_ms(); tix = sorted(v["tickets"], key=lambda t: t.get("start", 0))
    ahead = [t for t in tix if (t.get("end") or t.get("start", 0)) >= now]; past = [t for t in tix if t not in ahead][::-1]
    open_ = [t for t in tix if t.get("refund") in ("asked", "waiting")]
    return {"ahead": ahead, "past": past[:50], "refunds": open_, "refund_waiting_paise": sum(int(t.get("refund_paise") or 0) for t in open_),
            "late": [t["id"] for t in open_ if t.get("refund_by") and t["refund_by"] < now], "people": v["people"]}

def _need(db, u, side): T._need(db, u, "travelTrips", side); T._need(db, u, KEY, side)


@router.get("/travel/tickets")
def tickets(side: T.Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, side); return _view(_load(db, u.id))

@router.post("/travel/tickets")
def add(b: TicketIn, side: T.Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, side); v = _load(db, u.id, change=True)
    if len(v["tickets"]) >= MAX_TIX: raise HTTPException(409, f"You keep {MAX_TIX} tickets already. Remove old ones first.")
    v["tickets"].append({"id": M.nid("tix"), **b.model_dump(), "at": M.now_ms()}); _save(db, u.id, v); return _view(v)

@router.put("/travel/tickets/people")
def people(b: PeopleIn, side: T.Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, side); v = _load(db, u.id, change=True); v["people"] = [p.model_dump() for p in b.people]; _save(db, u.id, v); return _view(v)

@router.put("/travel/tickets/{tid}")
def change(tid: str, b: TicketIn, side: T.Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, side); v = _load(db, u.id, change=True); t = next((t for t in v["tickets"] if t.get("id") == tid), None)
    if t is None: raise HTTPException(404, "Not found")
    t.update(b.model_dump()); _save(db, u.id, v); return _view(v)

@router.delete("/travel/tickets/{tid}")
def remove(tid: str, side: T.Side = "glow", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u, side); v = _load(db, u.id, change=True); n = len(v["tickets"]); v["tickets"] = [t for t in v["tickets"] if t.get("id") != tid]
    if len(v["tickets"]) == n: raise HTTPException(404, "Not found")
    _save(db, u.id, v); return _view(v)
