"""CAT10K M084 Study tools (vibeloop4): private flashcards with spaced repetition and a daily revision reminder.
  POST /me/flashcards              {front, back, subject?, fromNote?}      (A04 flashcard note; fromNote = a Study Note you can see)
  GET  /me/flashcards?subject=&due=true                                    list / due now
  POST /me/flashcards/{id}/review  {result: again|good|easy}               Leitner boxes 1,2,4,8,16,32 days
  DELETE /me/flashcards/{id}
  GET/PUT /me/study-reminder       {on, hourLocal 0–23}                    (A09 revision reminder: one notice a day when cards are due)
  GET  /me/study-progress          cards per box, reviewed this week, due    (A08 progress)
No migration: kv ns "flashcards" (key = user id, ≤ 2,000 cards), "study_reminder" (key = user id). Private to the person.
"""
import secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db, SessionLocal
from . import models as M
from .security import current_user
from . import catalog10k as K

router = APIRouter()
NS, REM = "flashcards", "study_reminder"
DAY = 86_400_000
BOXES = (1, 2, 4, 8, 16, 32)
ITEM = {"cards": K.item_id(84, 4, 1), "progress": K.item_id(84, 8, 1), "reminder": K.item_id(84, 9, 1)}


def _deck(db: Session, uid: str, lock=False) -> M.KV:
    from .kvutil import kv_lock
    if lock: return kv_lock(db, NS, uid, {"cards": []})
    return db.get(M.KV, (NS, uid)) or M.KV(ns=NS, key=uid, value={"cards": []})

def _subj(s: str) -> str: return " ".join(s.split()).strip().title()[:40] or "General"


class CardIn(BaseModel):
    front: str = Field(default="", max_length=500); back: str = Field(default="", max_length=2000); subject: str = Field(default="General", max_length=40)
    fromNote: str | None = Field(default=None, max_length=40)

@router.post("/me/flashcards")
def add(b: CardIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    K.require_on(db, ITEM["cards"], "glow")
    front, back, subject = b.front.strip(), b.back.strip(), b.subject
    if b.fromNote:
        from .addons.routes_addons_b12 import get_note
        n = get_note(db, b.fromNote, u)                     # 404 unless you can see the note
        front, back, subject = front or n.title, back or n.text[:2000], n.subject
    if not front or not back: raise HTTPException(400, "A card needs a question and an answer")
    r = _deck(db, u.id, lock=True); cards = list((r.value or {}).get("cards", []))
    if len(cards) >= 2000: raise HTTPException(400, "Up to 2,000 cards")
    c = {"id": "fc_" + secrets.token_hex(5), "front": front, "back": back, "subject": _subj(subject), "box": 0, "due": M.now_ms(), "at": M.now_ms(), "reviews": []}
    r.value = {"cards": [*cards, c]}; db.commit(); return c

@router.get("/me/flashcards")
def list_cards(subject: str | None = Query(None, max_length=40), due: bool = False, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    K.require_on(db, ITEM["cards"], "glow")
    now = M.now_ms(); cards = (_deck(db, u.id).value or {}).get("cards", [])
    if subject: cards = [c for c in cards if c["subject"] == _subj(subject)]
    if due: cards = sorted((c for c in cards if c["due"] <= now), key=lambda c: c["due"])
    return {"items": [{k: v for k, v in c.items() if k != "reviews"} for c in cards], "subjects": sorted({c["subject"] for c in (_deck(db, u.id).value or {}).get("cards", [])})}

class ReviewIn(BaseModel): result: Literal["again", "good", "easy"]

@router.post("/me/flashcards/{cid}/review")
def review(cid: str, b: ReviewIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    K.require_on(db, ITEM["cards"], "glow")
    import copy
    r = _deck(db, u.id, lock=True); cards = copy.deepcopy((r.value or {}).get("cards", []))   # new objects so the JSON change is saved
    c = next((x for x in cards if x["id"] == cid), None)
    if not c: raise HTTPException(404, "No such card")
    box = 0 if b.result == "again" else min(len(BOXES) - 1, c["box"] + (2 if b.result == "easy" else 1))
    now = M.now_ms()
    c.update(box=box, due=now + (10 * 60_000 if b.result == "again" else BOXES[box] * DAY), reviews=[*c.get("reviews", [])[-49:], now])
    r.value = {"cards": cards}; db.commit()
    return {k: v for k, v in c.items() if k != "reviews"}

@router.delete("/me/flashcards/{cid}")
def delete(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = _deck(db, u.id, lock=True); cards = (r.value or {}).get("cards", [])
    r.value = {"cards": [x for x in cards if x["id"] != cid]}; db.commit(); return {"deleted": True}

@router.get("/me/study-progress")
def progress(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    K.require_on(db, ITEM["progress"], "glow")
    now = M.now_ms(); cards = (_deck(db, u.id).value or {}).get("cards", [])
    return {"cards": len(cards), "due": sum(1 for c in cards if c["due"] <= now), "byBox": [sum(1 for c in cards if c["box"] == i) for i in range(len(BOXES))],
            "reviewedThisWeek": sum(1 for c in cards for t in c.get("reviews", []) if t > now - 7 * DAY), "mastered": sum(1 for c in cards if c["box"] >= 4)}


class RemIn(BaseModel): on: bool; hourLocal: int = Field(default=19, ge=0, le=23)

@router.get("/me/study-reminder")
def get_rem(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(M.KV, (REM, u.id)); return {"on": False, "hourLocal": 19, **({k: v for k, v in r.value.items() if k in ("on", "hourLocal")} if r else {})}

@router.put("/me/study-reminder")
def put_rem(b: RemIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    K.require_on(db, ITEM["reminder"], "glow")
    from .kvutil import kv_put
    kv_put(db, REM, u.id, {**b.model_dump(), "last": None}); db.commit(); return get_rem(u, db)

def remind_due(db: Session, now_ms: int | None = None) -> int:
    """Once a day, at the person's chosen local hour (IST unless their wellbeing tzOffset says otherwise), a notice if cards are due."""
    import datetime as dt
    if not K.enabled(K.state(db), ITEM["reminder"], "glow"): return 0
    now_ms = now_ms or M.now_ms(); n = 0
    for r in db.scalars(select(M.KV).where(M.KV.ns == REM)):
        v = r.value or {}
        if not v.get("on"): continue
        try:
            from .routes_wellbeing import prefs_of; off = prefs_of(db, r.key)["tzOffset"]
        except Exception: off = 330
        local = dt.datetime.fromtimestamp(now_ms / 1000, dt.timezone.utc) + dt.timedelta(minutes=off)
        if local.hour != v.get("hourLocal", 19) or v.get("last") == local.strftime("%Y-%m-%d"): continue
        due = sum(1 for c in ((db.get(M.KV, (NS, r.key)) or M.KV(value={})).value or {}).get("cards", []) if c["due"] <= now_ms)
        r.value = {**v, "last": local.strftime("%Y-%m-%d")}
        if due:
            db.add(M.Notice(user_id=r.key, kind="system", title=f"{due} flashcard{'s' if due != 1 else ''} to revise", body="A few minutes now keeps them fresh.", route="Flashcards", params={}))
            n += 1
    db.commit(); return n

def study_loop(stop, every_sec: float = 600):
    import logging
    while not stop.wait(every_sec):
        db = SessionLocal()
        try: remind_due(db)
        except Exception: logging.getLogger("vibeloop").exception("study reminders failed"); db.rollback()
        finally: db.close()
