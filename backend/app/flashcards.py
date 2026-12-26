"""Private flashcards with spaced repetition, and one reminder a day when cards are due (R114 port of d7084a65d; features.flashcards, OFF).
KV flashcards/<person> = {cards}; study_reminder/<person> = {hour, next}. Nobody else sees them."""
import datetime as dt, secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock, kv_ms
from .realtime import feature
from .security import current_user

router = APIRouter(tags=["study"])
BASE["features"].setdefault("flashcards", False); META["flashcards"] = ("core", "vibeloop2", "normal", [])
NS, REM, DAY, BOXES, MOST = "flashcards", "study_reminder", 86_400_000, (1, 2, 4, 8, 16, 32), 1000      # BOXES: days until a card comes back

def on(u: M.User = Depends(current_user), db: Session = Depends(get_db)) -> M.User:
    if not feature(db, u, "flashcards"): raise HTTPException(404, "Not available")
    return u

def deck(db: Session, uid: str) -> list[dict]:
    r = db.get(M.KV, (NS, uid)); return list((r.value or {}).get("cards") or []) if r else []

def shown(c: dict) -> dict: return {k: v for k, v in c.items() if k != "reviews"}
def subject_of(s: str) -> str: return " ".join(s.split())[:40] or "General"

class CardIn(BaseModel):
    front: str = Field(default="", max_length=500); back: str = Field(default="", max_length=2000); subject: str = Field(default="", max_length=40)
    fromNote: str | None = Field(default=None, max_length=40)      # a Study Note this person can see

@router.post("/me/flashcards")
def add(b: CardIn, u: M.User = Depends(on), db: Session = Depends(get_db)):
    front, back, subject = b.front.strip(), b.back.strip(), b.subject
    if b.fromNote:
        from .addons.routes_addons_b12 import get_note
        n = get_note(db, b.fromNote, u); front, back, subject = front or n.title[:500], back or n.text[:2000], subject or n.subject
    if not front or not back: raise HTTPException(400, "A card needs a question and an answer")
    r = kv_lock(db, NS, u.id); cards = list((r.value or {}).get("cards") or [])
    if len(cards) >= MOST: raise HTTPException(409, f"Up to {MOST} cards")
    now = M.now_ms(); c = {"id": "fc_" + secrets.token_hex(6), "front": front, "back": back, "subject": subject_of(subject), "box": 0, "due": now, "at": now, "reviews": []}
    r.value = {"cards": [*cards, c]}; db.commit(); return shown(c)

@router.get("/me/flashcards")
def cards_of(subject: str = Query("", max_length=40), due: bool = False, u: M.User = Depends(on), db: Session = Depends(get_db)):
    every = deck(db, u.id); now = M.now_ms(); cards = [c for c in every if not subject or c["subject"].lower() == subject_of(subject).lower()]
    if due: cards = sorted((c for c in cards if c["due"] <= now), key=lambda c: c["due"])
    return {"items": [shown(c) for c in cards], "subjects": sorted({c["subject"] for c in every})}

class ReviewIn(BaseModel): result: Literal["again", "good", "easy"]

@router.post("/me/flashcards/{cid}/review")
def review(cid: str, b: ReviewIn, u: M.User = Depends(on), db: Session = Depends(get_db)):
    r = kv_lock(db, NS, u.id); cards = [dict(c) for c in (r.value or {}).get("cards") or []]; now = M.now_ms()
    c = next((x for x in cards if x["id"] == cid), None)
    if not c: raise HTTPException(404, "No such card")
    from . import deck_share; deck_share.spend(db, u)      # the day's number, only while shared study cards are on
    box = 0 if b.result == "again" else min(len(BOXES) - 1, c["box"] + (2 if b.result == "easy" else 1))
    c.update(box=box, due=now + (600_000 if b.result == "again" else BOXES[box] * DAY), reviews=[*c["reviews"][-19:], now])
    r.value = {"cards": cards}; db.commit(); return shown(c)

@router.delete("/me/flashcards/{cid}")
def delete(cid: str, u: M.User = Depends(on), db: Session = Depends(get_db)):
    r = kv_lock(db, NS, u.id); r.value = {"cards": [x for x in (r.value or {}).get("cards") or [] if x["id"] != cid]}; db.commit(); return {"ok": True}

@router.get("/me/study-progress")
def progress(u: M.User = Depends(on), db: Session = Depends(get_db)):
    cards = deck(db, u.id); now = M.now_ms()
    return {"cards": len(cards), "due": sum(c["due"] <= now for c in cards), "byBox": [sum(c["box"] == i for c in cards) for i in range(len(BOXES))],
            "reviewsThisWeek": sum(t > now - 7 * DAY for c in cards for t in c["reviews"])}

def next_at(db: Session, uid: str, hour: int, now: int) -> int:
    """The next time it is that hour where this person lives."""
    from .routes_wellbeing import prefs_of
    off = dt.timedelta(minutes=prefs_of(db, uid)["tzOffset"]); t = dt.datetime.fromtimestamp(now / 1000, dt.timezone.utc) + off
    at = t.replace(hour=hour, minute=0, second=0, microsecond=0); at += dt.timedelta(days=at <= t); return int((at - off).timestamp() * 1000)

class ReminderIn(BaseModel): hour: int | None = Field(default=None, ge=0, le=23)      # None: no reminder

@router.get("/me/study-reminder")
def get_reminder(u: M.User = Depends(on), db: Session = Depends(get_db)):
    r = db.get(M.KV, (REM, u.id)); return {"hour": (r.value or {}).get("hour") if r else None}

@router.put("/me/study-reminder")
def put_reminder(b: ReminderIn, u: M.User = Depends(on), db: Session = Depends(get_db)):
    r = kv_lock(db, REM, u.id)
    if b.hour is None: db.delete(r)
    else: r.value = {"hour": b.hour, "next": next_at(db, u.id, b.hour, M.now_ms())}
    db.commit(); return {"hour": b.hour}

def remind_due(db: Session) -> int:
    """Everybody whose time has come, 200 at a time (each commit lets go of its rows); at most 50 rounds, so that the other reminders get their turn."""
    n = 0
    for _ in range(50):
        sent, rows = _round(db); n += sent
        if rows < 200: break
    return n

def _round(db: Session) -> tuple[int, int]:
    """From the schedule loop. Two workers: each row is one's."""
    now = M.now_ms(); n = 0
    rows = db.scalars(select(M.KV).where(M.KV.ns == REM, kv_ms("next") <= now).order_by(M.KV.key).limit(200).with_for_update(skip_locked=True)).all()
    for r in rows:
        u = db.get(M.User, r.key); r.value = {**r.value, "next": next_at(db, r.key, r.value["hour"], now)}
        if not u or u.suspended or (u.settings or {}).get("deletedAt") or not feature(db, u, "flashcards"): continue
        if due := sum(c["due"] <= now for c in deck(db, u.id)): db.add(M.Notice(user_id=u.id, kind="system", title=f"{due} flashcard{'s' if due > 1 else ''} to revise", body="A few minutes now keeps them fresh.")); n += 1
    db.commit(); return n, len(rows)
